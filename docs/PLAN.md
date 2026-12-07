# RSL Compass: Build Plan

Derived from [Portfolio Project Spec RSL Compass.md](Portfolio%20Project%20Spec%20RSL%20Compass.md). Target: the demo story working end to end in about 10 focused days.

**Definition of done for the MVP:** a PM uploads a new AFIRM PDF, approves the proposed changes, two products turn amber because a limit dropped below the lab's detection limit, the PM opens a plain-language substance card, and the demo is live at a public URL with evals running in CI.

### Scope change (2026-12-04): finished products, not formulations

This replaces the spec's "MVP treats products as chemical formulations".

- **Products are finished materials of two types: `polymer` (raw material, e.g. PET chip/resin) and `fabric`.**
- Product status is checked against **article-level limits** (`applies_to = article`). Formulation-level limits are still loaded and shown in the comparison grid, but they never decide a product's status.
- **Material scope matters.** Article RSLs often set different limits for textiles and for polymers/plastics. Every `rsl_limit` gets a `material_scope` (textile / polymer / all), and a product is checked only against limits whose scope covers its type.
- **ZDHC changes role.** The ZDHC MRSL sets limits on chemical formulations, not finished goods (check this against the current PDF). It stays in the grid as "input chemistry" context, but by default it isn't used for product status. AFIRM RSL and the bluesign article-level list (BSSL/RSL) drive the product statuses.
- The demo story now works directly with an AFIRM update (this resolves G1).
### Platform change (2026-12-04): Postgres, Azure, optional Databricks

Chosen to match the target job posting (Azure Data & AI, Databricks/Spark):

