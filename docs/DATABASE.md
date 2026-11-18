# VerdictIQ — Database

**Project:** VerdictIQ (college major project) · **Database owner on the team:** Nirmith · **Matches:** `v3/core`, 2026-11-19

VerdictIQ keeps relational data in one SQL database: **PostgreSQL on Neon** in production (project `verdictiq`, region `aws-ap-southeast-1`, Singapore) and **SQLite** (`backend/verdictiq.db`) for local development and tests. Case-law passages are not in this database; they live in the Qdrant collection `sc_judgments_v1` (§5).

---

## 1. Engine and sessions (`backend/app/db/session.py`)

- SQLAlchemy 2.0 in async mode: `asyncpg` for Postgres, `aiosqlite` for SQLite.
- The URL comes from `DATABASE_URL`. The default is `sqlite+aiosqlite:///./verdictiq.db`.
- The query string is removed before the engine is built, because asyncpg rejects libpq parameters such as `sslmode=require`. For hosts containing `neon.tech`, TLS is requested with `connect_args={"ssl": True}`.
- Postgres gets a connection pool with `pool_pre_ping`. SQLite gets no pool settings.
- `get_db()` yields one `AsyncSession` per request: commit on success, roll back on error.
- **Schema ownership:** on SQLite the app runs `Base.metadata.create_all` at startup for zero-setup local runs. On Postgres the schema is owned by **Alembic**; Render runs `python -m alembic upgrade head` before uvicorn starts. `alembic/env.py` turns the async URL into a sync (psycopg2) URL and adds `sslmode=require` for Neon.

---

## 2. Entity-relationship diagram

```mermaid
erDiagram
    users ||--o{ research_sessions : owns
    users ||--o{ bookmarks : saves
    research_sessions ||--o| uploaded_documents : "has (PDF upload)"
    research_sessions ||--o{ judgments : retrieves
    research_sessions ||--o{ bookmarks : contains
    judgments ||--o{ bookmarks : "is bookmarked"

    statute_acts ||--o{ statute_provisions : contains
    statute_acts ||--o| statute_acts : "repealed_by"
    statute_section_mappings }o..o{ statute_provisions : "maps (by act + number, no FK)"
```

All user-data foreign keys use `ON DELETE CASCADE`: deleting a user or a session removes its judgments, uploaded document and bookmarks.

---

## 3. Tables

Common columns: `id` is a 36-character UUID string (`UUIDMixin`). `created_at` and `updated_at` are timezone-aware timestamps (`TimestampMixin`) on the five user-data tables. Enum columns store the enum **name** (`LITIGATION`, `COMPLETE`, …); the API exposes lower-case values.

### 3.1 `users`
| Column | Type | Notes |
|---|---|---|
| `email` | varchar(255) | unique (`uq_users_email`), indexed |
| `password_hash` | varchar(255) | bcrypt |
| `email_verified` | bool | |
| `first_name`, `last_name` | varchar(100) | |
| `organization` | varchar(200) | |
| `practice_area` | enum `practice_area_enum` | litigation, corporate, criminal, family, ip, tax, real_estate, other |
| `avatar_url` | varchar(500), null | |
| `plan` | enum `subscription_plan_enum` | free, pro, max, enterprise. Only selects the research quota below; no payments exist |
| `credits_used` | int | research runs used; each new research session adds 1. Quota: 100 for `free` (`plan_credits`) |
| `credits_reset_at` | varchar(30), null | |

### 3.2 `research_sessions`
| Column | Type | Notes |
|---|---|---|
| `user_id` | FK → users | indexed, cascade |
| `title` | varchar(500) | set from the extracted case type |
| `status` | enum | idle, understanding, extracting, querying, searching, retrieving, ranking, summarizing, complete, error (indexed). **This column is the progress channel** read by the SSE stream |
| `error_message` | text, null | honest failure reason, or "No judgments matched this matter." |
| `case_facts` | text | typed facts or text extracted from the uploaded PDF |
| `ai_analysis_json` | text (JSON) | `{caseType, legalIssues[], relevantActs[], relevantSections[], keywords[], proceedingStage, reliefSought, searchQueries[]}` |
| `judgment_count` | int | |

Indexes: `user_id`, `status`, `created_at`.

### 3.3 `judgments` (precedents retrieved for a session)
| Column | Type | Notes |
|---|---|---|
| `session_id` | FK → research_sessions | indexed, cascade |
| `kanoon_id` | varchar(100) | `sc:<case_id>` for VerdictIQ index cases, the Kanoon doc ID otherwise (indexed) |
| `title`, `court`, `citation`, `decision_date` | text fields | as found in the source; never invented |
| `judges_json` | text (JSON list) | |
| `indian_kanoon_url` | varchar(500) | Kanoon document URL, or a Kanoon title search for index cases |
| `similarity_score` | double | composite 0–100 (indexed) |
| `ai_summary`, `why_it_matches` | text | LLM summary of the stored excerpt |
| `important_paragraphs_json` | text (JSON) | `[{paragraph_number, text, relevance_note}]`. For index cases these are the labelled FACTS / RATIO / RULING passages |
| `legal_issues_json` | text (JSON list) | |
| `source` | varchar(20), default `kanoon` | `case_index` or `kanoon` (migration 0003) |
| `similarity_json` | text (JSON), null | `{scores: {factual, statutory, procedural, relief, ratio}, composite, evidence: {method, factualCosine, ratioCosine, sharedTerms, sharedProvisions, userProvisions, precedentProvisions, userStage, precedentStage, userRelief, precedentRelief}}` (migration 0003) |

