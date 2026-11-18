# VerdictIQ — System Architecture Specification

## 1. System Overview

**VerdictIQ** is an AI-powered legal precedent retrieval, ratio decidendi extraction, and jurisprudential analysis system for Indian Law designed as a capstone engineering project. The platform implements a high-performance hybrid architecture:

- **Client Presentation Layer**: React 19 SPA web application (`app/`) and Astro portal (`/`) hosted on **Cloudflare Pages** global edge CDN.
- **Cognitive & Task Execution Layer**: Python 3.12+ FastAPI backend (`backend/app/`), Legal Intelligence Engine (`LegalIntelligenceService`), and Celery background workers deployed on **Render** PaaS.
- **Data & Knowledge Layer**: Indian Kanoon REST API for statutory precedent harvesting, Groq Cloud AI for low-latency Llama 3.3 70B inference, and Cloudflare R2 for encrypted document storage.

```mermaid
flowchart TD
    subgraph Clients ["Client Edge Layer (Cloudflare Pages)"]
        Portal["Astro Research Portal (verdictiq.pages.dev)"]
        App["React 19 Web App (app.verdictiq.pages.dev)"]
        FloatingCopilot["Omnipresent JurisConsult AI Drawer"]
        App --> FloatingCopilot
    end

    subgraph ComputeGateway ["Compute & API Gateway (FastAPI on Render / Local :8002)"]
        FastAPI["FastAPI Gateway"]
        AuthModule["Bcrypt & JWT Auth Subsystem"]
        IntelService["LegalIntelligenceService"]
        
        subgraph CoreCapabilities ["Legal Intelligence Capabilities"]
            MemoGen["Court Written Submissions Generator"]
            HeatmapGen["5D Similarity Heatmap Engine"]
            RAGChat["Grounded Precedent RAG Chat"]
            JurisCopilot["JurisConsult AI Conversational Copilot"]
        end

        IntelService --> MemoGen
        IntelService --> HeatmapGen
        IntelService --> RAGChat
        IntelService --> JurisCopilot

        FastAPI --> AuthModule
        FastAPI --> IntelService

        subgraph WorkerPool ["Asynchronous Task Worker"]
            Broker[("Redis Broker / Queue")]
            CeleryWorker["Celery Worker Engine (Multi-stage Pipeline)"]
            FastAPI -.->|If Broker Online| Broker
            Broker --> CeleryWorker
        end
    end

    subgraph ExternalEngines ["AI & Legal Repositories"]
        Groq["Groq Cloud AI (Llama 3.3 70B Versatile @ Temp 0.1)"]
        Kanoon["Indian Kanoon REST API"]
        R2["Cloudflare R2 Object Storage"]
    end

    subgraph Database ["Persistence Layer"]
        DB[(PostgreSQL / SQLite via SQLAlchemy 2.0 Asyncio)]
    end

    App -->|REST / SSE / Chat API| FastAPI
    Portal -->|Direct Entry| App
    IntelService -->|LLM Prompts & RAG| Groq
    CeleryWorker -->|Inference| Groq
    CeleryWorker -->|Judgment Retrieval| Kanoon
    FastAPI --> DB
    CeleryWorker --> DB
```

---

## 2. Component Specifications

| Tier | Component | Technology | Role |
| :--- | :--- | :--- | :--- |
| **Frontend App** | `app/` | React 19, TypeScript, Vite 6, Tailwind CSS v4, TanStack Query v5 | Interactive workbench for case fact analysis, 5D similarity heatmap, court submissions drafting, and grounded RAG chat. |
| **Conversational Copilot** | `app/src/pages/JurisConsultPage.tsx` & `FloatingCopilot.tsx` | React 19, Framer Motion, Groq Llama 3.3 70B | Dedicated full-page copilot (`/chat`) and omnipresent floating drawer across all pages with context binding. |
| **Research Portal** | `src/` | Astro v7, Tailwind CSS v4 | Project documentation, case study showcases, and research publications. |
| **API Gateway** | `backend/app/` | FastAPI, Pydantic v2, Python 3.12+ | Secure REST API, Server-Sent Events (SSE), authentication, and research session orchestration. |
| **Legal Intelligence Service** | `backend/app/services/legal_intel_service.py` | Python 3.12+, Groq, Pydantic | Powers court memo compilation, 5D similarity matrix computation, grounded RAG chat, and JurisConsult AI. |
| **Async Worker** | `backend/app/workers` | Celery 5.4, Redis 5.2 | Multi-stage research pipeline execution with offline broker detection and fail-fast resilience. |
| **Relational DB** | `backend/app/models` | PostgreSQL (Neon) / SQLite (`verdictiq.db`) | Sessions, judgments, user accounts, and citation metadata via SQLAlchemy 2.0. |
| **AI Inference** | External | Groq Cloud AI (`llama-3.3-70b-versatile`) | Fast legal reasoning, ratio decidendi extraction, court memo drafting, and grounded conversation. |
| **Object Store** | Storage | Cloudflare R2 (S3 API) | Encrypted storage for uploaded petition PDFs and generated court drafts. |

