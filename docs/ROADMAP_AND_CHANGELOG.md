# VerdictIQ — Engineering Roadmap & System Changelog

**Project**: VerdictIQ — AI-Powered Legal Precedent Retrieval & Jurisprudential Analysis  
**Context**: College Major Project / Capstone Engineering System  
**Lead Engineer**: Partha Shankar  

---

## 1. System Release History & Changelog

### Version 2.0.0 (2026-09-29) — Legal Intelligence Subsystems & JurisConsult AI Copilot

This flagship release introduces four core algorithmic and user-facing legal intelligence subsystems, accompanied by backend resilience enhancements, dual-format environment compatibility, and zero-defect validation across all suites:

1. **Court-Ready Written Submissions & Case Memo Generator**:
   - Synthesizes retrieved precedents into structured, advocacy-grade court briefs matching Indian judicial formatting conventions.
   - Generates five formal sections: *Statement of Jurisdiction*, *Question of Law*, *Controlling Precedents with Pinpoint Paragraph Ratios*, *Submissions on Behalf of Petitioner/Respondent*, and *Formal Prayer*.
   - Supports jurisdictional customization for Supreme Court of India, High Courts, and District/Sessions Courts.
   - Built-in export tools: Markdown raw download, one-click clipboard copy, and formatted print-to-PDF styles (`@media print`).
   - Endpoint: `POST /api/v1/research/{sessionId}/court-memo`.

2. **Multidimensional Case Law Similarity Heatmap**:
   - Displaces opaque scalar similarity scores with a transparent 5-vector explainability matrix:
     - **Factual Alignment** (25% weight)
     - **Statutory Overlap** (25% weight)
     - **Procedural Posture** (15% weight)
     - **Relief Alignment** (15% weight)
     - **Ratio Decidendi Concordance** (20% weight)
   - Renders interactive color-coded badges (Emerald `≥80%`, Amber `60–79%`, Red `<60%`).
   - Offers sortable column headers, a toggleable comparative bar chart view, and expandable precedent distinction cards highlighting specific distinguishing factual variances.
   - Endpoint: `GET /api/v1/research/{sessionId}/similarity-matrix`.

3. **Grounded Precedent RAG ("Chat with Retrieved Precedents")**:
   - Provides an in-session contextual dialog interface grounded strictly within the factual record and retrieved judicial precedents of that specific matter.
   - Injects canonical Indian Kanoon IDs, citations, and ratio paragraphs directly into the prompt context.
   - Anti-hallucination guardrail: Mandates explicit citation pills (`[kanoonId:title]`) or states lack of authoritative support.
   - Generates contextual follow-up inquiry suggestions (e.g., distinguishing grounds, anticipatory bail exceptions).
   - Endpoint: `POST /api/v1/research/{sessionId}/chat`.

4. **JurisConsult AI Workbench & Omnipresent Copilot**:
   - Built a comprehensive dual-mode legal AI conversational system:
     - **Dedicated Legal AI Workbench** (`/chat`): Full-screen command center featuring session binder selection, research matter context injection, and structured question starters categorized into *Bail & Criminal Procedure*, *BNS & Statutory Transition*, *Constitutional Writs*, and *Commercial Injunctions*.
     - **Omnipresent Floating Copilot** (`FloatingCopilot.tsx`): Globally accessible floating widget and slide-over side panel mounted across all application routes in `AppShell.tsx`, allowing advocates to interrogate precedents without navigating away.
   - Endpoint: `POST /api/chat`, `GET /api/chat/starters`.

5. **Runtime & Infrastructure Resilience**:
   - **Non-Blocking Celery & Redis Health Probe**: Implemented `is_broker_reachable(timeout_seconds=0.2)` in `backend/app/workers/celery_app.py` and dispatched background tasks with `apply_async(..., retry=False)`. Prevents 90-second connection timeout hangs when Redis is offline during local evaluation.
   - **Environment Variable Dual-Compatibility**: Configured Pydantic `AliasChoices` in `backend/app/core/config.py` supporting both `JWT_SECRET` / `JWT_SECRET_KEY` and `CORS_ORIGIN` / `CORS_ORIGINS`.
   - **Self-Hosted Cryptographic Auth**: Pure Python FastAPI JWT + bcrypt authentication using SQLite `verdictiq.db` with seeded academic test accounts (`advocate@verdictiq.com` and `demo@verdictiq.com`).