### 3.4 `uploaded_documents`
One per session (`session_id` unique, cascade). `file_name`, `file_size`, `mime_type`, `storage_key` (R2 key `uploads/<user>/<session>/<file>`, or `local/...` when R2 is not available and the file was not kept), `extracted_text`.

### 3.5 `bookmarks`
`user_id`, `session_id`, `judgment_id` (all cascade), `note`, `collection`. Unique (`user_id`, `judgment_id`). Indexes on `user_id` and `judgment_id`.

### 3.6 `statute_acts`
| Column | Type | Notes |
|---|---|---|
| `id` | varchar(64) PK | canonical slug: `constitution, ipc, bns, crpc, bnss, iea, bsa, cpc, ni_act` |
| `short_name`, `title` | varchar | |
| `year`, `in_force_from` | int, date | e.g. BNS in force from 2024-07-01 |
| `repealed_by` | FK → statute_acts, null | `ipc → bns`, `crpc → bnss`, `iea → bsa` |

### 3.7 `statute_provisions`
`act_id` (FK, indexed), `kind` (`article`, `section`, `order_rule`, `schedule`), `number` (canonical lower case: `21a`, `498a`, `300a`; indexed), `heading`, `text`, `url`. Unique (`act_id`, `kind`, `number`).

### 3.8 `statute_section_mappings`
`from_act`, `from_number`, `to_act`, `to_number` (all indexed), `note`, `source`, `verified`. Unique on the four key columns. Rows are stored in both directions (old→new and new→old). `verified=true` only for pairs checked against the Gazette text; every other NCRB-derived row is `false`. The API returns the flag with each mapping, and dual citation in drafts marks unverified mappings "(verify)".

---

## 4. Migrations (`backend/alembic/versions/`)

| Revision | File | Change |
|---|---|---|
| `0001_baseline` | `20261118_0001_baseline_baseline_schema.py` | users, research_sessions, judgments, uploaded_documents, bookmarks. Adopt-safe: skipped when the tables already exist (old SQLite files) |
| `0002_statutes` | `20261118_0002_statutes_statute_tables.py` | statute_acts, statute_provisions, statute_section_mappings (adopt-safe) |
| `0003_judgment_similarity` | `20261118_0003_judgment_similarity_judgment_source_and_similarity.py` | `judgments.source`, `judgments.similarity_json` (adds only missing columns) |

CI runs `alembic upgrade head` and `alembic check` on a fresh SQLite file, so the migrations must match the models.

---

## 5. Data that lives elsewhere

| Data | Store | Written by |
|---|---|---|
| Supreme Court passages + vectors | Qdrant Cloud `sc_judgments_v1`: named vectors `dense` (384-d, cosine) and `bm25` (sparse); payload `case_id, title, court, decision_date, year, citation, judges, bench_size, disposal, chunk_type, chunk_index, text, provisions[], precedents_cited[], source_url, dataset_version`; payload indexes on `year, chunk_type, provisions, case_id` | Offline indexer (`indexer/`) |
| Uploaded PDFs | Cloudflare R2 bucket (`R2_BUCKET_NAME`) | `/api/research/upload` |
| LLM / Kanoon usage counters | Process memory (`api_tracker.py`) | every call; reset on restart |

---

## 6. Statute seed data

Source JSON is in `backend/data/statutes/` (origins and licences: [`SOURCES.md`](../backend/data/statutes/SOURCES.md)). `backend/scripts/seed_statutes.py` upserts it idempotently. It reads all existing rows of an act in one query, so seeding a remote database takes seconds, and it creates only the three statute tables if they are missing. It normalises the database URL the same way as `session.py`.

```powershell
cd backend
.\.venv\Scripts\python.exe scripts\seed_statutes.py                 # target = DATABASE_URL (default local SQLite)
$env:DATABASE_URL = "<postgresql+asyncpg://… neon URL>"; .\.venv\Scripts\python.exe scripts\seed_statutes.py
.\.venv\Scripts\python.exe scripts\seed_statutes.py --build-constitution <COI.pdf> --skip-seed   # rebuild constitution.json
```

Rows after seeding on 2026-11-19 (local SQLite and Neon were identical):

| Act | Rows | Source |
|---|---|---|
| Constitution | **507** (Preamble + 506 articles: 395 base numbers plus lettered articles; 34 shown as omitted in the source) | Legislative Department PDF "The Constitution of India [As on 1st May, 2024]" |
| IPC | 575 | civictech-India JSON |
| BNS | 358 | Gazette PDF + NCRB headings |
| CrPC | 525 | civictech-India JSON |
| BNSS | 531 | Gazette PDF + NCRB headings |
| IEA | 184 | civictech-India JSON |
| BSA | 170 | Gazette PDF + NCRB headings |
| CPC | 171 | civictech-India JSON (sections only, no Orders) |
| NI Act | 156 | civictech-India JSON |
| Mappings | 2,467 | NCRB Sankalan tables, both directions |

---

## 7. Local accounts

The local SQLite file used during development contains two test accounts (`advocate@verdictiq.com`, `demo@verdictiq.com`; see `AGENTS.md`). No script creates them and they do not exist on Neon. On a fresh database, register through `/register`.
