# VerdictIQ — Documentation

VerdictIQ is an AI-assisted legal research system for Indian law, built as a **college major project** by Partha Shankar (Team Lead, AI/ML), Nityapriya (Frontend), Nirmith (Database) and Anjum (API integration & QA). It retrieves Supreme Court precedents from its own case index, measures and explains their similarity to a user's facts, answers questions with a tool-using agent that verifies its citations, and handles the transition from IPC/CrPC/IEA to BNS/BNSS/BSA.

The documents below describe the system as built on `v3/core` (synchronised 2026-11-19; see [changes/2026-11-19-docs-sync.md](changes/2026-11-19-docs-sync.md)).

## Current documentation

| Document | Contents |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | Deployment view, components, research flow, background work, degradation, security |
| [AI_AND_PIPELINE.md](AI_AND_PIPELINE.md) | LLM provider chain and 503 policy, research pipeline stages, case index and offline indexer, 5-D similarity, JurisConsult agent, memo, verifier, drafts, transition engine |
| [PLATFORM_FEATURES.md](PLATFORM_FEATURES.md) | Every feature and page, with its endpoints and honesty safeguards |
| [DATABASE.md](DATABASE.md) | Engine setup, ER diagram, all 8 tables, migrations 0001–0003, statute seed counts, data held outside SQL |
| [DEVELOPMENT_AND_DEPLOYMENT.md](DEVELOPMENT_AND_DEPLOYMENT.md) | Local setup, tests and CI, deployment targets, environment variables, operations |
| [EVALUATION.md](EVALUATION.md) | Retrieval evaluation and corpus statistics (maintained with the indexer) |
| [PRODUCT_VISION.md](PRODUCT_VISION.md) | Problem statement, objectives, users, modules, comparison |
| [../PRODUCTION_DEPLOYMENT.md](../PRODUCTION_DEPLOYMENT.md) | Production checklist: Render, Neon, Qdrant, Cloudflare Pages, smoke test, troubleshooting |
| [../backend/data/statutes/SOURCES.md](../backend/data/statutes/SOURCES.md) | Provenance, licences and caveats of all statute data |
| [decisions/](decisions/) | ADRs. **ADR-008** (v3 free-tier stack) and **ADR-009** (own case index, agentic JurisConsult, verification) describe the current design; ADR-001…007 are history |
| [changes/](changes/) | Dated change logs for every working session |

## Planning and historical documents

| Document | Status |
|---|---|
| [REVISED_MASTER_PLAN.md](REVISED_MASTER_PLAN.md) | The approved v3 plan (2026-11-18). Where it differs from the documents above (for example bge-m3 and Cloudflare Workers AI embeddings), the documents above and ADR-009 describe what was built |
| [FRONTEND_AND_UI.md](FRONTEND_AND_UI.md) | UI architecture notes; written before the v3 pages (Verify, BNS Converter, Statutes, research insight tabs) were added |
| [SYSTEM_DESIGN.md](SYSTEM_DESIGN.md), [ROADMAP_AND_CHANGELOG.md](ROADMAP_AND_CHANGELOG.md) | Pre-v3 report diagrams and roadmap. They mention Celery, Redis and Llama models that v3 removed |
| `parallel/` | Multi-agent coordination boards and contracts used during the v3 build |

## Technology summary

```
Web app:      React 19, TypeScript, Vite 6, Tailwind CSS 4, TanStack Query 5, React Router 7 (Cloudflare Pages + Pages Function /api proxy)
Portal:       Astro 7, Tailwind CSS 4 (Cloudflare Pages)
Backend:      Python 3.12, FastAPI, SQLAlchemy 2.0 async, Alembic (Render free web service, Singapore)
Background:   in-process asyncio task, progress in the DB (no Celery, no Redis)
Database:     Neon Postgres (prod) / SQLite (local, tests)
LLM:          OpenAI-compatible chain: Groq → OpenRouter → Cerebras (Ollama opt-in locally); HTTP 503 when all fail
Case index:   Qdrant Cloud sc_judgments_v1, bge-small-en-v1.5 (384-d) + BM25, RRF; built offline from AWS Open Data SC judgments
Statutes:     own tables: complete Constitution, IPC/BNS, CrPC/BNSS, IEA/BSA, CPC, NI Act + NCRB mappings
```
