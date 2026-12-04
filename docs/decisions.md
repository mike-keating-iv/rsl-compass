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
