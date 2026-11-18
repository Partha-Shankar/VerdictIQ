# VerdictIQ — AI & Processing Pipeline Specification

## 1. AI Provider Abstraction Architecture

To ensure zero vendor lock-in and high reliability, all LLM inference in VerdictIQ adheres to the abstract `AIProvider` contract defined in [`backend/app/services/ai/base.py`](file:///c:/Users/ParthaShankar/Projects/LawAssist-clone/backend/app/services/ai/base.py).

```python
class AIProvider(ABC):
    @property
    @abstractmethod
    def provider_name(self) -> str: ...

    @abstractmethod
    async def generate(self, request: AIRequest) -> AIResponse: ...

    async def complete(self, request: AIRequest) -> AIResponse:
        return await self.generate(request)
```

### Underlying Implementation: GroqProvider
The primary production implementation [`GroqProvider`](file:///c:/Users/ParthaShankar/Projects/LawAssist-clone/backend/app/services/ai/groq_provider.py) utilizes Groq's high-speed LPU inference engine:
- **Primary Model**: `llama-3.3-70b-versatile` (State-of-the-art open weights model with 128k context window).
- **Fallback Model**: `llama-3.1-8b-instant` (Automatic fallback on rate limits or service degradation).
- **Temperature Configuration**: Set to `0.10`–`0.15` across all legal endpoints to enforce factual consistency, strict statutory alignment, and eliminate creative hallucinations.
- **Latency & Cost Telemetry**: Monitored on every completion call and recorded into `ApiTrackerService`.

---

## 2. Six-Stage Asynchronous Research Pipeline

```mermaid
flowchart TD
    Facts["Case Facts / PDF Upload"] --> Understanding["Stage 1: Fact Understanding (10%)"]
    Understanding --> Extracting["Stage 2: Legal Issue & Section Extraction (25%)"]
    Extracting --> Querying["Stage 3: Multi-Perspective Query Formulation (40%)"]
    Querying --> Searching["Stage 4: Indian Kanoon Precedent Harvesting (60%)"]
    Searching --> Ranking["Stage 5: Court Authority & Relevance Reranking (80%)"]
    Ranking --> Summarizing["Stage 6: Ratio Decidendi Extraction & Synthesis (100%)"]
    Summarizing --> DB[(Persist Session & Judgments in DB)]
    Summarizing -.->|SSE Events| Client[React Client UI]
```

1. **Stage 1 (Understanding, 10%)**: Validates case facts, extracts party relationships, procedural background, and core dispute.
2. **Stage 2 (Extracting, 25%)**: Extracts governing Indian statutes (IPC/BNS, CrPC/BNSS, Evidence/BSA, CPC, NI Act, Commercial Courts Act), specific legal sections, and keywords.
3. **Stage 3 (Querying, 40%)**: Translates legal issues into 5–10 Boolean and natural language search queries optimized for the Indian Kanoon search index.
4. **Stage 4 (Searching, 60%)**: Queries Indian Kanoon REST API with rate-limiting compliance (30 req/min), fetching up to 20 candidate judgments.
5. **Stage 5 (Ranking, 80%)**: Reranks precedents using judicial court hierarchy (Supreme Court Constitution Bench > Division Bench > High Court) and semantic relevance.
6. **Stage 6 (Summarizing, 100%)**: Extracts *Ratio Decidendi*, headnotes, and key quote excerpts from top retrieved judgments, persisting records and firing a `complete` SSE event.

---

## 3. Legal Intelligence Subsystem Pipelines

In addition to the initial 6-stage ingestion pipeline, [`LegalIntelligenceService`](file:///c:/Users/ParthaShankar/Projects/LawAssist-clone/backend/app/services/legal_intel_service.py) provides 4 on-demand cognitive pipelines:

### A. Court-Ready Written Submissions Pipeline
- **Method**: `generate_court_memo(session, court_type, party_side)`
- **Prompt Strategy**: Few-shot prompt conditioning modeling the persona of a Supreme Court Senior Advocate.
- **Extraction Targets**:
  - Executive Synopsis (3 paragraphs)
  - Chronological List of Dates and Events (milestone table)
  - Substantial Questions of Law (starting with "Whether...?")
  - Ground-by-Ground Legal Submissions with cited precedent holding excerpts
  - Precedents Distinguished (rebuttals to anticipated adverse contentions)
  - Formal Prayer Clause
- **Offline Fallback**: Deterministic template fallback ensuring 100% test reliability and zero downtime when offline.

### B. Multidimensional Similarity Heatmap Pipeline
- **Method**: `compute_similarity_matrix(session)`
- **Algorithmic Weighting**:
  $$\text{Composite Score} = 0.25 S_{\text{factual}} + 0.25 S_{\text{statutory}} + 0.15 S_{\text{procedural}} + 0.15 S_{\text{relief}} + 0.20 S_{\text{ratio}}$$
- **Outputs**: Granular 5D scores for each retrieved precedent along with an **Explainable Jurisprudential Distinction** note describing why the precedent applies or diverges.

### C. Grounded Precedent Conversational RAG Pipeline
- **Method**: `chat_with_precedents(session, message, history)`
- **Retrieval Augmented Context**: Constructs a tight context boundary containing only the session's facts and top retrieved judgments.
- **Hallucination Prevention**: Explicit system prompt instruction: *If the retrieved precedents do not discuss a point, state clearly that it is not covered in the retrieved corpus.*
- **Attribution**: Matches and extracts cited precedent records into structured citation pills.

### D. JurisConsult AI Conversational Engine
- **Method**: `execute_jurisconsult(message, history, session, focus_precedent)`
- **Model**: Groq `llama-3.3-70b-versatile` with low temperature (0.15) and dynamic fallback.
- **Knowledge Base**:
  - Indian Constitutional Law & Supreme Court Landmark Rulings (e.g. Article 21, Article 14, Article 19, Article 32, Article 226)
  - The New Criminal Laws (BNS 2023, BNSS 2023, BSA 2023) and legacy codes (IPC, CrPC, Evidence Act)
  - Civil Procedure (CPC 1908 Orders & Rules), Specific Relief, Limitation Act 1963, Commercial Courts Act
- **Dual Context Mode & Precedent Focus**: Operates in Global Indian Law Mode, binds directly to an active research session's facts and judgments, or targets a specific similar case / focus precedent with deep ratio extraction.

### E. IndiaCode Statute & eCourts India API Integration
- **Service**: `ECourtService` (`backend/app/services/search/ecourt_service.py`)
- **Key Configuration**:
  - `ECOURT_API_KEY`: Authenticated partner Bearer token (`eci_live_...`) for `webapi.ecourtsindia.com`.
  - `INDIACODE_BASE_URL`: Machine-readable statute API (`https://indiacode.ecourtsindia.com/api/v1`).
- **Core Endpoints**:
  - `GET /constitution-of-india/article/{number}`: Returns authoritative Constitution text, heading, and reported landmark judgments attached to that Article with ratio decidendi and CNRs (e.g. Article 21 Protection of life and personal liberty).
  - `GET /{act}/section/{number}`: Machine-readable sections across Central and State Acts (BNS, BNSS, BSA, IPC, CrPC, CPC, NI Act).
  - `GET /mappings?from={act}&section={sec}`: Official transition crosswalks (e.g. IPC to BNS).
  - `GET /search?q={query}`: Full-text statute discovery.
  - `POST /api/partner/search`: Multi-court live case docket queries.
- **Grounding in Chatbot**:
  - Inquiries mentioning constitutional articles (e.g. Article 21) or statutory sections automatically trigger machine-readable provision harvesting.
  - Verbatim statutory text and attached reported judgments are injected into the Groq prompt and returned to the client as verified `statutoryProvisions` cards.
