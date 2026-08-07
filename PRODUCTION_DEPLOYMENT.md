# 🚀 LawAssist.ai — Production Deployment Architecture & Recommendations

## 1. Cloudflare Feasibility Analysis

| Component | Target Environment | Feasible on Cloudflare? | Recommendation |
| :--- | :--- | :---: | :--- |
| **Astro Marketing Site** (`D:\LawAssist\`) | **Cloudflare Pages** | **YES (100%)** | 🌟 **Best Choice**: Deploy to Cloudflare Pages (Free, static/SSR, global edge CDN). |
| **React Web Application** (`D:\LawAssist\app\`) | **Cloudflare Pages** | **YES (100%)** | 🌟 **Best Choice**: Deploy SPA build (`dist/`) to Cloudflare Pages. |
| **FastAPI Backend Gateway** (`D:\LawAssist\backend\`) | **Cloudflare Workers** | **NO / Not Recommended** | Workers use JS/Wasm runtime (Pyodide). Python C-extensions (PyMuPDF), raw sockets (AsyncPG), and long tasks fail on Workers. |
| **Celery Background Worker** (`app.workers`) | **Cloudflare Workers** | **NO** | Celery requires a persistent daemon process listening to Redis queues. |

---

## 2. Recommended Production Cloud Topology

```mermaid
graph TD
    Client[Advocate Browser / Mobile] -->|1. Visit Marketing Site| CF_Marketing[Cloudflare Pages: lawassist.ai]
    Client -->|2. App Interface| CF_React[Cloudflare Pages: app.lawassist.ai]
    CF_React -->|3. HTTPS API Requests| API_Gateway[FastAPI Backend: api.lawassist.ai on Render / Railway]
    
    subgraph Cloud PaaS Backend (Render / Railway / AWS App Runner)
        API_Gateway -->|4. Push Research Task| Redis[Upstash Redis Broker]
        Worker[Celery Background Worker] -->|5. Poll & Execute 6-Stage Pipeline| Redis
        Worker -->|6. LLM Invocations| Groq[Groq Cloud AI]
        Worker -->|7. Legal Search| Kanoon[Indian Kanoon REST API]
        Worker -->|8. Store PDF Files| R2[Cloudflare R2 Storage]
        Worker -->|9. Save Results| Neon[Neon PostgreSQL DB]
        API_Gateway -->|10. Query Sessions| Neon
    end
```

---

## 3. Best Deployment Strategy & Platforms

### Option A: Cloudflare Pages + Render (Recommended & Fastest Setup)

- **Frontends (Astro & React)**: **Cloudflare Pages** (Free Tier)
  - Connect your GitHub repo `Partha-Shankar/LawAssist`.
  - Automatic SSL, global edge caching, zero maintenance.
- **Backend & Worker**: **Render.com** or **Railway.app**
  - Deploy 2 services from your `backend/` folder:
    1. **Web Service (FastAPI)**: `$ uvicorn app.main:app --host 0.0.0.0 --port 8000`
    2. **Background Worker (Celery)**: `$ celery -A app.workers.celery_app worker --loglevel=info --pool=solo`

### Option B: Cloudflare Pages + AWS App Runner / ECS Fargate (Enterprise Scale)

- Use Cloudflare Pages for frontends, and **AWS App Runner** / **AWS ECS Fargate** to run Docker containers for FastAPI and Celery.

---

## 4. Step-by-Step Production Deployment Guide

### Step 1: Deploy Astro Marketing Site on Cloudflare Pages
1. Go to **Cloudflare Dashboard** → **Workers & Pages** → **Create Application** → **Pages** → **Connect to Git**.
2. Select repository `LawAssist`.
3. Configure build settings:
   - **Framework Preset**: `Astro`
   - **Build Command**: `npm run build`
   - **Build Output Directory**: `dist`
   - **Root Directory**: `/`
4. Click **Save and Deploy**. (Custom Domain: `lawassist.ai`).

### Step 2: Deploy React Web App on Cloudflare Pages
1. In Cloudflare Pages, click **Create Application** → **Pages** → **Connect to Git**.
2. Configure build settings:
   - **Framework Preset**: `Vite`
   - **Build Command**: `npm run build`
   - **Build Output Directory**: `dist`
   - **Root Directory**: `app`
   - **Environment Variables**:
     - `VITE_API_BASE_URL`: `https://api.lawassist.ai/api/v1`
3. Click **Save and Deploy**. (Custom Domain: `app.lawassist.ai`).

### Step 3: Deploy FastAPI Backend & Celery Worker on Render
1. Create a `render.yaml` or create 2 services manually on [Render.com](https://render.com):

#### **Service 1: Web Service (FastAPI)**
- **Name**: `lawassist-backend`
- **Root Directory**: `backend`
- **Environment**: `Python 3.12`
- **Build Command**: `pip install -r requirements.txt`
- **Start Command**: `python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Environment Variables**: Copy all variables from `backend/.env` (`DATABASE_URL`, `REDIS_URL`, `GROQ_API_KEY`, `INDIAN_KANOON_API_KEY`, `S3_ENDPOINT_URL`, etc.).

#### **Service 2: Background Worker (Celery)**
- **Name**: `lawassist-celery-worker`
- **Root Directory**: `backend`
- **Environment**: `Python 3.12`
- **Build Command**: `pip install -r requirements.txt`
- **Start Command**: `python -m celery -A app.workers.celery_app worker --loglevel=info`
- **Environment Variables**: Same `.env` variables as Web Service.

---

## 5. Ready-to-Use Dockerfile for Backend (`backend/Dockerfile`)

```dockerfile
FROM python:3.12-slim

WORKDIR /app

# Install system dependencies for PyMuPDF and SSL
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

---

## 6. Summary Comparison

| Platform Pair | Frontend Cost | Backend Cost | Maintenance Effort | Scalability |
| :--- | :---: | :---: | :---: | :---: |
| **Cloudflare Pages + Render** *(Recommended)* | **$0 / mo** | **~$7 - $14 / mo** | ⭐ Low (Git auto-deploy) | 🚀 High |
| **Cloudflare Pages + Railway** | **$0 / mo** | **~$5 - $10 / mo** | ⭐ Low | 🚀 High |
| **Cloudflare Pages + AWS ECS** | **$0 / mo** | **~$25+ / mo** | 🔧 Medium-High | 🏢 Enterprise |
