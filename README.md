# VerdictIQ — AI-Powered Legal Precedent Retrieval & Jurisprudential Analysis System

[![Project Status](https://img.shields.io/badge/status-active-success.svg)]()
[![License](https://img.shields.io/badge/license-academic-blue.svg)]()
[![Python](https://img.shields.io/badge/python-3.12%2B-blue.svg)]()
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688.svg)]()
[![React](https://img.shields.io/badge/React-19.0-61DAFB.svg)]()
[![Astro](https://img.shields.io/badge/Astro-7.0-FF5D01.svg)]()

> **Academic Engineering Capstone Project**  
> **Team Lead & AI Systems Engineer**: **Partha Shankar**  
> **Primary Repository**: [https://github.com/Partha-Shankar/VerdictIQ.git](https://github.com/Partha-Shankar/VerdictIQ.git)

---

## 1. Project Overview

**VerdictIQ** is an advanced AI and Retrieval-Augmented Generation (RAG) platform tailored for Indian Jurisprudence, statutory mapping, and precedent similarity analysis. Designed as a college major engineering capstone system, VerdictIQ processes raw factual narratives and extracts:
- Core legal propositions & issues of law
- Applicable statutory sections across Indian enactments (IPC/BNS, CrPC/BNSS, CPC, NI Act, etc.)
- Highly relevant Supreme Court and High Court precedents
- *Ratio decidendi* and *obiter dicta* differentiation
- Jurisprudential citation analysis and similarity scoring

---

## 2. System Architecture

```mermaid
graph TD
    User([Advocate / Legal Researcher]) -->|Access Portal & Methodology| Portal[Cloudflare Pages: verdictiq.pages.dev]
    User -->|Interactive Query Console| WebApp[Cloudflare Pages: verdictiq-app.pages.dev]
    WebApp -->|REST / SSE API| Backend[Render Web Service: verdictiq-backend]
    
    subgraph Backend Infrastructure
        Backend -->|Task Queue| Redis[Redis Broker]
        Worker[Celery Background Worker] -->|Poll| Redis
        Worker -->|Inference Engine| Groq[Groq Llama 3.3 70B]
        Worker -->|Case Law Index| Kanoon[Indian Kanoon REST API]
        Worker -->|Artifact Storage| R2[Cloudflare R2 Bucket]
        Backend -->|Database Engine| DB[(PostgreSQL / SQLite fallback)]
    end
```

---

## 3. Technology Stack

- **Research Portal & Documentation (`/`)**: [Astro 7](https://astro.build/) static site with Tailwind CSS v4.
- **Web Application Console (`app/`)**: [React 19](https://react.dev/), [Vite 6](https://vitejs.dev/), TypeScript, Tailwind CSS, Lucide Icons.
- **Backend API Gateway (`backend/`)**: [FastAPI](https://fastapi.tiangolo.com/), [SQLAlchemy 2.0 Asyncio](https://www.sqlalchemy.org/), [Pydantic v2](https://docs.pydantic.dev/), [SlowAPI](https://github.com/laurents/slowapi).
- **Inference & Search**: [Groq Cloud](https://groq.com/) (Llama-3.3-70b-versatile), Indian Kanoon API.

---

## 4. Local Development Quickstart

### Prerequisites
- Node.js `>= 22.12.0`
- Python `>= 3.12`
- PowerShell on Windows / Bash on Linux

### 1. Backend REST API
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8002
```
*Note: Served on port `8002` locally to avoid port `8000` Docker collisions. Interactive Swagger UI is accessible at [http://127.0.0.1:8002/api/docs](http://127.0.0.1:8002/api/docs).*

### 2. Web Application Interface
```powershell
cd app
npm run dev
```
*Accessible at [http://localhost:5173/](http://localhost:5173/). Automatically proxies `/api` calls to port `8002`.*

### 3. Research Portal & Documentation
```powershell
npm run preview -- --port 4321
# or
npm run dev
```
*Accessible at [http://localhost:4321/](http://localhost:4321/).*

---

## 5. Deployment Mapping

- **Live Render Web Service**: [`https://verdictiq-backend-s5xo.onrender.com`](https://verdictiq-backend-s5xo.onrender.com) (Service: `srv-dat3dj942hec73fb8ub0`)
- **Cloudflare Portal Target**: `https://verdictiq.pages.dev`
- **Cloudflare Web App Target**: `https://verdictiq-app.pages.dev`
- **Deployment Details**: Full instructions in [`PRODUCTION_DEPLOYMENT.md`](file:///c:/Users/ParthaShankar/Projects/LawAssist-clone/PRODUCTION_DEPLOYMENT.md).

---

## 6. Project Documentation & Governance

- [`AGENTS.md`](file:///c:/Users/ParthaShankar/Projects/LawAssist-clone/AGENTS.md): Mandatory agent governance, leadership guidelines, and change logging rules.
- [`docs/`](file:///c:/Users/ParthaShankar/Projects/LawAssist-clone/docs/): Complete architectural specifications, database schemas, and AI pipeline documentation.
- [`docs/changes/`](file:///c:/Users/ParthaShankar/Projects/LawAssist-clone/docs/changes/): Granular chronological logs of all code changes and engineering decisions.
- [`docs/decisions/`](file:///c:/Users/ParthaShankar/Projects/LawAssist-clone/docs/decisions/): Architectural Decision Records (ADRs).
