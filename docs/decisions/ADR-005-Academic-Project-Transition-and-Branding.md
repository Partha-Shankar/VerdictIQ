# ADR-005: Academic Major Project Transition, VerdictIQ Rebrand, and Hybrid Cloud Deployment

* **Status**: Accepted
* **Date**: 2026-09-28
* **Author / Team Lead**: Partha Shankar

## Context
The repository was initially conceived as a commercial legaltech SaaS product ("LawAssist.ai"). However, the core engineering vision is now being executed as a **College Major Project / Capstone Engineering Project** under the name **VerdictIQ**. 

The commercial SaaS framing (pricing plans, marketing copy, and dual startup founder titles) was inappropriate for academic evaluation, which requires focus on architectural rigor, natural language understanding benchmarks, algorithmic precedent reranking, and ethical zero-retention legal data handling.

Additionally, production deployment needs to be standardized across Render (for the Python FastAPI backend and Celery worker) and Cloudflare Pages (for the React 19 and Astro frontend applications).

## Decision
1. **Academic Project Positioning**: Refactor the platform's positioning from a commercial legal SaaS to a College Major Project titled **VerdictIQ**.
2. **Team Structure**: Remove all references to previous startup co-founder Shishir Rao. Name **Partha Shankar** as **Team Lead & AI Systems Engineer**.
3. **Repository Identity**: Migrate git remote origin to `https://github.com/Partha-Shankar/VerdictIQ.git`.
4. **Hybrid Cloud Deployment**:
   - **Backend**: Python 3.12+ FastAPI backend (`verdictiq-backend`) and Celery background task worker (`verdictiq-celery-worker`) deployed on **Render** via root `render.yaml`.
   - **Frontend**: React 19 SPA (`app/`) and Astro portal (`/`) deployed on **Cloudflare Pages** edge network.
5. **Documentation & Process Governance**:
   - Institute `AGENTS.md` requiring that every user prompt, implementation step, and design change be chronologically logged in `docs/changes/`.
   - Continually synchronize and update architecture diagrams, database schemas, and decision records in `docs/`.

## Consequences
- **Academic Rigor**: Focus shifted to RAG latency, precision/recall on Indian Kanoon retrieval, and constitutional court authority reranking.
- **Clear Governance**: Transparent audit trail of all code and architectural changes maintained in `docs/changes/`.
- **Streamlined Cloud Topology**: Automated multi-service provisioning on Render with seamless global edge delivery via Cloudflare Pages.
