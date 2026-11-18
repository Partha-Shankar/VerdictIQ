# ADR-009: Own Case Index, Agentic JurisConsult and Citation Verification (as built)

* **Status**: Accepted (records what was built on `v3/core`, 2026-11-18 → 2026-11-19)
* **Date**: 2026-11-19
* **Author / Team Lead**: Partha Shankar
* **Refines**: [ADR-008](ADR-008-Revised-Free-Tier-Stack-and-Agentic-Retrieval.md) items 4–8. Where this ADR and ADR-008 differ, this ADR describes the running system.

## Context

ADR-008 set the direction for v3: an own Supreme Court case index, measured similarity, a tool-using JurisConsult and an own statute database. Building it on free tiers raised four problems that ADR-008 did not settle:

1. **Embedding model size.** `BAAI/bge-m3` (1024-d) is about 2.2 GB. The Render free instance has 512 MB of RAM, and the query must be embedded with the same model that embedded the corpus. Embedding queries through Cloudflare Workers AI would add a third external dependency and another account to manage.
2. **Offline NLP.** OpenNyAI's NER and rhetorical-role models need an old spaCy/torch stack (Python 3.10). They could not be installed reliably next to the rest of the indexer.
3. **Fabricated citations.** An LLM that answers legal questions will sometimes name cases that do not exist, even with retrieval. Prompts alone do not stop this.
4. **Statute coverage.** The first statute seed held only Articles 1–35 of the Constitution.

## Decision

1. **Dense model: `BAAI/bge-small-en-v1.5`** (384-d) through `fastembed` (ONNX, CPU). The offline indexer and the backend use the same model, so queries are embedded in-process on Render. The ONNX files are downloaded at build time (`render.yaml`). Embedding runs in batches of 4 to stay within 512 MB. `CASE_INDEX_DENSE=false` switches the backend to BM25-only search if memory runs out. Cloudflare Workers AI is not used.
2. **Hybrid retrieval in Qdrant Cloud** (collection `sc_judgments_v1`): dense vector `dense` plus sparse `bm25` (`Qdrant/bm25`), fused with Reciprocal Rank Fusion inside Qdrant (`query_points` with two prefetches), then grouped by case. No cross-encoder reranker.
3. **Heuristic offline NLP.** The indexer (`indexer/`) segments judgments with a deterministic heading / keyword / discourse-marker rhetorical-role segmenter (`facts, issues, arguments, analysis, ratio, ruling, headnote, other`). Provisions and cited precedents are extracted with regular expressions into canonical IDs (`ipc:498a`, `constitution:21`). `segment.py` can call OpenNyAI if that package is installed, but OpenNyAI is not a dependency.
4. **Index first, Indian Kanoon second.** The research pipeline and the agent search the own index first. Indian Kanoon is a supplement. In the pipeline it runs all extracted queries (up to 3) when the index returned fewer than 6 cases, otherwise only the first query, and it stops after the first failure. At least two Kanoon documents are fetched when Kanoon returns results. In the agent's `search_case_law`, Kanoon is called only when the index gave fewer than 5 results.
5. **Measured 5-D similarity.** Factual = calibrated cosine between the user's facts and the precedent's FACTS passage. Ratio = calibrated cosine between the extracted issues and the RATIO passage. Statutory = share of the user's provisions that the precedent deals with. Procedural and relief = keyword-cue classifiers. A dimension that cannot be measured is `null`, and the composite re-weights over the measured ones. Kanoon results, which have no role-labelled passages, use TF-IDF overlap instead (`lexical-interim-v1`).
6. **JurisConsult is an agent with a verification pass.** Tools: `search_case_law`, `read_judgment`, `get_statute`, `map_section` and, inside a matter, `get_matter`. The loop allows at most 5 model steps. Every case name in the draft answer must match a source returned by a tool (or a judgment of the bound matter). Unmatched names trigger one revision round (2 steps). Names still unmatched are flagged in the answer and returned in `unverifiedCitations`. The response carries the tool `trace` and the verified `citations`.
7. **Citation Verifier as a separate feature** (`/api/verify/citations`, `/api/verify/upload`). It checks case names against the index and Kanoon, quotations against the available text, and section references against the statute DB. When it cannot check something, it reports "unchecked" or "not found in available text" instead of guessing.
8. **Statute DB is the only statute source.** It holds the complete Constitution (507 rows parsed from the Legislative Department's 2024 PDF; see `backend/data/statutes/SOURCES.md`), IPC/BNS, CrPC/BNSS, IEA/BSA, CPC and NI Act, plus NCRB-sourced correspondence tables. The deterministic transition engine (`POST /api/statutes/transition`) uses them; contested points come back as warnings.

## Consequences

- **Positive:** every part runs on free tiers with no GPU. Retrieval is reproducible and can be measured (see [`docs/EVALUATION.md`](../EVALUATION.md)). Each similarity number has a stated method and evidence. A case name the tools did not retrieve is never presented as verified.
- **Negative:** bge-small is weaker than bge-m3 on long legal text. Heuristic segmentation mislabels some passages, and the FACTS/RATIO cosines inherit those errors. The index holds key passages, not full judgments, so quotations can only be checked against those passages. The index covers only the Supreme Court; High Court authority comes only from Indian Kanoon when that service is reachable.
- **Operational:** the Render instance sleeps when idle (cold start), Neon suspends, and Qdrant free clusters pause after inactivity. The first request after idle is slow. Research that a restart interrupts is marked as an error at startup.
- **Supersedes:** ADR-008's bge-m3 + Workers AI embedding and reranking, and the OpenNyAI-based offline processing, as built.
