# VerdictIQ — Team Roles & Individual Contributions

This document provides a clear, balanced, and professional breakdown of the roles and technical contributions for each of the **4 team members** for the Major Project submission and viva evaluation.

---

## 👥 Summary of Roles

| Member | Designated Role | Primary Technical Domain |
| :--- | :--- | :--- |
| **Partha Shankar** | **Team Lead & AI/ML Systems Engineer** | AI/ML Pipeline, LLM Integration, RAG Architecture, NLP Algorithms |
| **Nityapriya (Nitya)** | **Frontend & UI/UX Engineer** | React 19, Vite, TypeScript, Tailwind CSS, Interactive Heatmap & UI |
| **Nirmith** | **Database & Data Systems Engineer** | Relational Database Design, SQLAlchemy Async ORM, Redis & Indexing |
| **Anjum** | **API Integration, Security & QA Engineer** | FastAPI Endpoints, External Legal APIs, Auth Security & Pytest Suite |

---

## 1. 🤖 Partha Shankar — Team Lead & AI/ML Systems Engineer

### Primary Focus:
Core AI architecture, large language model (LLM) orchestration, precedent similarity algorithms, and hallucination-free legal RAG.

### Key Contributions:
1. **LLM Inference & Model Selection**:
   - Integrated Meta’s **Llama 3.3 70B Versatile** via the **Groq LPU (Language Processing Unit)** cloud for ultra-fast, low-latency legal reasoning.
   - Configured deterministic low temperatures (`0.10`–`0.15`) to eliminate creative drift and enforce statutory accuracy.
2. **6-Stage Autonomous Research Pipeline**:
   - Designed and built the asynchronous ingestion pipeline (Fact Understanding $\rightarrow$ Statutory Section Extraction $\rightarrow$ Multi-perspective Query Formulation $\rightarrow$ Precedent Harvesting $\rightarrow$ Authority Reranking $\rightarrow$ Ratio Decidendi Extraction).
3. **Legal Algorithms & Ranking**:
   - Formulated the **Weighted Legal Precedent Index (WLPI)** to rank court judgments by constitutional authority (Supreme Court Constitution Bench $\ge 5$ judges = 100 pts vs High Court = 70 pts).
   - Designed the logic for separating binding **Ratio Decidendi** from non-binding **Obiter Dicta** in judgments.
4. **Grounded RAG & Hallucination Prevention**:
   - Engineered strict context boundary prompts ensuring the AI only answers questions using retrieved court texts, completely stopping fake citations.

---

## 2. 🎨 Nityapriya (Nitya) — Frontend & UI/UX Engineer

### Primary Focus:
User interface development, state management, interactive data visualizations, and client-side real-time communications.

### Key Contributions:
1. **Client Application Architecture**:
   - Developed the modern Single Page Application (SPA) using **React 19**, **Vite 6**, and **TypeScript**.
   - Created clean, accessible styling and animations using **Tailwind CSS v4** and **Framer Motion**.
2. **Interactive 5D Similarity Heatmap**:
   - Built the dynamic **5D Similarity Heatmap component** (`SimilarityHeatmap.tsx`) with color-coded score cells (emerald, teal, sky, amber).
   - Implemented multi-column sorting (sort by Factual, Statutory, Procedural, Relief, or Ratio score) and toggleable grid/bar visualization modes.
3. **Real-Time Pipeline Streaming (SSE)**:
   - Built the custom React hook (`useSSEResearch.ts`) to consume **Server-Sent Events** from the backend, providing live stage-by-stage progress bars (10% to 100%) to users without page refreshing.
4. **Court Document Submissions & Chat Interfaces**:
   - Developed the **Court Memo Generator modal** with print-to-PDF formatting, markdown download, and one-click clipboard copy.
   - Built the **Session RAG Chat** interface and the floating **JurisConsult AI Copilot drawer**.

---

## 3. 🗄️ Nirmith — Database & Data Systems Engineer

