# VerdictIQ — Revised End-to-End Master Plan (v3)

> Prepared 2026-11-18 after a full local end-to-end run, a code audit and research on free services.
> **Status: Approved 2026-11-18.** Decision record: [ADR-008](decisions/ADR-008-Revised-Free-Tier-Stack-and-Agentic-Retrieval.md). Fallback snapshot of the pre-v3 code: git tag `pre-v3-2026-11-18`. Implementation proceeds phase by phase (§8).

---

## 0. Context: why a revised plan

The project *runs*, but most of its intelligence is fake or broken today. These are verified facts from the 2026-11-18 E2E run, the backend logs and the code:

| # | Problem | Evidence |
|---|---|---|
| 1 | **No LLM works.** Gemini returns 503 and the Groq key is invalid (401). Every chat, memo, draft and summary is a canned template that looks like an AI answer. | backend logs; `legal_intel_service._fallback_jurisconsult_response` |
| 2 | **Similar cases are keyword hits, not similar cases.** A 498A bail query returned *Gurmeet Ram Rahim v. CBI*. | `tasks.py:165-206` |
| 3 | **Scores are fake.** All 75 stored judgments score 75.0 or 70.0. The "78–96%" matcher scores are hard-coded literals. The heatmap multiplies 0–100 scores by 100, so every row shows 98. | `precedent_matcher.py:592-596`, `legal_intel_service.py:269` |
| 4 | **The court field is garbage**, e.g. "learned Counsel for both the parties cit…". Citation is a placeholder; date and judges are never saved. | `kanoon_service.py:250-280` |
| 5 | **When the LLM fails, the pipeline silently assumes "anticipatory bail"**, whatever the facts. | `tasks.py:129-138, 142-157` |
| 6 | **The pipeline can run twice per session.** Celery is queued *and* `asyncio.create_task` runs. | `research.py:75-82, 144-151` |
| 7 | **`POST /api/chat` with a sessionId crashes (500).** It reads `j.ratio_decidendi`, which doesn't exist. | `legal_intel_service.py:541` |
| 8 | **The IndiaCode statute API is dead (410 Gone).** Statute cards and IPC→BNS mapping don't work. | logs |
| 9 | **Production data is ephemeral.** Render has no `DATABASE_URL`, so it falls back to SQLite on a wiped disk. | `render.yaml`, `config.py:95-110` |
| 10 | **Secrets leaked.** An eCourts key is hard-coded in tracked `config.py`; keys sit in change logs and `credentials.txt`. | `git grep` |
| 11 | **The docs claim features that don't exist**: Citation Graph, Risk Analyzer, Case Comparison. | code search |
| 12 | **The AI layer can't do tool calling.** `AIRequest` is prompt-only; there is no messages list and no tools. | `ai/base.py:27-48` |
| 13 | **The local venv is Python 3.14.** ML libraries need an older Python. Render pins 3.12.7. | `backend/runtime.txt` |

**Goal:** a deployable, free-tier system where every existing feature works for real. It should have:
- Measured similar-case retrieval, not keyword hits.
- An agentic JurisConsult that verifies citations, instead of a template chatbot.
- No Gemini.
- Honest failure modes: a legal tool must **never fabricate** content when AI is unavailable.

---

## 1. Feature inventory: everything stays, and gets fixed