6. **Quality & Validation Metrics**:
   - **Integration & Unit Tests**: **40 / 40 passed (100%)** via `pytest` in 14.71s across authentication, Kanoon search, AI providers, Celery tasks, storage, and legal intelligence endpoints.
   - **Static Portal Build**: **24 pages generated** in 926ms via Astro v5.
   - **React Application Build**: **0 errors / 0 lint failures** via Vite 6 in 8.81s.

---

### Version 1.7.0 (2026-08-08) — Authority-First Legal Retrieval Engine Overhaul
- **Authority-First WLPI Reranker**: Formulated the Weighted Legal Precedent Authority Index: 30% Court Authority, 25% Legal Issue Match, 20% Statutory Overlap, 20% Fact Vector Cosine Similarity, and 5% Recency Decay.
- **Landmark Precedent Injection Layer**: Integrated `LANDMARK_PRECEDENT_REGISTRY` mapping statutory provisions (`Sec 438 CrPC`, `Sec 482 CrPC`, `Sec 498A IPC`, `Consumer Protection Act`, `Sec 11 Arbitration Act`) directly to canonical Supreme Court Kanoon IDs.
- **Multi-Pass Parallel Kanoon Harvester**: Implemented query synthesis executing parallel Kanoon searches to build a candidate pool of 50–150 judgments deduplicated by Kanoon ID.
- **Explainability Layer**: Added explicit match rationale badges detailing the mathematical and legal factors contributing to rank.

### Version 1.6.0 (2026-08-08) — Self-Hosted Cryptographic Engine & Local PDF Processing
- **Self-Hosted PDF Extraction**: Embedded native PDF parser eliminating external CDN dependencies and third-party API exposure.
- **Dynamic CORS & Request Interception**: Implemented security middleware with dynamic origin reflection and request tracing.
- **Cache Invalidation Policy**: Added strict HTTP cache-control policies ensuring fresh client bundle delivery.

### Version 1.5.0 (2026-08-07) — Interactive Visualization & Analysis Suite
- **Precedent Citation Graph**: Visualized citation topology (`FOLLOWED`, `REFERRED`, `DISTINGUISHED`, `OVERRULED`).
- **Precedent Risk Analyzer**: Automated vulnerability scoring (0–100) identifying opposing authorities and formulating distinguishing counter-arguments.
- **Side-by-Side Case Comparison**: Multi-metric comparative analysis between retrieved judgments and the user's factual brief.

---

## 2. Academic & Engineering Research Roadmap

### Phase 3: Domain-Specific Fine-Tuned Models & Indic Legal NLP (Q4 2026)
- **Domain Fine-Tuning**: Benchmark open-weight LLMs (Llama 3.3 70B vs. Mistral Large) fine-tuned on Indian Supreme Court judgments using LoRA/QLoRA.
- **Multilingual Judgments**: Extend extraction support to bilingual High Court judgments (Hindi, Tamil, Marathi) using IndicBERT and NLLB.
- **High-Density Vector Store**: Integrate Qdrant / Milvus for sub-5ms semantic indexing across 500,000+ full-text Indian Kanoon decisions.

### Phase 4: Judicial Bench Evolution & Overruling Detection (Q1 2027)
- **Bench Strength Precedence Engine**: Graph algorithm mapping Constitution Bench (5+ judges) decisions automatically superseding 2-judge or 3-judge division benches.
- **Automated Overruling Timeline**: Visual chronological timeline tracing whether a ratio has suffered implied or express overruling by subsequent larger benches.
- **Automated Pleading Compliance Checker**: Static analysis of draft court submissions against Supreme Court Practice & Procedure Rules 2013 and High Court Original Side Rules.
