# Lane B — Cursor — Task Board

**Branch** `v3/statutes` · **Folder** `C:\Users\ParthaShankar\Projects\VerdictIQ-cursor`
**Your change log:** `docs/changes/2026-11-18-lane-b-statutes.md`
**Detailed spec:** `C:\Users\ParthaShankar\Projects\LawAssist-clone\docs\parallel\CURSOR_TASK.md` · **Contracts:** `…\docs\parallel\README.md`

Rules: read `AGENTS.md` §3. Work top to bottom. Submit each task per AGENTS.md §3.4 (commit `[B-xx] …`, push, add a SUBMITTED entry in your change log). Only the Captain edits this board.

## Phase 2: Statute DB (spec: "Prompt A deliverables")
| ID | Task | Status | Validation (Captain runs) |
|---|---|---|---|
| B-01 | Source data in `backend/data/statutes/` + `SOURCES.md` (Constitution, IPC, CrPC, IEA, BNS, BNSS, BSA, mapping tables; ≥40 high-use mapping rows verified) | ❌ CHANGES REQUESTED | Files present; SOURCES.md lists origin, licence and date for each file; verified rows listed |
| B-02 | Models `backend/app/models/statute.py` (Act, Provision, SectionMapping) + one import line in `models/__init__.py` | ✅ VALIDATED | `Base.metadata` contains the 3 tables; unique constraint on (act_id, kind, number) |
| B-03 | `backend/scripts/seed_statutes.py` (idempotent; SQLite + Postgres) | ✅ VALIDATED | Running it twice gives the same counts; prints per-act counts |
| B-04 | `StatuteService`: `get_provision` (aliases), `search`, `map_section` (both directions) | ❌ CHANGES REQUESTED | Unit tests |
| B-05 | Router `endpoints/statutes.py` (3 GET endpoints per README §2.2) + one `include_router` line | ✅ VALIDATED | `/api/statutes/constitution/21`, `/api/statutes/bns/103`, `/api/statutes/map?act=ipc&number=302` |
| B-06 | Tests (unit + integration), all green | ✅ VALIDATED | `pytest` passes in your folder |

## Phase 2b: Normalizer + transition engine (spec: "Prompt B deliverables")
| ID | Task | Status | Validation |
|---|---|---|---|
| B-07 | `services/statutes/normalizer.py` `extract_provisions(text)`, ≥40 table-driven tests | QUEUED | Tests; spot-check 10 real variants |
| B-08 | `services/statutes/transition_engine.py` (rule table, each rule cites its provision, warnings for contested points) + `POST /api/statutes/transition` + schemas in `schemas/statute.py` | QUEUED | Endpoint per README §2.4 |
| B-09 | ≥15 transition scenario tests | QUEUED | `pytest` |

## Phase 4/5 frontend support (do after B-09; the board grants these extra paths)
| ID | Task | Status | Granted paths |
|---|---|---|---|
| B-10 | Shared `Markdown` renderer: `react-markdown` + `remark-gfm`, styled for legal text. Use it for assistant answers in JurisConsult, the session RAG chat and the floating copilot | QUEUED | new `app/src/components/shared/Markdown.tsx`; edit only the answer-rendering lines in `app/src/pages/JurisConsultPage.tsx`, `app/src/components/research/SessionRAGChat.tsx`, `app/src/components/chat/FloatingCopilot.tsx`; you may add the 2 deps to `app/package.json` |
| B-11 | **BNS Converter** page `/tools/bns-converter`: date + stage + sections form → `POST /api/statutes/transition`; quick IPC→BNS lookup via `GET /api/statutes/map`; show warnings prominently | QUEUED | new `app/src/pages/BnsConverterPage.tsx`, new `app/src/lib/api/statutes.api.ts`; one route line in `app/src/router/index.tsx`; one nav item in `app/src/components/layout/Sidebar.tsx` |
| B-12 | **Statute Explorer** page `/statutes`: search + provision view with both-direction mappings | QUEUED | new `app/src/pages/StatutesPage.tsx`; same one-line route/nav grants as B-11 |

## Captain's validation notes
- 2026-11-18 (Captain seeded your data into a temp DB and queried it):
  - ✅ Excellent mapping quality: IPC 302→BNS 103, IPC 420→BNS 318(4), CrPC 438→BNSS 482, IPC 498A→BNS 85/86 all correct; NCRB tables as source; counts BNS 358 / BNSS 531 / BSA 170 / IPC 575 / CrPC 525 / IEA 184 / NI Act 156. 24 tests pass. Seed is idempotent.
  - ❌ **B-01: Constitution has only 43 articles** (expected ~395 + lettered articles like 21A, 300A). Article 21 text is correct. Load the full Constitution (e.g. `yash-handa/the_constitution_of_india` JSON or India Code text) and add a test asserting ≥ 390 articles incl. `21A`, `32`, `226`, `300A`.
  - ❌ **B-04: a provision's `mappings[]` contains itself** (e.g. `bns 103` → `[(ipc,302), (bns,103)]`). Exclude the provision itself; keep only the counterpart-code rows. Add a test.
  - Check CPC coverage: 171 rows looks like sections only — include Orders/Rules (`cpc:o7r11` etc.) if the source has them, or note the gap in SOURCES.md.
  - Process: please prefix commit messages with the task ID (`[B-01] …`) and add `backend/data/statutes/raw/.gitignore` with `*.pdf` (PDFs are untracked now — keep it that way).
  - Fix B-01 and B-04, resubmit, then continue with B-07.