| Feature | Today | Target |
|---|---|---|
| Auth (register/login/refresh/me), profile, credits | ✅ works | Keep. Move to Postgres. |
| Dashboard, history, bookmarks + notes, settings, help | ✅ works | Keep |
| New research (text + PDF upload) + 6-stage pipeline + progress | ⚠️ runs, results poor/fake | Hybrid retrieval over own corpus + Kanoon. Real scores. Honest errors. |
| Research detail: precedent cards | ⚠️ bad court/citation/date | Correct metadata from structured corpus |
| 5D similarity heatmap | ❌ fake (×100 bug, generated) | **Measured** dimensions (see §5.3) |
| Court-ready written submissions (memo) + copy/.md/print | ⚠️ template output | LLM + only verified precedents and ratio quotes |
| Session RAG chat ("chat with precedents") | ⚠️ template output | Agent restricted to session corpus |
| JurisConsult page + floating copilot + starters + focus precedent | ❌ templates / 500 with session | **Intelligent agent** (§6). Same API shape. Markdown rendering. |
| Statute lookup (Constitution/IPC/BNS…) + statute cards | ❌ IndiaCode 410 | **Own statute DB** (§5.4) |
| Legal draft generator (6 templates) + A4 PDF | ✅ PDF works / ⚠️ content is template | LLM-grounded. Sections auto dual-cited (IPC/BNS). |
| Analytics / API telemetry | ✅ | Keep. Add retrieval & agent metrics. |
| Astro portal (marketing, blog, login/register) | ✅ | Keep. Login/register link to the app login (one auth flow). |
| Citation Graph *(documented, missing)* | ❌ | Build from corpus citation edges (§7) |
| Risk Analyzer / adverse precedents *(documented, missing)* | ❌ | Build as an agent tool + panel (§7) |
| Case Comparison *(documented, missing)* | ❌ | Side-by-side via 5D dimensions (§7) |
| **NEW: Citation Verifier** | — | Check any draft or upload for fake, misquoted or overruled cites (§7) |
| **NEW: BNS/BNSS/BSA Transition Engine** | — | Rule-based "which code applies" + section converter (§5.4) |

---

## 2. Tech-stack decisions (what changes and why)

| Area | Before | After | Why |
|---|---|---|---|
| Frontend app | React 19 + Vite on CF Pages | **Keep** | Works, free, unlimited static |
| Portal | Astro on CF Pages | **Keep** | Works |
| API | FastAPI on Render free | **Keep FastAPI on Render free**, Python **3.12** everywhere | Rewrite is wasteful. Render free = 512 MB, so **no ML models in-process**. |
| Background jobs | Celery + Redis worker | **Remove.** In-process async task + progress stored in DB; SSE/polling reads the DB | Render free has no background workers and no Redis. This also fixes the double-run bug. |
| App database | SQLite (ephemeral on Render) | **Neon Postgres (free)** + Alembic | Persistent; free 0.5 GB / 100 CU-hrs |
| Case index | none (live Kanoon keyword search) | **Qdrant Cloud free cluster**, hybrid dense + sparse (BM25) with RRF fusion | Built-in hybrid search; 1 GB RAM / 4 GB disk free; int8 quantization fits ~100k+ vectors |
| Embeddings | none | **BAAI/bge-m3.** Corpus embedded offline (local/Colab); queries embedded via **Cloudflare Workers AI `@cf/baai/bge-m3`** | Same model both sides; free 10k neurons/day; nothing heavy on Render |
| Reranker | none | **Workers AI `@cf/baai/bge-reranker-base`** (top 30 → top 10) | Cheap, hosted |
| Legal NLP | none | **OpenNyAI** NER + rhetorical roles, **offline only** | Real ratio/facts sections; statute/precedent extraction |
| LLM | Gemini → Groq chain, prompt-only | **One OpenAI-compatible provider** (base_url + key + models) with **tool calling**. Chain: **Groq → OpenRouter/Cerebras free → Ollama (local dev)**. **Gemini removed.** | Groq/OpenRouter/Cerebras/Ollama all speak the OpenAI format; one class replaces 4 |
| Statutes | IndiaCode API (dead) | **Own tables** in Postgres from open datasets + official bare acts | No external dependency |
| Live case law | Indian Kanoon (only source) | **Supplementary**: recent judgments, cited-by, full text | Corpus is the primary retriever |
| File storage | R2 | **Keep R2** (10 GB free): uploads + full judgment text | Already coded (`services/storage/r2_storage.py`) |
| Rate limit / cache | SlowAPI + Redis fallback | **SlowAPI in-memory** + DB cache table | No Redis needed |
| CI | none | **GitHub Actions**: pytest + app build + astro build | Free |
| Heavy offline compute | laptop | **Google Colab / Kaggle free GPU** for NER + embedding the corpus | The laptop CPU is too slow for transformer NER over ~10⁴–10⁵ judgments |

---

## 3. Free services to use (verify limits at signup; they change often)

