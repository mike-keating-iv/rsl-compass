# Models and agents

This covers two things: which Claude models run inside the app, and which coding agents build the app. Prices are Anthropic API list prices as of 2026-11 (USD per million input / output tokens).

## 1. Architecture: LangGraph graphs, one model wrapper inside the nodes

Every AI feature is a **small, fixed graph**: extract → validate (code) → review → wait for human approval. The model never chooses the next step; graph edges do. LangGraph (the `langgraph` package) runs the orchestration:

- **One `StateGraph` per feature** (`lab_report_graph`, `rsl_change_graph`, `substance_card_graph`) in `backend/rsl_compass/ai/graphs/`. The state is a typed Pydantic or TypedDict object (document, proposals, validation flags, review verdicts).
- **Conditional edges** handle the loops the spec needs: re-extract a page whose rows failed validation, or regenerate a card whose reading level is above grade 10. Every loop has a maximum retry count.
- **The human approval gate is LangGraph's `interrupt()`.** The graph pauses after review, the API returns the proposal batch to the UI, and `POST /proposals/{id}/decide` resumes the graph with the decision (`Command(resume=...)`). The graph's last node writes the approved rows. This maps the spec's approval gate onto a built-in feature, which is a good interview point.
- **Checkpointer: `PostgresSaver`** (`langgraph-checkpoint-postgres`), in the app's Postgres database. Paused graphs survive a restart, and the `thread_id` is the `proposal_batch.id`. Keep the `proposal_batch` / `proposal_item` tables too: they're the audit record the UI reads; the checkpointer only holds the graph state.
- **Nodes call models through one wrapper in `ai/client.py`**, not a provider SDK directly and not `langchain-anthropic`. The wrapper takes a prompt and a Pydantic output model and returns a validated object. Its Claude path uses the Anthropic SDK (`client.messages.parse(...)`), so the newest API settings (effort, server-side fallbacks, structured output, prompt caching, batches) stay under direct control. Its local path is described in §2c. LangGraph doesn't require LangChain model wrappers.
- **Deterministic nodes stay plain Python** and call `engine/` or the validators. LangGraph decides only the order steps run in; the engine still decides compliance.
- **Tracing:** Langfuse has a LangGraph callback handler that gives one trace per graph run, with a span per node. Add token cost per model call from `response.usage`.
- **Visualise:** `graph.get_graph().draw_mermaid()` produces each graph's diagram for the README.

## 2. Model per step

**Default: Claude Opus 5.5 (`claude-opus-5-5`, $4 / $20) for every step.** Cheaper models are an option per step (section 3). Decide using eval results, not by guessing.

| Feature | Step | Who does it | Effort | Input | Output |
|---|---|---|---|---|---|
| **Lab report parsing** | Table extraction | pdfplumber (code) | - | Lab PDF | Raw table rows |
| | Extractor | Opus 5.5 | `low` | Table text; the PDF itself only if pdfplumber fails | `list[TestResultProposal]` with page numbers |
| | Validator | Code | - | Proposals | CAS checksum + exists, Pint unit check, method exists for the lab, low-confidence flags |
| **RSL change extraction** | Extractor | Opus 5.5 | `medium` | RSL PDF, page by page or section by section | `list[RslLimitProposal]` with page numbers, `material_scope`, `measurand`, basis |
| | Diff | Code (`engine/diff.py`) | - | Proposals vs stored version | Change list |
| | Reviewer | Opus 5.5 | `high` | Each change + its cited page | Verdict (confirmed / rejected / unsure) + a **verbatim quote** from the page |
| | Quote check | Code | - | Quote + pdfplumber text of the page | The quote must appear on the cited page, or the change is flagged |
| **Substance cards** | Retrieval | Code | - | CAS, PubChem, RSL notes | Numbered source snippets |
| | Writer | Opus 5.5 | `medium` | Source snippets | About 120 words, every sentence tagged with source IDs |
| | Verifier | Opus 5.5 | `high` | Card + sources | Sentences without support removed |
| | Reading level | Code (`textstat`) | - | Card | FK grade; regenerate if > 10 |
| **Evals** | Faithfulness judge | Opus 5.5 | `high` | Card + sources | Score per sentence. Calibrate against your own spot-checks, because the judge is the same model family as the writer. |

Settings that apply to every call:

