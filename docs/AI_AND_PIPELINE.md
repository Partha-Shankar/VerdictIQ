# VerdictIQ — AI Layer, Retrieval and Research Pipeline

This document describes how VerdictIQ uses language models, how it finds precedents, and how it measures similarity. It matches the code on `v3/core` (2026-11-19). Design decisions are in [ADR-008](decisions/ADR-008-Revised-Free-Tier-Stack-and-Agentic-Retrieval.md) and [ADR-009](decisions/ADR-009-Own-Case-Index-Agentic-JurisConsult-and-Verification.md). Retrieval quality is measured in [EVALUATION.md](EVALUATION.md).

**Golden rule:** VerdictIQ never fabricates legal content. If no language model answers, the API returns **HTTP 503 `AI_UNAVAILABLE`**. No code path builds a canned answer, a default precedent list or a made-up score.

---

## 1. LLM layer (`backend/app/services/ai/`)

| File | Role |
|---|---|
| `base.py` | `AIRequest` (prompt or chat messages, tools, JSON mode), `AIResponse` (text, tool calls, usage), `AIProvider` interface, JSON parsing helpers |
| `openai_compatible.py` | `OpenAICompatibleProvider`: one client for every OpenAI-compatible Chat Completions endpoint, with tool calling, JSON mode, per-model fallback and Retry-After backoff |
| `chained_provider.py` | `ChainedAIProvider`: tries providers in order, fails over on any error, raises `AIUnavailableError` when all fail |
| `factory.py` | Builds the chain from settings (`create_ai_provider()`) |
| `exceptions.py` | `AIUnavailableError` (→ 503), `AIRateLimitError`, `AIAuthenticationError`, `AISchemaParseError`, … |

### 1.1 Provider chain

The order comes from `LLM_PROVIDERS` (default `groq,openrouter,cerebras,openai`; `render.yaml` sets `groq,openrouter,cerebras`). A provider without a key, or without models, is skipped.

| Provider | Base URL | Models (setting) | Notes |
|---|---|---|---|
| Groq | `https://api.groq.com/openai/v1` | `openai/gpt-oss-120b`, `qwen/qwen3.8-27b`, `openai/gpt-oss-20b` (`GROQ_MODELS`) | Primary. Model IDs checked against Groq's model list on 2026-11-18 |
| OpenRouter | `https://openrouter.ai/api/v1` | `openrouter/free` (`OPENROUTER_MODELS`) | Free models are rate-limited |
| Cerebras | `https://api.cerebras.ai/v1` | none by default (`CEREBRAS_MODELS`) | Used only when models are configured |
| OpenAI | `https://api.openai.com/v1` | `gpt-4o-mini` (`OPENAI_MODELS`) | Optional |
| Ollama | `http://localhost:11434/v1` | `qwen3.5:9b`, `qwen2.5:3b` | **Opt-in, local development only** (add `ollama` to `LLM_PROVIDERS`). Disabled when `APP_ENV=production`. CPU inference takes about a minute per answer |

### 1.2 Failure handling

```mermaid
flowchart LR
    R[AIRequest] --> P1[Provider 1: try each model]
    P1 -- "429 on every model" --> W["wait Retry-After<br/>(or Groq's 'try again in Xs'),<br/>max 12 s, one retry pass"]
    W --> P1
    P1 -- "401/403, timeout, 5xx,<br/>invalid JSON" --> P2[Provider 2 …]
    P2 -- all failed --> E["AIUnavailableError → HTTP 503<br/>{code: AI_UNAVAILABLE, Retry-After: 30}"]
    P1 -- success --> OK[AIResponse]
    P2 -- success --> OK
```

- Inside one provider, a 4xx other than auth or rate limit (for example, an unknown model) moves on to the next model.
- In JSON mode, a response that cannot be parsed counts as a failure, so the chain moves to the next provider.
- `main.py` maps `AIUnavailableError` to **503 `AI_UNAVAILABLE`** and any other `AIException` to **502 `AI_ERROR`**. The frontend shows these as errors, never as answers.
- Temperatures are 0.1–0.15 throughout. `LLM_TIMEOUT_SECONDS` defaults to 90 (Ollama: at least 180).
- Every call is counted in `services/analytics/api_tracker.py`: calls, failures, latency and tokens. The counters are in memory, start at zero and reset when the server restarts.

---

## 2. Research pipeline (`backend/app/services/research_pipeline.py`)

