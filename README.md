# Campus Accessibility MCP Demo

A simple MVP showing how an LLM can query campus map data through an MCP server backed by GeoPandas.

## What this demonstrates

- Structured map reasoning from GeoJSON (not vision guesses)
- Accessibility-aware answers (`accessible`, `path_surface`, `path_width_m`)
- Deterministic spatial queries (nearest facilities, building perimeter)
- MCP tools an LLM can call to answer navigation questions

## Project structure

- `data/campus.geojson` - Small synthetic campus dataset
- `src/campus_mcp_server.py` - MCP server + GeoPandas query tools
- `eval/benchmark_cases.json` - Proposed benchmark cases with expected tool-call outputs
- `eval/run_benchmark.py` - Local benchmark validator
- `WORKPLAN.md` - Critique, execution plan, and architecture diagrams
- `requirements.txt` - Python dependencies

## Quick start

1. Create a virtual environment and install dependencies:

   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. Run the MCP server:

   ```bash
   python src/campus_mcp_server.py
   ```

3. Connect from an MCP-compatible client and call tools such as:
   - `get_nearest_facility`
   - `check_accessibility`
   - `describe_perimeter`
   - `get_path_info`

4. Run the benchmark harness:

   ```bash
   python eval/run_benchmark.py
   ```
