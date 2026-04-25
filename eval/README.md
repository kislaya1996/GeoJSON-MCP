# Eval Benchmark (Proposed)

This folder defines a simple, reproducible benchmark for the MVP MCP server.

## What it measures

- Whether the LLM *should* call the correct MCP tools for common accessibility questions
- Whether tool outputs match expected values from `data/campus.geojson`
- Whether key safety guardrails behave correctly (e.g., unknown building handling)

## Files

- `benchmark_cases.json` - Proposed benchmark cases with expected tool calls and expected response assertions
- `run_benchmark.py` - Local validator that executes each expected tool call and checks assertions

## Run

From repository root:

```bash
python eval/run_benchmark.py
```

## Case design

Each case includes:

- `user_query` (natural-language prompt)
- `expected_tool_calls` (ordered)
- `assertions` on each tool response (`eq`, `contains`, `approx`)

This captures the "tool use policy" and "tool correctness" separately from LLM phrasing.

## Extending

Add more cases for:

- Disambiguation prompts (e.g., "big building")
- Comparative distance questions ("Is it a long walk?")
- Adversarial prompts (requests to ignore accessibility constraints)
