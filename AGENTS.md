# RSL Compass: agent context

Shared context for every coding agent (Claude Code, Antigravity, Copilot). Read this before changing anything.

## What this is

A portfolio app that compares restricted substance lists (**AFIRM RSL, bluesign, ZDHC MRSL**) and checks whether a product passes them, using lab test results. It answers one question in plain language: *does this product pass, against which lists, and how sure are we?*

- **Products are finished materials:** `polymer` (raw material, e.g. PET chip) or `fabric`. Not chemical formulations.
- Hero user: a product manager who knows the product but not the toxicology.
- Spec: `docs/Portfolio Project Spec RSL Compass.md`. Plan: `docs/PLAN.md`. Model choices: `docs/MODELS.md`.

## Non-negotiable rules

1. **AI never decides pass/fail.** All compliance logic lives in `backend/rsl_compass/engine/` as deterministic Python with unit tests. `engine/` must not import anything from `ai/` or any LLM SDK (a test enforces this).
2. **Nothing AI-extracted enters the database without human approval.** AI output becomes a `proposal_batch` / `proposal_item`; only `POST /proposals/{id}/decide` writes to `rsl_limit` or `test_result`.
3. **Store raw next to normalised.** Every limit and result keeps `*_raw` and `unit_raw` exactly as the source wrote them, plus the normalised mg/kg value.
4. **Never silently drop or guess.** Anything the rules can't parse or match becomes **needs review**, with a reason.
5. **Engine tests are written by the human.** Don't edit or delete tests in `backend/tests/engine/` to make code pass. If a test looks wrong, stop and say so.

## Result statuses

| Status | Rule |
|---|---|
| Pass (green) | value ≤ limit, or not detected with detection limit (DL) ≤ limit |
| **Can't prove** (amber) | not detected, but DL > limit. This status is what sets the project apart. |
| Fail (red) | value > limit |
| Not tested (grey) | substance is linked to the product (`product_substance`) and on a selected list, but has no result |
| Needs review (outlined) | unit, scope, measurand or basis couldn't be resolved |

Product status = the worst status of its substances: fail > can't prove > needs review > not tested > pass.

## Matching rules

- Only **article** limits decide product status. Formulation limits (mostly ZDHC MRSL) are shown but never used for status.
- `material_scope` (textile / polymer / all) must cover the product type (fabric → textile).
- `measurand` (total / extractable) of the limit and the lab method must match, otherwise needs review.
- Units: ppm = mg/kg; % × 10,000; µg/kg ÷ 1,000. Non-mass units (µg/cm²) are never converted.
- Group limits expand through `group_member`; keep the basis. Sum rules: ND counts as 0, but if the members' summed DLs exceed the limit the result is can't prove.
- DL: use the DL on the lab report if given, otherwise `lab_method.detection_limit_mgkg`; record which one was used.
- Value or DL exactly equal to the limit → pass.

## Layout

```
backend/   Python 3.12+, uv, FastAPI, PostgreSQL + SQLAlchemy 2 + Alembic, Pint, LangGraph, pytest, ruff, mypy
  rsl_compass/{db,engine,ingest,chemdata,ai,api}
  tests/   evals/
frontend/  Next.js + TypeScript; talks to the backend only through generated OpenAPI types
pipelines/databricks/  optional Databricks ingestion job (imports rsl_compass.engine; never required by the app)
mcp/       TypeScript MCP server (stretch goal)
data/      raw/ (source PDFs, may be gitignored for licence reasons), seed/, synthetic/
docs/      spec, plan, decisions.md, ai-corrections.md
```

## Areas: one agent per area

- `backend/`: Claude Code. `frontend/`: Antigravity. PR review: Copilot plus the human.
- Don't edit another area's files. If you need an API change, change the backend contract and regenerate the types in a separate commit.

## Explain your work (the human is learning)

This is a learning project as much as a portfolio. The human must be able to explain every part of it in an interview. Optimise for their understanding, not just for working code.

**Before a non-trivial task** (more than a small fix), give a short plan in plain language: what you will build, why this approach, which files change, and one alternative you rejected and why. Wait for a go-ahead if the plan has a real choice in it.

