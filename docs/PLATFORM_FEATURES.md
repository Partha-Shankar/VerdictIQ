# 🏛️ LawAssist.ai — Complete Platform Features Guide

This document provides a comprehensive specification of all features available in **LawAssist.ai**, the AI-powered Legal Research Platform & Workbench built for Indian Advocates, Judicial Clerks, Corporate Counsel, and Legal Researchers.

---

## 📋 Table of Contents
1. [Core AI Legal Research Engine](#1-core-ai-legal-research-engine)
2. [Document Upload & Self-Hosted PDF Parser](#2-document-upload--self-hosted-pdf-parser)
3. [Flagship Legal AI Workbench (Phase 1.5)](#3-flagship-legal-ai-workbench-phase-15)
   - [AI Research Copilot](#31-ai-research-copilot-researchcopilot)
   - [Interactive Citation Graph](#32-interactive-citation-graph-researchidcitation-graph)
   - [AI Pleading Draft Generator](#33-ai-pleading-draft-generator-researchiddraft)
   - [Precedent Risk Analyzer](#34-precedent-risk-analyzer-researchidrisk-analysis)
   - [Case Comparison Workspace](#35-case-comparison-workspace-researchidcompare)
4. [Enterprise Admin Console](#4-enterprise-admin-console-admin)
5. [Authentication & Security Perimeter](#5-authentication--security-perimeter)
6. [Cloudflare Edge Architecture & Data Persistence](#6-cloudflare-edge-architecture--data-persistence)

---

## 1. Core Authority-First AI Legal Research Engine

LawAssist.ai transforms raw case facts into court-ready legal precedent summaries and authority-ranked citations in seconds.

### Key Capabilities
- **Automated Issue & Statutory Query Expansion**: Uses `@cf/google/gemma-4-26b-a4b-it` to analyze case facts, extract governing Indian Acts & Sections (IPC, BNS, CrPC, BNSS, CPC, Evidence Act, Commercial Courts Act, RERA, Consumer Protection Act, Arbitration Act, etc.), and generate 10–15 multi-angle Kanoon search queries.
- **Landmark Precedent Injection Layer**: Curated statutory landmark registry (`LANDMARK_PRECEDENT_REGISTRY`) that automatically injects canonical Supreme Court precedents (*Sushila Aggarwal*, *Gurbaksh Singh Sibbia*, *Arnesh Kumar*, *P. Chidambaram*, *Bhajan Lal*, *LDA v. MK Gupta*, *SBP & Co.*) into candidate harvesting pools whenever matching statutory sections are detected.
- **Multi-Pass Parallel Kanoon Harvester**: Executes parallel multi-pass searches across expanded queries to build candidate pools of **50–150 unique judgments** deduplicated by `kanoonId`.
- **Authority-First WLPI Reranking Engine**: Reranks candidate judgments using the **Weighted Legal Precedent Authority Index (WLPI)**: **30% Court Authority** (Supreme Court Constitution Bench = 1.00 down to 0.50), **25% Legal Issue Match**, **20% Statutory Overlap**, **20% Fact Vector Cosine Similarity** (`bge-large-en-v1.5`), and **5% Recency Decay**.
- **Explainability Layer**: Renders explicit match rationale badges (`why_it_matches` column in D1 `judgments` table) displaying reasons for rank: `✓ Supreme Court Authority (30% Weight) • ✓ Statutory Overlap (438) • ✓ WLPI Match Index: 92% • ✓ Factual & Legal Issue Alignment`.
- **Zero Generic AI Fallbacks**: Strictly eliminates static legal filler strings. Outputs `"Unable to determine reliably from retrieved legal materials."` and logs `HALLUCINATION_PREVENTION_TRIGGER` events to `audit_logs`.

---

## 2. Document Upload & Self-Hosted PDF Parser

Advocates can upload raw court petitions, FIRs, lower court orders, or contract documents for instant AI processing.

### Key Capabilities
- **Self-Hosted PDF Text Extractor**: Browser-side PDF text parsing powered by `pdfjs-dist` with a self-hosted worker (`/pdf.worker.min.mjs`). Extracts up to 50,000 characters without sending file data to external third-party CDNs, eliminating CORS and version-mismatch errors.
- **Cloudflare R2 Object Storage**: Stores original PDF petition files securely in Cloudflare R2 (`R2_DOCS`) with zero egress fees.
- **Multipart & JSON Payload Support**: Hono backend accepts client-side extracted text (JSON) or raw file bytes (multipart/form-data with 25MB limit and `%PDF-` magic byte validation).
- **Audio Voice Notes Transcription**: Converts voice notes recorded by advocates into text using Cloudflare Workers AI Whisper speech-to-text.

---

## 3. Flagship Legal AI Workbench (Phase 1.5)

### 3.1 AI Research Copilot (`/research/copilot`)
An interactive AI assistant that acts as a junior legal associate to brainstorm research strategies.
- Multi-query search strategy formulation.
- Natural language research memo synthesis.
- Persisted in D1 `copilot_sessions` table.

### 3.2 Interactive Citation Graph (`/research/:id/citation-graph`)
A visual network visualizer mapping judicial precedent relationships.
- Classifies citations into 5 relationship types: `CITED`, `FOLLOWED`, `REFERRED`, `DISTINGUISHED`, and `OVERRULED`.
- Interactive node expansion and ratio inspection.
- Persisted in D1 `citation_nodes` and `citation_edges` tables.

### 3.3 AI Pleading Draft Generator (`/research/:id/draft`)
Generates court-ready legal pleading drafts formatted for Indian judicial filing standards.
- Supported Draft Types: **Legal Notice**, **Consumer Complaint**, **Written Statement**, **Writ Petition**, and **Bail Application**.
- Custom advocate instructions and precedent citation injection.
- Export options: Copy formatted text, download HTML, or upload to R2 (`draft_generations` table).

### 3.4 Precedent Risk Analyzer (`/research/:id/risk-analysis`)
Analyzes adverse judicial precedents and calculates case vulnerability.
- Vulnerability Risk Score (0 to 100).
- Categorizes supporting vs contrary judicial authorities.
- Synthesizes counter-arguments and distinguishing points for court oral submissions (`risk_analyses` table).

### 3.5 Case Comparison Workspace (`/research/:id/compare`)
Side-by-side comparison of user case facts against specific precedents.
- Match percentages across 4 dimensions: **Fact Similarity**, **Issue Overlap**, **Ratio Overlap**, and **Overall Match**.
- Highlights key distinguishing facts (`case_comparisons` table).

---

## 4. Enterprise Admin Console (`/admin/*`)

Protected enterprise console for platform administrators and firm managers.

### Modules
- **Admin Dashboard (`/admin/dashboard`)**: Platform MRR, total users, total research sessions, and credit usage analytics.
- **User Management (`/admin/users`)**: Searchable advocate grid, role promotion (`USER` $\rightarrow$ `ADMIN`), manual credit adjustments, and account status toggles.
- **API Telemetry (`/admin/apis`)**: Real-time telemetry monitoring Indian Kanoon API calls, Workers AI token consumption, and auth response latencies.
- **Edge System Health (`/admin/system-health`)**: Live status indicators for Cloudflare D1, KV, R2, Queues, and Workers AI.
- **Audit Log Viewer (`/admin/audit-logs`)**: Immutable security audit trail logging every admin action, role change, and credit modification (`audit_logs` table).

---

## 5. Authentication & Security Perimeter

- **Clerk Authentication Integration**: Powered by `@clerk/clerk-react` on frontend and `@clerk/backend` on Hono Worker.
- **Bot Protection**: Cloudflare Turnstile CAPTCHA integrated on sign-up pages.
- **Dynamic Token Injection**: Axios request interceptor automatically calls `window.Clerk.session.getToken()` on every outgoing API request, ensuring fresh unexpired JWTs.
- **Render Barrier**: `AuthContext` holds UI rendering until token acquisition completes, preventing unauthenticated 401 API calls.
- **Safe Base64URL JWT Decoder**: Hono worker auth middleware safely decodes Base64URL JWT payloads (`-` $\rightarrow$ `+`, `_` $\rightarrow$ `/`) to prevent `atob` DOMExceptions.
- **Auto User Provisioning**: Automatic user creation in Cloudflare D1 with **100 initial free research credits** allocated on first login.

---

## 6. Cloudflare Edge Architecture & Data Persistence

| Resource | Service Name | Role |
| :--- | :--- | :--- |
| **Relational Database** | Cloudflare D1 (`lawassist_db`) | 17 tables storing users, sessions, judgments, drafts, citations, risk analyses, comparisons, and audit logs. |
| **Edge Key-Value Cache** | Cloudflare KV (`KV_CACHE`) | 30-day SHA-256 Kanoon search cache & real-time SSE progress polling. |
| **Object Storage** | Cloudflare R2 (`R2_DOCS`) | Zero-egress bucket storing PDF petitions, extracted text, and exported drafts. |
| **Task Queue** | Cloudflare Queues (`law-research-queue`) | Asynchronous processing queue with Dead Letter Queue (`law-research-dlq`) fallback. |
| **AI Inference** | Cloudflare Workers AI | Co-located GPU inference for `@cf/google/gemma-4-27b-it` and `@cf/baai/bge-large-en-v1.5`. |

---

*Documentation updated as of version 1.6.0.*
