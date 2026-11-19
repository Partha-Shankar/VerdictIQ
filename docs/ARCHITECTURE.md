# VerdictIQ — System Architecture

VerdictIQ is a college major project: an AI-assisted legal research system for Indian law. It finds Supreme Court precedents similar to a user's facts, measures and explains that similarity, answers questions with a tool-using assistant that verifies its own citations, and works with the 2023 criminal codes (BNS, BNSS, BSA) next to the old ones. This document describes the system as built on `v3/core` (2026-11-19). The reasons for the main choices are in [ADR-008](decisions/ADR-008-Revised-Free-Tier-Stack-and-Agentic-Retrieval.md) and [ADR-009](decisions/ADR-009-Own-Case-Index-Agentic-JurisConsult-and-Verification.md).

---

## 1. Deployment view

```mermaid
flowchart LR
    U([Advocate / law student / evaluator])

    subgraph CF["Cloudflare Pages"]
        Portal["Astro portal<br/>verdictiq-portal.pages.dev<br/>(repo root, src/)"]
        App["React 19 + Vite app<br/>verdictiq-app.pages.dev<br/>(app/)"]
        Fn["Pages Function<br/>app/functions/api/[[path]].js<br/>same-origin /api proxy"]
    end

    subgraph Render["Render free web service (Singapore, Python 3.12)"]
        API["FastAPI backend (backend/)<br/>start: alembic upgrade head → uvicorn"]
        Task["Research pipeline<br/>in-process asyncio task"]
        Emb["fastembed ONNX models<br/>bge-small-en-v1.5 + BM25<br/>(downloaded at build)"]
    end

    subgraph Data["Data services"]
        Neon[("Neon Postgres<br/>ap-southeast-1")]
        Qdrant[("Qdrant Cloud<br/>sc_judgments_v1")]
        R2[("Cloudflare R2<br/>uploaded PDFs")]
    end

    subgraph Ext["External APIs"]
        LLM["LLM chain: Groq → OpenRouter → Cerebras<br/>(OpenAI-compatible)"]
        IK["Indian Kanoon API<br/>(supplementary source)"]
    end

    Offline["Offline indexer (indexer/)<br/>AWS Open Data SC judgments → Qdrant"]

    U --> Portal
    U --> App
    App -->|"/api/*"| Fn --> API
    API --> Task
    API --> Emb
    Task --> Emb
    API --> Neon
    Task --> Neon
    API --> Qdrant
    Task --> Qdrant
    API --> R2
    API --> LLM
    Task --> LLM
    API --> IK
    Task --> IK
    Offline -.->|batch upsert| Qdrant
```

In local development the Vite dev server proxies `/api` to `http://127.0.0.1:8002` and the backend uses SQLite (`backend/verdictiq.db`). The Pages Function plays the same role in production. Because the browser only talks to the app's own origin, the HTTP-only refresh cookie stays first-party.

---

## 2. Components