`POST /api/research` (or `/api/research/upload` for a PDF) creates a `research_sessions` row, uses one credit and calls `research_pipeline.launch(session_id)`. The pipeline runs as **one in-process asyncio task** per session. Celery, Redis and workers are not used. Each stage writes `research_sessions.status`. The SSE endpoint `GET /api/research/{id}/stream?token=…` polls that row once a second and sends `progress`, `complete` or `error` events. On startup, sessions left mid-pipeline by a restart are marked `error` with an honest message (`mark_interrupted_sessions`).

```mermaid
flowchart TD
    A["understanding (10%)<br/>facts ≥ 30 chars?"] --> B["extracting (25%)<br/>LLM JSON: caseType, legalIssues,<br/>relevantSections, keywords,<br/>proceedingStage, reliefSought, searchQueries"]
    B --> C["querying (40%)<br/>≤ 3 queries (fallback: keywords)"]
    C --> D["searching (55%)<br/>1. VerdictIQ SC index: hybrid search, 8 cases<br/>2. Indian Kanoon: all queries if index gave fewer than 6 cases,<br/>else 1 query, stop after first failure"]
    D --> E["retrieving (68%)<br/>pre-rank Kanoon hits lexically,<br/>fetch max(2, 7 − index cases) documents"]
    E --> F["ranking (80%)<br/>dense cosines: facts ↔ FACTS passage,<br/>issues ↔ RATIO passage"]
    F --> G["summarizing (92%)<br/>LLM per judgment: summary, why it matches,<br/>key paragraphs, relevance high / medium / low"]
    G --> H["5-D similarity per judgment<br/>→ judgments.similarity_json"]
    H --> I["keep ≤ 6: drop low-relevance ones when ≥ 3 are relevant,<br/>sort by (relevance, composite)"]
    I --> J[("complete")]
    B -. "AI unavailable" .-> X[("error: honest message")]
    D -. "index and Kanoon both unreachable" .-> X
    D -. "no matches" .-> K[("complete, 0 judgments:<br/>No judgments matched this matter.")]
```

Notes:

- **Issue extraction** (`ANALYSIS_PROMPT`) tells the model to use only information in the facts: no invented dates, names or sections. The JSON is stored in `research_sessions.ai_analysis_json`.
- **Index candidates** already carry role-labelled passages (facts, issues, ratio, analysis, ruling, headnote). They are stored as `kanoon_id = "sc:<case_id>"` with `source = "case_index"`. Their link opens an Indian Kanoon search for the exact title.
- **Kanoon candidates** keep the first 4 paragraphs, the 3 paragraphs that share most terms with the facts, and the last 3 paragraphs. They are stored with `source = "kanoon"`.
- **Summaries** (`SUMMARY_PROMPT`) may use only the excerpt shown. At most 2 LLM or Kanoon calls run at once, to stay within free-tier limits.
- Typical run time with real services is about 10–20 seconds.

---

## 3. Case retrieval

### 3.1 VerdictIQ Supreme Court index (primary)

`backend/app/services/search/case_index_service.py` → Qdrant Cloud collection **`sc_judgments_v1`**.

| Aspect | Value |
|---|---|
| Corpus | Supreme Court of India judgments from the AWS Open Data registry (Dattam Labs `indian-supreme-court-judgments`, **CC-BY-4.0**). Corpus size and metrics: [EVALUATION.md](EVALUATION.md) |
| Unit | Passage (≤ 1,500 chars) labelled with a rhetorical role (`facts, issues, arguments, analysis, ratio, ruling, headnote, other`) plus case metadata (title, court, date, year, citation, judges, disposal, `provisions`, `precedents_cited`) |
| Dense vector | `dense`: `BAAI/bge-small-en-v1.5`, 384-d, cosine, through `fastembed` (ONNX). The **same model** embeds queries in the backend |
| Sparse vector | `bm25`: `Qdrant/bm25` (fastembed), IDF modifier |
| Fusion | Qdrant `query_points` with a sparse and a dense prefetch (80 each, optional `year ≥` filter) fused by **Reciprocal Rank Fusion**; `limit = cases × 6` passages, grouped by `case_id` |
| Output | `CaseHit` per case: metadata plus its best passage of each role, with the dense cosine of that passage to the query |
| Degradation | Dense model cannot load, or `CASE_INDEX_DENSE=false` → BM25-only. Qdrant not configured or unreachable → `CaseIndexUnavailable`, and the callers fall back to Kanoon |

