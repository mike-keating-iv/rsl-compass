# Portfolio Project Spec: RSL Compass

Dec 2, 2026 · @Mike

## Problem and users

A fictional chemical supplier sells polyester wet-processing chemicals (dyes, auxiliaries, finishes) to mills and brands. It has to prove compliance against AFIRM, bluesign and ZDHC, but the three lists use different units, different substance groupings and different scopes. On top of that, most people asking about compliance can't tell what a substance is or why it's restricted.

RSL Compass puts the three lists, the company's lab capabilities and its test results in one place. It answers one question in plain language: does this product pass, against which lists, and how sure are we?

| User | Need | Technical level |
| --- | --- | --- |
| **Product manager (hero)** | Show a product's compliance status to customers and leadership; find out fast when an RSL update affects their portfolio | Medium: knows the product, not the toxicology |
| Brand sourcing contact (external) | A one-page compliance summary they can trust and forward | Low |
| Compliance / lab lead (internal) | Check that the lab methods and detection limits are actually good enough to prove compliance | High |

**Demo story:** a new AFIRM version comes out. The product manager uploads the PDF. The tool proposes a change list, the PM approves it, and two products turn amber because a limit tightened below the lab's detection limit. The PM opens one restricted substance, reads a plain-language explanation, and exports a summary for a brand customer.

## MVP scope

The MVP covers your five goals for about 50–100 substances used in polyester wet processing, across AFIRM, bluesign and ZDHC. Everything else waits until the demo story works end to end.

