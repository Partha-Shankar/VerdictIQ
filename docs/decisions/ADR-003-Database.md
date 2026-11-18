# ADR-003: Cloudflare D1 SQLite Database & Drizzle ORM

* **Status**: Superseded by [ADR-005](file:///docs/decisions/ADR-005-Academic-Project-Transition-and-Branding.md) and [ADR-006](file:///docs/decisions/ADR-006-Local-Runtime-Stabilization-and-Independent-Render-Service.md)
* **Date**: 2026-08-07

> [!NOTE]
> **Historical Record**: This ADR documents the earlier Cloudflare D1 edge database design. VerdictIQ now uses **SQLAlchemy 2.0** with **PostgreSQL** (Render) and **SQLite** (`verdictiq.db`), as specified in [DATABASE.md](file:///docs/DATABASE.md).

## Context
PostgreSQL required complex connection poolers (PgBouncer/Neon) to prevent connection limit exhaustion when serverless workers scale rapidly.

## Decision
Use Cloudflare D1 (SQLite at the edge) with Drizzle ORM for schema definition and migration management (`0001` through `0004`).

## Consequences
- Zero connection pool management.
- Co-located SQL query execution inside worker isolates.
- Global read replicas for instant read queries.
