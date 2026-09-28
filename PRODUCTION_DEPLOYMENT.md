# 🚀 VerdictIQ — Production Deployment Architecture & Infrastructure Guide

## 1. System Overview & Deployment Mapping

VerdictIQ is an academic engineering capstone system designed for legal precedent retrieval, ratio decidendi extraction, and jurisprudential analysis under Indian law.

```mermaid
graph TD
    Client[User / Browser] -->|1. Research & Portal Site| CF_Portal[Cloudflare Pages: verdictiq.pages.dev]
    Client -->|2. Web App Interface| CF_App[Cloudflare Pages: verdictiq-app.pages.dev]
    CF_App -->|3. REST / SSE API| Render_API[FastAPI Backend: verdictiq-backend on Render]
    
    subgraph Render PaaS Backend
        Render_API -->|Tasks| Redis[Redis Broker]
        Worker[Celery Background Worker] -->|Poll| Redis
        Worker -->|LLM Inference| Groq[Groq AI Llama 3.3]
        Worker -->|Precedent Search| Kanoon[Indian Kanoon REST API]
        Worker -->|Artifacts & PDFs| R2[Cloudflare R2 Storage]
        Render_API -->|Session Persistence| DB[(PostgreSQL / SQLite fallback)]
    end
```

---

## 2. Infrastructure Inventory

| Component | Technology | Target Host | Live URL / Config | Status |
| :--- | :--- | :--- | :--- | :--- |
| **Research & Docs Portal** | Astro 7 (Static) | **Cloudflare Pages** | `https://verdictiq.pages.dev` | Ready to build (`npm run build`, output: `dist/`) |
| **Web Application** | React 19 / Vite | **Cloudflare Pages** | `https://verdictiq-app.pages.dev` | Ready to build (`npm run build`, root: `app`, output: `dist/`) |
| **Backend API Gateway** | FastAPI / Uvicorn | **Render (Free Tier)** | `https://verdictiq-backend-s5xo.onrender.com` | **Live** (`srv-dat3dj942hec73fb8ub0`) |
| **Legacy / Original Backend** | FastAPI | **Render** | `https://lawassist-backend-5vfj.onrender.com` | **Preserved Untouched** (`srv-d9qniuvavr4c73fv4jl0`) |
| **Source Repositories** | Git / GitHub | **GitHub** | `https://github.com/Partha-Shankar/VerdictIQ.git` | Primary repo (`main` branch) |
| **Deployment Bridge** | Git / GitHub | **GitHub** | `https://github.com/Partha-Shankar/LawAssist.git` | Bridge repo (`verdictiq` branch) |

---

## 3. Cloudflare Pages Deployment Guide

### A. Academic Portal & Methodology Site (`/`)
1. Log in to Cloudflare Dashboard → **Compute (Workers & Pages)** → **Create application** → **Pages** → **Connect to Git**.
2. Select repository: `Partha-Shankar/VerdictIQ`.
3. Configure settings:
   - **Project Name**: `verdictiq`
   - **Framework Preset**: `Astro`
   - **Build Command**: `npm run build`
   - **Build Output Directory**: `dist`
   - **Root Directory**: `/`
4. Click **Save and Deploy**. Target URL: `https://verdictiq.pages.dev`.

### B. Web Application Interface (`app/`)
1. In Cloudflare Pages, click **Create application** → **Pages** → **Connect to Git**.
2. Select repository: `Partha-Shankar/VerdictIQ`.
3. Configure settings:
   - **Project Name**: `verdictiq-app`
   - **Framework Preset**: `Vite`
   - **Build Command**: `npm run build`
   - **Build Output Directory**: `dist`
   - **Root Directory**: `app`
   - **Environment Variables**:
     - `VITE_API_BASE_URL`: `https://verdictiq-backend-s5xo.onrender.com/api`
4. Click **Save and Deploy**. Target URL: `https://verdictiq-app.pages.dev`.

---

## 4. Render Cloud Backend Deployment (`backend/`)

The live Render service is actively running on the Free tier:
- **Service ID**: `srv-dat3dj942hec73fb8ub0`
- **Dashboard**: [Render Dashboard](https://dashboard.render.com/web/srv-dat3dj942hec73fb8ub0)
- **Live URL**: `https://verdictiq-backend-s5xo.onrender.com`
- **Root Directory**: `backend`
- **Build Command**: `pip install -r requirements.txt`
- **Start Command**: `python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Auto-Deploy**: Enabled on branch `verdictiq` of `https://github.com/Partha-Shankar/LawAssist.git`.

### Key Environment Variables Configured:
- `APP_ENV`: `production`
- `DATABASE_URL`: Optional (falls back automatically to async SQLite via `aiosqlite`)
- `GROQ_API_KEY`: Groq inference API key
- `INDIAN_KANOON_API_KEY`: Legal search query API key
- `ALLOWED_HOSTS`: `verdictiq-backend-s5xo.onrender.com,localhost,127.0.0.1`
- `CORS_ORIGINS`: `https://verdictiq.pages.dev,https://verdictiq-app.pages.dev,http://localhost:5173,http://localhost:4321`

---

## 5. Local Development Ports

When developing locally on Windows PowerShell:
- **Portal**: `http://localhost:4321/` (`npm run preview -- --port 4321` or `npm run dev`)
- **Web App**: `http://localhost:5173/` (`cd app && npm run dev`)
- **Backend API**: `http://127.0.0.1:8002/` (`cd backend && .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8002`)
  *(Port 8002 used to avoid collision with Docker container on 8000).*
