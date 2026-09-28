# ADR-004: AI Provider Abstraction & Vector Embedding Re-ranking

* **Status**: Accepted
* **Date**: 2026-08-07

## Context
Relying directly on external AI APIs created single-vendor lock-in, rate limit vulnerabilities, high costs, and latency spikes.

## Decision
1. Implement a decoupled `AIProvider` interface.
2. Use Workers AI `@cf/baai/bge-large-en-v1.5` embeddings for cosine similarity precedent re-ranking.
3. Reserve `@cf/google/gemma-4-26b-a4b-it` for legal issue extraction, ratio summarization, research memos, risk analysis, and pleading draft generation.

## Consequences
- High-precision vector similarity matching.
- Reduced LLM token consumption and cost.
- Ability to swap AI providers without changing application services.
