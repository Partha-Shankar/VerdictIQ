# ADR-003: Cloudflare D1 SQLite Database & Drizzle ORM

* **Status**: Accepted
* **Date**: 2026-08-07

## Context
PostgreSQL required complex connection poolers (PgBouncer/Neon) to prevent connection limit exhaustion when serverless workers scale rapidly.

## Decision
Use Cloudflare D1 (SQLite at the edge) with Drizzle ORM for schema definition and migration management (`0001` through `0004`).

## Consequences
- Zero connection pool management.
- Co-located SQL query execution inside worker isolates.
- Global read replicas for instant read queries.