| Layer | Path | Technology | Responsibility |
|---|---|---|---|
| Portal | `src/` (repo root) | Astro 7, Tailwind CSS 4 | Project pages (about, research lab, showcase, access, blog, legal pages). Static |
| Web app | `app/` | React 19, TypeScript, Vite 6, TanStack Query 5, React Router 7, Tailwind 4, react-markdown | All interactive features: [PLATFORM_FEATURES.md](PLATFORM_FEATURES.md) |
| API proxy | `app/functions/api/[[path]].js` | Cloudflare Pages Function | Forwards `/api/*` to `BACKEND_URL` (Render), including SSE streams and PDF downloads |
| API | `backend/app/api/v1/endpoints/` | FastAPI, Pydantic 2 | 11 routers under `/api`: auth, research, bookmarks, dashboard, profile, analytics, chat, drafts, statutes, verify, public (portal feed of recent judgments, unauthenticated and edge-cacheable) |
| Services | `backend/app/services/` | Python 3.12, asyncio | `ai/` (LLM chain), `research_pipeline.py`, `search/` (case index, Kanoon), `scoring/` (5-D similarity), `agent/` (JurisConsult), `legal_intel_service.py` (memo, matrix, session chat), `verification/` (verifier, insights), `statutes/` (DB lookups, transition engine, dual citation), `draft_service.py`, `storage/` (R2, PDF text) |
| Persistence | `backend/app/models/`, `backend/alembic/` | SQLAlchemy 2.0 async, Alembic | 8 tables ([DATABASE.md](DATABASE.md)). asyncpg for Postgres, aiosqlite for SQLite |
| Case index | Qdrant Cloud | Qdrant hybrid (dense + sparse), RRF | Supreme Court passages with rhetorical-role labels ([AI_AND_PIPELINE.md §3](AI_AND_PIPELINE.md#3-case-retrieval)) |
| Offline indexer | `indexer/` | Python 3.10–3.12, PyMuPDF, fastembed, qdrant-client | Download → extract → segment → entities → chunk → embed → upsert |
| Statute seed | `backend/data/statutes/`, `backend/scripts/seed_statutes.py` | JSON + idempotent seeder | Acts, provisions, IPC↔BNS / CrPC↔BNSS / IEA↔BSA mappings |

### Backend request handling

```mermaid
flowchart TD
    R[HTTP request] --> MW["Middleware: CORS → SlowAPI (60/min per IP, in memory)<br/>→ request ID → security headers"]
    MW --> RT["Router /api/... (JWT bearer via deps.get_current_user)"]
    RT --> SV[Service layer]
    SV --> DB[(SQLAlchemy AsyncSession)]
    SV --> EXT["LLM chain / Qdrant / Kanoon / R2"]
    SV -- AIUnavailableError --> H503["503 AI_UNAVAILABLE"]
    SV -- other AIException --> H502["502 AI_ERROR"]
```

---

## 3. Research flow (main path)

```mermaid
sequenceDiagram
    participant B as Browser (app)
    participant A as FastAPI
    participant P as Pipeline task
    participant D as Database
    participant Q as Qdrant
    participant K as Indian Kanoon
    participant L as LLM chain

    B->>A: POST /api/research {facts}
    A->>D: insert research_sessions (status idle), credits_used += 1
    A->>P: launch(session_id) (asyncio task)
    A-->>B: 200 {session}
    B->>A: GET /api/research/{id}/stream?token=… (SSE)
    loop every 1 s
        A->>D: read status
        A-->>B: progress / complete / error event
    end
    P->>L: extract issues, sections, queries (JSON)
    P->>Q: hybrid search (facts + issues)
    P->>K: supplementary search + fetch (may fail; tolerated)
    P->>P: dense cosines facts↔FACTS, issues↔RATIO
    P->>L: summarise + relevance label per judgment
    P->>D: insert judgments (+ similarity_json), status complete
    B->>A: GET /api/research/{id}
```

Each stage is written to `research_sessions.status`, so the SSE stream and plain polling read the same truth. Details: [AI_AND_PIPELINE.md §2](AI_AND_PIPELINE.md#2-research-pipeline-backendappservicesresearch_pipelinepy).

---

## 4. Background work

- **No Celery, Redis or worker processes.** The Render free plan has no background workers. The research pipeline is an asyncio task inside the web process (`research_pipeline.launch`), which keeps a strong reference so the task is not garbage-collected.
- **Progress lives in the database**, not in a message broker.
- **Restarts:** a restart or spin-down kills running tasks. At startup, `mark_interrupted_sessions()` marks unfinished sessions as `error` ("The server restarted while this research was running").
- **Caches and counters** (`core/server_cache.py`, `services/analytics/api_tracker.py`) are in memory and per process.

---

## 5. Graceful degradation

| Condition | Behaviour |
|---|---|
| All LLM providers fail | 503 `AI_UNAVAILABLE` with `Retry-After: 30`. A research session ends in `error` with a plain message. No fabricated output |
| Qdrant not configured or unreachable | Research and the agent use Indian Kanoon only; adverse precedents and the citation network report that the index is unavailable |
| Dense model cannot load (memory) or `CASE_INDEX_DENSE=false` | BM25-only index search; similarity falls back to lexical measures |
| Indian Kanoon down | Research continues with index results (one failure stops further Kanoon calls) |
| Both index and Kanoon down | Session ends in `error`: "The case-law search services could not be reached" |
| R2 not configured | Uploaded PDF text is still extracted and stored; the original file is not kept (`storage_key = local/...`) |
| Database unreachable | `/health` reports `database: unreachable`, status `degraded` |

`GET /health` returns `{status, version, components: {database, llm, llmProviders}}`.

---

## 6. Security

- **Authentication** (self-hosted, `core/security.py`): passwords hashed with bcrypt. JWT (HS256) access tokens last 15 minutes and are kept **in memory** in the browser (never in localStorage). Refresh tokens last 7 days in an **HTTP-only cookie** (`verdictiq_rt`); `/api/auth/refresh` issues new access tokens and the Axios interceptor retries after a 401. In production the cookie is `Secure` and `SameSite=None`.
- **SSE authentication:** `EventSource` cannot send headers, so the stream takes the access token as a `token` query parameter and checks that the session belongs to that user.
- **CORS:** only the origins in `CORS_ORIGINS`, with credentials.
- **Rate limiting:** SlowAPI with in-memory storage, 60 requests/minute per client IP on all routes. The client IP is the first `X-Forwarded-For` entry, which the Pages Function sets from Cloudflare's `cf-connecting-ip`; without it, all users would share the proxy's IP. This is an abuse guard, not an authentication control. `rate_limit_auth` and `rate_limit_research` exist in settings but are not attached to routes yet.
- **Headers:** `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, a restrictive CSP, and HSTS in production.
- **Uploads:** PDF only, 20 MB maximum, text extracted with PyMuPDF.
- **Secrets** live in `backend/.env` locally (git-ignored) and in the Render dashboard (`sync: false` in `render.yaml`). `JWT_SECRET_KEY` is generated by Render.
- `ALLOWED_HOSTS` is read into settings, but no trusted-host middleware uses it.

---

## 7. What v3 removed

Celery and Redis, the Google Gemini provider, the IndiaCode and eCourts statute APIs, Clerk authentication, the "landmark precedent injector" and every template answer that looked like AI output. The old Render worker blueprint and other unused files are archived in [`bin/`](../bin/README.md).
