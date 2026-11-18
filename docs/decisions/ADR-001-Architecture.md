# ADR-001: Migration to 100% Cloudflare Native Edge Stack

* **Status**: Superseded by [ADR-005](file:///docs/decisions/ADR-005-Academic-Project-Transition-and-Branding.md) and [ADR-006](file:///docs/decisions/ADR-006-Local-Runtime-Stabilization-and-Independent-Render-Service.md)
* **Date**: 2026-08-07

> [!NOTE]
> **Historical Record**: This ADR documents the initial edge-first prototype. For VerdictIQ's canonical capstone engineering architecture (FastAPI, Celery, SQLAlchemy 2.0, and Groq Llama 3.3 on Render), refer to **ADR-005**, **ADR-006**, and **ADR-007**.

## Context
The legacy stack relied on Python (FastAPI), PostgreSQL, Redis, and external AI APIs hosted across container services. This introduced cold start delays (>1s), connection pooling bottlenecks (PgBouncer limits), and high operational cost (~$8,500/month at scale).

## Decision
Migrate 100% of backend and storage infrastructure to Cloudflare Native Edge Services:
- **Backend API**: Cloudflare Workers + Hono (TypeScript)
- **Database**: Cloudflare D1 (SQLite at the edge)
- **Caching**: Cloudflare KV
- **Object Storage**: Cloudflare R2
- **Async Queue**: Cloudflare Queues
- **AI Inference**: Cloudflare Workers AI (Gemma 4 & bge-large)

## Consequences
- **Sub-10ms Edge Latency**: Zero cold starts (<5ms startup).
- **85% Cost Reduction**: Eliminates idle server billing ($1,205/mo vs $8,500/mo at 100k MAU).
- **Zero Data Egress**: Confidential Indian legal documents stay inside the Cloudflare security perimeter.
