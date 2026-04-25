"""Campus accessibility MCP server.

MVP server that loads a GeoJSON dataset with buildings, entrances, and paths,
then exposes spatial tools for LLM-assisted map exploration.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

import geopandas as gpd
from mcp.server.fastmcp import FastMCP
from shapely.geometry import Point

DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "campus.geojson"


def _load_data() -> gpd.GeoDataFrame:
    if not DATA_PATH.exists():
        raise FileNotFoundError(f"GeoJSON not found at {DATA_PATH}")

    gdf = gpd.read_file(DATA_PATH)
    if "feature_type" not in gdf.columns:
        raise ValueError("GeoJSON must include a 'feature_type' property on all features.")
    return gdf


GDF = _load_data()
MCP = FastMCP("Campus Accessibility MCP")


def _nearest_row(source_point: Point, candidates: gpd.GeoDataFrame) -> Optional[Dict[str, Any]]:
    if candidates.empty:
        return None

    local = candidates.copy()
    local["distance_m"] = local.geometry.distance(source_point)
    nearest = local.loc[local["distance_m"].idxmin()]

    return {
        "id": nearest.get("id"),
        "name": nearest.get("name"),
        "feature_type": nearest.get("feature_type"),
        "building_name": nearest.get("building_name"),
        "accessible": nearest.get("accessible"),
        "distance_m": round(float(nearest.get("distance_m")), 2),
        "coordinates": list(nearest.geometry.coords)[0] if nearest.geometry.geom_type == "Point" else None,
    }


@MCP.tool()
def get_nearest_facility(
    lat: float,
    lon: float,
    facility_type: str,
    building_name: Optional[str] = None,
    accessible_only: bool = False,
) -> Dict[str, Any]:
    """Find nearest facility from a coordinate.

    Args:
        lat: User y-coordinate in meters.
        lon: User x-coordinate in meters.
        facility_type: Feature type to search (e.g., 'entrance', 'building').
        building_name: Optional building filter (useful for entrances).
        accessible_only: If true, only return entries tagged accessible.
    """
    user_point = Point(lon, lat)
    candidates = GDF[GDF["feature_type"] == facility_type]

    if building_name:
        if "building_name" in candidates.columns:
            candidates = candidates[candidates["building_name"] == building_name]
        elif "name" in candidates.columns and facility_type == "building":
            candidates = candidates[candidates["name"] == building_name]

    if accessible_only and "accessible" in candidates.columns:
        candidates = candidates[candidates["accessible"] == True]  # noqa: E712

    nearest = _nearest_row(user_point, candidates)
    if nearest is None:
        return {
            "found": False,
            "message": "No matching facilities found for the given filters.",
        }

    return {"found": True, "query": {"lat": lat, "lon": lon, "facility_type": facility_type}, "nearest": nearest}


@MCP.tool()
def check_accessibility(building_name: str) -> Dict[str, Any]:
    """Return accessibility details for a building and its entrances."""
    building = GDF[(GDF["feature_type"] == "building") & (GDF["name"] == building_name)]
    entrances = GDF[(GDF["feature_type"] == "entrance") & (GDF["building_name"] == building_name)]

    if building.empty:
        return {"found": False, "message": f"Building '{building_name}' not found."}

    b = building.iloc[0]
    accessible_entrances = entrances[entrances["accessible"] == True] if "accessible" in entrances.columns else entrances  # noqa: E712

    return {
        "found": True,
        "building": {
            "name": b.get("name"),
            "building_type": b.get("building_type"),
            "floors": b.get("floors"),
            "wheelchair_accessible": b.get("wheelchair_accessible"),
        },
        "entrances": {
            "total": int(len(entrances)),
            "accessible_count": int(len(accessible_entrances)),
            "items": [
                {
                    "id": e.get("id"),
                    "name": e.get("name"),
                    "accessible": e.get("accessible"),
                    "curb_cut": e.get("curb_cut"),
                }
                for _, e in entrances.iterrows()
            ],
        },
    }


@MCP.tool()
def describe_perimeter(building_name: str) -> Dict[str, Any]:
    """Return perimeter shape details for a named building."""
    rows = GDF[(GDF["feature_type"] == "building") & (GDF["name"] == building_name)]
    if rows.empty:
        return {"found": False, "message": f"Building '{building_name}' not found."}

    row = rows.iloc[0]
    geom = row.geometry
    minx, miny, maxx, maxy = geom.bounds
    coords = []
    if geom.geom_type == "Polygon":
        coords = [list(c) for c in geom.exterior.coords]

    return {
        "found": True,
        "building_name": building_name,
        "geometry_type": geom.geom_type,
        "area_sq_m": round(float(geom.area), 2),
        "perimeter_m": round(float(geom.length), 2),
        "bounding_box": {"min_lon": minx, "min_lat": miny, "max_lon": maxx, "max_lat": maxy},
        "coordinates": coords,
    }


@MCP.tool()
def get_path_info(from_lat: float, from_lon: float, to_lat: float, to_lon: float) -> Dict[str, Any]:
    """Return path segments nearest to source and destination, with accessibility cues."""
    paths = GDF[GDF["feature_type"] == "path"].copy()
    if paths.empty:
        return {"found": False, "message": "No path features found."}

    source = Point(from_lon, from_lat)
    dest = Point(to_lon, to_lat)
    paths["source_dist_m"] = paths.geometry.distance(source)
    paths["dest_dist_m"] = paths.geometry.distance(dest)
    paths["score"] = paths["source_dist_m"] + paths["dest_dist_m"]
    nearest_paths = paths.nsmallest(3, "score")

    segments = []
    for _, p in nearest_paths.iterrows():
        width = p.get("width_m")
        surface = p.get("surface")
        wheelchair_friendly = bool(surface == "paved" and width is not None and float(width) >= 1.5)
        segments.append(
            {
                "id": p.get("id"),
                "name": p.get("name"),
                "surface": surface,
                "width_m": width,
                "length_m": round(float(p.geometry.length), 2),
                "wheelchair_friendly": wheelchair_friendly,
            }
        )

    return {
        "found": True,
        "from": {"lat": from_lat, "lon": from_lon},
        "to": {"lat": to_lat, "lon": to_lon},
        "candidate_segments": segments,
    }


@MCP.resource("campus://schema")
def campus_schema() -> str:
    """Describe dataset assumptions for prompting."""
    schema = {
        "coordinate_system": "Synthetic local XY meters (planar)",
        "feature_types": ["building", "entrance", "path"],
        "important_properties": {
            "building": ["name", "building_type", "floors", "wheelchair_accessible"],
            "entrance": ["building_name", "accessible", "curb_cut"],
            "path": ["surface", "width_m"],
        },
    }
    return json.dumps(schema, indent=2)


if __name__ == "__main__":
    MCP.run()
