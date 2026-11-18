# VerdictIQ — Development, Testing and Deployment

How to run VerdictIQ locally, test it, and deploy it. Matches `v3/core` on 2026-11-19. The step-by-step production checklist is in [`PRODUCTION_DEPLOYMENT.md`](../PRODUCTION_DEPLOYMENT.md).

---

## 1. Repository layout

| Path | What it is |
|---|---|
| `backend/` | FastAPI API, Alembic migrations, statute seed data and seeder, tests |
| `app/` | React 19 + Vite web app; `app/functions/` holds the Cloudflare Pages Function that proxies `/api` |
| `src/`, `public/`, `astro.config.mjs` (repo root) | Astro portal |
| `indexer/` | Offline Supreme Court indexer (writes to Qdrant) |
| `render.yaml` | Render blueprint for the backend (single web service) |
| `.github/workflows/ci.yml` | CI |
| `docs/` | Documentation, ADRs (`docs/decisions/`), change logs (`docs/changes/`) |
| `bin/` | Archived, unused files (see `bin/README.md`) |

---

## 2. Local development (Windows, PowerShell)

PowerShell script execution is restricted on the development machine, so use `node …` or `npm.cmd`, not `npm`.

### 2.1 Backend (port 8002; 8000 is used by a local Docker container)

```powershell
cd backend
py -3.12 -m venv .venv                          # Render and CI use Python 3.12; newer 3.x also works locally
.\.venv\Scripts\python.exe -m pip install -r requirements.txt pytest pytest-asyncio pytest-cov
copy .env.example .env                          # then fill in keys (never commit .env)
.\.venv\Scripts\python.exe scripts\seed_statutes.py      # statute DB into local SQLite (idempotent)
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8002
```

- With no `DATABASE_URL`, the backend uses `backend/verdictiq.db` (SQLite) and creates tables at startup.
- OpenAPI docs: `http://127.0.0.1:8002/api/docs` (development only). Health: `http://127.0.0.1:8002/health`.
- **No LLM key?** Install Ollama, pull `qwen3.5:9b` or `qwen2.5:3b`, and set `LLM_PROVIDERS=groq,ollama`. It is slow (about a minute per answer on a CPU), so it is opt-in and never used in production.
- **No Qdrant credentials?** Research and the agent fall back to Indian Kanoon; adverse precedents and the citation network report that the index is unavailable.

### 2.2 Web app (port 5173)

```powershell
cd app
npm.cmd install
npm.cmd run dev          # proxies /api → http://127.0.0.1:8002 (override with VITE_BACKEND_URL)
npm.cmd run typecheck
npm.cmd run build
```

### 2.3 Portal (port 4321)

```powershell
npm.cmd install
node ./node_modules/astro/bin/astro.mjs dev --background   # also: status | logs | stop
npm.cmd run build                                          # output: dist/
```

### 2.4 Offline indexer (optional)

```powershell
uv venv indexer/.venv --python 3.10
uv pip install --python indexer/.venv/Scripts/python.exe -e "indexer[dev]"
cd indexer
.\.venv\Scripts\python.exe -m verdictiq_indexer run --years 2020-2021 --limit 200 --qdrant local   # or --qdrant cloud
.\.venv\Scripts\python.exe -m pytest -v
```

`--qdrant cloud` reads `QDRANT_URL` and `QDRANT_API_KEY` from `indexer/.env`. Other options: `--max-chunks-per-case` (default 3), `--batch-size`, `--recreate`.

### 2.5 Accounts

Register through `/register`. The local development SQLite file also contains two test accounts listed in `AGENTS.md`; no script creates them and they do not exist in production.

---

