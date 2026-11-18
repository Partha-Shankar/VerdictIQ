# VerdictIQ — Development, Operations & Deployment Specification

## 1. Local Development Reference

To launch all components of VerdictIQ on a local workstation:

```powershell
# ── 1. FastAPI Python Backend (Port 8002) ─────────────────── #
cd c:\Users\ParthaShankar\Projects\LawAssist-clone\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8002
# (Note: Port 8002 is used to avoid local collision with Docker container on port 8000).

# ── 2. React 19 Web Application (Port 5173) ───────────────── #
cd c:\Users\ParthaShankar\Projects\LawAssist-clone\app
npm.cmd run dev
# (Vite dev server runs at http://localhost:5173, proxying /api to http://127.0.0.1:8002)

# ── 3. Astro Research Portal (Port 4321) ──────────────────── #
cd c:\Users\ParthaShankar\Projects\LawAssist-clone
node ./node_modules/astro/bin/astro.mjs dev --background
# Manage Astro server:
#   node ./node_modules/astro/bin/astro.mjs dev status
#   node ./node_modules/astro/bin/astro.mjs dev logs
#   node ./node_modules/astro/bin/astro.mjs dev stop

# ── 4. Running Backend Tests (40 Tests) ───────────────────── #
cd c:\Users\ParthaShankar\Projects\LawAssist-clone\backend
.\.venv\Scripts\python.exe -m pytest -v
```

---

## 2. Seeded Local Test Accounts

Two pre-configured advocate accounts are seeded into the local SQLite database (`verdictiq.db`):

| Role | Email Address | Password | Organization | Practice Area | Plan |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Primary Account** | `advocate@verdictiq.com` | `Password123!` | VerdictIQ Chambers | Litigation | Full Suite (`FREE`) |
| **Secondary Account** | `demo@verdictiq.com` | `Password123!` | Apex Legal Chambers | Corporate | Full Suite (`FREE`) |

*(On the login screen at `http://localhost:5173/login`, a "Demo Credentials" helper box with an "Autofill Demo" button is provided for instant testing).*

---

## 3. Render Backend Deployment

The backend web service and asynchronous Celery worker deploy on **Render** using the root `render.yaml` Blueprint specification.

### Services Defined:
1. **`verdictiq-backend`** (Web Service):
   - Service ID: `srv-dat3dj942hec73fb8ub0`
   - Production URL: `https://verdictiq-backend-s5xo.onrender.com`
   - Runtime: Python 3.12+
   - Root Directory: `backend`
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT`
2. **`verdictiq-celery-worker`** (Background Worker):
   - Runtime: Python 3.12+
   - Root Directory: `backend`
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `python -m celery -A app.workers.celery_app worker --loglevel=info`

---

## 4. Cloudflare Pages Frontend Deployment

Both the React application and the Astro portal are hosted on **Cloudflare Pages** for global edge distribution:

### Service 1: React Web Application (`app/`)
- **Project Name**: `verdictiq-app`
- **Framework Preset**: `Vite`
- **Root Directory**: `app`
- **Build Command**: `npm run build`
- **Build Output Directory**: `dist`
- **Environment Variables**:
  - `VITE_API_BASE_URL`: `https://verdictiq-backend-s5xo.onrender.com/api` (Production) or `/api` (Local Dev)

### Service 2: Research Portal & Documentation (`/`)
- **Project Name**: `verdictiq-portal`
- **Framework Preset**: `Astro`
- **Root Directory**: `/`
- **Build Command**: `npm run build`
- **Build Output Directory**: `dist`

---

## 5. Environment Variables Matrix

| Variable | Aliases Supported | Description | Target Service |
| :--- | :--- | :--- | :--- |
| `APP_ENV` | — | `development` / `production` | Backend, Worker |
| `DATABASE_URL` | — | Async SQLAlchemy URL (SQLite locally, Neon/PG in prod) | Backend, Worker |
| `GROQ_API_KEY` | — | Groq Cloud AI inference key (`gsk_...`) | Backend, Worker |
| `INDIAN_KANOON_API_KEY`| — | Indian Kanoon REST API key | Backend, Worker |
| `JWT_SECRET_KEY` | `JWT_SECRET` | 32+ character cryptographic secret for signing JWTs | Backend |
| `CORS_ORIGINS` | `CORS_ORIGIN` | Comma-separated allowed origins (or `*`) | Backend |
| `REDIS_URL` | — | Redis URL for caching & Celery broker (optional locally) | Backend, Worker |
| `R2_ACCOUNT_ID` | — | Cloudflare account ID for R2 storage | Backend, Worker |
| `R2_ACCESS_KEY_ID` | — | Cloudflare R2 access key | Backend, Worker |
| `R2_SECRET_ACCESS_KEY`| — | Cloudflare R2 secret key | Backend, Worker |
| `VITE_API_BASE_URL` | — | Frontend API gateway base URL (`/api` locally) | Cloudflare Pages (App) |
| `VITE_BACKEND_URL` | — | Local reverse-proxy backend URL (`http://127.0.0.1:8002`) | Local Dev (Vite) |
