# 2026-11-19 — Lane A (Captain): own case index, agent, verifier, insights, deploy hardening

**Branch:** `v3/core`

## Prompts
- "i have stopped both cursor and antigravity — now you continue and finish it off end to end and fix all bugs and implement fully"
- "if you feel frontend is not correct, change it also"
- "invoke up to 2 subagents and get the work done"
- Two subagents were launched: (1) index upload + evaluation, in the `VerdictIQ-antigravity` worktree; (2) full Constitution, seed fix and docs rewrite, in disjoint files. Their own change logs record their work.

## Infrastructure
- **Neon:** project `verdictiq` (aws-ap-southeast-1) created through the Neon API using the user's API key. The existing `lawAsssit` and `niranjan-research` projects were left untouched. Migrations 0001–0003 were applied and statutes seeded. The URL is stored as `NEON_DATABASE_URL` in `backend/.env`.
- **Qdrant Cloud:** credentials loaded from `qdrantkey` into `backend/.env` and `indexer/.env` without displaying them. `qdrantkey`, `neonapikey` and `deploy.env.local` are git-ignored.

## Engineering (commits on `v3/core`, 2026-11-18 → 19)
| Area | Change |
|---|---|
| Embedding model | Switched to `BAAI/bge-small-en-v1.5` (384-d, fastembed/ONNX). bge-m3 (2.2 GB) cannot run on Render's 512 MB, and the same model must embed queries in the backend. |
| Case index | `CaseIndexService`: Qdrant hybrid (dense + BM25, RRF) grouped by case with FACTS/RATIO passages; BM25-only fallback. Lane C indexer merged. |
| Research | Index first, then Kanoon (stops after one failure). Embedding similarity facts↔FACTS and issues↔RATIO; NER provisions; `judgments.source` + `similarity_json` (migration 0003); statutory dimension = coverage. Live run: real SCR-cited SC precedents in about 20 s while Kanoon was down. |
| Agent | Index-first `search_case_law`, `read_judgment` for `sc:` cases, search cap, forced final answer, tool-markup stripping, filler-aware citation matching. |
| Statutes | Mapping orientation fix (a provision never lists itself); transition engine + `POST /api/statutes/transition`; word-based statute search with legal synonyms; dual citation in drafts. |
| Verifier & insights | `/api/verify/citations` and `/upload`; `/research/{id}/citation-network`, `/adverse-precedents`, `/compare`. |
| Frontend | Markdown answers; agent trace + verified-citation chips; source badges; key passages; heatmap method note. New pages: Citation Verifier, BNS Converter, Statute Explorer. Research tabs: Network, Adverse, Compare. |
| Honesty fixes (UI) | Removed invented advocate enrollment/chamber defaults in drafts, the stale "IndiaCode" badge, the commercial pricing page (replaced by `/access`) and the non-functional newsletter form. |
| Deploy | `render.yaml`: Singapore region, ONNX models pre-downloaded at build, Qdrant env vars, `CASE_INDEX_DENSE` switch. Embedding batch of 4 measured at +60 MB vs +115 MB, which keeps the backend around 400 MB. |

## Live verification (real Groq, Qdrant, Kanoon, statute DB)
| Feature | Result |
|---|---|
| Transition engine | 2023 offence + Aug 2024 FIR gives IPC / BNSS / BSA with a warning and dual citation |
| Verifier | Verified Sushila Aggarwal and Nathu Singh; flagged an invented case and Section 999 IPC |
| Citation network | Common authorities: Sushila Aggarwal (2020) 5 SCC 1 and Neeru Yadav (2016) 15 SCC 422 |
| Adverse precedents, compare | Both work |

Backend tests: **110 pass**. CI green.

## Remaining
- Subagent results to review and merge: index upload, evaluation, full Constitution, docs.
- The user needs to deploy using the Render dashboard (the CLI can only reach a different workspace) and Cloudflare Pages.
- Merging `v3/core` into `main` needs the user's approval.