| Service | Used for | Free tier (as researched 2026-11) |
|---|---|---|
| Cloudflare Pages | portal + app | unlimited static |
| Render | FastAPI | 1 web service, 512 MB, spins down after ~15 min idle; **no free workers** |
| Neon | Postgres | 0.5 GB/project, 100 CU-hrs/month, autosuspend |
| Qdrant Cloud | vector + sparse case index | 1 node, 0.5 vCPU, 1 GB RAM, 4 GB disk; may pause after ~7 days idle |
| Cloudflare Workers AI | query embeddings + rerank | 10,000 neurons/day |
| Cloudflare R2 | PDFs, judgment text | 10 GB |
| Groq | primary LLM (tool calling) | ~30 req/min; daily caps vary by model |
| OpenRouter (free models) / Cerebras | LLM fallback | rate-limited free models |
| Ollama (local) | dev/offline LLM + embeddings | free; already installed (qwen3.5:9b, nomic-embed-text) |
| Google Colab / Kaggle | offline batch NER + embeddings | free GPU hours |
| GitHub Actions | CI | free for public repos / 2,000 min private |
| Indian Kanoon API | live supplementary search | **paid, prepaid** per request; optional |

Not chosen:
- **Supabase**: pauses after 1 week idle and has a 500 MB DB.
- **HF Spaces**: 2026 reports say free CPU Spaces may have been restricted.
- **Koyeb**: card hold since Feb 2026.

---

## 4. Open-source repos & datasets

**Case law corpus**
- AWS Open Data `indian-supreme-court-judgments` (Dattam Labs, CC-BY-4.0, 1950–2025, Parquet metadata + text/PDF tars). Fetch with `aws s3 sync --no-sign-request`. The GitHub repo is `vanga/indian-supreme-court-judgments`.
- `indian-high-court-judgments` (25 HCs). Phase 2+ only; it is huge.
- `bharat-courts` (PyPI): `ArchiveClient` reads the AWS buckets; also an eCourts client.