---

## 3. Four Core Legal Intelligence Subsystems

### A. Court-Ready Written Submissions & Case Memo Generator (`/api/research/{sessionId}/court-memo`)
- Compiles the entire research session into formal Indian court format:
  1. **Court Header & Cause Title**: Formatted for Supreme Court of India, High Courts, or District & Sessions Courts.
  2. **Executive Synopsis**: Concise synopsis of facts and relief sought.
  3. **Chronological List of Dates and Events**: Tabular timeline of milestones.
  4. **Substantial Questions of Law**: Formulated judicial questions.
  5. **Grounds & Legal Submissions**: Ground-by-ground arguments citing retrieved precedents with verbatim *Ratio Decidendi* excerpts.
  6. **Distinguishing Adverse Arguments**: Rebuttals to anticipated opposing counsel contentions.
  7. **Formal Prayer Clause**.
- One-click copy, Markdown export, and print/PDF generation.

### B. Multidimensional Case Law Similarity Heatmap (`/api/research/{sessionId}/similarity-matrix`)
- Breaks down black-box vector similarity into 5 explainable jurisprudential dimensions:
  1. **Factual Alignment (25%)**: Overlap in material occurrences, parties, and locus.
  2. **Statutory Alignment (25%)**: Cross-statute overlap (IPC vs BNS, CrPC vs BNSS, NI Act, etc.).
  3. **Procedural Posture (15%)**: Stage of proceedings (FIR, Bail, Framing of Charges, Trial, SLP).
  4. **Relief Congruence (15%)**: Equivalence of legal remedy sought.
  5. **Ratio Decidendi Applicability (20%)**: Direct binding force and precedential applicability.
- Rendered as an interactive color-coded matrix with column sorters, expandable distinction drawers, and bar comparison charts.

### C. Grounded Conversational RAG ("Chat with Retrieved Precedents") (`/api/research/{sessionId}/chat`)
- Multi-turn conversational interface embedded directly in the research session view.
- Strictly bounded by retrieved judicial texts to mitigate hallucinations, attaching verbatim citation pills and smart follow-up probing chips.

### D. JurisConsult AI — Advanced Conversational Legal Copilot (`/api/chat` & `/api/chat/starters`)
- Available both as a dedicated workbench page (`/chat`) and as an omnipresent floating drawer on every screen.
- Supports **Global Indian Law Mode** (Constitution, IPC/BNS, CrPC/BNSS, CPC, Commercial Courts, Arbitration) and **Session Context Binding** (tethered to an active research session's facts and judgments).
- Categorized prompt starters, cited case extraction, and one-click copy.

---

## 4. Multi-Stage Pipeline Execution & Offline Worker Resilience

1. **Fact Parsing & Pre-processing**: Input text validation, extraction of procedural facts, parties, and core dispute.
2. **Issue Synthesis**: LLM identifies legal issues and generates multi-perspective Indian Kanoon search queries.
3. **Precedent Harvester**: Queries Indian Kanoon REST API, fetching candidate judgments.
4. **Court Authority Reranker**: Computes weighted scores factoring in constitutional court hierarchy (Supreme Court > High Courts) and semantic overlap.
5. **Ratio Decidendi Extraction**: Summarizes binding legal principles from the top retrieved judgments.
6. **Report Generation & SSE Streaming**: Real-time progress updates sent to the React client via Server-Sent Events.
7. **Offline Broker Resilience**: When running locally without Redis, the system detects unreachable brokers via lightweight socket checks (`is_broker_reachable`) and executes asynchronously without hanging.
