# Copilot instructions

All project rules live in [AGENTS.md](../AGENTS.md). Read it first; it overrides anything here.

When reviewing a pull request, check these first, in this order:

1. `backend/rsl_compass/engine/` imports nothing from `rsl_compass.ai` or any LLM SDK (`anthropic`, `langfuse`, `openai`, `langchain*`).
2. Nothing in `backend/tests/engine/` was edited or deleted. If it was, say so at the top of the review: only the human writes those tests.
3. Every database change has an Alembic migration. No hand-written schema changes.
4. Limits and results use `NUMERIC` / `Decimal`, never `float`.
5. Every stored limit or result keeps `*_raw` and `unit_raw` next to the normalised mg/kg value.
6. Nothing AI-extracted is written to `rsl_limit` or `test_result` except through `POST /proposals/{id}/decide`.
7. Anything that can't be parsed or matched becomes "needs review" with a reason. Flag silent drops, defaults and guesses.
8. The PR stays inside one area (`backend/` or `frontend/`). If it touches both, flag it unless it is an API contract change with regenerated types.
9. No secrets, real lab names, client names or employer names in code, data or fixtures.
10. The PR description fills in every section of the template, including "Concept to learn" and "How to check it". If the explanation is missing, vague or doesn't match the diff, say so.

Write review comments for someone learning: say *why* something is a problem and link the relevant docs, not just what to change.
