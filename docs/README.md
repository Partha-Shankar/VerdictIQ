# VerdictIQ — Technical & Academic Project Documentation

Welcome to the official technical documentation for **VerdictIQ**, an AI-Powered Legal Precedent Retrieval and Jurisprudential Analysis System developed as a **College Major Project** under the leadership of **Partha Shankar** (Team Lead & AI Systems Engineer).

---

## 1. Project Overview & Academic Scope
VerdictIQ addresses the critical latency and information-retrieval challenges inherent in the Indian legal system. By leveraging modern Large Language Models (LLMs), dense vector embeddings, and an authority-first reranking pipeline, VerdictIQ automatically maps plain-language case facts to binding Supreme Court and High Court precedents, identifies statutory provisions, and extracts ratio decidendi in real time.

---

## 2. Documentation Directory Index

| Document | Description |
| :--- | :--- |
| 📘 **[PRODUCT_VISION.md](file:///docs/PRODUCT_VISION.md)** | Academic project objectives, system scope, problem statement, and comparative study against existing systems. |
| ⚡ **[PLATFORM_FEATURES.md](file:///docs/PLATFORM_FEATURES.md)** | Feature specifications: Precedent Discovery, Legal Copilot, Citation Graph, Draft Generator, Risk Analyzer, and Case Comparison. |
| 🏗️ **[ARCHITECTURE.md](file:///docs/ARCHITECTURE.md)** | End-to-end system architecture: FastAPI backend, Celery task queue, Groq AI inference, Indian Kanoon API harvester, and React/Astro frontends. |
| 🗄️ **[DATABASE.md](file:///docs/DATABASE.md)** | Database schemas, entity relationships, session state persistence, and migration pipelines. |
| 🤖 **[AI_AND_PIPELINE.md](file:///docs/AI_AND_PIPELINE.md)** | Retrieval-Augmented Generation (RAG) pipeline, multi-pass search query formulation, court authority reranker, and hallucination safeguards. |
| 🎨 **[FRONTEND_AND_UI.md](file:///docs/FRONTEND_AND_UI.md)** | UI/UX architecture using React 19, Vite, Tailwind CSS v4, and the Astro research portal. |
| 🛠️ **[DEVELOPMENT_AND_DEPLOYMENT.md](file:///docs/DEVELOPMENT_AND_DEPLOYMENT.md)** | Local execution instructions, Render backend configuration, and Cloudflare Pages deployment workflows. |
| 📜 **[changes/](file:///docs/changes/)** | Chronological record of user prompts, design evolutions, and codebase modifications. |
| 🏛️ **[decisions/](file:///docs/decisions/)** | Architectural Decision Records (ADRs) detailing structural choices, frameworks, and academic adaptations. |

---

## 3. Technology Stack Summary

```
Frontend Web App:  React 19, TypeScript, Vite 6, Tailwind CSS v4, TanStack Query v5, React Router v7
Portal & Docs:     Astro v7, Tailwind CSS v4, Static/SSR Edge
Backend API:       Python 3.12+, FastAPI, SQLAlchemy 2.0, AsyncPG / aiosqlite
Task Queue:        Celery, Redis broker
AI Inference:      Groq Cloud (Llama 3.3 70B Versatile, Llama 3.1 8B Instant)
Legal Data:        Indian Kanoon API Harvester + Landmark Precedent Injector
Deployment:        Render (FastAPI Web Service + Celery Worker), Cloudflare Pages (Frontends)
```
