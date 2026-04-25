"""Run benchmark cases against local campus MCP tool functions.

This validates expected tool-call responses for the synthetic dataset.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import sys
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
BENCHMARK_PATH = ROOT / "eval" / "benchmark_cases.json"
sys.path.insert(0, str(ROOT))

from src.campus_mcp_server import (  # noqa: E402
    check_accessibility,
    describe_perimeter,
    get_nearest_facility,
    get_path_info,
)

TOOL_FUNCS = {
    "get_nearest_facility": get_nearest_facility,
    "check_accessibility": check_accessibility,
    "describe_perimeter": describe_perimeter,
    "get_path_info": get_path_info,
}


def _get_path(data: Any, path: str) -> Any:
    current = data
    for token in path.split("."):
        if isinstance(current, list):
            current = current[int(token)]
        else:
            current = current[token]
    return current


def _assert(assertion: Dict[str, Any], actual: Dict[str, Any]) -> str | None:
    path = assertion["path"]
    op = assertion["op"]
    expected = assertion["value"]
    observed = _get_path(actual, path)

    if op == "eq":
        if observed != expected:
            return f"{path}: expected {expected!r}, got {observed!r}"
        return None

    if op == "contains":
        if expected not in str(observed):
            return f"{path}: expected substring {expected!r}, got {observed!r}"
        return None

    if op == "approx":
        tolerance = float(assertion.get("tolerance", 1e-6))
        if not math.isclose(float(observed), float(expected), abs_tol=tolerance):
            return (
                f"{path}: expected approx {expected!r} +/- {tolerance}, "
                f"got {observed!r}"
            )
        return None

    return f"Unsupported assertion op {op!r}"


def run() -> int:
    suite = json.loads(BENCHMARK_PATH.read_text(encoding="utf-8"))
    total_calls = 0
    failed_calls = 0
    failures: List[str] = []

    for case in suite["cases"]:
        case_id = case["id"]
        for step_idx, step in enumerate(case["expected_tool_calls"], start=1):
            total_calls += 1
            tool = step["tool"]
            args = step["args"]
            fn = TOOL_FUNCS.get(tool)
            if fn is None:
                failed_calls += 1
                failures.append(f"[{case_id}#{step_idx}] Unknown tool: {tool}")
                continue

            try:
                response = fn(**args)
            except Exception as exc:  # pragma: no cover
                failed_calls += 1
                failures.append(f"[{case_id}#{step_idx}] Tool raised error: {exc}")
                continue

            for assertion in step["assertions"]:
                error = _assert(assertion, response)
                if error:
                    failed_calls += 1
                    failures.append(f"[{case_id}#{step_idx}] {error}")

    passed_calls = total_calls - failed_calls
    print(f"Benchmark: {suite['suite_name']}")
    print(f"Tool calls checked: {total_calls}")
    print(f"Passed checks: {passed_calls}")
    print(f"Failed checks: {failed_calls}")
    if failures:
        print("\nFailures:")
        for item in failures:
            print(f"- {item}")
        return 1

    print("\nAll benchmark checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