**Legal NLP models (Hugging Face)**
- `opennyaiorg/en_legal_ner_trf`: Indian legal NER (F1 ≈ 91). Extracts provisions, statutes, precedents, court, judges. Fast variant: `en_legal_ner_sm`.
- OpenNyAI rhetorical-role model plus the `OpenNyAI/Opennyai` pipeline: segments a judgment into Facts / Issues / Arguments / Ratio / Ruling. It pins spaCy 3.2.4, so run it in a **Python 3.10 env (Colab)**.
- `BAAI/bge-m3` (embeddings) and `BAAI/bge-reranker-v2-m3` / `bge-reranker-base` (rerank).
- `law-ai/InLegalBERT` (MIT): optional research phase, a reranker fine-tuned on IL-PCR.
- *Skip*: Aalap-Mistral-7B (its card says it doesn't beat base Mistral on AIBE/LegalBench) and Legal-Pegasus/LED (the LLM covers summaries).

**Evaluation**
- **IL-TUR** benchmark (ACL 2024, exploration-lab.github.io/IL-TUR). It includes the **IL-PCR** prior-case-retrieval task, which supplies Recall@k / MRR numbers for the report.

**Statutes & mappings**
- `yash-handa/the_constitution_of_india`: the whole Constitution as JSON.
- `civictech-India/Indian-Law-Penal-Code-Json`: IPC, CrPC (and others) as JSON.
- HF `mratanusarkar/Indian-Laws`: bare acts (Parquet).
- IEEE DataPort "Indian Criminal Law Transition Mapping Dataset" (IPC→BNS, CrPC→BNSS, IEA→BSA, Excel). Check its licence.
- NeGD **Nyaykosh** (law-as-code JSON APIs). Verify its BNS/BNSS coverage.
- BNS / BNSS / BSA official text from India Code PDFs, parsed with PyMuPDF (already a dependency).
- ⚠️ Sources disagree on some mappings, e.g. IPC 302 → BNS 103 vs 101. Every mapping row must be checked against the official bare act or MHA comparison table before seeding.

**Libraries**
- `qdrant-client`, `qdrant/fastembed` (BM25 sparse vectors, lightweight)
- `FlagEmbedding` / `sentence-transformers` (offline only)
- `react-markdown` + `remark-gfm` (render agent answers)

---

## 5. Target architecture

```
Browser ─► CF Pages: Astro portal  ─► (links to) CF Pages: React app
                                         │ REST + SSE
                                         ▼
                        Render free: FastAPI (Py 3.12, no ML in-process)
           ┌──────────────┬──────────────┼───────────────┬──────────────────┐
           ▼              ▼              ▼               ▼                  ▼
     Neon Postgres   Qdrant Cloud   CF Workers AI    LLM chain          Cloudflare R2
     users, sessions, hybrid case    bge-m3 query     Groq → OpenRouter   uploads,
     judgments,       index (dense   embeddings,      /Cerebras →         judgment text
     statutes,        + BM25 sparse) bge reranker     (Ollama in dev)
     mappings, logs                                    + Indian Kanoon (optional live)

Offline (laptop/Colab, Py 3.10): AWS SC corpus → text → OpenNyAI NER + rhetorical roles
   → chunks (facts / ratio / headnote) → bge-m3 dense + BM25 sparse → upsert to Qdrant
   → citation edges + metadata → Postgres
```

### 5.1 Research pipeline (rewritten `workers/tasks.py` → `services/research_pipeline.py`)
1. **Understand.** The LLM extracts structured analysis (JSON). On failure, mark the session `error` with a clear message. **No hard-coded defaults.**
2. **Normalize statutes.** Map IPC↔BNS, CrPC↔BNSS, IEA↔BSA via the mapping table, so both numbering systems match.
3. **Retrieve.** `CaseRetriever` interface:
   - `LocalCaseIndex` (Qdrant hybrid, primary)
   - `KanoonRetriever` (optional, recent cases)
   - merged with RRF
   - It plugs in where `tasks.py:165-206` sits today. Downstream only needs a candidate tuple + real score.
4. **Rerank** (Workers AI) → top 10.
5. **Score 5D** (§5.3) and summarise with the LLM (ratio quotes taken from corpus RATIO sections, not invented).
6. **Persist** with correct court/citation/date/judges; progress events written to the DB.

### 5.2 Background execution
- `POST /research` creates the session and starts `asyncio.create_task(pipeline(session_id))` exactly once.
- The task updates `status/progress` rows; the SSE endpoint reads the DB.
- On startup, sessions stuck in non-terminal states are marked `error` ("server restarted, please retry"). This covers Render spin-down.

### 5.3 Measured 5D similarity (replaces generated scores)
| Dimension | Weight | Computation |
|---|---|---|
| Factual | 25% | cosine(user facts, judgment FACTS chunks) |
| Statutory | 25% | weighted Jaccard of normalized provisions (NER on the judgment vs extracted from facts) |
| Procedural posture | 15% | stage classifier (FIR / bail / quashing / trial / appeal / writ): LLM label vs judgment metadata/rhetorical roles. Exact = 1, adjacent = 0.5 |
| Relief | 15% | relief-type match (bail, quash, compensation, injunction, …) |
| Ratio | 20% | cosine(user legal issues, judgment RATIO chunks) |

The UI shows each component and the formula: explainable and reproducible.

### 5.4 Statute DB + Transition Engine
- Tables:
  - `acts(id, short, title, year)`
  - `provisions(act_id, kind, number, heading, text)`
  - `section_map(from_act, from_no, to_act, to_no, note, verified_by)`
- Seed: Constitution, IPC, CrPC, IEA, BNS, BNSS, BSA, NI Act, CPC.
- Endpoints keep the existing `StatutoryProvisionItem` shape (`chat.api.ts:31-43`), so the UI is unchanged.
- **Transition engine** (deterministic): offence date + FIR date + stage → which substantive law and which procedure applies, plus dual citation text.
  - Encodes BNSS §531 / BNS §358 savings rules.
  - Shows a "contested point" warning where High Courts differ.

---

## 6. Intelligent agent (JurisConsult, session chat, floating copilot)

**What makes it "intelligent", not a typical chatbot**
- It plans and calls tools.
- It verifies its own citations before answering.
- It shows its work.
- It says "not found" instead of inventing.

**Tools (OpenAI-format function calling)**
| Tool | Backed by |
|---|---|
| `search_similar_cases(facts, filters)` | Qdrant hybrid + rerank |
| `read_judgment(case_id, section=facts/ratio/ruling)` | corpus chunks / R2 |
| `get_statute(act, number)` | statute DB |
| `map_section(act, number)` / `which_code_applies(dates, stage)` | transition engine |
| `verify_citation(text)` | citation verifier (§7) |
| `get_session_context(session_id)` | Postgres (facts, analysis, retrieved judgments) |
| `find_adverse_precedents(issue, side)` | corpus + ruling labels |

**Loop**
1. Plan, then call tools (max ~5 steps).
2. Draft the answer.
3. **Verification pass**: every case named must resolve to a retrieved/verified record, and every quote must fuzzy-match source text. Failures are removed or flagged.
4. Return the answer.

**Response**
- Keeps the current contract: `answer, detectedCases, statutoryProvisions, suggestedFollowUps, modelUsed, provider`.
- Adds `trace[]` (tools used) and `citations[]` (verified, with paragraph refs). The UI ignores unknown keys, so this is backward compatible.

**Frontend**
- Render markdown (react-markdown).
- Show a collapsible "How I found this" trace and verified-citation badges.

**AI provider layer rewrite (`services/ai/`)**
- `AIRequest(messages[], tools?, tool_choice?, response_format?, temperature, max_tokens)` → `AIResponse(content, tool_calls[], usage, provider, model)`.
- One `OpenAICompatibleProvider` class; providers are config entries (`LLM_PROVIDERS=groq,openrouter,ollama`).
- Delete `gemini_provider.py`. Fold `groq_provider.py` into the compatible class (Groq exposes `/openai/v1`).
- **When every provider fails**, return HTTP 503 `{"detail": "AI service temporarily unavailable"}`. The UI shows an honest message. **Delete all fabricated fallback answers.** Keep deterministic fallbacks only where content isn't invented (e.g., draft skeleton with blanks).

---

## 7. Features to restore or add

- **Citation Verifier**
  - Input: an upload, a generated draft or memo, or agent output.
  - Extract citations (regex for SCC/AIR/SCR/INSC neutral citations + NER PRECEDENT), then resolve each against the corpus (then Kanoon).
  - Status per citation: ✅ verified / ⚠️ quote mismatch / ❌ not found / ⚠️ later treated (overruled/distinguished via citation edges + ruling text).
  - Endpoint `POST /api/verify/citations`; page `/verify`.
- **Citation Graph**
  - Edges come from NER PRECEDENT mentions resolved to corpus IDs (+ Kanoon cites/cited-by when available).
  - Component on research detail (e.g., `react-force-graph` or vis-network).
- **Risk Analyzer / Adverse precedents**: same-issue cases whose ruling went against the user's side, with distinguishing points generated from FACTS differences.
- **Case Comparison**: pick 2–3 precedents, then a side-by-side 5D view + facts/ratio diff.
- **Drafts & Court memo**: grounded in verified precedents only. Statutes auto dual-cited (IPC/BNS) via the transition engine.

---

## 8. Phased work: what must be done, in order

Each phase ends with tests green and a `docs/changes/` log, per AGENTS.md. Owners suggest the existing team split:
- Partha: AI/ML
- Nitya: frontend
- Nirmith: database
- Anjum: API/QA

### Phase 0: Stabilize & secure (≈2–3 days) — Anjum + Partha
- [ ] Rotate **all** keys:
  - eCourts (committed in `config.py:174-177`)
  - Groq (new key)
  - Kanoon
  - R2
  - JWT secret
- [ ] Remove secrets from `config.py`, the change logs and `credentials.txt`; add a gitignore rule.
- [ ] Recreate `backend/.venv` on Python 3.12.
- [ ] Fix bugs #4–7:
  - court/citation/date parsing
  - remove the anticipatory-bail defaults
  - single pipeline run
  - `ratio_decidendi` crash
  - ×100 heatmap bug
  - duplicated chat history
  - `factory.py` `Any` import
- [ ] Rewrite the AI provider layer (§6). Delete Gemini and the fabricated fallbacks.
- **Done when:** the E2E script shows real LLM answers (provider = groq), no 500s, honest 503 when keys are removed.

### Phase 1: Infrastructure migration (≈3 days) — Nirmith + Anjum
- [ ] Neon Postgres + Alembic migrations for the existing tables.
- [ ] Remove Celery/Redis, `celery_app.py`, the worker env vars and Redis health. Add in-process tasks + DB progress (§5.2).
- [ ] `render.yaml`: single web service with the new env vars. Set `DATABASE_URL` (Neon).
- [ ] GitHub Actions CI: pytest + `app` build + astro build.
- **Done when:** deployed Render API + Neon persists users across redeploys; the CF Pages app logs in against prod.

### Phase 2: Statute DB + Transition Engine (≈4 days) — Nirmith + Partha
- [ ] Ingest scripts (`backend/scripts/seed_statutes.py`) from the §4 sources. Verify mapping rows against official tables (store `verified_by`).
- [ ] Replace `ecourt_service` statute calls with DB lookups; keep the response shape.
- [ ] Transition engine + `/api/statutes/transition` + UI widget (research page + drafts).
- **Done when:** Article 21, BNS 103, IPC 302→BNS 103 all resolve offline; the transition engine passes table-driven unit tests.

### Phase 3: Case corpus & hybrid retrieval (≈1.5–2 weeks) — Partha (+ Nirmith for storage)
- [ ] `indexer/` (separate Python 3.10 env / Colab notebook):
  - download the SC corpus
  - extract text
  - OpenNyAI NER + rhetorical roles
  - chunk
  - bge-m3 dense + BM25 sparse
  - upsert to Qdrant
  - write metadata + citation edges to Postgres
- [ ] Start with SC 1990–2025 (or full if Qdrant capacity allows). Measure size before scaling.
- [ ] `services/search/case_index_service.py` (Qdrant hybrid + Workers AI query embedding + rerank). Plug into the pipeline (§5.1). Kanoon becomes optional.
- [ ] Real 5D scoring (§5.3).
- [ ] Remove the fake-score `precedent_matcher` logic (keep the landmark catalog only as a labelled "curated landmark" source with no invented score).
- [ ] **Evaluation script** on IL-PCR: BM25 vs dense vs hybrid vs hybrid+rerank (Recall@10, MRR), plus a 30-query hand-labelled set vs Kanoon. Results go into `docs/EVALUATION.md`.
- **Done when:** the 498A bail query returns relevant 498A/anticipatory-bail SC precedents, with metrics reported.

### Phase 4: Intelligent agent (≈1 week) — Partha + Nitya
- [ ] Agent loop + tools (§6), used by `/api/chat`, `/api/research/{id}/chat` and the floating copilot.
- [ ] Verification pass + `trace` + `citations`.
- [ ] Frontend: markdown rendering, trace panel, verified badges.
- **Done when:** a test suite of ~20 legal questions shows 0 unverified case names in answers; "not covered" is returned for out-of-corpus questions.

### Phase 5: Verifier, graph, risk, comparison, grounded drafts (≈1–1.5 weeks) — Nitya + Partha + Anjum
- [ ] Citation Verifier endpoint + `/verify` page (upload PDF/DOCX/text).
- [ ] Citation Graph, Adverse-precedent panel, Case Comparison view.
- [ ] Court memo + drafts use only verified precedents; dual citation.
- **Done when:** a planted fake citation in a test draft is flagged ❌; a real one is ✅ with its paragraph.

### Phase 6: Deploy, docs, demo (≈3 days) — all
- [ ] Production deploy of all services; smoke-test script against prod.
- [ ] Sync docs to reality: ARCHITECTURE, AI_AND_PIPELINE, DATABASE, PLATFORM_FEATURES, DEVELOPMENT_AND_DEPLOYMENT. Add ADR-008 (stack change) and ADR-009 (agent + retrieval). Remove claims that aren't true.
- [ ] Viva demo script + evaluation numbers in the report.

---

## 9. Critical files

- **Modify:**
  - `backend/app/workers/tasks.py` (→ pipeline service)
  - `backend/app/api/v1/endpoints/research.py`
  - `backend/app/services/legal_intel_service.py`
  - `backend/app/services/search/kanoon_service.py`
  - `backend/app/services/search/precedent_matcher.py`
  - `backend/app/services/ai/*`
  - `backend/app/core/config.py`
  - `backend/app/main.py`
  - `backend/app/db/session.py`
  - `render.yaml`
  - `backend/requirements.txt`
  - `app/src/pages/JurisConsultPage.tsx`
  - `app/src/components/chat/FloatingCopilot.tsx`
  - `app/src/components/research/*`
  - `app/src/lib/api/chat.api.ts`
- **Add:**
  - `backend/app/services/search/case_index_service.py`
  - `backend/app/services/agent/` (loop, tools, verifier)
  - `backend/app/services/statutes/` (DB lookup, transition engine)
  - `backend/alembic/versions/*`
  - `backend/scripts/seed_statutes.py`
  - `indexer/` (offline corpus build)
  - `.github/workflows/ci.yml`
  - `app/src/pages/VerifyPage.tsx`
  - graph/comparison components
- **Delete:**
  - `backend/app/services/ai/gemini_provider.py`
  - `backend/app/workers/celery_app.py`
  - fabricated fallback functions in `legal_intel_service.py`
- **Reuse:**
  - `services/storage/r2_storage.py`, `services/storage/pdf_parser.py`
  - `services/draft_service.py` PDF engine
  - `services/analytics/api_tracker.py`
  - auth (`core/security.py`, `endpoints/auth.py`)
  - all existing pages/components (UI contracts preserved)

---

## 10. Verification (end-to-end)

1. `pytest` (unit + integration). New tests cover:
   - provider tool-calling (mocked)
   - transition engine tables
   - retriever (mocked Qdrant)
   - citation verifier
   - honest-503 path
2. `npm run build` in `app/` and at the root (Astro).
3. A scripted E2E smoke test against **local and prod**, running this flow:
   - login
   - create research (498A / bail facts)
   - wait for completion
   - check that the precedents are relevant and their metadata is valid
   - check the heatmap varies per row
   - memo
   - session chat with verified citations
   - JurisConsult with sessionId (no 500)
   - statute lookup (Article 21)
   - IPC 302 → BNS mapping
   - citation verifier on a draft with one fake cite
   - draft + PDF
4. Retrieval metrics on IL-PCR recorded in `docs/EVALUATION.md`.
5. A manual browser walkthrough of every page in §1.

---

## 11. Decisions still open (defaults chosen; change if needed)

- **Corpus scope:** start with SC 1990–2025; extend to all SC years, then 1–2 High Courts, if Qdrant capacity allows.
- **Indian Kanoon:** keep as optional (paid). The system must work without it.
- **Matter/hearing tracker** (eCourts CNR): out of scope for v3 (unstable external APIs); a future phase.

---

## 12. On approval (immediate actions)
1. Save this plan as `docs/REVISED_MASTER_PLAN.md`.
2. Add `docs/decisions/ADR-008-Revised-Free-Tier-Stack-and-Agentic-Retrieval.md` (status: Proposed).
3. Log in `docs/changes/2026-11-18-local-e2e-run-and-feature-research.md`.
4. Wait for the user's go-ahead before starting Phase 0 code changes.

## Sources (research 2026-11-18)
AWS SC judgments https://registry.opendata.aws/indian-supreme-court-judgments/ · AWS HC judgments https://registry.opendata.aws/indian-high-court-judgments/ · bharat-courts https://pypi.org/project/bharat-courts/ · InLegalBERT https://huggingface.co/law-ai/InLegalBERT · OpenNyAI NER https://huggingface.co/opennyaiorg/en_legal_ner_trf · OpenNyAI https://github.com/OpenNyAI/Opennyai · Aalap https://huggingface.co/opennyaiorg/Aalap-Mistral-7B-v0.1-bf16 · IL-TUR https://arxiv.org/html/2407.05399v2 · U-CREAT/IL-PCR https://arxiv.org/html/2307.05260v1 · Constitution JSON https://awesome.ecosyste.ms/projects/github.com%2Fyash-handa%2Fthe_constitution_of_india · IPC/CrPC JSON https://www.github.com/civictech-India/Indian-Law-Penal-Code-Json · Transition mapping https://ieee-dataport.org/documents/indian-criminal-law-transition-mapping-dataset-ipc-bns-crpc-bnss-and-iea-bsa · Nyaykosh https://negd.gov.in/our_projects/nyaykosh-law-as-code/ · Neon https://neon.com/docs/introduction/pro-plan · Supabase https://supabase.com/pricing.md · Qdrant https://qdrant.tech/pricing/%20 · Workers AI https://developers.cloudflare.com/workers-ai/platform/pricing/ · Render free https://www.activepieces.com/blog/render-pricing-2026-free-tier-workers-total-cost.md · Free LLM APIs https://openrouter.ai/blog/tutorials/free-llm-apis-compared/ · HF Spaces https://huggingface.co/docs/hub/en/spaces-overview · Koyeb https://www.koyeb.com/docs/faqs/pricing · Upstash https://www.activepieces.com/blog/upstash-pricing-2026-redis-vector-and-qstash-costs.md
