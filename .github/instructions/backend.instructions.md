---
applyTo: "backend/**"
---

Backend rules (full list in AGENTS.md):

- `engine/` is deterministic Python. Flag any import of `rsl_compass.ai`, `anthropic`, `langfuse`, `openai` or `langchain*` there.
- Model clients come only from `rsl_compass/ai/client.py`. Flag any other place that constructs one.
- Graph nodes call models only through the wrapper in `ai/client.py` (Pydantic output model in, validated object out). Flag a node that calls a provider SDK directly.
- Inside the wrapper's Claude path: `client.messages.parse(...)`, set `output_config.effort`, and check `stop_reason == "refusal"`. The `local` path must turn an invalid or empty answer into a bounded retry, then needs review.
- Live model calls respect the daily spend cap; the deployed config never uses `LLM_PROVIDER=local`.
- Every LangGraph retry loop has a maximum count.
- Unit conversion: ppm = mg/kg; % × 10,000; µg/kg ÷ 1,000. Non-mass units (µg/cm²) are never converted. A value or DL exactly equal to the limit is a pass.
- Use `Decimal` and `NUMERIC` for limits and results, never `float`.
- If the API changed, `backend/openapi.json` must be regenerated in the same PR (`uv run python scripts/export_openapi.py`).