### 3.2 Offline indexer (`indexer/`, Python 3.10–3.12)

Built and run offline. The backend only reads the result.

```mermaid
flowchart LR
    S3["AWS Open Data S3<br/>(metadata + PDFs, per year)"] --> DL[download.py]
    DL --> EX["extract.py<br/>PyMuPDF text, header/footer cleanup"]
    EX --> SEG["segment.py<br/>heuristic rhetorical roles<br/>(headings, keywords, discourse markers,<br/>quoted passages → analysis, not ratio)"]
    SEG --> ENT["entities.py<br/>regex provisions → canonical IDs,<br/>precedents cited, judges, disposal"]
    ENT --> CH["chunk.py<br/>role-aware chunks ≤ 1,500 chars,<br/>uuid5 point IDs"]
    CH --> EMB["embed.py<br/>bge-small-en-v1.5 + BM25"]
    EMB --> UP["upsert.py → Qdrant sc_judgments_v1<br/>(payload indexes: year, chunk_type,<br/>provisions, case_id)"]
    UP --> EXP["export.py → cases.parquet,<br/>citation_edges.parquet"]
```

The segmenter can call OpenNyAI's rhetorical-role model when that package is installed. It is not a dependency, and the default path is the heuristic segmenter. Note: `indexer/README.md` still describes the earlier bge-m3 (1024-d) contract; `embed.py` uses bge-small (384-d).

### 3.3 Indian Kanoon (supplement)

`backend/app/services/search/kanoon_service.py` calls the Indian Kanoon API (`INDIAN_KANOON_API_KEY`) for search and document fetch. Court and date come from `docsource` / `publishdate`; bench and citations come from the document header. Kanoon supplies High Court coverage, which the own index does not have. When Kanoon is down (HTTP 5xx or timeouts), research continues with index results only.

---

## 4. Measured 5-D similarity (`backend/app/services/scoring/similarity.py`)

Every judgment gets five scores in [0, 1] or `null` (not measurable), plus the evidence behind them.

