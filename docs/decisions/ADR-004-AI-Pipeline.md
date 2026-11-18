# ADR-004: AI Provider Abstraction & Vector Embedding Re-ranking

* **Status**: Superseded by [ADR-005](file:///docs/decisions/ADR-005-Academic-Project-Transition-and-Branding.md), [ADR-006](file:///docs/decisions/ADR-006-Local-Runtime-Stabilization-and-Independent-Render-Service.md), and [ADR-007](file:///docs/decisions/ADR-007-Court-Ready-Submissions-Similarity-Heatmap-and-JurisConsult-AI.md)
* **Date**: 2026-08-07

> [!NOTE]
> **Historical Record**: This ADR documents the initial Workers AI experiment. VerdictIQ now uses **Groq Cloud (Llama 3.3 70B Versatile & Llama 3.1 8B Instant)** with the 5D similarity matrix, grounded in-session RAG, and JurisConsult AI subsystems as specified in [AI_AND_PIPELINE.md](file:///docs/AI_AND_PIPELINE.md).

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
