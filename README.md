# VerdictIQ — AI-Assisted Legal Precedent Retrieval and Analysis for Indian Law

[![Python](https://img.shields.io/badge/python-3.12-blue.svg)]()
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688.svg)]()
[![React](https://img.shields.io/badge/React-19-61DAFB.svg)]()
[![Astro](https://img.shields.io/badge/Astro-7-FF5D01.svg)]()
[![License](https://img.shields.io/badge/license-academic-blue.svg)]()

> **College major project (academic capstone)**. It is not a commercial product or legal advice.
> **Team:** Partha Shankar (Team Lead, AI/ML systems) · Nityapriya (Frontend & UI) · Nirmith (Database & data systems) · Anjum (API integration, security & QA)
> **Repository:** [github.com/Partha-Shankar/VerdictIQ](https://github.com/Partha-Shankar/VerdictIQ)

---

## 1. What VerdictIQ does

A user describes a matter in plain language, or uploads a petition PDF. VerdictIQ then:

- **Extracts the legal issues** and provisions with an LLM, using only what the facts say.
- **Retrieves similar Supreme Court precedents** from its **own case index**: Supreme Court judgments from AWS Open Data, segmented into FACTS / ISSUES / RATIO / RULING passages and searched with hybrid dense + BM25 retrieval in Qdrant. Indian Kanoon is a supplementary source.
- **Measures similarity on five explained dimensions:** factual 25%, statutory 25%, ratio 20%, procedural 15%, relief 15%. Each score has a stated method; "n/a" means the dimension could not be measured, never a guess.
- **Answers questions with JurisConsult**, a tool-using agent (case search, judgment reader, statute lookup, IPC↔BNS mapping). A verification pass flags any case name that its tools did not retrieve.
- **Checks citations** in any text or PDF (Citation Verifier), drafts written submissions and pleadings without inventing facts, and shows citation networks, adverse precedents and side-by-side comparisons.
- **Handles the 1 July 2024 changeover** to BNS / BNSS / BSA: a statute DB (complete Constitution, IPC/BNS, CrPC/BNSS, IEA/BSA, CPC, NI Act), NCRB-sourced section mappings and a deterministic transition engine.

**Golden rule:** VerdictIQ never fabricates legal content. When no AI model is reachable, the API returns HTTP 503 `AI_UNAVAILABLE` instead of a template answer.

---

## 2. Architecture

```mermaid
flowchart LR
    U([User]) --> Portal["Astro portal<br/>Cloudflare Pages"]
    U --> App["React 19 app<br/>Cloudflare Pages"]
    App -->|"/api via Pages Function"| API["FastAPI backend<br/>Render free · Python 3.12"]
    API --> DB[("Neon Postgres<br/>(SQLite locally)")]
    API --> Q[("Qdrant Cloud<br/>sc_judgments_v1")]
    API --> LLM["LLM chain<br/>Groq → OpenRouter → Cerebras"]
    API --> IK["Indian Kanoon API<br/>(supplement)"]
    API --> R2[("Cloudflare R2")]
    IDX["indexer/ (offline)<br/>AWS Open Data SC judgments"] -.-> Q
```

The research pipeline runs as an in-process asyncio task, and its progress is stored in the database; the SSE stream polls that row. There is no Celery, Redis, Gemini, IndiaCode or Clerk. Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

| Layer | Technology |
|---|---|
| Portal (`/`) | Astro 7, Tailwind CSS 4 |
| Web app (`app/`) | React 19, TypeScript, Vite 6, TanStack Query 5, React Router 7, Tailwind CSS 4 |
| API (`backend/`) | FastAPI, Pydantic 2, SQLAlchemy 2.0 async, Alembic, SlowAPI, sse-starlette |
| LLM | One OpenAI-compatible client with tool calling; failover Groq (`openai/gpt-oss-120b`, `qwen/qwen3.8-27b`, `openai/gpt-oss-20b`) → OpenRouter → Cerebras; Ollama opt-in for local development |
| Case index | Qdrant Cloud, `BAAI/bge-small-en-v1.5` (384-d, fastembed ONNX) + BM25, Reciprocal Rank Fusion |
| Database | Neon Postgres (prod, Singapore), SQLite (local/tests) |
| Offline indexer (`indexer/`) | PyMuPDF, heuristic rhetorical-role segmenter, regex provision extraction, fastembed, qdrant-client |

---

## 3. Run it locally (Windows / PowerShell)

Prerequisites: Python 3.12, Node.js ≥ 22.12.

```powershell
# Backend (port 8002)
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt pytest pytest-asyncio pytest-cov
copy .env.example .env                                   # add GROQ_API_KEY etc.; never commit .env
.\.venv\Scripts\python.exe scripts\seed_statutes.py      # statute DB into local SQLite
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8002
.\.venv\Scripts\python.exe -m pytest -q                  # ~115 tests, no network

# Web app (http://localhost:5173, proxies /api to :8002)
cd app
npm.cmd install
npm.cmd run dev

# Portal (http://localhost:4321)
npm.cmd install
node ./node_modules/astro/bin/astro.mjs dev --background
```

Without Qdrant credentials, research uses Indian Kanoon only. Without any LLM key, AI features return 503 (or set `LLM_PROVIDERS=groq,ollama` and run Ollama locally). Full guide: [docs/DEVELOPMENT_AND_DEPLOYMENT.md](docs/DEVELOPMENT_AND_DEPLOYMENT.md).

---

## 4. Deployment

| Component | Target |
|---|---|
| Backend | Render free web service `verdictiq-backend` (`render.yaml`, Singapore): `https://verdictiq-backend-s5xo.onrender.com` |
| Database | Neon project `verdictiq` (aws-ap-southeast-1) |
| Case index | Qdrant Cloud collection `sc_judgments_v1` |
| Web app | Cloudflare Pages `verdictiq-app` (`https://verdictiq-app.pages.dev`), `/api` proxied to Render |
| Portal | Cloudflare Pages `verdictiq` (`https://verdictiq.pages.dev`) |

Step-by-step guide: [PRODUCTION_DEPLOYMENT.md](PRODUCTION_DEPLOYMENT.md). CI (GitHub Actions) runs the backend tests, `alembic upgrade head` + `alembic check`, the app typecheck and build, and the portal build.

---

## 5. Documentation

- [docs/README.md](docs/README.md): documentation index
- [docs/PLATFORM_FEATURES.md](docs/PLATFORM_FEATURES.md) · [docs/AI_AND_PIPELINE.md](docs/AI_AND_PIPELINE.md) · [docs/DATABASE.md](docs/DATABASE.md) · [docs/EVALUATION.md](docs/EVALUATION.md)
- [docs/decisions/](docs/decisions/): architecture decision records (ADR-008 v3 stack, ADR-009 case index, agent and verification)
- [docs/changes/](docs/changes/): dated change logs
- [AGENTS.md](AGENTS.md): rules for AI coding agents working on this repository
- [backend/data/statutes/SOURCES.md](backend/data/statutes/SOURCES.md): where every statute text and mapping comes from

**Data credits:** Supreme Court judgments from the AWS Open Data registry (Dattam Labs, CC-BY-4.0). The Constitution and BNS / BNSS / BSA texts are parsed from official Government of India PDFs. IPC, CrPC, IEA, CPC and NI Act come from civictech-India's JSON encodings. Section mappings come from NCRB Sankalan tables. See SOURCES.md for details and caveats.