| Dimension | Weight | How it is measured |
|---|---|---|
| Factual | 25% | **Index cases:** `calibrate(cos(user facts, precedent FACTS passage))`. **Kanoon cases:** TF-IDF cosine between the facts and the stored summary and passages, scaled by `/0.45` |
| Statutory | 25% | **Coverage**: share of the user's provisions (from the facts and the extracted sections) that appear in the precedent's provisions (regex on the stored text plus the indexer's `provisions`) |
| Ratio | 20% | **Index cases:** `calibrate(cos(user issues, precedent RATIO passage))`. **Kanoon cases:** TF-IDF cosine on the holding text |
| Procedural | 15% | Stage cues (anticipatory bail, regular bail, quashing, trial, appeal, writ, civil suit, cheque dishonour). Same stage = 1, both in the bail family = 0.5, otherwise 0 |
| Relief | 15% | Relief cues (bail, quashing, acquittal, conviction, compensation, injunction, recovery, writ relief). Same = 1, otherwise 0 |

- `calibrate(c) = clamp((c − 0.55) / 0.30, 0, 1)`. For bge-small on Supreme Court passages, unrelated text scores about 0.45–0.60 and same-topic text about 0.65–0.80.
- **Composite** (0–100) = Σ wᵢ·sᵢ / Σ wᵢ over the **measured** dimensions only.
- `evidence` records `method` (`embedding-v1` or `lexical-interim-v1`), the raw cosines, shared terms, shared provisions, and the detected stages and reliefs. It is stored in `judgments.similarity_json`. `GET /api/research/{id}/similarity-matrix` returns these stored scores with a `methodNote`, and the UI shows unmeasured cells as "n/a".

---

## 5. JurisConsult agent (`backend/app/services/agent/`)

`POST /api/chat` → `legal_intel_service.execute_jurisconsult` → `run_jurisconsult_agent`. It works globally, or bound to a research matter (`sessionId`) and an optional focus precedent.

| Tool | What it does |
|---|---|
| `search_case_law(query)` | Own index (5 cases; returns `sc:<id>`, title, court, date, citation, holding snippet). Indian Kanoon only when the index gave fewer than 5 results |
| `read_judgment(kanoon_id, focus)` | `sc:` IDs: stored passages from Qdrant. Kanoon IDs: the 4 paragraphs most relevant to the question |
| `get_statute(act, number)` | Provision text from the statute DB |
| `map_section(act, number)` | IPC↔BNS, CrPC↔BNSS, IEA↔BSA correspondence (with the `verified` flag) |
| `get_matter()` | Only inside a matter: its facts and retrieved precedents |

```mermaid
sequenceDiagram
    participant U as User
    participant A as Agent (LLM)
    participant T as Tools
    U->>A: question (+ history, matter, statutes cited in the question)
    loop ≤ 5 steps (≤ 4 tool calls per step)
        A->>T: tool call
        T-->>A: result (each case found becomes a citable source)
    end
    A-->>A: draft answer
    Note over A: Verification: each case name in the answer<br/>must match a retrieved source
    alt unmatched names
        A->>T: one revision round (≤ 2 steps): verify or remove
        A-->>U: answer + "⚠️ Not verified by VerdictIQ: …" for anything still unmatched
    else all matched
        A-->>U: answer
    end
```

The response contains `answer`, `citations` (verified sources, with a `read` flag), `unverifiedCitations`, `statutoryProvisions`, `trace` (tool name, arguments and summary for each step), `modelUsed` and `provider`. If the tool budget runs out, the model must write the final answer from what it retrieved. Pseudo tool-call markup that some models print is removed.

---

## 6. Other AI features

| Feature | Endpoint | Grounding and checks |
|---|---|---|
| Court memo (written submissions) | `POST /api/research/{id}/court-memo` | LLM JSON from the facts plus up to 6 retrieved precedents (the only citable authorities). Each cited precedent is matched to a session judgment; its quoted holding must appear in the stored text. Failures are returned as `warnings` and marked `verified: false` |
| Session chat | `POST /api/research/{id}/chat` | Answers only from up to 8 retrieved precedents and statutes cited in the question. If they do not cover the point, it must say so. Citation chips come from matching titles in the answer |
| Citation network | `GET /api/research/{id}/citation-network` | No LLM. Authorities cited by the retrieved index judgments (`precedents_cited`), counted across the matter |
| Adverse precedents | `GET /api/research/{id}/adverse-precedents` | Index search for similar cases where relief was refused or dismissed. For each hit, the LLM reads only the stored passages and returns `againstRelief`, a one-line outcome, 1–3 ways to distinguish it, and a confidence. Needs the case index; without it the endpoint says so and returns nothing |
| Compare | `POST /api/research/{id}/compare` | 2–3 session judgments side by side. Scores are the stored measured ones; the comparison text is labelled as an AI reading of stored passages |
| Citation Verifier | `POST /api/verify/citations`, `/api/verify/upload` | Case names (with SCC/AIR/SCR/INSC citations) checked against the index, then Kanoon; quotations near a verified index case checked against its stored passages; section references checked against the statute DB. Cases: `verified` / `not_found` / `unchecked` (search services down). Quotes: `found` / `not_found_in_available_text` / `unchecked`. Sections: `valid` / `not_found` |
| Legal drafts | `POST /api/drafts/generate`, `/api/drafts/pdf` | 6 templates (anticipatory bail, regular bail, quashing, writ, NI Act s.138 notice, commercial suit). The LLM may use only the user's facts and the matter's precedents; missing details are left as `______` blanks. Old and new code sections are dual-cited (`dual_citation.py`). PDF rendered with PyMuPDF |

---

## 7. Statute grounding and transition engine

- **Statute DB** (tables in [DATABASE.md](DATABASE.md)): the complete Constitution (507 rows), IPC, BNS, CrPC, BNSS, IEA, BSA, CPC and NI Act, plus 2,467 correspondence rows from NCRB tables. Rows not checked against the Gazette are `verified=false`. Sources: [`backend/data/statutes/SOURCES.md`](../backend/data/statutes/SOURCES.md).
- `statute_context()` finds sections and articles cited in a chat message and injects their text, so that statutory language is quoted from the DB, not from model memory.
- **Transition engine** (`services/statutes/transition_engine.py`, `POST /api/statutes/transition`): from the offence date, FIR date, stage and sections, it decides which code applies on either side of **1 July 2024** (BNS/BNSS/BSA commencement), names the provision each conclusion rests on, converts sections, and returns contested points as warnings that recommend dual citation.

---

## 8. Tests

The backend suite (`backend/tests`, about 115 tests) uses a fake LLM (`tests/fakes.py`), a fake Kanoon client and a stubbed case index. **No test calls the network.** It covers the pipeline end to end, the 503 path, scoring, citation matching, the agent loop and verification, the statute service and transition engine, the verifier and insights endpoints, and the Constitution seed data.
