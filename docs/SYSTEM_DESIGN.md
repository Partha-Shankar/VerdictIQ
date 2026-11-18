# VerdictIQ — System Design Documents

> All diagrams are sourced from [`VerdictIQ_Major_Project_Report.md`](file:///c:/Users/ParthaShankar/Projects/LawAssist-clone/major%20project%20docs/VerdictIQ_Major_Project_Report.md) and refined for correctness and clarity.

---

## 1. 🎭 Use Case Diagram

**Actors:**
- **Advocate / Researcher** — Primary user: searches, reads heatmaps, chats, downloads briefs
- **Judicial Law Clerk / Student** — Studies legal doctrine using the system
- **Legal Search Service** — External Indian Kanoon API (judgment database)
- **AI Inference Engine** — Groq Cloud Llama 3.3 70B (reasoning + drafting)

```mermaid
flowchart TD
    Advocate["👤 Advocate / Researcher"]
    Student["🎓 Law Clerk / Student"]
    SearchSvc["🔍 Legal Search Service\n(Indian Kanoon API)"]
    AIEngine["🤖 AI Inference Engine\n(Groq Llama 3.3 70B)"]

    subgraph VerdictIQ ["VerdictIQ Platform"]
        UC1(["UC-01\nEnter Case Facts\nor Upload PDF"])
        UC2(["UC-02\nExtract Legal Issues\n& Sections"])
        UC3(["UC-03\nRetrieve & Rank\nPrecedents"])
        UC4(["UC-04\nView 5D Similarity\nHeatmap"])
        UC5(["UC-05\nChat with Retrieved\nJudgments (RAG)"])
        UC6(["UC-06\nGenerate Court\nSubmissions"])
        UC7(["UC-07\nConsult JurisConsult\nAI Copilot"])
        UC8(["UC-08\nBookmark Precedent\nwith Custom Note"])

        UC1 -.->|"«include»"| UC2
        UC2 -.->|"«include»"| UC3
        UC3 -.->|"«enable»"| UC4
        UC3 -.->|"«enable»"| UC5
        UC3 -.->|"«enable»"| UC6
    end

    Advocate --> UC1
    Advocate --> UC4
    Advocate --> UC5
    Advocate --> UC6
    Advocate --> UC7
    Advocate --> UC8

    Student --> UC1
    Student --> UC4
    Student --> UC7

    UC3 <--> SearchSvc
    UC2 <--> AIEngine
    UC5 <--> AIEngine
    UC6 <--> AIEngine
    UC7 <--> AIEngine
```

### Use Case Descriptions

| UC | Name | Description |
|----|------|-------------|
| **UC-01** | Enter Case Facts / Upload PDF | User types case narrative or uploads FIR/petition. System validates and starts a new research session. |
| **UC-02** | Extract Legal Issues & Sections | AI reads the story and identifies IPC/BNS sections, the core dispute, and best search keywords. |
| **UC-03** | Retrieve & Rank Precedents | Background worker queries Indian Kanoon, downloads up to 20 judgments, ranks them Supreme Court first. |
| **UC-04** | View 5D Similarity Heatmap | Color-coded table shows Factual, Statutory, Procedural, Relief, and Rule-of-Law scores per judgment. |
| **UC-05** | Chat with Retrieved Judgments | Q&A strictly grounded in retrieved case texts — no hallucinations, with clickable citation pills. |
| **UC-06** | Generate Court Submissions | Drafts a complete court brief: synopsis, dates, questions of law, grounds, prayer clause. |
| **UC-07** | JurisConsult AI Copilot | Floating assistant for general Indian law Q&A — available from every page. |
| **UC-08** | Bookmark Precedent | Saves judgments with personal notes and custom collection tags. |

---

## 2. 🏗️ High Level Design (HLD)

### 2a. System Architecture Overview

```mermaid
flowchart TD
    subgraph UI ["1️⃣ User Interface — React 19 + Vite 6 + TypeScript"]
        FactInput["📝 Case Facts Input\n& Research Dashboard"]
        HeatmapUI["🌡️ 5D Similarity\nHeatmap Viewer"]
        ChatUI["💬 RAG Chat &\nJurisConsult Copilot"]
        MemoUI["📄 Court Submissions\nViewer & Exporter"]
    end

    subgraph Backend ["2️⃣ API & Logic Server — FastAPI + Python 3.12"]
        Gateway["FastAPI Gateway\n(REST + SSE)"]
        AuthSvc["Auth Service\n(JWT + bcrypt)"]
        IntelSvc["Legal Intelligence\nService"]
        RateLimiter["SlowAPI Rate\nLimiter"]
    end

    subgraph Workers ["3️⃣ Background Task Runner — Celery + Redis"]
        RedisQ["Redis\nTask Queue"]
        CeleryW["Celery Worker\n(6-Stage Pipeline)"]
    end

    subgraph External ["4️⃣ External Services & Data"]
        Groq["🤖 Groq Cloud\nLlama 3.3 70B"]
        Kanoon["⚖️ Indian Kanoon\nREST API"]
        DB[("🗄️ Database\nSQLite / PostgreSQL")]
        R2["☁️ Cloudflare R2\nPDF Storage"]
    end

    UI -->|"REST API calls"| Gateway
    Gateway --> AuthSvc
    Gateway --> IntelSvc
    Gateway --> RateLimiter
    Gateway -->|"Queue task"| RedisQ
    RedisQ -->|"Dequeue"| CeleryW
    CeleryW --> Groq
    CeleryW --> Kanoon
    CeleryW --> DB
    CeleryW --> R2
    IntelSvc --> Groq
    Gateway --> DB
    CeleryW -.->|"SSE live progress"| UI
```

### 2b. Class Diagram

```mermaid
classDiagram
    class User {
        +String id PK
        +String email UK
        +String password_hash
        +String first_name
        +String last_name
        +String practice_area
        +String plan
        +DateTime created_at
        +verify_password(plain_password) bool
    }

    class ResearchSession {
        +String id PK
        +String user_id FK
        +String title
        +String status
        +Text case_facts
        +Text ai_analysis_json
        +Integer judgment_count
        +DateTime created_at
        +to_dict() dict
    }

    class UploadedDocument {
        +String id PK
        +String session_id FK
        +String file_name
        +Integer file_size
        +String mime_type
        +Text extracted_text
        +DateTime created_at
    }

    class Judgment {
        +String id PK
        +String session_id FK
        +String kanoon_id
        +String title
        +String court
        +String citation
        +Float similarity_score
        +Text ai_summary
        +Text ratio_decidendi
        +Text why_it_matches
        +DateTime created_at
        +to_dict() dict
    }

    class Bookmark {
        +String id PK
        +String user_id FK
        +String session_id FK
        +String judgment_id FK
        +Text note
        +String collection
        +DateTime created_at
    }

    class ApiCallLog {
        +String id PK
        +String session_id FK
        +String provider
        +String call_type
        +String status
        +Float latency_ms
        +Integer total_tokens
        +DateTime created_at
    }

    class LegalIntelligenceService {
        +generate_court_memo(session, court, party) dict
        +compute_similarity_matrix(session) dict
        +chat_with_precedents(session, message, history) dict
        +execute_jurisconsult(message, history, session) dict
    }

    class GroqProvider {
        +String primary_model
        +String fallback_model
        +Float temperature
        +generate(request) AIResponse
        +complete(request) AIResponse
    }

    User "1" --> "*" ResearchSession : creates
    User "1" --> "*" Bookmark : saves
    ResearchSession "1" --> "0..1" UploadedDocument : attaches
    ResearchSession "1" --> "*" Judgment : contains
    ResearchSession "1" --> "*" ApiCallLog : tracks
    Judgment "1" --> "*" Bookmark : bookmarked_in
    LegalIntelligenceService --> ResearchSession : analyzes
    LegalIntelligenceService --> GroqProvider : delegates to
```

### 2c. Sequence Diagram — Full Research Flow

```mermaid
sequenceDiagram
    autonumber
    actor User as 👤 Advocate (Browser)
    participant API as FastAPI Gateway
    participant Redis as Redis Queue
    participant Worker as Celery Worker
    participant Kanoon as Indian Kanoon API
    participant AI as Groq AI (Llama 3.3)
    participant DB as Database

    User->>API: Submit Case Facts (POST /api/research)
    API->>DB: Create Session (status = idle)
    API->>Redis: Enqueue Research Task
    API-->>User: 201 Created — Session ID returned

    User->>API: Open SSE Stream (GET /api/research/events)

    Worker->>Redis: Dequeue Task
    Worker->>DB: Update status = understanding (10%)
    Worker-->>User: SSE: "Understanding your case..."

    Worker->>AI: Extract Issues, Acts & Sections
    AI-->>Worker: Structured Issues JSON
    Worker->>DB: Update status = extracting (25%)
    Worker-->>User: SSE: "Legal issues extracted" (25%)

    Worker->>AI: Generate 5–10 Search Queries
    AI-->>Worker: Query List
    Worker-->>User: SSE: "Queries formulated" (40%)

    Worker->>Kanoon: Execute Search Queries (parallel)
    Kanoon-->>Worker: Up to 20 Candidate Judgments
    Worker-->>User: SSE: "Judgments retrieved" (60%)

    Worker->>Worker: Rank by Court Hierarchy (WLPI)
    Worker-->>User: SSE: "Ranking by authority" (80%)

    loop For Each Top Judgment
        Worker->>AI: Extract Ratio Decidendi & Similarity Score
        AI-->>Worker: Score + Summary + Rule-of-Law Paragraph
        Worker->>DB: Save Judgment Record
    end

    Worker->>DB: Update status = complete (100%)
    Worker-->>User: SSE: "Research complete!" ✅

    User->>API: GET /api/research/{id}/similarity-matrix
    API-->>User: 5D Heatmap Data

    User->>API: POST /api/research/{id}/court-memo
    API-->>User: Formatted Court Submission Draft
```

---

## 3. 🗄️ ER Diagram

> 6 database tables. Primary Keys shown as `PK`, Foreign Keys as `FK`, Unique Keys as `UK`.

```mermaid
erDiagram
    USERS ||--o{ RESEARCH_SESSIONS : "1 user → many sessions"
    USERS ||--o{ BOOKMARKS : "1 user → many bookmarks"
    RESEARCH_SESSIONS ||--o| UPLOADED_DOCUMENTS : "1 session → 0 or 1 doc"
    RESEARCH_SESSIONS ||--o{ JUDGMENTS : "1 session → many judgments"
    RESEARCH_SESSIONS ||--o{ BOOKMARKS : "session referenced in bookmarks"
    RESEARCH_SESSIONS ||--o{ API_CALL_LOGS : "1 session → many API logs"
    JUDGMENTS ||--o{ BOOKMARKS : "1 judgment → many bookmarks"

    USERS {
        string id PK
        string email UK
        string password_hash
        string first_name
        string last_name
        string practice_area
        string plan
        datetime created_at
    }

    RESEARCH_SESSIONS {
        string id PK
        string user_id FK
        string title
        string status
        text case_facts
        text ai_analysis_json
        int judgment_count
        datetime created_at
    }

    UPLOADED_DOCUMENTS {
        string id PK
        string session_id FK
        string file_name
        int file_size
        string mime_type
        text extracted_text
        datetime created_at
    }

    JUDGMENTS {
        string id PK
        string session_id FK
        string kanoon_id
        string title
        string court
        string citation
        float similarity_score
        text ai_summary
        text ratio_decidendi
        text why_it_matches
        datetime created_at
    }

    BOOKMARKS {
        string id PK
        string user_id FK
        string session_id FK
        string judgment_id FK
        text note
        string collection
        datetime created_at
    }

    API_CALL_LOGS {
        string id PK
        string session_id FK
        string provider
        string call_type
        string status
        float latency_ms
        int total_tokens
        datetime created_at
    }
```

---

## 4. 🔩 Low Level Design (LLD)

### 4a. System Logic Flowchart

```mermaid
flowchart TD
    Start(["👤 User Submits Case Facts or Uploads PDF"])
    CheckLen{"Is text ≥ 50\ncharacters?"}
    Err1["❌ Show Error:\nPlease provide more details"]
    CreateDB["📦 Create Session in DB\nstatus = 'idle'"]
    CheckRedis{"Is Redis/\nCelery online?"}
    Async["📤 Add Task to\nCelery Queue"]
    Sync["⚡ Run Pipeline\nDirectly on Server"]

    AI_Extract["🤖 AI Step:\nExtract Issues, Acts & Sections"]
    BuildQ["🔎 Build 5–10 Targeted\nSearch Queries"]
    Search["📡 Query Indian Kanoon API\n(up to 20 judgments)"]
    Rank["⚖️ Rank by Court Hierarchy\n(SC Constitution Bench > HC > District)"]
    AI_Sum["🤖 AI Step:\nExtract Ratio Decidendi & Score"]
    SaveDB[("💾 Save Judgments\nSet status = 'complete'")]
    SSE["📡 Push 'complete' SSE\nEvent to Browser"]

    UserChoice{"What does the\nlawyer want?"}
    Heatmap["🌡️ Compute 5D\nSimilarity Scores"]
    RAGChat["💬 Grounded RAG:\nAnswer using ONLY retrieved text"]
    CourtMemo["📄 Generate Court-Ready\nWritten Submission Draft"]
    Done(["✅ Display Results on Dashboard"])

    Start --> CheckLen
    CheckLen -- No --> Err1
    CheckLen -- Yes --> CreateDB
    CreateDB --> CheckRedis
    CheckRedis -- Yes --> Async
    CheckRedis -- No --> Sync
    Async --> AI_Extract
    Sync --> AI_Extract
    AI_Extract --> BuildQ
    BuildQ --> Search
    Search --> Rank
    Rank --> AI_Sum
    AI_Sum --> SaveDB
    SaveDB --> SSE
    SSE --> UserChoice
    UserChoice -->|"View Breakdown"| Heatmap
    UserChoice -->|"Ask Questions"| RAGChat
    UserChoice -->|"Download Brief"| CourtMemo
    Heatmap --> Done
    RAGChat --> Done
    CourtMemo --> Done
```

### 4b. Algorithm 1 — Authority-Aware Precedent Ranking (WLPI)

**Goal:** Ensure Supreme Court rulings rank higher than High Courts, even if a High Court judgment has more keyword overlap.

$$\text{Final Score} = (0.50 \times S_{\text{word\_match}}) + (0.35 \times S_{\text{court\_power}}) + (0.15 \times S_{\text{year}})$$

| Court Level | Court Power Score |
|-------------|:-----------------:|
| Supreme Court — Constitution Bench (5+ judges) | **100** |
| Supreme Court — Full Bench (3 judges) | **90** |
| Supreme Court — Division Bench (2 judges) | **85** |
| High Court | **70** |
| District / Sessions Court | **50** |

> [!NOTE]
> Year Score gives a slight boost to newer cases but **always protects landmark constitutional rulings** (e.g., *Kesavananda Bharati*, *Maneka Gandhi*) from being downranked.

---

### 4c. Algorithm 2 — 5D Similarity Heatmap

**Goal:** Break down case similarity into 5 transparent, human-readable dimensions instead of one opaque percentage.

$$\text{Composite Score} = 0.25 \cdot S_{\text{factual}} + 0.25 \cdot S_{\text{statutory}} + 0.15 \cdot S_{\text{procedural}} + 0.15 \cdot S_{\text{relief}} + 0.20 \cdot S_{\text{ratio}}$$

| Dimension | Weight | What It Measures |
|-----------|:------:|-----------------|
| **Factual Alignment** | 25% | Do the two cases involve similar events, parties, and transactions? |
| **Statutory Alignment** | 25% | Are the same legal sections applied? (e.g. S.438 CrPC / S.482 BNSS) |
| **Procedural Posture** | 15% | Same stage of proceedings? (FIR → Bail → Charges → Trial → Appeal) |
| **Relief Congruence** | 15% | Same remedy sought? (Bail / Quashing / Injunction / Damages) |
| **Ratio Decidendi Applicability** | 20% | Does the judge's core rule of law directly apply? |

**Color coding in the heatmap UI:**

| Score Range | Colour | Meaning |
|:-----------:|:------:|---------|
| ≥ 90% | 🟢 Emerald | Very strong match |
| ≥ 80% | 🔵 Teal | Strong match |
| ≥ 70% | 🔷 Sky | Moderate match |
| ≥ 60% | 🟡 Amber | Partial match |
| < 60% | ⬜ Grey | Weak / indirect match |

---

### 4d. Algorithm 3 — Safe Grounded Legal RAG (No Hallucinations)

```mermaid
flowchart TD
    Q["👤 Lawyer asks a question"] --> Collect["Collect real text of\ntop retrieved judgments"]
    Collect --> BuildCtx["Build strict context boundary:\nCase Facts + Judgment Texts only"]
    BuildCtx --> Prompt["Inject system prompt:\n'Answer ONLY from provided judgments.\nIf not found → say so explicitly.'"]
    Prompt --> LLM["🤖 Groq Llama 3.3 (temp=0.10)"]
    LLM --> Resp["AI generates answer\nusing only provided text"]
    Resp --> CitMatch["Match mentioned cases →\nInsert citation pills with links"]
    CitMatch --> User["👤 Lawyer sees answer\nwith clickable source citations"]
```

> [!IMPORTANT]
> The system prompt explicitly forbids the AI from going outside the retrieved corpus: *"You must answer using ONLY the court judgments provided. If the answer is not in these judgments, state clearly: 'The retrieved court records do not mention this issue.' Never invent case names or citations."*

---

### 4e. Court Memo Generation Pipeline

```mermaid
flowchart LR
    Session["Research Session\n(Facts + Judgments)"] --> Persona["Persona: Senior\nSupreme Court Advocate"]
    Persona --> Prompt["Few-shot prompt with\ncourt formatting rules"]
    Prompt --> AI["Groq AI\n(Llama 3.3 70B)"]
    AI --> Sections["Draft Output Sections:"]
    Sections --> S1["1. Court Header & Cause Title"]
    Sections --> S2["2. Executive Synopsis (3 paras)"]
    Sections --> S3["3. List of Dates & Events"]
    Sections --> S4["4. Questions of Law (Whether...?)"]
    Sections --> S5["5. Grounds & Legal Submissions"]
    Sections --> S6["6. Precedents Distinguished"]
    Sections --> S7["7. Formal Prayer Clause"]
    S1 & S2 & S3 & S4 & S5 & S6 & S7 --> Export["📥 Export:\nClipboard / Markdown / Print PDF"]
```

---

*All diagrams verified against [`major project docs/VerdictIQ_Major_Project_Report.md`](file:///c:/Users/ParthaShankar/Projects/LawAssist-clone/major%20project%20docs/VerdictIQ_Major_Project_Report.md). Mermaid syntax corrected and enhanced for rendering compatibility.*
