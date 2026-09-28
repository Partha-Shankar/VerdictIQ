# VerdictIQ — Development, Operations & Deployment Specification

## 1. Local Development Reference

```powershell
# 1. Astro Research Portal (Port 4321)
cd c:\Users\ParthaShankar\Projects\LawAssist-clone
node ./node_modules/astro/bin/astro.mjs dev --background
# Check status: node ./node_modules/astro/bin/astro.mjs dev status
# Stop server:  node ./node_modules/astro/bin/astro.mjs dev stop

# 2. React 19 Web App (Port 5173)
cd c:\Users\ParthaShankar\Projects\LawAssist-clone\app
npm.cmd run dev

# 3. FastAPI Python Backend (Port 8002)
cd c:\Users\ParthaShankar\Projects\LawAssist-clone\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8002
# (Note: Port 8002 is used to avoid local collision with Docker container on port 8000).

# 4. Celery Background Worker (Optional for local async testing)
cd c:\Users\ParthaShankar\Projects\LawAssist-clone\backend
.\.venv\Scripts\python.exe -m celery -A app.workers.celery_app worker --loglevel=info --pool=solo
```

---

## 2. Render Backend Deployment

The backend and async worker run on **Render** using the project's root `render.yaml` Blueprint.

### Services Defined:
1. **`verdictiq-backend`** (Web Service):
   - Runtime: Python 3.12+
   - Root Directory: `backend`
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT`
2. **`verdictiq-celery-worker`** (Background Worker):
   - Runtime: Python 3.12+
   - Root Directory: `backend`
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `python -m celery -A app.workers.celery_app worker --loglevel=info`

### Deploying via Render CLI:
Render CLI v2.28.0 is authenticated to workspace `tea-d4294hpr0fns7391s070` (Partha Shankar).
```powershell
# Verify workspace
render workspace set tea-d4294hpr0fns7391s070

# Launch blueprint deployment
render blueprints launch
```

### Deploying via Render Dashboard:
1. Navigate to [dashboard.render.com](https://dashboard.render.com/).
2. Click **New +** &rarr; **Blueprint**.
3. Select repository `VerdictIQ` (`https://github.com/Partha-Shankar/VerdictIQ.git`).
4. Render automatically reads `render.yaml` and provisions both services.
5. Provide the required production environment variables (`DATABASE_URL`, `REDIS_URL`, `GROQ_API_KEY`, `INDIAN_KANOON_API_KEY`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`).

---

## 3. Cloudflare Pages Frontend Deployment

Both the React application and the Astro portal are hosted on **Cloudflare Pages** for global edge performance:

### Service 1: React Web Application (`app/`)
- **Project Name**: `verdictiq-app`
- **Framework Preset**: `Vite`
- **Root Directory**: `app`
- **Build Command**: `npm run build`
- **Build Output Directory**: `dist`
- **Environment Variables**:
  - `VITE_API_BASE_URL`: `https://verdictiq-backend-s5xo.onrender.com/api`

### Service 2: Research Portal & Documentation (`/`)
- **Project Name**: `verdictiq-portal`
- **Framework Preset**: `Astro`
- **Root Directory**: `/`
- **Build Command**: `npm run build`
- **Build Output Directory**: `dist`

---

## 4. Environment Variables Checklist

| Variable | Description | Target Service |
| :--- | :--- | :--- |
| `APP_ENV` | `development` / `production` | Backend, Worker |
| `DATABASE_URL` | PostgreSQL connection string (e.g. Neon or Render PG) | Backend, Worker |
| `REDIS_URL` | Redis URL for caching & Celery broker | Backend, Worker |
| `GROQ_API_KEY` | Groq Cloud AI key for Llama 3.3 legal reasoning | Backend, Worker |
| `INDIAN_KANOON_API_KEY`| API key for statutory & judgment harvesting | Backend, Worker |
| `JWT_SECRET_KEY` | Cryptographic secret for signing JWT access tokens | Backend |
| `R2_ACCOUNT_ID` | Cloudflare account ID for R2 storage | Backend, Worker |
| `R2_ACCESS_KEY_ID` | Cloudflare R2 access key | Backend, Worker |
| `R2_SECRET_ACCESS_KEY`| Cloudflare R2 secret key | Backend, Worker |
| `VITE_API_BASE_URL` | Production Render backend API URL | Cloudflare Pages (App) |
