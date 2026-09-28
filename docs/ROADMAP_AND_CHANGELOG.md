# LawAssist.ai — Product Roadmap & Changelog

## 1. Release History & Changelog

### Version 1.7.0 (2026-08-08) — Authority-First Legal Retrieval Engine Overhaul (Indian Kanoon First)
- **Authority-First WLPI Reranker**: Replaced generic vector similarity with Weighted Legal Precedent Authority Index formula: **30% Court Authority**, **25% Legal Issue Match**, **20% Statutory Overlap**, **20% Fact Vector Cosine Similarity**, and **5% Recency Decay**. Supreme Court Constitution Benches (`1.00`) rank at the top regardless of minor textual variations.
- **Landmark Precedent Injection Layer**: Created `LANDMARK_PRECEDENT_REGISTRY` mapping statutory provisions (`Sec 438 CrPC`, `Sec 482 CrPC`, `Sec 498A IPC`, `Consumer Protection Act`, `Sec 11 Arbitration Act`) directly to canonical Supreme Court Kanoon IDs (*Sushila Aggarwal*, *Gurbaksh Singh Sibbia*, *Arnesh Kumar*, *P. Chidambaram*, *Bhajan Lal*, *LDA v. MK Gupta*, *SBP & Co.*). Canonical landmarks are automatically injected into candidate harvesting pools.
- **Multi-Pass Parallel Kanoon Harvester**: Generates 10–15 specialized statutory, issue, and precedent queries per matter. Executes parallel Kanoon search calls to build a deep candidate pool of **50–150 unique judgments** deduplicated by `kanoonId`.
- **Explainability Layer**: Added explicit match rationale badges (`why_it_matches` column in D1 `judgments` table) displaying reasons for rank: `✓ Supreme Court Authority (30% Weight) • ✓ Statutory Overlap (438) • ✓ WLPI Match Index: 92% • ✓ Factual & Legal Issue Alignment`.
- **Zero Generic AI Fallbacks**: Removed all static legal text placeholders. Returns `"Unable to determine reliably from retrieved legal materials."` and logs `HALLUCINATION_PREVENTION_TRIGGER` to D1 `audit_logs` whenever data is unavailable.
- **Dynamic CORS & Citation Graph Alignment**: Resolved W3C CORS credentials preflight blocks with dynamic origin reflection and aligned D1 column schemas for `citation_nodes` and `citation_edges`.

### Version 1.6.0 (2026-08-08) — Clerk Authentication & Self-Hosted PDF Engine
- **Clerk Auth Infrastructure Integration**: Replaced legacy authentication with Clerk Authentication (`@clerk/clerk-react` and `@clerk/backend`). Added safe Base64URL JWT payload decoding and live `window.Clerk.session.getToken()` request interceptor to prevent token expiration 401 errors.
- **Self-Hosted PDF Text Extractor**: Copied `pdf.worker.min.mjs` directly to `app/public/pdf.worker.min.mjs` and updated `pdfExtractor.ts` to serve `/pdf.worker.min.mjs` locally from origin, eliminating external CDN dependencies, version mismatches, and CORS blocks.
- **Automatic D1 User Provisioning**: Added seamless fallback user creation in Cloudflare D1 with 100 free research credits allocated upon first login.
- **Cache Invalidation Policy**: Added `Cache-Control: no-cache, no-store, must-revalidate` in `app/public/_headers` to ensure browsers instantly fetch fresh production JS chunks.

### Version 1.5.0 (2026-08-07) — Phase 1.5 Legal AI Workbench
- **AI Research Copilot (`/research/copilot`)**: Multi-query Indian Kanoon strategy generator, issue extraction, and research memo synthesis (`POST /api/copilot/start`).
- **Interactive Citation Graph (`/research/:id/citation-graph`)**: Precedent relationship network (`CITED`, `FOLLOWED`, `REFERRED`, `DISTINGUISHED`, `OVERRULED`).
- **AI Draft Generator (`/research/:id/draft`)**: Automated legal pleading draft creation (Legal Notice, Consumer Complaint, Written Statement, Writ Petition, Bail Application) with HTML/R2 export (`POST /api/drafts/generate`).
- **Precedent Risk Analyzer (`/research/:id/risk-analysis`)**: Vulnerability risk score (0-100), supporting vs contrary authorities, and distinguishing counter-arguments.
- **Case Comparison Workspace (`/research/:id/compare`)**: Side-by-side match percentages for Fact Similarity, Issue Similarity, Legal Ratio Overlap, and Overall Match.
- **D1 Schema Migration `0004_flagship_features.sql`**: Added 6 new tables (`copilot_sessions`, `draft_generations`, `citation_nodes`, `citation_edges`, `risk_analyses`, `case_comparisons`).

### Version 1.1.0 (2026-08-07) — 100% Cloudflare Native Migration & Enterprise Admin Portal
- **Cloudflare Edge Infrastructure**: Migrated backend from legacy Python stack to Cloudflare Workers + Hono + D1 SQLite + KV Cache + R2 Storage + Workers AI Gemma 4 & bge-large + Cloudflare Queues.
- **Enterprise Admin Portal (`/admin/*`)**: Built admin console with User Metrics, Research Analytics, MRR Revenue, Credit Adjustments, API Telemetry, Edge System Health, and Audit Logs.
- **Credit Transactions Ledger**: Added `user_credits` and `credit_transactions` tables with audit logging.

---

## 2. Future Development Roadmap

### Phase 2: Enterprise Firm Collaboration & Multi-Tenancy (Q4 2026)
- **Law Firm Workspaces**: Multi-user firm accounts with role-based access control (Partner, Senior Associate, Junior Associate, Intern).
- **Shared Research Collections**: Team-wide judgment bookmark collections, notes, and draft templates.
- **Durable Objects SSE Hub**: Real-time collaborative document editing and live research progress notifications using Cloudflare Durable Objects.

### Phase 3: Regional Language Models & Voice Workbench (Q1 2027)
- **Multilingual Support**: Hindi, Tamil, Telugu, Marathi, and Bengali legal translation and summary extraction.
- **Voice Research Workbench**: Real-time voice note transcription for court arguments using Cloudflare Workers AI Whisper.
- **Cloudflare Vectorize**: Distributed vector database integration for sub-5ms semantic precedent searching across 5M+ High Court judgments.
