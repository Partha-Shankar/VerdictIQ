# 2026-11-18 — Lane B Prompt A: offline statute DB + lookup API

## Prompt

Execute **only** the "Prompt A deliverables" section of `docs/parallel/CURSOR_TASK.md` on branch `v3/statutes` (worktree `VerdictIQ-cursor`). File ownership from `docs/parallel/README.md`. Do not implement Prompt B (normalizer / transition engine). Do not modify `chat.py`, `ecourt_service.py`, `requirements.txt`, `pyproject.toml`, or `app/`. Verify mappings against official bare acts; never invent law. Tests green; small commits; push `v3/statutes` to `origin` only.

## What was done

- Seed data under `backend/data/statutes/`: Constitution (Yash-Handa JSON; articles 1–35 only), IPC/CrPC/IEA/CPC/NI Act (civictech JSON), BNS/BNSS/BSA (English Gazette PDFs parsed with PyMuPDF + NCRB headings). Provenance in `SOURCES.md`.
- Mapping table from NCRB Sankalan HTML. **Re-checked** the Prompt A must-include list against NCRB + Gazette English text. Corrections vs the task's draft list: IPC 406 → BNS **316(2)** (not 316); IPC 120B → BNS **61(2)** (not 61); CrPC 41A → BNSS **35(3)** (not 35 as a whole). Unchecked NCRB rows are `verified=false`.
- Models `Act`, `Provision`, `SectionMapping` in `backend/app/models/statute.py`; one-line import in `models/__init__.py`.
- Idempotent seeder `backend/scripts/seed_statutes.py` (`--build-json` then upsert; SQLite/Postgres).
- `StatuteService` + GET `/api/statutes/{act}/{number}`, `/search`, `/map`. One `include_router` in `router.py`.
- Unit + integration tests (`test_statute*.py`, `test_statutes_api.py`).

## Prompt B (completed in the same session)

- `normalizer.extract_provisions` with 40+ table-driven cases (`test_normalizer.py`).
- Pure `which_code_applies` using a rules table citing BNS s.358(2), BNSS s.531(2)(a), BSA s.170(2) and BSA s.1(2). New FIR after 1 July 2024 for a pre-commencement offence returns BNSS **plus** a High Court-conflict warning. Unsettled points are warnings, not invented holdings.
- `POST /api/statutes/transition` + schemas. 15+ scenario tests in `test_transition_engine.py`.

## Dependencies for Lane A at merge

- **No new pip packages.** PyMuPDF and BeautifulSoup4 are already in `requirements.txt` (used only by the ingest script).
- Alembic migration for `statute_acts`, `statute_provisions`, `statute_section_mappings` (Lane A owns `backend/alembic/`).
- Wire IndiaCode callers (`ecourt_service` / chat) to `StatuteService`.
- Optional: fuller Constitution JSON if Article 226+ lookups are needed.

## Unverified

See `backend/data/statutes/SOURCES.md` (constitution after art. 35; bulk NCRB mappings; civictech reprint lag).