### Primary Focus:
Relational schema design, ORM implementation, database indexing, caching strategies, and data persistence.

### Key Contributions:
1. **Entity-Relationship (ER) Schema Modeling**:
   - Designed the complete database architecture comprising **6 relational entities**: `Users`, `ResearchSessions`, `UploadedDocuments`, `Judgments`, `Bookmarks`, and `ApiCallLogs`.
   - Defined proper primary keys (`UUIDv4`), foreign key relationships, cascade deletion rules, and unique constraints.
2. **SQLAlchemy 2.0 Async ORM**:
   - Implemented database models and asynchronous session handlers in Python using **SQLAlchemy 2.0 Asyncio**.
   - Configured dual database support: **SQLite** for zero-dependency local development and **PostgreSQL** for cloud production.
3. **Caching & Celery Queue Persistence**:
   - Configured **Redis** connection pools for caching repetitive legal queries and holding asynchronous task payloads.
   - Structured persistent storage of retrieved Kanoon judgments, eliminating redundant external API network calls.
4. **Data Integrity & Query Optimization**:
   - Created database indexes on frequently queried fields (`user_id`, `session_id`, `created_at`, `similarity_score`).
   - Managed schema migrations and database revision tracking using **Alembic**.

---

## 4. 🛡️ Anjum — API Integration, Security & QA Engineer

### Primary Focus:
FastAPI backend service gateway, external legal search integration, authentication perimeter, and comprehensive system testing.

### Key Contributions:
1. **API Gateway & External Integration**:
   - Structured and implemented the **FastAPI REST API routing** (`/api/v1/auth`, `/api/v1/research`, `/api/v1/chat`, `/api/v1/bookmarks`, `/api/v1/dashboard`).
   - Integrated the **Indian Kanoon REST API adapter**, implementing query rate-limiting protection (**SlowAPI**) to prevent IP blocking.
2. **Authentication & Security Perimeter**:
   - Implemented self-hosted in-house authentication with **JWT (JSON Web Tokens)** and **bcrypt** password hashing.
   - Built the dual-token security architecture: short-lived (15-min) access tokens in memory and long-lived (7-day) HTTP-only refresh tokens with silent rotation.
3. **Testing Suite & Quality Assurance**:
   - Developed the **40-test automated test suite** using `pytest` and `pytest-asyncio`.
   - Verified 100% test pass rate across user authentication, mock Kanoon retrieval, 5D heatmap calculation, and court submission drafting in under 15 seconds.
4. **Deployment & System Integration**:
   - Managed cross-tier coordination between the **Render PaaS backend**, **Celery background workers**, and **Cloudflare Pages CDN** deployment targets.

---

## 🗣️ 1-Minute Speaking Script for Evaluators (When Asked: "Who Did What?")

> **Partha (Team Lead)**:  
> *"Respected evaluators, our team divided VerdictIQ into four specialized engineering modules:*
> - *I led the **AI/ML and RAG Architecture** — integrating the Groq Llama 3.3 70B model, engineering the 6-stage autonomous research pipeline, and designing the court authority ranking (WLPI) and Ratio Decidendi extraction algorithms.*
> - * **Nityapriya** took charge of the **Frontend & UI/UX** — building the entire React 19 and TypeScript interface, the real-time Server-Sent Events progress system, and the interactive 5D Similarity Heatmap.*
> - * **Nirmith** engineered the **Database & Data Infrastructure** — designing our 6-table ER schema, implementing SQLAlchemy 2.0 Asyncio ORM, managing SQLite/PostgreSQL migrations with Alembic, and optimizing Redis caching.*
> - * **Anjum** led the **API Integration, Security & Testing** — developing the FastAPI endpoints, integrating the Indian Kanoon search adapter, building our JWT authentication perimeter, and authoring our 40-case automated test suite.*
> 
> *Together, these four components form the end-to-end working system you see today."*