- **Set `effort` explicitly.** On Opus 5.5 thinking can't be turned off, and effort is the only setting that controls cost (default `medium`).
- **Refusal handling:** check `stop_reason == "refusal"` before reading the content, and turn on server-side fallbacks (`fallbacks: "default"`). Chemical-hazard text (carcinogens, toxicity) could occasionally trigger a safety classifier; when that happens the fallback retries on another model, and the trace records it.
- **Prompt caching:** cache the PDF document block so the extractor and reviewer calls on the same RSL reuse it.
- **Message Batches (50% cheaper)** for anything that doesn't need an answer within seconds: generating all ~100 substance cards, and the nightly full eval run.
- **Citations API: not used.** It can't be combined with structured outputs. The reviewer's verbatim quote, checked by code against the page text, does the same job and can be tested.
- **Prompt versions:** each prompt is a file under `ai/prompts/` with a version. The version, model, effort and token cost go into Langfuse and into `substance_card` / `proposal_batch`.

## 2b. Provider: Microsoft Foundry on Azure (configurable)

Same Claude models, called through Azure: `AnthropicFoundry(...)` from the same `anthropic` package. It has the same `messages.parse` interface, so the graphs don't change. `ai/client.py` returns the client according to `LLM_PROVIDER` (`foundry` in the Azure deployment, `anthropic` locally if you prefer).

| Feature this project uses | First-party API | Foundry | What we do |
|---|---|---|---|
| Structured outputs | Yes | Yes | Same code on both |
| Prompt caching | Yes | Yes | Same code on both |
| PDF input | Yes | Yes | Same code on both |
| Server-side refusal fallbacks | Yes (beta) | **No** | On Foundry, wrap the client with the SDK's client-side refusal-fallback middleware |
| Message Batches (50% off) | Yes | **No** | On Foundry, run card generation as concurrent normal calls (about $3 more for 100 cards). Nightly evals can run on the first-party API if you want the discount. |

Effort settings and model names are the same. Record the provider in every trace and in `proposal_batch`, so eval results are comparable across providers.

## 2c. Provider: local open-weight models (development and evals only)

`LLM_PROVIDER=local` runs an open-weight model on your own GPU through **Ollama**, called through its OpenAI-compatible endpoint (`LOCAL_LLM_BASE_URL`, default `http://localhost:11434/v1`; model tag in `LOCAL_LLM_MODEL`). Using the OpenAI-compatible endpoint means llama.cpp server or vLLM can replace Ollama without code changes. The Python client package for this is chosen in plan step 34 and recorded then.

**What it's for**
- **Free, unlimited runs while iterating** on prompts and graphs, instead of paying for every attempt.
- **The comparison in §3:** a local column next to Haiku/Sonnet/Opus in the eval results.
- **Data-privacy story:** lab reports are confidential in this industry. "The lab parser also runs fully on-premises; here is how it scored" is a real product point.

**What it's not for:** the deployed demo. Azure Container Apps has no GPU, a GPU VM costs more than the API calls it would replace, and a model running on a dev PC can't serve a public URL.

**Hardware**

| VRAM | Realistic models | Good enough for |
|---|---|---|
| 12 GB (RTX 3080) | ~7-14B instruct, 4-bit quantised, moderate context | Lab report extractor, card writer; RSL sections only if short |
| 6-8 GB | ~3-8B, 4-bit | Wiring and development; expect clearly weaker extraction |

Pick the specific models when step 34 starts. Open-weight releases move fast, so choose from what's current then. Record the model tag **and quantisation** in every trace; they change scores.

**How the wrapper handles the gaps**

