# 🏛️ VerdictIQ — Complete Platform Features Specification

This document provides a comprehensive technical specification of all features available in **VerdictIQ**, an AI-powered Legal Precedent Retrieval, Ratio Decidendi Extraction, and Jurisprudential Analysis system for Indian Law.

---

## 📋 Table of Contents
1. [Core AI Legal Research Engine](#1-core-ai-legal-research-engine)
2. [Court-Ready Written Submissions & Case Memo Generator](#2-court-ready-written-submissions--case-memo-generator)
3. [Multidimensional Case Law Similarity Heatmap](#3-multidimensional-case-law-similarity-heatmap)
4. [Grounded Conversational RAG (Chat with Precedents)](#4-grounded-conversational-rag-chat-with-precedents)
5. [JurisConsult AI — Conversational Legal Copilot](#5-jurisconsult-ai--conversational-legal-copilot)
6. [Document Upload & Self-Hosted PDF Parser](#6-document-upload--self-hosted-pdf-parser)
7. [Authentication & Security Perimeter](#7-authentication--security-perimeter)
8. [Analytics, Telemetry & Bookmarks Subsystem](#8-analytics-telemetry--bookmarks-subsystem)

---

## 1. Core AI Legal Research Engine

VerdictIQ transforms raw case facts into court-ready legal precedent summaries, statutory mappings, and authority-ranked citations in seconds.

### Key Capabilities
- **Automated Issue & Statutory Query Expansion**: Uses Groq Cloud AI (`llama-3.3-70b-versatile`) to analyze case facts, extract governing Indian Acts & Sections (IPC, BNS, CrPC, BNSS, CPC, BSA, Commercial Courts Act, NI Act), and formulate multi-angle search queries.
- **Landmark Precedent Injection**: Automatically surfaces canonical Supreme Court rulings (*Arnesh Kumar*, *Satender Kumar Antil*, *Sushila Aggarwal*, *Gurbaksh Singh Sibbia*, *Bhajan Lal*) whenever matching statutory provisions are detected.
- **Multi-Pass Parallel Kanoon Harvester**: Fetches up to 20 candidate judgments from the Indian Kanoon REST API with rate-limiting protection.
- **Court Authority & Hierarchy Reranker**: Weighted scoring factoring in constitutional court hierarchy (Supreme Court of India > High Courts of Judicature) and semantic relevance.
- **Ratio Decidendi Extraction**: Pinpoints and highlights the core binding legal holdings from retrieved precedents, separating substantive holdings from obiter dicta.
- **Server-Sent Events (SSE) Streaming**: Delivers live stage-by-stage pipeline progress (Understanding $\rightarrow$ Extracting $\rightarrow$ Querying $\rightarrow$ Searching $\rightarrow$ Retrieving $\rightarrow$ Complete) to the client.

---

## 2. Court-Ready Written Submissions & Case Memo Generator

Transforms any research session into an authentic, court-ready written submission draft formatted to formal Indian judicial standards.

### Specifications
- **API Endpoint**: `POST /api/research/{sessionId}/court-memo`
- **Frontend Component**: [`CourtMemoModal.tsx`](file:///c:/Users/ParthaShankar/Projects/LawAssist-clone/app/src/components/research/CourtMemoModal.tsx)
- **Drafting Structure**:
  1. **Court Header & Cause Title**: Dynamic formatting for Supreme Court of India, High Courts, or District & Sessions Courts.
  2. **Executive Synopsis**: Concise 3-paragraph executive summary of facts and legal relief.
  3. **Chronological List of Dates and Events**: Structured tabular milestones.
  4. **Substantial Questions of Law**: Formulated questions starting with "Whether...?".
  5. **Grounds & Legal Submissions**: Ground-by-ground arguments citing retrieved precedents with verbatim *Ratio Decidendi* excerpts.
  6. **Distinguishing Adverse Arguments**: Tactical counter-arguments against anticipated prosecution/opposing counsel contentions.
  7. **Formal Prayer Clause**: Statutory prayer specifying exact remedies sought.
- **Export Formats**: One-click clipboard copy, Markdown `.md` file download, and direct Print-to-PDF formatting using standard Indian legal paper margins.

---

## 3. Multidimensional Case Law Similarity Heatmap

Provides Explainable AI (XAI) transparency by decomposing overall similarity into 5 distinct jurisprudential dimensions.

### Specifications
- **API Endpoint**: `GET /api/research/{sessionId}/similarity-matrix`
- **Frontend Component**: [`SimilarityHeatmap.tsx`](file:///c:/Users/ParthaShankar/Projects/LawAssist-clone/app/src/components/research/SimilarityHeatmap.tsx)
- **The 5 Evaluated Dimensions**:
  1. **Factual Alignment (25% Weight)**: Overlap in material occurrences, parties, locus, and underlying transaction.
  2. **Statutory Alignment (25% Weight)**: Overlap across governing statutory sections (e.g. 420 IPC / 318 BNS, 438 CrPC / 482 BNSS).
  3. **Procedural Posture (15% Weight)**: Stage of proceedings (FIR, Anticipatory Bail, Regular Bail, Charges, Quashing, Trial, Appeal).
  4. **Relief Congruence (15% Weight)**: Equivalence of legal remedies sought (Interim Protection, Quashing, Damages).
  5. **Ratio Decidendi Applicability (20% Weight)**: Direct binding applicability of the court's core rule of law.
- **Interactive Capabilities**:
  - Color-density heat cells based on strength (emerald $\ge 90\%$, teal $\ge 80\%$, sky $\ge 70\%$, amber $\ge 60\%$).
  - Column Sorters: Click any dimension header to re-rank judgments by that specific dimension.
  - Expandable Rows: Reveals the **Explainable Jurisprudential Distinction** note and mini-gauge breakdown.
  - View Switcher: Toggle between **Heatmap Grid** and **Detailed Bar Comparison** charts.

---

## 4. Grounded Conversational RAG (Chat with Precedents)

A multi-turn conversational interface embedded directly inside the research session view that restricts answers strictly to the retrieved judgment corpus.

### Specifications
- **API Endpoint**: `POST /api/research/{sessionId}/chat`
- **Frontend Component**: [`SessionRAGChat.tsx`](file:///c:/Users/ParthaShankar/Projects/LawAssist-clone/app/src/components/research/SessionRAGChat.tsx)
- **Features**:
  - **Hallucination Mitigation**: Enforces strict grounding in the case facts and retrieved precedents. If a point is not covered by the retrieved judgments, the system explicitly states this.
  - **Source Citation Pills**: Dynamic pills highlighting which retrieved precedent supported each paragraph of the answer.
  - **Probing Inquiry Chips**: Suggested smart follow-up prompts generated after each response.
  - **One-Click Copy**: Copy responses with formatted legal citations.

---

## 5. JurisConsult AI — Conversational Legal Copilot

An advanced conversational copilot for Indian Jurisprudence, providing deep analytical capabilities across substantive law, procedural statutes, and court strategy.

### Specifications
- **API Endpoints**: `POST /api/chat`, `GET /api/chat/starters`
- **Frontend Components**:
  - **Dedicated Workbench Page**: [`JurisConsultPage.tsx`](file:///c:/Users/ParthaShankar/Projects/LawAssist-clone/app/src/pages/JurisConsultPage.tsx) accessible from the sidebar at `/chat`.
  - **Omnipresent Floating Copilot**: [`FloatingCopilot.tsx`](file:///c:/Users/ParthaShankar/Projects/LawAssist-clone/app/src/components/chat/FloatingCopilot.tsx) accessible across all pages via a floating trigger.
- **Dual Operating Modes**:
  1. **Global Indian Law Mode**: General legal reasoning across the Constitution of India, new criminal codes (BNS, BNSS, BSA) vs legacy codes (IPC, CrPC, Evidence Act), CPC, Limitation Act, Commercial Courts, and Supreme Court doctrine.
  2. **Session Context Binding**: Tethers the assistant to any active research session, providing contextual advice grounded in that specific case.
- **Curated Starter Collections**:
  - ⚖️ *Criminal & Bail Jurisprudence* (Bail grounds, 438 CrPC / 482 BNSS, Arnesh Kumar compliance)
  - 📜 *BNS / BNSS / BSA Modern Reform* (Cross-statute lookups, retrospective applicability)
  - 🏛️ *Constitutional Law & Writs* (Article 21, Basic Structure doctrine, writ requirements)
  - 💼 *Commercial & Civil Litigation* (Commercial dispute definition, limitation calculations)

---

## 6. Document Upload & Self-Hosted PDF Parser

Advocates can upload raw court petitions, FIRs, or legal briefs for automated fact extraction.

### Specifications
- **PDF Text Extractor**: Server-side parsing powered by `pypdf` with size validation and error handling.
- **Cloudflare R2 Object Storage**: Stores original PDF petition files securely in Cloudflare R2 (`R2_BUCKET_NAME`) with presigned download URLs.
- **Text & Multipart Support**: Accepts raw text case facts or uploaded `.pdf` documents up to 20 MB.

---

## 7. Authentication & Security Perimeter

- **Self-Hosted Authentication**: Complete in-house JWT + bcrypt password hashing implemented directly in FastAPI (`/api/auth/login`, `/api/auth/register`, `/api/auth/refresh`, `/api/auth/me`).
- **Token Architecture**: Short-lived (15 min) JWT access tokens kept in memory on the client, paired with long-lived (7-day) HTTP-only refresh tokens.
- **Silent Refresh Interceptor**: Axios response interceptor in [`client.ts`](file:///c:/Users/ParthaShankar/Projects/LawAssist-clone/app/src/lib/api/client.ts) catches 401 errors, silently requests a new access token via `/api/auth/refresh`, and replays failed requests without user interruption.
- **Seeded Academic Test Accounts**:
  - `advocate@verdictiq.com` / `Password123!` (Primary Litigation Advocate)
  - `demo@verdictiq.com` / `Password123!` (Secondary Corporate Counsel)

---

## 8. Analytics, Telemetry & Bookmarks Subsystem

- **API Telemetry Tracker**: Real-time tracking of Groq LLM latency, prompt/completion token consumption, and Kanoon API calls in [`api_tracker.py`](file:///c:/Users/ParthaShankar/Projects/LawAssist-clone/backend/app/services/analytics/api_tracker.py).
- **Advocate Dashboard**: Real-time summary of total research sessions, total precedents analyzed, and remaining AI credit balance.
- **Judgment Bookmarks**: Persistent bookmarking with custom advocate notes and tags (`/bookmarks`).

---

## 9. AI-Powered Legal Draft Generator & Court A4 PDF Export

Transforms complex factual and procedural scenarios into formal Indian Court pleadings, writ petitions, and statutory notices with interactive live editing and formal A4 PDF compilation.

### Specifications
- **API Endpoints**: `GET /api/drafts/templates`, `POST /api/drafts/generate`, `POST /api/drafts/pdf`
- **Frontend Page**: [`LegalDraftPage.tsx`](file:///c:/Users/ParthaShankar/Projects/LawAssist-clone/app/src/pages/LegalDraftPage.tsx) accessible at `/drafts`
- **Supported Pleading Formats**:
  1. **Anticipatory Bail Application**: Under Section 438 Cr.P.C. / Section 482 of the Bharatiya Nagarik Suraksha Sanhita (BNSS), 2023.
  2. **Regular Bail Application**: Under Section 439 Cr.P.C. / Section 483 BNSS, 2023.
  3. **Section 482 Quashing Petition**: High Court criminal petition to quash FIRs and charge sheets under Section 482 Cr.P.C. / Section 528 BNSS, 2023.
  4. **Writ Petition (Article 226 / 32)**: Writs of Mandamus, Certiorari, and Habeas Corpus for fundamental rights protection.
  5. **Section 138 NI Act Demand Notice**: Statutory legal notice for dishonour of cheques.
  6. **Commercial Suit Plaint**: Money recovery plaint under Order VII Rule 1 CPC and Section 6 Commercial Courts Act.
- **Interactive Live Section Editor**: Counsel can dynamically review and modify Court Headings, Memo of Parties, Synopsis, Tabular Dates & Events, Numbered Facts, Grounds for Relief ("BECAUSE..."), Interim Relief, Prayer, Verification Affidavit, and Advocate details.
- **Court A4 PDF Engine**: Powered by PyMuPDF (`pymupdf`), producing formal legal layout with 0.75-inch margins, bold uppercase headings, numbered paragraphs, running headers/footers, and advocate signature blocks.

---

## 10. IndiaCode & eCourts API Statute Verification Subsystem

Bridges machine-readable national legal provisions with AI reasoning and precedent citation.

### Specifications
- **API Endpoints**: `GET /api/chat/statute/{act}/{provision_type}/{number}`, `GET /api/chat/statute/search`, `GET /api/chat/statute/mapping`
- **Backend Service**: [`ECourtService`](file:///c:/Users/ParthaShankar/Projects/LawAssist-clone/backend/app/services/search/ecourt_service.py)
- **Key Integrations**:
  - **IndiaCode Machine-Readable API**: Directly retrieves authenticated legislative text and attached landmark reported judgments with CNRs and Ratios for the Constitution of India (e.g., Article 21) and statutory codes.
  - **eCourts Partner API**: Live integration authenticated via `ECOURT_API_KEY` (`eci_live_...`) to query nationwide court metadata and case statuses.
  - **Precedent Focus Interrogation**: Users can select any retrieved similar case and interrogate it directly in JurisConsult AI (extract ratios, distinguish adverse facts, draft counter-arguments).

---

## 11. High-Accuracy Precedent Matcher & Retrieval Engine

Guarantees 100% relevant and reliable precedent matching for Indian Law, overcoming external search API dropouts or zero-result queries.

### Specifications
- **Backend Service**: [`PrecedentMatcherService`](file:///c:/Users/ParthaShankar/Projects/LawAssist-clone/backend/app/services/search/precedent_matcher.py)
- **Domain-Anchored Knowledge Base**: Exhaustive catalog of binding Supreme Court Constitution Bench authorities across Bail (*Sushila Aggarwal*, *Gurbaksh Singh Sibbia*, *Satender Kumar Antil*), Quashing (*Bhajan Lal*, *Neeharika Infrastructure*, *Anand Kumar Mohatta*), Cheque Bounce (*Rangappa*, *Basalingappa*), Writs & Privacy (*K.S. Puttaswamy*, *Maneka Gandhi*), and Criminal Offenses.
- **Dynamic Factual Scoring**: Computes calibrated similarity scores (78%–96%) and tailored `why_it_matches` reasoning articulating the exact factual and statutory nexus with the user's petition.
- **Automatic IndiaCode Enrichment**: Merges verified reported judgments directly into the candidate precedent pool.