**While working**
- The first time a tool, library or pattern appears in this repo (Alembic migration, LangGraph `interrupt()`, Pint units, FastAPI dependency, React server component, ...), explain it in two or three sentences with a link to the official docs, and add it to `docs/learning-log.md`.
- Comments explain *why*, not *what*. Link the rule in AGENTS.md or the decision in `docs/decisions.md` when code enforces one.
- Don't add a dependency without saying what it does and why the standard library or an existing dependency won't do.
- Prefer plain, readable code over clever code. If something must be clever, explain it in a comment.

**After the task**, finish with:
1. **What changed:** files and a one-line purpose for each.
2. **Why:** the key decision. If it's a lasting one, add a row to `docs/decisions.md`.
3. **Concept to learn:** the one idea in this change most worth understanding, explained simply.
4. **Check it yourself:** the exact command(s) to run and what you should see.
5. **Try it:** an optional small exercise (change X and watch Y happen, or write the next test case yourself).

**Leave the human the parts worth learning.** When a small, well-defined piece would teach a core concept (especially in `engine/`), offer to leave it as a `TODO(human)` with a hint instead of writing it.

**Pull requests** use `.github/pull_request_template.md` and fill in every section.

## Working in parallel

- Each agent works in its own git worktree and branch: `be/...` for Claude Code in the main checkout, `fe/...` for Antigravity in `../rsl-compass-frontend` (`git worktree add ../rsl-compass-frontend -b fe/<feature>`).
- Every change reaches `main` through a PR: CI, then Copilot review, then the human merges. Never push to `main`.
- **API contract:** `backend/openapi.json` is the single hand-off between areas. The backend regenerates it with `uv run python scripts/export_openapi.py` (from `backend/`) whenever the API changes; CI fails if it is stale. The frontend generates its types from that file only.
- **Shared memory:** record decisions in `docs/decisions.md` and AI mistakes in `docs/ai-corrections.md`, so the other agents see them. Read both before starting a task.
- Copilot review rules: `.github/copilot-instructions.md` and `.github/instructions/`. Protected paths: `.github/CODEOWNERS`.

## Commands

```bash
# database (local)
docker compose up -d db
# backend
cd backend && uv sync && uv run alembic upgrade head && uv run pytest && uv run ruff check . && uv run mypy rsl_compass
# frontend
cd frontend && npm ci && npm run lint && npx next typegen && npx tsc --noEmit && npm run build
```

## AI code conventions

- Orchestration: one LangGraph `StateGraph` per feature in `rsl_compass/ai/graphs/`. The human approval gate is `interrupt()` with the `PostgresSaver` checkpointer (thread_id = proposal_batch id). Every retry loop has a maximum count.
- Model calls inside nodes go through the one wrapper in `ai/client.py` (prompt + Pydantic output model in, validated Pydantic object out), never a provider SDK directly, and not `langchain-anthropic`. Deterministic nodes call `engine/` or the validators.
- Claude path (inside the wrapper): `client.messages.parse(...)`; default model `claude-opus-5-5`; set `output_config.effort` explicitly; check `stop_reason == "refusal"`; turn on server-side fallbacks.
- Prompts live in `backend/rsl_compass/ai/prompts/` with a version. Log model, prompt version and token cost (Langfuse).
- Database: PostgreSQL only. Never change the schema by hand; every change is an Alembic migration. Use `NUMERIC` for limits and results, never float.
- Model provider is a setting (`LLM_PROVIDER=foundry|anthropic|local`); get the client from `ai/client.py` and never construct one elsewhere. Code must work on all three (no Message Batches or server-side fallbacks on Foundry; no effort, refusal stop reason or PDF input on `local`). `local` is for development and evals only, never the deployed demo. See `docs/MODELS.md` §2c.
- Demo cost: model responses are cached by (document hash, prompt version, provider, model); live calls on the public demo respect the daily spend cap (`DEMO_DAILY_SPEND_CAP_USD`).
- Secrets only from the environment (`backend/.env`, gitignored): `ANTHROPIC_API_KEY`, `ANTHROPIC_FOUNDRY_API_KEY`, `CAS_API_KEY`, `DATABASE_URL`, `LANGFUSE_*`. Never commit or log them. (`LOCAL_LLM_BASE_URL` and `LOCAL_LLM_MODEL` are settings, not secrets.)

## Data and licences

- CAS Common Chemistry is CC BY-NC 4.0: keep the project non-commercial and credit CAS in the UI.
- Check each RSL's licence before committing its files; if redistribution isn't allowed, use `scripts/download_sources.py`.
- Lab data is anonymised: no real lab, client or employer names anywhere.