| Claude feature | Local path |
|---|---|
| Structured output | JSON-schema constrained decoding (Ollama's `format` / `response_format`), then Pydantic validation; a validation failure uses the same bounded retry as any other |
| `effort` | Not applicable; ignored |
| Refusal `stop_reason` + fallbacks | Not applicable; an empty or invalid answer is a validation failure, and after the last retry the item becomes **needs review** (rule 4) |
| PDF input (vision fallback) | Not available. If pdfplumber fails, the page becomes **needs review** with reason "no text layer, local provider" |
| Prompt caching | Not relied on; local calls are free anyway |
| Token cost | Logged as $0, with token counts kept for comparison |

## 2d. Demo cost controls

The public demo runs on Claude (Foundry or first-party). Expected cost is a few dollars a month. The controls stop a bot or a curious visitor from turning that into a big bill.

1. **Curated demo mode (default).** The demo's sample documents (the AFIRM update, a few lab reports) replay **cached model responses**, keyed by (document SHA-256, prompt version, provider, model). Only the model call is replayed. Validation, the `interrupt()` approval gate, the human decision and the engine all run for real, so visitors see the actual flow for $0. The same cache keeps CI eval costs down.
2. **Live mode for visitor uploads.** Per-IP rate limit on upload and AI endpoints, plus a **daily global spend cap** (`DEMO_DAILY_SPEND_CAP_USD`, e.g. 3). The app sums today's logged token cost before each live call. Over the cap, it refuses with a friendly message and points to the curated documents.
3. **Provider-side backstops.** Anthropic console monthly spend limit (it blocks calls). Azure budget alerts **only notify**; they don't stop spending, so on Foundry the in-app cap is the real stop.

Rough worst case without the cache: 50 visitors who each parse a lab report (~$0.05) and run an RSL extraction (~$0.75) come to about $40. With the cache and the cap, the most you can spend is the cap × days.

## 3. Cheaper models: a decision for you, made with eval data

| Step | Candidate | Price | Why it might be enough |
|---|---|---|---|
| Lab report extractor | Claude Haiku 5.5 (`claude-haiku-5-5`); local 7-14B model | $0.10 / $0.50; $0 | Clean tables, and code validates every row |
| Card writer | Claude Sonnet 5.5 (`claude-sonnet-5-5`); local 7-14B model | $2 / $10; $0 | Short writing task from given sources, and the verifier checks it |
| RSL extractor | Opus 5.5 (Sonnet as a candidate) | - | Long, messy regulatory PDFs; local models are a poor fit on 12 GB |
| RSL reviewer, verifier, judge | Keep Opus 5.5 | - | These are the safety net, so keep the strongest model there |

Once the evals exist (phase 5), run each candidate on the same eval set and record score against cost per document in `docs/decisions.md`. "Haiku matched Opus at 1/40th of the cost for lab parsing, a local 14B model got to X% at zero cost and with no data leaving the network, but neither held up on RSL extraction" is a strong, measured interview point. Until then, everything uses Opus 5.5.

### Rough cost (estimates, to check after the first run)

| Job | Per item | Volume | Total |
|---|---|---|---|
| Lab report (Opus) | ~$0.05 | 30 eval reports | ~$1.50 |
| RSL version extract + review | ~$0.50-1.00 | 20 synthetic versions | ~$10-20 |
| Substance card (writer + verifier, batched) | ~$0.03 | 100 | ~$3 |
| **Full eval suite** | | | **~$15-25 per run** |

That's why PRs run a small sample (for example 3 RSL versions, 5 reports, 10 cards; about $2-4) and the full suite runs nightly or on merge to `main`.

## 4. Coding agents that build the app

These follow the spec's split by area, so agents don't edit the same files.

| Area | Tool | Notes |
|---|---|---|
| Backend, engine, AI pipelines, evals | Claude Code | Works from `CLAUDE.md`. The engine tests are yours; the agent writes code until they pass. |
| Next.js front end | Antigravity | Works only in `frontend/`, against the generated OpenAPI types. |
| Inline edits, PR review | GitHub Copilot | A second opinion on every PR. |
| Final review | You | Every PR. Log each correction in `docs/ai-corrections.md`. |

Use one branch per agent per feature (`be/...`, `fe/...`), and fix the API contract before splitting work, so the two tracks only meet through `openapi.json`.

## 5. Credentials

- **Anthropic (first-party):** `ANTHROPIC_API_KEY` in `backend/.env` (or `ant auth login` for local use).
- **Foundry:** `ANTHROPIC_FOUNDRY_API_KEY` and the Foundry resource name. In Azure, put it in a Container Apps secret (or Key Vault); in GitHub Actions, use an environment secret.
- **Local models:** no key. `LOCAL_LLM_BASE_URL` and `LOCAL_LLM_MODEL` in `backend/.env`; install Ollama and `ollama pull <model>` first.
- **CAS Common Chemistry:** `CAS_API_KEY` in `backend/.env`.
- **Langfuse:** `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST`.
- Set a **monthly spend limit / Azure budget alert**, because the demo URL will be public, and the in-app daily cap from §2d (`DEMO_DAILY_SPEND_CAP_USD`).