| Goal | In the MVP | Later |
| --- | --- | --- |
| 1. Easily comparable | Side-by-side limits per substance, normalised to mg/kg; a combined "strictest limit" column; mismatches flagged | Brand RSLs, OEKO-TEX, REACH |
| 2. Easily understood | Plain-language card per substance (what it is, where it shows up in wet processing, why it's restricted), with sources; drill-down to CAS identifiers and GHS hazards | Structure images, alternatives finder |
| 3. History tracking | Two versions per list, stored as snapshots; AI-proposed change list on upload; human approves before it applies | Email alerts, full version timeline |
| 4. Labs understood | Fictional labs built from your anonymised method list: method, analyte, detection limit, matrix | Lab cost and turnaround comparison |
| 5. Test data passes? | Upload a fictional lab PDF; AI parses it; each result marked pass, fail, or can't prove (detection limit above the RSL limit) | Batch trends, certificates of compliance |

**Scope update (2026-12-04):** products are finished materials of two types, `polymer` (raw material, e.g. PET chip) and `fabric`. Product status uses article-level limits only, matched by material scope (textile / polymer / all) and measurand (total / extractable). Formulation-level limits (mainly the ZDHC MRSL) are shown for context but never decide a product's status. See `docs/PLAN.md` for the details.

**Out of scope for MVP:** user accounts and roles, a real CAS Registry licence, chemical-formulation products (dyes, auxiliaries, finishes), and non-English documents.

## Architecture

&#91;embedded content: RSL Compass architecture · 3 sources, 3 AI steps, 1 approval gate\]

Documents flow left to right. The AI turns PDFs into proposed rows, a person approves them, and only then does the deterministic rules engine use them. Substance cards are generated from public chemical data and cached in the database.

## Data model

The app needs eight tables. The key design choice: every limit is stored exactly as the source list writes it, plus a normalised copy. That way the tool can always show what the list actually says.

| Table | Key fields | Notes |
| --- | --- | --- |
| `substance` | cas\_rn, name, synonyms, formula, smiles, ghs\_hazards, source\_ids | CAS Common Chemistry for identity, PubChem for hazards |
| `substance_group` | group\_id, name (e.g. "Azo amines", "PFAS", "APEOs") | Your parent categories from the earlier list |
| `group_member` | group\_id, cas\_rn | Expands a group into its substances |
| `rsl_version` | list (AFIRM / bluesign / ZDHC), version, published\_date, source\_pdf | One row per snapshot |
| `rsl_limit` | version\_id, cas\_rn or group\_id, limit\_raw, unit\_raw, limit\_mgkg, applies\_to (formulation / article), material\_scope (textile / polymer / all), measurand (total / extractable), basis (each / sum), test\_method, notes | The raw values stay next to the normalised ones |
| `lab_method` | lab\_id, method (e.g. ISO 14362), analyte (cas\_rn or group), detection\_limit\_mgkg, matrix | From your anonymised lab list |
| `product` | product\_id, name, type (polymer, fabric) | Fictional catalogue, 5–10 finished products |
| `test_result` | product\_id, lab\_id, method, cas\_rn, value\_mgkg or "ND", report\_id, extracted\_by (human / AI), approved | Parsed from fictional lab PDFs |

The lists differ on whether a limit applies to a chemical formulation or a finished article, so `applies_to` is part of every comparison. Comparing a formulation limit to an article limit gets flagged, not merged.

## Comparison logic

All comparison logic is plain, deterministic Python with unit tests. No AI is involved in deciding pass or fail. That is a deliberate, defensible choice for regulated work and a good interview talking point.

**Normalisation rules**

- ppm (w/w) = mg/kg. % × 10,000 = mg/kg. µg/kg ÷ 1,000 = mg/kg. Use Pint, as you did at Reju.
- Non-numeric limits ("not detected", "prohibited", "usage ban") become a status, not a number, and always display as text.
- Group limits expand to their member substances through `group_member`. The basis is kept: "each ≤ X" and "sum ≤ X" are different rules, and a sum rule is checked against the total of the group's results.
- Anything the rules can't parse is flagged "needs review" and never silently dropped.

**Strictest combined limit:** for each substance and each `applies_to`, take the lowest normalised limit across the selected lists, and show which list sets it.

**Result status for each test result**

| Status | Rule | Shown as |
| --- | --- | --- |
| Pass | Measured value ≤ limit, or "not detected" with detection limit ≤ limit | Green |
| Can't prove | "Not detected", but the lab's detection limit is above the RSL limit | Amber |
| Fail | Measured value > limit | Red |
| Not tested | The substance is on a selected list but has no result | Grey |
| Needs review | Unit, scope or basis couldn't be resolved | Outlined |

The "can't prove" status is the domain insight that will set this project apart. Make it prominent in the README and the demo.

## AI features and evals

The AI does three jobs: reading documents and explaining chemicals. It never makes compliance decisions. Each feature returns schema-validated output (Pydantic models), and nothing it extracts goes into the database until a person approves it.

| Feature | Input → output | Agent design |
| --- | --- | --- |
| **RSL change extraction** | New RSL PDF → proposed change list (added, removed, limit tightened or loosened, method changed) | Extractor agent turns the PDF into `rsl_limit` rows; deterministic diff against the stored version; reviewer agent checks every change against the source page and attaches a page citation |
| **Lab report parsing** | Fictional lab PDF → `test_result` rows | Extractor agent plus validation: CAS numbers checked against the substance table, units checked by Pint, low-confidence rows flagged |
| **Plain-language substance cards** | CAS number → a 120-word explanation at a non-specialist reading level, with sources | Retrieval over CAS Common Chemistry, PubChem hazard data and the RSL notes; writer agent; verifier agent strips any claim without a source |

**The eval trick: generate your ground truth.** Write a script that takes a real RSL version and makes synthetic "next versions" with known edits (for example, 5 limits tightened, 3 substances added, 2 removed). Render the fictional lab reports from known data the same way. You then know the exact right answer for every test document, with no hand labelling.

| Feature | Metric | Starting target |
| --- | --- | --- |
| Change extraction | Precision and recall on 20 synthetic versions | Both ≥ 0.95 |
| Lab report parsing | Field-level exact match (CAS, value, unit) on 30 reports | ≥ 0.98 |
| Lab report parsing | Bad rows caught by validation instead of saved silently | 100% |
| Substance cards | Faithfulness, scored by an LLM judge and spot-checked by you | ≥ 0.90 |
| Substance cards | Reading level (Flesch-Kincaid grade) | ≤ 10 |

Run the evals in GitHub Actions on every pull request and show the score history in the README. Adjust the targets after your first baseline run.

## Tech stack

Optimise for speed: tools you already know on the backend, plus TypeScript on the front end and the MCP server to show a second language.

| Layer | Choice | Why |
| --- | --- | --- |
| Backend and comparison engine | Python, FastAPI, Pint, pytest | Your strongest language; the rules engine is easy to test |
| Database | PostgreSQL (Azure Database for PostgreSQL; Docker locally) with pgvector available, SQLAlchemy + Alembic | What enterprise teams run; schema changes as reviewed migrations *(changed 2026-12-04)* |
| Ingestion pipeline (optional) | Databricks Free Edition: RSL versions → Delta tables → Postgres | Shows Databricks/Spark from the posting; ingestion only *(added 2026-12-04)* |
| PDF handling | pdfplumber for text and tables, with a vision-capable LLM as fallback for messy tables | Your Reju parsing experience carries over |
| Agents | Python, one agent SDK or LangGraph; Pydantic for structured output | Small graphs: extractor → validator → reviewer |
| Chemical data | CAS Common Chemistry API (identity), PubChem PUG REST (GHS hazards) | Both free for non-commercial use |
| Front end | Next.js + TypeScript, a table component for the comparison grid | Covers the posting's second-language requirement |
| MCP server | TypeScript MCP server exposing `check_product`, `compare_lists`, `explain_substance` | Lets Copilot CLI or Claude query the database; builds on your MCP experience |
| Observability | Langfuse traces, token cost per call | Shows production thinking |
| Deploy | Docker, GitHub Actions, Azure Container Apps; Claude via Microsoft Foundry | Public demo URL on the cloud the posting uses *(changed 2026-12-04)* |

## Build plan

Aim for a working demo in about 10 focused days. Data entry and checking will take longer than the code, so start the data work first. Run the AI tools in parallel on separate branches. This is the "delivery bot mesh" the posting describes, so keep notes on how you split the work: they make a strong interview story.

**How to use the tools**

- Turn this spec into `AGENTS.md` / `CLAUDE.md` in the repo root, so every agent works from the same context.
- Write the comparison-engine tests yourself first (the status table above becomes test cases), then let the agents write code until the tests pass. Your judgement goes into the tests, not the typing.
- Split by area so the agents don't collide: Claude Code on the backend and agents, Antigravity on the Next.js front end, Copilot for inline edits and pull-request review.
- Review every pull request yourself, and log what you had to correct. That log is evidence for "direct, validate and course-correct AI-generated code".

**Phases**

1. **Data (days 1–3):** load AFIRM, bluesign and ZDHC (two versions each) for your 50–100 substances; map parent groups; load your anonymised lab list; pull CAS and PubChem data. Mostly you, with an agent drafting the parsers.
2. **Engine (days 2–4):** normalisation, group expansion, strictest limit and status rules, all behind passing tests.
3. **UI (days 3–6):** comparison grid, substance drill-down, product status page. Run this alongside phase 2.
4. **AI features (days 5–8):** lab report parser first (easiest to evaluate), then the RSL change extractor, then substance cards.
5. **Evals and synthetic data (days 6–9):** the version generator, the fake lab report generator, the eval suite in CI.
6. **Ship (days 9–10):** deploy, record the 3-minute demo of the story in "Problem and users", write the README, `HANDOFF.md` and a one-page kill/continue memo.

The MCP server and the brand summary export are stretch goals. Do them after the demo works.

## Inputs and open questions

**Needed from Mike**

- [ ] Request CAS Common Chemistry API access today; approval is by email and not instant ([request form](https://www.cas.org/services/commonchemistry-api))
- [ ] The anonymised lab list (methods, analytes, detection limits). Strip lab names, client names and anything else identifying, and check that your employer is fine with you using it.
- [ ] Your previous list of parent substance categories
- [ ] The public PDF or Excel versions of AFIRM, bluesign and ZDHC: two versions each, saved in the repo's `data/raw/`
- [ ] A list of 5–10 fictional products with the substances each might contain

**Open questions**

- Name: "RSL Compass" is a placeholder. Rename it if you like.
- Check the licence terms of each RSL before publishing the data. If redistribution isn't allowed, ship a download script instead of the raw files.
- CAS Common Chemistry is licensed CC BY-NC 4.0, so keep the project non-commercial and credit CAS in the app.
