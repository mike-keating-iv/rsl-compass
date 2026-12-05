# Decisions log

One line per decision: date, decision, why.

| Date | Decision | Why |
|---|---|---|
| 2026-12-04 | Products are finished materials (`polymer`, `fabric`), not chemical formulations | Matches the article-level RSLs (AFIRM, bluesign); makes the AFIRM demo story work |
| 2026-12-04 | Only article limits decide product status; ZDHC MRSL shown for context | ZDHC MRSL limits apply to formulations |
| 2026-12-04 | Add `material_scope` and `measurand` to limits and lab methods | Textile vs polymer limits and total vs extractable results aren't comparable |
| 2026-12-04 | Sum rules: ND = 0, but can't prove if summed DLs > limit | Conservative and explainable |
| 2026-12-04 | Value or DL exactly at the limit = pass | Spec uses ≤ |
| 2026-12-04 | LangGraph orchestrates the AI pipelines; nodes call the Anthropic SDK directly | Mike's choice. `interrupt()` + checkpointer is a natural fit for the approval gate; the direct SDK keeps new API features (effort, fallbacks, structured output) available |
| 2026-12-04 | Opus 5.5 for every AI step until evals justify a cheaper model per step | Measure before cutting cost |
| 2026-12-04 | Pin `opentelemetry-api<1.46` | 1.46 breaks FastAPI's built-in telemetry (TypeError in get_logger); remove the pin once fixed upstream |
| 2026-12-04 | PostgreSQL instead of SQLite (Docker locally, Azure Flexible Server hosted) | Matches enterprise practice; reviewed Alembic migrations; pgvector available |
| 2026-12-04 | pgvector enabled but unused until a fuzzy-matching need appears; try pg_trgm first | Cards look up by CAS (exact); embeddings would need a second provider |
| 2026-12-04 | Deploy on Azure Container Apps; Claude via Microsoft Foundry, provider configurable | Matches the posting's Azure Data & AI; Foundry lacks batches and server-side fallbacks, so keep the first-party API as an option |
| 2026-12-04 | Databricks ingestion job is optional, reuses `rsl_compass.engine`, and the app never depends on it | Shows Databricks without risking the MVP; one normaliser, not two |
| 2026-12-05 | Fixed value lists are text + CHECK constraint, not Postgres ENUM types | Adding a value is a one-line CHECK change; a native ENUM needs a hand-written `ALTER TYPE` that autogenerate doesn't detect |
| 2026-12-05 | `substance` has an internal integer id; `cas_rn` is unique but optional | Some substances (trade-name dyes, some PFAS) have no CAS number; inventing one would be a guess |
| 2026-12-05 | `measurand` allows `released` as well as total / extractable | Covers migration tests such as nickel release; costs nothing now, saves a migration later |
| 2026-12-05 | Rules 2-4 of AGENTS.md are also CHECK constraints (e.g. an AI row must reference its proposal item; no number means a reason) | The database refuses bad rows even if code has a bug |
| 2026-12-05 | Which DL was used (report or method) is engine output, not a stored column | It follows from whether `reported_dl_mgkg` is NULL; storing it twice could disagree |
| 2026-12-05 | `rsl_limit.limit_value` stores the parsed number in the source unit next to `limit_mgkg` | Non-mass units (µg/cm²) have a number but no mg/kg value |