## 3. Tests and CI

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q        # about 115 tests, ~30 s, no network
```

The tests use a fake LLM (`tests/fakes.py`), a fake Indian Kanoon client and a stubbed case index. They cover the research pipeline end to end, the 503 path, scoring, citation matching, the agent loop and its verification pass, statutes and the transition engine, the verifier and insights endpoints, drafts, auth, and the Constitution seed data.

GitHub Actions (`.github/workflows/ci.yml`) runs on pushes to `main` and `v3/**`, and on pull requests:

| Job | Steps |
|---|---|
| Backend tests + migrations | Python 3.12, `pip install -r requirements.txt`, `pytest -q` with `LLM_PROVIDERS=none`, then `alembic upgrade head` and `alembic check` on a fresh SQLite file |
| Web app | Node from `.node-version` (22.12.0), `npm ci`, `npm run typecheck`, `npm run build` in `app/` |
| Portal | `npm ci`, `npm run build` at the repo root |

---

## 4. Deployment

```mermaid
flowchart LR
    GH["GitHub repo"] -->|"Pages build: root /"| P["Cloudflare Pages: verdictiq<br/>(Astro portal)"]
    GH -->|"Pages build: root app/"| A["Cloudflare Pages: verdictiq-app<br/>(React app + Pages Function)"]
    LA["lawassist remote<br/>branch verdictiq"] -->|auto-deploy| R["Render web service<br/>verdictiq-backend (Singapore)"]
    A -->|"/api/* via BACKEND_URL"| R
    R --> N[("Neon Postgres<br/>verdictiq, ap-southeast-1")]
    R --> Q[("Qdrant Cloud<br/>sc_judgments_v1")]
    I["indexer (offline)"] --> Q
```

| Target | Config |
|---|---|
| **Backend: Render free web service** `verdictiq-backend` (`render.yaml`) | `rootDir: backend`, region Singapore, Python 3.12.7. **Build:** `pip install -r requirements.txt`, then pre-download the fastembed models (`BAAI/bge-small-en-v1.5`, `Qdrant/bm25`) into `.fastembed_cache`. **Start:** `python -m alembic upgrade head && python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT`. Health check `/health`. 512 MB RAM: the embedding batch of 4 keeps the process around 400 MB; set `CASE_INDEX_DENSE=false` for BM25-only search if it runs out of memory |
| **Database: Neon** | Project `verdictiq`, `aws-ap-southeast-1`. Migrations 0001–0003 applied; statutes seeded with `scripts/seed_statutes.py` (see [DATABASE.md §6](DATABASE.md#6-statute-seed-data)) |
| **Case index: Qdrant Cloud** | Collection `sc_judgments_v1`, built by `indexer/` (`--qdrant cloud`). The backend only reads it |
| **Web app: Cloudflare Pages** `verdictiq-app` | Root `app`, build `npm run build`, output `dist`. Set `BACKEND_URL` (the Render URL) for the Pages Function and leave `VITE_API_BASE_URL` unset, so the app calls its own `/api` and the refresh cookie stays first-party |
| **Portal: Cloudflare Pages** `verdictiq` | Root `/`, framework Astro, build `npm run build`, output `dist` |

Render auto-deploys the backend from the `verdictiq` branch of the `lawassist` remote (`github.com/Partha-Shankar/LawAssist`). Per `AGENTS.md`, agents never push to that remote; the team lead deploys.

---

## 5. Environment variables

Backend settings are in `backend/app/core/config.py` (read from the environment or `backend/.env`). Values marked *secret* are set in the Render dashboard (`sync: false`) and never committed.

| Variable | Default | Purpose |
|---|---|---|
| `APP_ENV` | `development` | `production` enables secure cookies, HSTS, hides `/api/docs`, disables Ollama |
| `DATABASE_URL` *(secret)* | SQLite `./verdictiq.db` | `postgresql+asyncpg://…` for Neon (a `?sslmode=require` suffix is tolerated) |
| `DATABASE_URL_SYNC` | derived | Optional explicit sync URL for Alembic |
| `JWT_SECRET_KEY` *(secret)* | dev placeholder | ≥ 32 chars; Render generates it |
| `CORS_ORIGINS` | localhost:5173 / 4321 | Comma-separated allowed origins |
| `LLM_PROVIDERS` | `groq,openrouter,cerebras,openai` | Failover order (Render: `groq,openrouter,cerebras`; add `ollama` locally if wanted) |
| `GROQ_API_KEY`, `GROQ_MODELS` | –, `openai/gpt-oss-120b,qwen/qwen3.8-27b,openai/gpt-oss-20b` | Primary LLM |
| `OPENROUTER_API_KEY`, `OPENROUTER_MODELS` | –, `openrouter/free` | Second provider |
| `CEREBRAS_API_KEY`, `CEREBRAS_MODELS` | –, empty | Used only when models are set |
| `OPENAI_API_KEY`, `OPENAI_MODELS` | –, `gpt-4o-mini` | Optional |
| `OLLAMA_BASE_URL`, `OLLAMA_MODELS` | `http://localhost:11434/v1`, `qwen3.5:9b,qwen2.5:3b` | Local only |
| `LLM_TIMEOUT_SECONDS` | 90 | Per request |
| `QDRANT_URL`, `QDRANT_API_KEY` *(secret)* | empty | Case index; empty = Kanoon-only |
| `CASE_INDEX_COLLECTION` | `sc_judgments_v1` | |
| `CASE_INDEX_DENSE` | `true` | `false` = BM25-only (saves memory) |
| `FASTEMBED_CACHE_DIR` | `.fastembed_cache` | Where the ONNX models live (pre-filled at build) |
| `INDIAN_KANOON_API_KEY` *(secret)* | placeholder | Supplementary search |
| `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY` *(secret)*, `R2_BUCKET_NAME` | empty / `lawassist` (Render: `verdictiq`) | PDF storage; optional |
| `ALLOWED_HOSTS` | localhost | Read into settings; not used by any middleware |
| `PYTHON_VERSION` | – | Render: `3.12.7` |

Frontend and Pages variables:

| Variable | Where | Purpose |
|---|---|---|
| `BACKEND_URL` | Cloudflare Pages (app), used by `app/functions/api/[[path]].js` | Render backend URL the `/api` proxy forwards to |
| `VITE_API_BASE_URL` | build time | Leave unset (defaults to `/api`). Setting it to the Render URL bypasses the proxy and makes the refresh cookie third-party |
| `VITE_BACKEND_URL` | local dev | Target of the Vite `/api` proxy (default `http://127.0.0.1:8002`) |

Indexer variables (`indexer/.env`): `QDRANT_URL`, `QDRANT_API_KEY`, optional `INDEX_DENSE_MODEL` and `DATASET_VERSION`.

---

## 6. Operations notes

- **Cold starts:** Render free instances sleep after inactivity, Neon suspends, and Qdrant free clusters pause when idle. The first request can take tens of seconds. Research running during a restart is marked `error` at startup.
- **Rate limits:** Groq's free tier returns 429 during bursts. The provider waits for `Retry-After` (at most 12 s), retries once, then fails over to the next provider. Keep a second provider (OpenRouter) configured.
- **Secrets:** keys live in `backend/.env`, `indexer/.env`, or the Render and Cloudflare dashboards. The drop files `grokkey`, `qdrantkey`, `neonapikey` and `deploy.env.local` are git-ignored. Never print keys in logs or docs.
- **Re-seeding statutes** is safe at any time; the seeder updates rows in place and reports the counts now in the database.