- **Database: PostgreSQL** (not SQLite), via SQLAlchemy 2 + Alembic. Local: Docker Compose with the `pgvector/pgvector` image. Hosted: Azure Database for PostgreSQL Flexible Server (or Neon's free tier as a fallback). Every schema change is an Alembic migration that gets reviewed in a pull request.
- **pgvector: enabled, used only where it earns its place.** Substance cards look substances up by CAS number, an exact key, so they don't need vector search. Use the extension only when there's a fuzzy-matching job; the likeliest is matching analyte names on lab reports that have no CAS number. Try `pg_trgm` first and switch to embeddings only if it isn't good enough, because embeddings need a second provider (Claude has no embeddings endpoint).
- **LangGraph checkpointer: `PostgresSaver`** in the same database, instead of `SqliteSaver`.
- **Deploy: Azure Container Apps**; images in Azure Container Registry; secrets in Container Apps secrets or Key Vault. GitHub Actions deploys with OIDC (no long-lived keys).
- **Model calls: Claude through Microsoft Foundry on Azure, as a setting.** `LLM_PROVIDER=foundry|anthropic`; both SDK clients have the same `messages` interface. On Foundry, Message Batches and server-side fallbacks aren't available, so use the SDK's client-side refusal-fallback middleware, and skip batching (substance cards cost about $3 at full price, so that's acceptable). See [MODELS.md](MODELS.md).
- **Local models (added 2026-12-06): a third provider for development and evals only.** `LLM_PROVIDER=local` calls an open-weight model through Ollama on the dev GPU (RTX 3080, 12 GB). It gives free iteration, a local column in the eval comparison and a data-privacy story. It is never used by the deployed demo. The demo keeps cost near $0 by replaying cached model responses for its curated documents, with a rate limit and a daily spend cap for live uploads. See [MODELS.md](MODELS.md) §2c-2d.
- **Databricks (optional, ingestion only):** a job on Databricks Free Edition that loads the RSL versions into Delta tables (bronze: raw parsed rows → silver: normalised), then writes the cleaned limits to Postgres. It imports the same `rsl_compass.engine` normalisation code (built as a wheel), so the app and the pipeline can't disagree on units. The app must never depend on it: `make seed` remains the local path that does the same thing without Databricks.

- **CAS Common Chemistry API access: received.** Store the key as `CAS_API_KEY` in `backend/.env`, which is gitignored. Never commit it.

---

## 0. Spec gaps to settle before coding

These come from reading the spec closely. Each needs a decision; my recommendation is given.

| # | Gap | Why it matters | Recommendation |
|---|-----|----------------|----------------|
| G1 | ~~Scope mismatch in the demo story.~~ **Resolved** by the move to finished products. | - | The demo uses an AFIRM update. |
| G12 | **Material scope.** One substance can have different article limits for textiles and for plastics/polymers, and some lists exempt materials outright. | Checking a polymer against a textile limit gives a wrong status. | Add `rsl_limit.material_scope` (textile / polymer / all) and `product.type` (polymer / fabric). If the scope is unclear, mark the limit "needs review"; never guess. |
| G13 | **Total vs extractable.** Some article limits are for *extractable* content (e.g. heavy metals in artificial sweat) and others for *total* content. A lab method measures one or the other. | Comparing a total-content result to an extractable limit (or the reverse) is not like-for-like. | Add `measurand` (total / extractable / released) to both `rsl_limit` and `lab_method`. If they don't match, the status is "needs review", with the reason shown. |
| G14 | **Units other than mass fractions.** Article RSLs sometimes use units like µg/cm² or µg/cm²/week, which can't be converted to mg/kg. | Pint can't convert them, and the converter mustn't pretend it can. | Store them raw and never convert to mg/kg. Only compare them with results in the same unit; otherwise the status is "needs review". These are mostly outside polymer/fabric, but handle them anyway. |
| G15 | **What does ZDHC contribute?** Its MRSL limits apply to chemical formulations. | Mixing it into product status would repeat the formulation/article mismatch. | Show ZDHC in the grid and on substance pages. Leave it out of product status by default, and add a toggle later if you want it. |
| G2 | **No product-to-substance link.** "Not tested" fires for every substance on a selected list with no result. With 50-100 substances, every product would be mostly grey. | The product status page would be noise. | Add a `product_substance` table (product_id, cas_rn, expected: yes/possible). "Not tested" applies only to substances linked to the product. |
| G3 | **Approval workflow has no tables.** AI proposals must wait for a human, but there's nowhere to store them. | Core to "nothing goes in the DB until approved". | Add `proposal_batch` (id, kind: rsl_change / lab_report, source_pdf, status, created_at, approved_at) and `proposal_item` (batch_id, payload JSON, citation_page, confidence, decision). |
| G4 | **Substance cards are "cached in the database" but have no table.** | Needs a home, plus provenance. | Add `substance_card` (cas_rn, body, sources JSON, model, prompt_version, fk_grade, faithfulness, generated_at). |
| G5 | **No `lab` table**, although `lab_method.lab_id` references one. | Minor. | Add `lab` (lab_id, display_name, accreditation). |
| G6 | **Test results keep only the normalised value.** The spec's key rule is "store raw next to normalised" for limits. | Same audit argument applies to lab data. | `test_result` gets value_raw, unit_raw, value_mgkg, is_nd, reported_dl_mgkg. |
| G7 | **Sum rules with "not detected" members.** How does ND count in a group total? | Changes pass/fail for PFAS, APEOs, azo amines. | Conservative default: ND counts as 0 for the sum, **but** if the sum of the members' detection limits exceeds the limit, the group is "can't prove". Make this a documented, tested rule. |
| G8 | **Reported DL vs method DL.** A lab report may state its own DL, different from `lab_method.detection_limit_mgkg`. | Decides amber vs green. | Use the report's DL if given, else the method's. Record which was used. |
| G9 | **Boundary cases.** Value exactly equal to the limit; DL exactly equal to the limit. | Must be unambiguous in tests. | Both pass (spec says ≤). Write explicit tests. |
| G10 | **Agent framework choice** ("one agent SDK or LangGraph"). | Pick once, don't mix. | **Decided:** LangGraph `StateGraph` per feature, `interrupt()` for the approval gate, `PostgresSaver` checkpointer; nodes call one model wrapper (`ai/client.py`) with Pydantic structured output, using the Anthropic SDK on its Claude path. Opus 5.5 by default; cheaper or local models only per step after the evals. See [MODELS.md](MODELS.md). |
| G11 | **"Two versions of each list" may not all be public.** Older PDFs can be hard to find. | Blocks phase 1. | If a prior version is unavailable, keep the real current version and build the "previous" one with the synthetic version generator (phase 5 code, pulled forward). Say so in the README. |

---

## 1. Repository layout

One monorepo, split by area so the coding agents don't collide.

```
rsl-compass/
├── AGENTS.md / CLAUDE.md        # shared agent context (from the spec)
├── docs/                        # spec, plan, decisions log, correction log
├── data/
│   ├── raw/                     # RSL PDFs/Excel (gitignored if licence forbids; see download script)
│   ├── seed/                    # hand-curated CSVs: groups, products, lab methods, product_substance
│   └── synthetic/               # generated RSL versions and lab reports (eval fixtures)
├── backend/                     # Python 3.12, uv, FastAPI
│   ├── rsl_compass/
│   │   ├── db/                  # SQLAlchemy models, Alembic migrations
│   │   ├── engine/              # normalise.py, groups.py, strictest.py, status.py  (NO AI)
│   │   ├── ingest/              # pdfplumber parsers, seed loaders
│   │   ├── chemdata/            # CAS Common Chemistry + PubChem clients, cached
│   │   ├── ai/                  # extractors, validators, reviewers, card writer, verifier
│   │   └── api/                 # FastAPI routers
│   ├── evals/                   # generators + eval runners + scores history
│   └── tests/
├── frontend/                    # Next.js + TypeScript
├── mcp/                         # TypeScript MCP server (stretch)
├── docker/ & .github/workflows/
```

---

## 2. Phase-by-phase steps

Days overlap on purpose, as in the spec. Each step lists the output and how you know it's done.

### Phase 0: Setup (day 1, morning; about 2 hours)

1. ~~Request CAS Common Chemistry API access.~~ **Done.** Put the key in `backend/.env` as `CAS_API_KEY` and add a `.env.example` with a blank placeholder.
2. **Confirm with your employer** that the anonymised lab list can be used. *Done when:* you have a yes in writing.
3. **Write `CLAUDE.md` / `AGENTS.md`** from the spec: problem, the five statuses, the "AI never decides pass/fail" rule, the raw-plus-normalised rule, repo layout, commands, and the decisions from section 0. *Done when:* a fresh agent session can answer "what does can't-prove mean and where does that logic live?"
4. **Scaffold the repo:** `backend/` with uv, ruff, pytest, mypy; `frontend/` with create-next-app (TS, ESLint); pre-commit hooks; `.gitignore` covering `data/raw/` and `.env`.
5. **CI skeleton:** GitHub Actions job running ruff + pytest + `tsc --noEmit` + `next lint` on every PR.
6. **Start `docs/decisions.md`** (one line per decision) and **`docs/ai-corrections.md`** (date, agent, PR, what you corrected, why). This log is the interview evidence.

### Phase 1: Data (days 1-3, mostly you)

7. **Collect sources into `data/raw/`:** AFIRM RSL, bluesign BSSL, ZDHC MRSL, two versions each (see G11). Record URL, version, published date and licence terms in `data/raw/SOURCES.md`.
8. **Licence check per list.** If redistribution isn't allowed, gitignore the file and write `scripts/download_sources.py`.
9. **Map each list's scope structure.** For AFIRM and bluesign, write down how each one splits limits by material (textile, synthetic/plastic, etc.) and by measurand (total or extractable). This decides how `material_scope` and `measurand` get filled in. Pick the AFIRM limit change the demo will use.
10. **Pick the 50-100 substances**, chosen for finished polyester fabric and PET polymer:
    - Residues from textile wet processing: allergenic and carcinogenic disperse dyes, azo amines, APs/APEOs, PFAS, chlorobenzenes and chlorotoluenes, chlorophenols, formaldehyde, quinoline, organotins, chlorinated paraffins.
    - Substances specific to the polymer: antimony (PET catalyst), other heavy metals, phthalates, bisphenols, residual monomers and solvents such as DMF, PAHs.

    Save the list as `data/seed/substances.csv` (cas_rn, name, group, relevant_to: polymer / fabric / both).
11. **Map parent groups** from your earlier category list → `data/seed/groups.csv` and `group_members.csv`.
12. **Define the DB schema** (spec's 8 tables + `product_substance`, `proposal_batch`, `proposal_item`, `substance_card`, `lab`). SQLAlchemy 2 models + first Alembic migration (it also runs `CREATE EXTENSION IF NOT EXISTS vector` and `pg_trgm`). Use Postgres features where they help: `NUMERIC` for limits (not float), `CHECK` constraints for the enums, `JSONB` for proposal payloads. *Done when:* `alembic upgrade head` builds an empty database in the local Docker Postgres and in CI.
13. **Write the RSL parsers** (agent drafts, you check): one pdfplumber parser per list, each producing `rsl_limit` rows with limit_raw and unit_raw exactly as printed, plus page numbers. Messy tables fall back to manual CSV entry for now (the AI extractor comes in phase 4).
14. **Hand-check the parsed limits.** Spot-check at least 20% of rows per list against the PDF, all group/sum rules, and every non-numeric limit. Log error rates; they become the baseline the AI extractor must beat.
15. **Load the anonymised lab list** into `lab` and `lab_method` (method, analyte, DL in mg/kg, matrix: textile / polymer, measurand: total / extractable). Use methods for articles: e.g. ISO 14362-1 (azo amines), ISO 18254-1 (APEOs), ISO 14184-1 (formaldehyde), EN 17681 (PFAS), ISO 14389 (phthalates), extractable or total metals. Create 2-3 fictional labs with deliberately different DLs, so at least one lab's DL is above the tightened AFIRM limit. That is what produces the amber result in the demo.
16. **Create 5-10 fictional products:** 2-3 `polymer` (e.g. bright, semi-dull and recycled PET chip) and 4-6 `fabric` (e.g. dyed polyester knit, PFAS-free DWR-finished woven, printed fabric). Link each to its substances in `product_substance`. Design at least two products so the demo's tightened limit falls between their result and the lab DL. Ideally one is a polymer and one a fabric, to show that the material scope works.
17. **Write fictional test results** for those products as seed CSV (the parsed-PDF version comes in phase 4).
18. **Chemical data clients:** PubChem PUG REST (GHS hazards, synonyms, formula, SMILES) now; CAS Common Chemistry once access arrives. Cache every response to disk/DB with a timestamp; respect rate limits. *Done when:* every seed substance has identity + hazards, or is flagged "missing".
19. **`make seed`** rebuilds the whole DB from `data/` in one command. *Done when:* it is idempotent and runs in CI.
19b. **(Optional) Databricks ingestion job.** Do a one-hour spike first: on Databricks Free Edition, confirm that (a) a job can install the `rsl_compass` wheel, and (b) it can reach your hosted Postgres over the network. If either fails, keep the notebook as a Delta-only demo and load Postgres from its exported output. Notebook steps: read the parsed rows → bronze Delta table → normalise with `rsl_compass.engine` → silver Delta table → write to Postgres over JDBC. Check the result against `make seed`: the row-for-row output must be identical. Put the notebook source in `pipelines/databricks/` and the job definition in a Databricks Asset Bundle (`databricks.yml`). Do this **after** the demo works, unless the data phase finishes early.

### Phase 2: Comparison engine (days 2-4; tests written by you first)

20. **Write the tests before the code.** Turn the status table and section 0 decisions into pytest cases. Minimum set:
    - Units: ppm, mg/kg, %, µg/kg, g/kg, "ppb"; unknown unit → needs review.
    - Non-numeric limits: "not detected", "prohibited", "usage ban" → status, shown as text.
    - Pass on value < limit, value = limit; fail on value > limit.
    - ND with DL < limit → pass; DL = limit → pass; DL > limit → can't prove.
    - Each-basis group expands to members; sum-basis group checks the total; ND handling per G7.
    - Formulation vs article mismatch → flagged, never merged; formulation limits never affect product status.
    - Material scope: a polymer product ignores textile-only limits, a fabric ignores polymer-only ones; "all" applies to both; unclear scope → needs review.
    - Measurand mismatch (total result vs extractable limit) → needs review, with the reason.
    - Non-mass units (µg/cm²) are never converted to mg/kg.
    - Substance on list, linked to product, no result → not tested.
    - Strictest limit across selected lists, per applies_to, with the setting list named; ties name all lists.
    - Unparseable row never dropped: it surfaces as needs review.
21. **`engine/normalise.py`:** Pint registry with ppm/ppb defined as mass fractions; returns `NormalisedLimit` (value_mgkg | status, needs_review reason).
22. **`engine/groups.py`:** expand group limits to members, keep basis.
23. **`engine/strictest.py`:** combined strictest limit per (substance, applies_to, selected lists).
24. **`engine/status.py`:** per-result and per-product status; product status = worst of its substances (fail > can't prove > needs review > not tested > pass), with the reasons kept.
25. **`engine/diff.py`:** deterministic diff between two `rsl_version`s: added, removed, tightened, loosened, method changed, unit/basis changed. (The change extractor in phase 4 reuses this.)
26. **Property-based tests** with Hypothesis for unit round-trips and "strictest ≤ every input". *Done when:* engine coverage ≥ 95% and zero AI imports in `engine/` (enforce with an import-linter rule or a simple test).

### Phase 3: API and UI (days 3-6, in parallel with phase 2)

27. **Freeze the API contract first:** FastAPI routers + Pydantic response models; export OpenAPI and generate TS types (`openapi-typescript`) so the front-end agent works against a stable contract. Endpoints:
    - `GET /substances`, `GET /substances/{cas}` (limits per list, raw + normalised, hazards, card)
    - `GET /compare?lists=afirm,zdhc&applies_to=formulation`
    - `GET /products`, `GET /products/{id}/status?lists=...`
    - `GET /labs`, `GET /labs/{id}/methods`
    - `POST /uploads/rsl`, `POST /uploads/lab-report` → proposal batch
    - `GET /proposals/{id}`, `POST /proposals/{id}/decide` (approve/reject per item, then apply)
28. **Comparison grid page:** TanStack Table; one row per substance, a column per list (raw value on hover, normalised in cell), strictest column with the setting list as a badge, mismatch flags, filters by group / applies_to / list.
29. **Substance page:** plain-language card on top, then limits per list, then CAS identifiers, synonyms, GHS hazard pictograms, and lab methods that cover it with their DLs.
30. **Product status page:** overall status chip, per-substance table with the five statuses (amber made prominent), the reason text ("ND at 5 mg/kg, but ZDHC limit is 1 mg/kg"), and the evidence (report, lab, method).
31. **Labs page** (for the compliance lead): methods × analytes, DL vs strictest limit, gaps highlighted where DL > limit.
32. **Status legend + accessibility:** colour plus icon plus text for every status (don't rely on colour alone).
33. **E2E smoke test** with Playwright: grid loads, substance opens, product status shows the right chips from seed data.

### Phase 4: AI features (days 5-8)

Shared foundations first:

34. **`ai/client.py` + `ai/graphs/`:** LangGraph setup (state types, `PostgresSaver` checkpointer, Langfuse callback) and one wrapper for model calls: structured output into Pydantic models, retries on validation failure, prompt versioning, Langfuse tracing with token cost per call. The wrapper has three providers (`anthropic`, `foundry`, `local`; MODELS.md §2b-2c), a response cache keyed by (document hash, prompt version, provider, model), and the daily spend-cap check (MODELS.md §2d). Start with the `local` path, so wiring and prompt iteration cost nothing; switch to Claude for the first real eval numbers.
35. **Proposal/approval service:** each graph pauses with `interrupt()` after review and records a `proposal_batch`; `decide` resumes the graph (thread_id = batch id), and only its final node writes to `rsl_limit` or `test_result`. Approval is audited.

Then the three features, in the spec's order:

36. **Lab report parser** (easiest to evaluate):
    - pdfplumber table extraction → extractor agent maps to `TestResultProposal` (cas, value_raw, unit_raw, is_nd, dl, method, page).
    - Validation: CAS checksum + must exist in `substance`; unit through Pint; method must exist for that lab; value plausibility; low-confidence rows flagged.
    - Vision-LLM fallback only when the table extraction fails (Claude providers only; on `local` the page becomes needs review).
    - UI: upload → review table with flags → approve → product status updates.
37. **RSL change extractor:**
    - Extractor agent turns the new PDF into candidate `rsl_limit` rows with page numbers (chunk by page/section).
    - **Deterministic** `engine/diff.py` against the stored version produces the change list.
    - Reviewer agent re-reads the cited page for each change and confirms or rejects it, attaching the citation.
    - UI: change list grouped by type, each with "before / after / page N" and a PDF snippet; approve per item or all; on apply, show the "impact" panel: which products changed status. **This is the demo's key moment.**
38. **Substance cards:**
    - Retrieval: CAS identity, PubChem GHS + description, the RSL notes for that substance.
    - Writer agent: about 120 words, three parts (what it is / where it appears in wet processing / why it's restricted), each sentence tied to a source ID.
    - Verifier agent removes any sentence without a supporting source; compute Flesch-Kincaid; regenerate if > grade 10.
    - Cache in `substance_card`; batch-generate for all seed substances; show sources and "AI-generated, verified against sources" on the card.

### Phase 5: Synthetic data and evals (days 6-9)

39. **Synthetic RSL version generator:** takes a real version, applies N known edits (tighten, loosen, add, remove, method change, unit change), renders a PDF that looks like the source, and writes the ground-truth change list as JSON. Seeded RNG for reproducibility. Generate 20.
40. **Fake lab report generator:** from known `test_result` data, render 30 PDFs across 2-3 layouts (different column orders, units, ND notations like "ND", "<0.5", "n.d."), plus a few deliberately broken rows (bad CAS checksum, unknown unit) to test validation.
41. **Eval runners** (`evals/run_*.py`), one per metric in the spec:
    - Change extraction precision/recall (target ≥ 0.95 each).
    - Lab parsing field-level exact match (≥ 0.98) and bad-row catch rate (100%).
    - Card faithfulness via LLM judge (≥ 0.90), plus your spot-check of 10 cards; FK grade ≤ 10.
42. **CI:** eval workflow on every PR (use a small sample on PRs, the full set nightly or on `main` to control cost); write results to `evals/history.csv`; a script renders the score table/chart into the README.
43. **First baseline run, then adjust targets** (spec says to). Record the before/after in `docs/decisions.md`.

### Phase 6: Ship (days 9-10)

44. **Docker:** multi-stage images for backend and frontend; `docker compose up` runs Postgres (pgvector image), backend and frontend, and the backend runs `alembic upgrade head` + seed on start.
45. **Deploy to Azure:** Azure Container Registry + two Container Apps (backend, frontend) + Azure Database for PostgreSQL Flexible Server (smallest burstable tier; allow-list the `vector` and `pg_trgm` extensions in its server parameters). Secrets in Container Apps secrets/Key Vault; GitHub Actions deploys using OIDC federated credentials. Set the backend's minimum replicas to 0 to save cost, and accept the cold start. Basic rate limiting on upload and AI endpoints, since the demo is public. Pre-fill the response cache for the curated demo documents, set `DEMO_DAILY_SPEND_CAP_USD`, and set an Azure budget alert. Budget alerts only notify, so the in-app cap is the real stop (MODELS.md §2d). The deployed app never uses `LLM_PROVIDER=local`.
46. **Demo reset:** a `POST /admin/reset` (or nightly job) that truncates and re-seeds the database, so visitors always see the starting state of the story.
47. **README:** problem in two sentences, a GIF of the demo, the **can't prove** explanation up front, architecture diagram, "AI never decides pass/fail" rationale, eval score table, data sources + licences + CAS CC BY-NC credit, and how to run it locally.
48. **Record the 3-minute demo** following the story exactly.
49. **`HANDOFF.md`** (how to run, extend, where the risks are) and a **one-page kill/continue memo**.
50. **Stretch, only after the demo works:** MCP server (`check_product`, `compare_lists`, `explain_substance`) calling the FastAPI backend; brand summary PDF export.

---

## 3. Suggested day-by-day schedule

| Day | Main track (you + Claude Code, backend) | Parallel track (front-end agent) |
|-----|------------------------------------------|----------------------------------|
| 1 | Steps 1-9: setup, sources, licence check, resolve G1 | - |
| 2 | Steps 10-14: substances, groups, schema, parsers; **write engine tests (20)** | - |
| 3 | Steps 15-19: labs, products, results, chem data, seed; engine code (21-23); **Azure hello-world deploy (Postgres + Container App)** | Step 27 contract → scaffold pages with mock data |
| 4 | Engine finished (24-26), all tests green | Grid + substance page (28-29) |
| 5 | AI foundations (34-35); lab report parser (36) | Product + labs pages (30-32) |
| 6 | Lab report generator (40) + parser evals (41); start change extractor (37) | Upload + review/approval UI |
| 7 | Change extractor + RSL version generator (39) | Impact panel, E2E test (33) |
| 8 | Substance cards (38) + card evals | Card display, polish |
| 9 | Evals in CI (42-43), Docker + deploy (44-46) | Bug fixes from a full run-through |
| 10 | README, demo recording, HANDOFF, memo (47-49) | - |

**Critical path:** data (steps 7-17) → engine tests → engine → change extractor → impact panel. If you slip, cut in this order: labs page, vision fallback, card regeneration loop, Playwright test. Never cut the approval gate or the engine tests.

---

## 4. Risks

| Risk | Mitigation |
|------|------------|
| CAS API rate limits or outages during seeding | Cache every response; PubChem as fallback for identity. |
| Article limits split by material are hard to parse | Fill in `material_scope` by hand for the seed data; the AI extractor must reproduce it, and the evals check that. |
| RSL PDFs too messy to parse | Manual CSV for the seed data; that becomes the ground truth for the AI extractor. |
| Demo story doesn't produce amber with real data (G1) | Design the fictional labs' DLs and products around the real limit change you pick. |
| AI costs in CI | Sample evals on PRs, full set nightly; cache model responses per prompt version. |
| Licence prevents redistributing RSL data | Download script plus derived-data-only in the repo. |
| Azure setup eats days (networking, identities, extensions) | Deploy a hello-world Container App + Postgres on day 3, not day 9. Neon + Render remain a same-day fallback. |
| Databricks Free Edition limits (network access, compute quotas) | The one-hour spike in step 19b; the app never depends on Databricks. |
| Foundry lacks a feature the code uses | Provider is a setting; evals can run on the first-party API. |
| Public demo runs up an AI bill | Curated documents replay cached responses; live uploads are rate-limited and stop at the daily spend cap; Anthropic console spend limit as a backstop. |
| Local models eat time (setup, per-model prompt tuning) | Local is optional and timeboxed: use it for wiring and the lab parser comparison; if it gets in the way, drop to Claude only. The demo never depends on it. |
| Employer objection to the lab list | Fall back to fully invented methods with realistic DLs from public standards (ISO 14362, ISO 18254, etc.). |
