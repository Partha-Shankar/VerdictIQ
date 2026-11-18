# Lane C — Antigravity — Task Board

**Branch** `v3/indexer` · **Folder** `C:\Users\ParthaShankar\Projects\VerdictIQ-antigravity`
**Your change log:** `docs/changes/2026-11-18-lane-c-indexer.md`
**Detailed spec:** `C:\Users\ParthaShankar\Projects\LawAssist-clone\docs\parallel\ANTIGRAVITY_TASK.md` · **Contracts (Qdrant §2.3, provision IDs §2.1):** `…\docs\parallel\README.md`

Rules: read `AGENTS.md` §3. Work top to bottom. Submit each task per AGENTS.md §3.4 (commit `[C-xx] …`, push, add a SUBMITTED entry in your change log). Only the Captain edits this board. Never touch `backend/` or `app/`.

## Phase 3a: Pipeline on a 200-judgment sample, local (spec: "Prompt A deliverables")
| ID | Task | Status | Validation (Captain runs) |
|---|---|---|---|
| C-01 | Scaffold: `indexer/README.md`, Python 3.10 env via `uv`, deps file, `.env.example`, `.gitignore` (output/) | ✅ VALIDATED | Setup steps reproduce from a clean shell |
| C-02 | `download.py`: SC metadata (parquet) + selected years from AWS Open Data, resumable | ✅ VALIDATED | `--years 2020-2021 --limit 200` downloads |
| C-03 | `extract.py`: PDF → clean text | ✅ VALIDATED | No page headers/footers in 5 sampled outputs |
| C-04 | `segment.py`: rhetorical roles → `chunk_type` (OpenNyAI, or the documented fallback; record which) | ✅ VALIDATED (see C-04b) | FACTS + RATIO found in ≥70% of the sample |
| C-05 | `entities.py`: provisions (canonical IDs), precedents cited, judges, bench size, disposal; ≥25 normalizer tests | ✅ VALIDATED | Tests |
| C-06 | `chunk.py` + `embed.py`: role-aware chunks ≤1500 chars; bge-m3 dense + bm25 sparse | TODO | Shapes: 1024-d normalized; sparse non-empty |
| C-07 | `upsert.py` + `export.py`: collection `sc_judgments_v1` **exactly per contract** (int8 quantization, payload indexes, uuid5 ids); `cases.parquet`, `citation_edges.parquet` | TODO | Captain inspects the collection schema in local mode |
| C-08 | `search_demo.py` (dense + sparse prefetch, RRF) for 3 fact patterns incl. 498A anticipatory bail; commit fixture `indexer/sample/` (≤5 MB, ~20 cases JSONL) | TODO | Top 10 relevant; fixture loads |
| C-04b | **Ratio precision** (do right after C-08). `ratio` is over-inclusive: the Captain measured 72k of 106k chars labelled ratio in *Arifur Rahman Khan v. DLF*, starting with procedural history ("On 28 September 2018, this Court set aside…"), and *Om Prakash v. Suresh Kumar* ratio starts with a quoted earlier judgment. Fix: (1) passages quoted from other judgments (inside quotation marks or introduced by "held/observed as under:") → `analysis`, never `ratio`; (2) chronology / "this Court set aside / directed" history → `facts`; (3) `ratio` = the court's own conclusions (cues: "we hold", "in our considered view", "we are of the opinion", "accordingly", "the principle is"), typically the final third before the operative order; (4) report the median ratio share over the 200-sample in your log (target ≤ 35% of body chars) + 3 hand-checked examples | TODO | Captain re-samples 3 judgments |
| C-09 | Tests green (segmenter, normalizer, chunker, id stability) | TODO | `pytest indexer/tests` |

## Phase 3b: Full build + evaluation (spec: "Prompt B deliverables")
| ID | Task | Status | Validation |
|---|---|---|---|
| C-10 | `notebooks/build_index.ipynb`: capacity estimate **first**, then a resumable full SC 1990–2025 build into Qdrant Cloud | BLOCKED (U-4: Qdrant Cloud creds) | Capacity numbers in your log; collection count matches |
| C-11 | `parity.py`: local bge-m3 vs Workers AI `@cf/baai/bge-m3`, mean cosine ≥ 0.99 on 50 texts | BLOCKED (U-5: CF token) | Reported number |
| C-12 | IL-PCR eval (BM25 / dense / hybrid / hybrid+rerank) + 30-query hand-check set → `docs/EVALUATION.md` | QUEUED | Metrics table reproducible |

## Retrieval modules for the backend (do while C-10/C-11 are blocked; the board grants `indexer/client/**`)
| ID | Task | Status | Notes |
|---|---|---|---|
| C-13 | `indexer/client/case_search.py`: pure-Python hybrid search client. Qdrant `query_points` with dense + bm25 prefetch and RRF; filters (year range, provisions, chunk_type); results grouped by `case_id` (best chunk + matched FACTS/RATIO snippets). The query embedder is **pluggable** (local bge-m3 / Cloudflare Workers AI REST). Python ≥3.12 compatible, no OpenNyAI imports. Tested against the local sample collection | QUEUED | The Captain ports this into `backend/app/services/search/case_index_service.py` |
| C-14 | `indexer/client/citations.py`: extract citations from free text (SCC, AIR, SCR, INSC neutral, Kanoon URLs, "X v. Y (year)") and resolve them to `case_id` via `cases.parquet` (exact citation, then fuzzy title + year). Returns `{raw, normalized, case_id or None, confidence}`; ≥30 tests | QUEUED | Feeds the Citation Verifier (A-14) |

## Captain's validation notes
- 2026-11-18: C-01…C-05 validated (34 tests pass; 200 real SC PDFs downloaded; extraction clean). C-04 meets its stated ≥70% criterion but ratio labels are over-inclusive — follow-up C-04b added after C-08. Great pace — keep going.
