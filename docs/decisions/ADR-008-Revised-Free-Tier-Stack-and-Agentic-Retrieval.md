# ADR-008: Revised Free-Tier Stack, Own Case Index, and Agentic Legal Assistant

* **Status**: Accepted
* **Date**: 2026-11-18
* **Author / Team Lead**: Partha Shankar
* **Supersedes (in part)**: ADR-006 (Celery/Redis runtime), ADR-007 (generation approach for the similarity heatmap and JurisConsult)
* **Full plan**: [docs/REVISED_MASTER_PLAN.md](../REVISED_MASTER_PLAN.md)

## Context
A full end-to-end run and code audit on 2026-11-18 found:
- No LLM worked: Gemini returned 503 and the Groq key was invalid. Users saw canned templates presented as AI answers.
- Similar-case retrieval was Indian Kanoon keyword search, which returned irrelevant cases.
- Similarity scores were hard-coded or mis-scaled (×100).
- The court metadata parser stored body text.
- The IndiaCode statute API returned 410 Gone.
- Production used ephemeral SQLite.
- `POST /api/chat` with a session crashed.
- The pipeline could run twice.
- API keys were committed.

## Decision
1. **Keep:** React 19 app and Astro portal on Cloudflare Pages; FastAPI on Render free (Python 3.12, no ML in-process); self-hosted JWT auth; R2; PyMuPDF drafts.
2. **Remove:** Celery + Redis (Render free has no workers), Gemini, the IndiaCode dependency, and all fabricated fallback answers. If AI is unavailable, the API returns HTTP 503 with an honest message.
3. **Database:** Neon Postgres (free) with Alembic migrations.
4. **Case retrieval:** own Supreme Court corpus (AWS Open Data, CC-BY-4.0), processed offline with OpenNyAI NER + rhetorical roles. It is indexed in Qdrant Cloud (free) as hybrid dense (BAAI/bge-m3) + sparse (BM25) vectors with RRF fusion. Queries are embedded and reranked via Cloudflare Workers AI. Indian Kanoon becomes an optional supplement.
5. **Measured 5D similarity:** computed from section-wise embeddings (FACTS / RATIO), normalized statute overlap, and posture/relief labels.
6. **LLM layer:** a single OpenAI-compatible provider with tool calling. Chain: Groq → OpenRouter/Cerebras free → Ollama (local dev).
7. **Agentic JurisConsult:** plans and calls tools (case search, judgment reader, statutes, IPC↔BNS mapping, citation verifier). A verification pass runs before each answer. The existing API response shape is preserved.
8. **Own statute DB + IPC/CrPC/IEA ↔ BNS/BNSS/BSA mapping table**, with a deterministic transition engine.
9. **Evaluation:** retrieval measured on IL-PCR (IL-TUR benchmark) with Recall@k and MRR.

## Consequences
- Every existing feature keeps working, and the documented-but-missing ones (Citation Graph, Risk Analyzer, Case Comparison) get built.
- All components fit free tiers. Cold starts happen on Render and Neon; Qdrant may pause when idle.
- Heavy NLP runs offline (Colab/Kaggle), so corpus updates are batch jobs, not real time.
- Retrieval quality becomes measurable, which strengthens the academic evaluation.
