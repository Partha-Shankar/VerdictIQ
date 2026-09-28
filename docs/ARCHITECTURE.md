# VerdictIQ — System Architecture Specification

## 1. System Overview

**VerdictIQ** utilizes a high-performance hybrid cloud architecture:
- **Client Presentation Layer**: React 19 SPA web application (`app/`) and Astro portal (`/`) hosted on **Cloudflare Pages** global edge CDN.
- **Cognitive & Task Execution Layer**: Python 3.12+ FastAPI backend (`backend/app/`) and Celery asynchronous background worker deployed on **Render** PaaS.
- **Data & Knowledge Layer**: Indian Kanoon REST API for statutory precedent harvesting, Groq Cloud AI for low-latency Llama 3.3 inference, and Cloudflare R2 for object storage.

```mermaid
flowchart TD
    subgraph Clients ["Client Edge Layer (Cloudflare Pages)"]
        Portal["Astro Portal (verdictiq.pages.dev)"]
        App["React 19 Web App (app.verdictiq.pages.dev)"]
    end

    subgraph RenderPaaS ["Compute & API Gateway (Render PaaS)"]
        FastAPI["FastAPI API Gateway (:8000)"]
        AuthModule["JWT Auth & Session Manager"]
        CacheModule["Server-side In-Memory / Redis Cache"]
        FastAPI --> AuthModule
        FastAPI --> CacheModule

        subgraph WorkerPool ["Asynchronous Task Worker"]
            Broker[("Redis Broker / Queue")]
            CeleryWorker["Celery Worker Engine"]
            FastAPI -->|Enqueue Task| Broker
            Broker -->|Consume| CeleryWorker
        end
    end

    subgraph ExternalEngines ["AI & Legal Repositories"]
        Groq["Groq Cloud AI (Llama 3.3 70B Versatile)"]
        Kanoon["Indian Kanoon REST Engine"]
        R2["Cloudflare R2 Object Storage"]
    end

    subgraph Database ["Persistence Layer"]
        DB[(PostgreSQL / SQLite via SQLAlchemy 2.0)]
    end

    App -->|HTTPS REST / SSE| FastAPI
    Portal -->|Direct Links| App
    CeleryWorker -->|LLM Queries| Groq
    CeleryWorker -->|Judgment Retrieval| Kanoon
    CeleryWorker -->|Brief PDF Uploads| R2
    FastAPI --> DB
    CeleryWorker --> DB
```

---

## 2. Component Specifications

| Tier | Component | Technology | Role |
| :--- | :--- | :--- | :--- |
| **Frontend App** | `app/` | React 19, TypeScript, Vite 6, Tailwind CSS v4, TanStack Query v5 | Interactive workbench for case fact analysis, citation graph, and report generation. |
| **Research Portal** | `src/` | Astro v7, Tailwind CSS v4 | Project documentation, case study showcases, and research publications. |
| **API Gateway** | `backend/app/` | FastAPI, Pydantic v2, Python 3.12+ | Secure REST API, Server-Sent Events (SSE), authentication, and research session orchestration. |
| **Async Worker** | `backend/app/workers` | Celery 5.4, Redis 5.2 | Multi-stage research pipeline execution (query formulation, Kanoon harvest, reranking, synthesis). |
| **Relational DB** | `backend/app/models` | PostgreSQL (Neon) / SQLite (Local Dev) | Session data, user records, bookmark collections, and citation metadata. |
| **AI Inference** | External | Groq Cloud AI (`llama-3.3-70b-versatile`) | Fast legal reasoning, ratio decidendi extraction, and draft pleading formulation. |
| **Object Store** | Storage | Cloudflare R2 (S3 API) | Encrypted storage for generated court drafts and extracted case files. |

---

## 3. Six-Stage Asynchronous Legal Analysis Pipeline

When a user submits case facts or legal petitions:
1. **Fact Parsing & Pre-processing**: Input text validation, extraction of procedural facts, parties, and core dispute.
2. **Issue Synthesis**: LLM identifies legal issues and generates multi-perspective Indian Kanoon search queries.
3. **Precedent Harvester**: Queries Indian Kanoon REST API, fetching up to 20 candidate judgments.
4. **Court Authority Reranker**: Computes weighted scores factoring in constitutional court hierarchy (Supreme Court > High Courts) and semantic overlap.
5. **Ratio Decidendi Extraction**: Summarizes binding legal principles from the top retrieved judgments.
6. **Report Generation & SSE Streaming**: Real-time progress updates sent to the React client via Server-Sent Events.
