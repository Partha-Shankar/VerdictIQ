# VerdictIQ: AI-Powered Legal Precedent Retrieval, Ratio Decidendi Extraction, and Legal Analysis System for Indian Law

---

## 1. Title Page

```
================================================================================
                                PROJECT REPORT
                                      ON
                                  VerdictIQ
         AI-Powered Legal Precedent Retrieval, Ratio Decidendi Extraction,
                     and Legal Analysis System for Indian Law
================================================================================

Submitted in partial fulfillment of the requirements for the degree of

                          BACHELOR OF ENGINEERING
                                     IN
                      COMPUTER SCIENCE AND ENGINEERING

--------------------------------------------------------------------------------

SUBMITTED BY:
Partha Shankar
Department of Computer Science and Engineering

ACADEMIC YEAR: 2026 – 2027
================================================================================
```

---

## 2. Abstract

### 2.1 Brief Overview
**VerdictIQ** is an artificial intelligence (AI) platform built to help lawyers, law students, and legal researchers find past court decisions in India quickly and easily. In the Indian legal system, past judgments delivered by higher courts—such as the Supreme Court of India and High Courts—act as binding rules that lower courts must follow. This rule is known as a **legal precedent**.

Finding the right past judgments today is very slow. A lawyer often has to spend hours searching through thousands of pages of old judgments using simple keyword searches. VerdictIQ changes this. It allows a user to type the facts of a legal case in plain, everyday English. The system automatically reads the story, finds the legal issues, searches verified legal databases, ranks the most important judgments based on court authority, breaks down why each case is relevant, and even drafts formal court submissions.

### 2.2 Problem Being Solved
1. **Too Many Cases**: There are over 5 crore (50 million) pending cases in India, and courts produce thousands of new judgments every month.
2. **Keyword Searches Fail**: Traditional search tools only look for exact words. If a lawyer types "car accident compensation" but an old judgment used the words "motor vehicle tribunal claim", the search tool will not find it.
3. **No Clear Explanation**: When current search tools return a judgment, they either show no score or show a single percentage number like "85% match". They do not tell the lawyer *why* the case matches or how it is different.
4. **AI Hallucinations**: General chatbots like ChatGPT often make up fake case names, wrong court dates, and non-existent judges when asked legal questions. In a court of law, using a fake case citation is illegal and dangerous.

### 2.3 Proposed Solution
VerdictIQ solves these problems through an easy-to-use web application powered by a smart, multi-step pipeline:
1. **Understanding Case Facts**: The user writes what happened in plain English or uploads a case document (PDF). The AI identifies the core dispute, the relevant laws, and the section numbers.
2. **Smart Query Generation**: The system creates targeted search queries and retrieves real judgments from verified legal databases.
3. **Authority-First Ranking**: The system ranks judgments based on court hierarchy. For example, a 5-judge Supreme Court Constitution Bench ruling is placed higher than a single-judge High Court ruling.
4. **5D Similarity Heatmap**: Instead of one confusing percentage score, VerdictIQ breaks the match down into 5 simple scores:
   - **Factual Match (25%)**: Do the stories and events match?
   - **Statutory Match (25%)**: Are the same legal sections applied?
   - **Stage of Case (15%)**: Is the case at the same stage (e.g., bail, trial, appeal)?
   - **Relief Match (15%)**: Is the client asking for the same remedy?
   - **Rule of Law (20%)**: Does the main legal principle apply directly?
5. **Safe Chat with Judgments (Grounded RAG)**: Lawyers can ask questions about the retrieved judgments. The AI answers using *only* the real text of the retrieved judgments, so it never invents fake cases.
6. **Court-Ready Document Drafting**: With one click, the system compiles the entire research into a formal court brief containing a Case Synopsis, List of Dates, Questions of Law, Legal Arguments, and a Formal Prayer for the judge.

### 2.4 Expected Outcomes
- **Saves Massive Time**: Reduces preliminary legal research time from 6 to 8 hours down to under 25 seconds.
- **Clear and Explainable**: Lawyers can see exactly why a judgment was suggested and how to argue against the opposing side.
- **Accurate and Safe**: Every citation comes with a real link to the source document with zero fake citations.
- **Court-Ready Output**: Automatically generates ready-to-file court briefs formatted for Indian High Courts and the Supreme Court.

---

## 3. Introduction

### 3.1 Background of Indian Law
The Indian legal system follows the **Common Law** tradition. In this system, judicial decisions are just as important as written statutes. Under **Article 141 of the Constitution of India**, any law declared by the Supreme Court of India is binding on all other courts in the country. Similarly, High Court rulings are binding on all subordinate district courts within that state.

When a judge writes a decision, it contains two main parts:
1. **Ratio Decidendi**: The exact legal reason or principle on which the decision is based. This is the binding rule that future courts must follow.
2. **Obiter Dicta**: Remarks or opinions made by the judge in passing. These are not strictly binding, though they can be persuasive.

Because of this rule of precedent, whenever an advocate argues a case, they must present past judgments that support their client's position.

### 3.2 Current Scenario in India
- **Massive Case Backlog**: India has more than 5 crore (50 million) pending court cases.
- **Long, Unstructured Judgments**: Indian judgments are often very long—from 20 pages to over 500 pages. They contain witness statements, arguments from both sides, police reports, and quotes from older cases.
- **Manual, Painful Search**: Lawyers currently use commercial search engines where they have to guess old keywords. Young lawyers, junior advocates, and students spend most of their nights reading hundreds of pages just to find one or two useful paragraphs.

### 3.3 Importance of the Problem
1. **Fairness and Equal Justice**: Big corporate law firms have large teams of junior researchers and expensive library subscriptions. Independent advocates and legal aid lawyers do not have these resources. VerdictIQ levels the playing field so that any lawyer can do top-quality research in seconds.
2. **Saving Court Time**: When lawyers present clear, relevant judgments, judges can make decisions faster, helping reduce court delays.
3. **New Indian Criminal Laws**: India recently replaced old colonial laws (like the Indian Penal Code 1860 and the Code of Criminal Procedure 1973) with new laws:
   - **Bharatiya Nyaya Sanhita (BNS 2023)**
   - **Bharatiya Nagarik Suraksha Sanhita (BNSS 2023)**
   - **Bharatiya Sakshya Adhiniyam (BSA 2023)**
   Lawyers urgently need software that connects past Supreme Court rulings to these newly numbered sections.

### 3.4 Need for the Project
There is a clear need for a software tool that:
- Reads case stories written in everyday human language.
- Finds the correct Indian legal sections automatically.
- Ranks cases by court authority so that the most important rulings appear first.
- Explains why a case matches in plain words.
- Never makes up fake citations.
- Prepares ready-to-file court documents instantly.
VerdictIQ was built to fulfill this exact need.

---

## 4. Literature Survey

### 4.1 Research Papers Reviewed

| No. | Paper & Authors | Key Findings | How VerdictIQ Uses This |
| :---: | :--- | :--- | :--- |
| **1** | **LEGAL-BERT** *(Chalkidis et al., 2020)* | Standard language models do not understand legal jargon well. They need legal-specific prompt instructions. | VerdictIQ uses prompts designed specifically around Indian court procedures and legal terms. |
| **2** | **Retrieval-Augmented Generation (RAG)** *(Lewis et al., 2020)* | Combining search retrieval with AI generation stops AI models from making up facts. | VerdictIQ uses RAG so that the AI only answers questions using real, retrieved judgments. |
| **3** | **Precedent Retrieval in Indian Law** *(Bhattacharya et al., IIT Kharagpur, 2019)* | Found that court level (Supreme Court vs High Court) and bench size are more important than just word count. | Inspired VerdictIQ's court authority reranking system (WLPI). |
| **4** | **Explainable Legal AI** *(Branting et al., 2021)* | Lawyers do not trust a single percentage score. They need to see which factors matched. | Inspired VerdictIQ's 5D Similarity Heatmap, which breaks down similarity into 5 clear factors. |
| **5** | **Rhetorical Role Labeling** *(Joshi et al., 2023)* | Proved that machine learning can locate the central holding (*Ratio Decidendi*) inside Indian court judgments. | Used in VerdictIQ's pipeline to extract the exact ruling paragraph from judgments automatically. |

### 4.2 Existing Systems and Their Limitations
1. **Traditional Legal Search Portals (Indian Kanoon, Manupatra, SCC Online)**:
   - *Good points*: They have huge databases containing millions of Indian court decisions.
   - *Weak points*: They only do keyword matching. If you do not know the exact legal word, you will not find the case. They do not read factual stories, do not explain similarity, and cannot draft court documents.
2. **General AI Chatbots (ChatGPT, Gemini)**:
   - *Good points*: They write fluent English and can answer basic questions.
   - *Weak points*: They frequently make up fake case citations, invent judges' names, and give misleading legal advice because they are not restricted to real court records.
3. **Commercial Legal AI Tools (Harvey AI, CoCounsel)**:
   - *Good points*: Advanced AI drafting tools for corporate law firms.
   - *Weak points*: Very expensive, closed-source, mainly designed for US and UK laws, and lack templates for Indian High Courts or the new criminal laws (BNS/BNSS).

### 4.3 Comparison Table

| Feature | Legacy Search Portals | General Chatbots | VerdictIQ |
| :--- | :---: | :---: | :---: |
| **Plain English Story Input** | ❌ (Keywords only) | ✅ (Accepts stories) | ✅ **(Finds legal issues automatically)** |
| **Extracts Main Rule of Law** | ❌ (Manual reading) | ⚠️ (General summary) | ✅ **(Extracts exact binding paragraphs)** |
| **Ranks by Court Hierarchy** | ❌ (Shows by date) | ❌ (No court awareness) | ✅ **(Supreme Court Bench ranked highest)** |
| **Explainable 5D Heatmap** | ❌ (None) | ❌ (None) | ✅ **(5 clear, simple scores)** |
| **Stops Fake Citations** | N/A | ❌ (High hallucination) | ✅ **(Strictly bounded to real court texts)** |
| **Drafts Court Submissions** | ❌ (None) | ⚠️ (Generic text) | ✅ **(Ready-to-file Indian court brief)** |
| **Cost & Accessibility** | Expensive subscriptions | General purpose | **Open engineering web app** |

---

## 5. Problem Formulation / Objectives

### 5.1 Problem Statement
"To design and build an easy-to-use, explainable, and hallucination-free legal AI system that takes plain English case facts, identifies governing Indian statutes, retrieves authoritative court precedents, ranks them by judicial authority, breaks down their similarity across five clear dimensions, and generates formal court-ready written submissions."

### 5.2 Objectives of the Project
1. **Understand Plain English Case Stories**: Allow users to enter a case narrative or upload a PDF document and extract the legal issues, relevant acts, sections, and keywords automatically.
2. **Smart Query Creation**: Turn the extracted issues into targeted search queries to fetch candidate judgments from verified legal databases.
3. **Authority-Based Ranking (WLPI)**: Score and rank cases so that larger Supreme Court benches appear above single-judge benches and trial courts.
4. **5D Explainable Similarity Heatmap**: Break down case similarity into five easy-to-understand scores: Factual Match, Statutory Match, Case Stage, Relief Match, and Rule of Law.
5. **Safe, Grounded Chat (RAG)**: Provide a chat interface where lawyers can ask questions about the retrieved judgments with zero risk of fake citations.
6. **One-Click Court Brief Drafting**: Automatically generate formal Indian court submissions containing a Case Title, Synopsis, List of Dates, Questions of Law, Legal Submissions, and a Formal Prayer.

### 5.3 Scope of the Project
- **Court Focus**: Decisions from the Supreme Court of India and state High Courts.
- **Law Topics Covered**: Criminal Law (IPC, CrPC, BNS, BNSS), Constitutional Law, Civil Procedure, and Commercial Arbitration.
- **Intended Users**: Lawyers, judicial clerks, legal researchers, law students, and legal aid clinics.

### 5.4 Constraints
- **Search Rate Limits**: External legal search databases have limits on how many requests can be sent per minute. The system uses queues and pauses to prevent getting blocked.
- **Long Court Judgments**: Judgments can be hundreds of pages long. The system extracts the most important sections to fit within AI processing limits.
- **Client Privacy**: User case stories are processed safely and are never used to train external public AI models.
- **Zero Tolerance for Fake Information**: Because legal work is serious, every suggested case must be real and verifiable.

---

## 6. Methodology / Planning of Work

### 6.1 How the System Works
VerdictIQ is organized into three clean layers:
1. **User Interface (Frontend)**: A modern web application built with React 19, TypeScript, and Tailwind CSS. It is fast, clean, and responsive on both laptops and mobile devices.
2. **API and Logic Server (Backend)**: Built using Python 3.12 and FastAPI. It receives requests, runs the AI logic, and communicates with background workers.
3. **Background Worker & Database**: Uses Celery and Redis to run the 6-stage search pipeline in the background so that the website stays fast and never freezes. Data is stored in a clean relational database using SQLAlchemy.

```mermaid
flowchart TD
    subgraph UserInterface ["1. User Interface (React 19 & Tailwind CSS)"]
        UI["Web App: Fact Input & Case Dashboard"]
        HeatmapUI["5D Similarity Heatmap & Precedent Cards"]
        ChatUI["Grounded RAG Chat & JurisConsult Copilot"]
        MemoUI["Court Written Submissions Viewer"]
    end

    subgraph BackendServer ["2. API & Logic Server (FastAPI & Python 3.12)"]
        API["FastAPI Gateway"]
        Auth["User Login & Authentication"]
        IntelService["Legal Intelligence Service"]
    end

    subgraph WorkerLayer ["3. Background Task Runner (Celery & Redis)"]
        Queue["Redis Task Queue"]
        Worker["Celery Worker (Runs 6-Stage Pipeline)"]
    end

    subgraph DataAndAI ["4. External Legal Data & AI Models"]
        SearchAPI["Legal Precedent Search Adapters"]
        AIModel["Groq Cloud AI (Llama 3.3 70B Model)"]
        Database[(Relational Database: SQLite / PostgreSQL)]
    end

    UI --> API
    API --> Auth
    API --> IntelService
    API --> Queue
    Queue --> Worker
    Worker --> SearchAPI
    Worker --> AIModel
    Worker --> Database
    IntelService --> AIModel
    API --> Database
    Worker -.->|Send Real-Time Progress| UI
```

### 6.2 The 6-Stage Research Pipeline
When a user types a case story and clicks "Analyze", the system runs through 6 clear stages:
1. **Stage 1: Understanding (10%)**: Checks the story length, cleans the text, and identifies who the parties are.
2. **Stage 2: Extracting (25%)**: Uses the AI model to identify the legal domain, relevant statutes (like Section 438 CrPC), and main legal issues.
3. **Stage 3: Query Formulation (40%)**: Builds targeted search queries combining legal terms and section numbers.
4. **Stage 4: Searching & Harvesting (60%)**: Queries legal databases to retrieve top candidate judgments.
5. **Stage 5: Ranking by Authority (80%)**: Evaluates court bench strength and semantic match to rank the most important judgments at the top.
6. **Stage 6: Ratio Decidendi Extraction (100%)**: Summarizes each judgment, extracts the exact rule of law paragraph, saves the results, and displays them on the dashboard.

### 6.3 Project Timeline (16 Weeks)

| Weeks | Phase | Tasks Completed |
| :---: | :--- | :--- |
| **Weeks 1–3** | Requirements & Database Design | Studied Indian court formats, created database tables, and set up user login. |
| **Weeks 4–6** | Legal Search & Document Parsing | Built PDF document reader and connected search adapters to legal databases. |
| **Weeks 7–9** | Core AI Pipeline & Court Ranking | Connected the AI model (Llama 3.3 70B), designed prompt templates, and built the ranking formula. |
| **Weeks 10–12** | 5D Heatmap, Chat & Court Drafting | Built the 5D similarity matrix, grounded chat interface, and court brief generator. |
| **Weeks 13–14** | Frontend User Interface | Designed the interactive dashboard using React 19, Tailwind CSS, and smooth animations. |
| **Weeks 15–16** | Testing & Final Verification | Ran 40 automated tests, verified sub-25 second speed, and prepared project documentation. |

### 6.4 Technologies Used

| Technology | Category | Role in VerdictIQ |
| :--- | :--- | :--- |
| **React 19 & Vite 6** | Frontend Framework | Fast, modern web user interface for advocates and students. |
| **Tailwind CSS v4** | UI Styling | Clean, minimalist, and responsive styling across all screens. |
| **FastAPI (Python 3.12)** | Backend Server | Handles API requests, coordinates AI tasks, and streams real-time updates. |
| **Celery & Redis** | Background Queue | Runs the 6-stage pipeline asynchronously so the app never hangs. |
| **SQLAlchemy 2.0** | Database ORM | Connects to PostgreSQL in production and SQLite for local development. |
| **Groq Cloud AI (Llama 3.3 70B)** | AI Inference Engine | Reads facts, extracts legal issues, scores similarity, and drafts briefs at high speed. |
| **ReportLab & PyMuPDF** | Document Generation | Generates clean, downloadable PDF reports and court submissions. |

---

## 7. System Design

### 7.1 Use Case Model

#### Actors:
- **Advocate / Researcher**: The main person using the system to search case law, read heatmaps, chat with cases, and download court drafts.
- **Judicial Law Clerk / Student**: Uses the system to study legal doctrines and explore how past cases apply to new facts.
- **Legal Search Service**: The external legal database that provides candidate judgments.
- **AI Inference Engine**: The AI model that processes text, extracts rules, and drafts legal arguments.

#### Use Case Diagram:

```mermaid
flowchart TD
    subgraph VerdictIQ ["VerdictIQ Platform"]
        UC1(["UC-01: Enter Case Facts or Upload PDF"])
        UC2(["UC-02: Extract Legal Issues & Sections"])
        UC3(["UC-03: Retrieve & Rank Precedents"])
        UC4(["UC-04: View 5D Similarity Heatmap"])
        UC5(["UC-05: Chat with Retrieved Judgments (RAG)"])
        UC6(["UC-06: Generate Formal Court Submissions"])
        UC7(["UC-07: Consult JurisConsult AI Copilot"])
        UC8(["UC-08: Bookmark Precedent with Custom Note"])
        
        UC1 -.->|includes| UC2
        UC2 -.->|includes| UC3
        UC3 -.->|enables| UC4
        UC3 -.->|enables| UC5
        UC3 -.->|enables| UC6
    end

    User["Advocate / Student"] --> UC1
    User --> UC4
    User --> UC5
    User --> UC6
    User --> UC7
    User --> UC8

    UC3 <--> SearchService["Legal Search Database"]
    UC2 <--> AIModel["AI Language Model"]
    UC5 <--> AIModel
    UC6 <--> AIModel
    UC7 <--> AIModel
```

#### Use Case Descriptions:
- **UC-01: Enter Case Facts / Upload PDF**: The user types what happened into the text box or uploads a case document. The system validates the text and starts a new research session.
- **UC-02: Extract Legal Issues & Sections**: The system asks the AI model to read the story and list the criminal or civil sections, the core dispute, and the best search keywords.
- **UC-03: Retrieve & Rank Precedents**: The background worker searches legal databases, downloads candidate cases, and sorts them with Supreme Court rulings at the top.
- **UC-04: View 5D Similarity Heatmap**: The user opens the Heatmap view to see a color-coded table showing Factual, Statutory, Procedural, Relief, and Rule of Law scores for every judgment.
- **UC-05: Chat with Retrieved Judgments**: The user asks questions like "Did the court grant bail because of medical grounds?". The AI answers using only the retrieved judgments and gives clickable links to the exact paragraphs.
- **UC-06: Generate Formal Court Submissions**: The user chooses the court (Supreme Court, High Court, or Sessions Court) and their side (Petitioner or Respondent). The system drafts a complete court brief with a formal prayer.
- **UC-07: Consult JurisConsult AI Copilot**: The user opens the floating assistant drawer to ask general questions about Indian law, court filing procedures, or the new criminal codes.
- **UC-08: Bookmark Precedent**: The user saves important judgments into custom collections with personal research notes.

---

## 8. Detailed Design

### 8.1 High Level Design (HLD)

#### a) Class Diagram
The class diagram below shows the main object models in the backend system:

```mermaid
classDiagram
    class User {
        +String id
        +String email
        +String password_hash
        +String first_name
        +String last_name
        +String practice_area
        +verify_password(plain_password) bool
    }

    class ResearchSession {
        +String id
        +String user_id
        +String title
        +String status
        +String case_facts
        +String ai_analysis_json
        +Integer judgment_count
        +to_dict() dict
    }

    class UploadedDocument {
        +String id
        +String session_id
        +String file_name
        +Integer file_size
        +String mime_type
        +String extracted_text
    }

    class Judgment {
        +String id
        +String session_id
        +String kanoon_id
        +String title
        +String court
        +String citation
        +Float similarity_score
        +String ratio_decidendi
        +String why_it_matches
        +to_dict() dict
    }

    class Bookmark {
        +String id
        +String user_id
        +String session_id
        +String judgment_id
        +String note
        +String collection
    }

    class LegalIntelligenceService {
        +generate_court_memo(session, court, party) dict
        +compute_similarity_matrix(session) dict
        +chat_with_precedents(session, message, history) dict
        +execute_jurisconsult(message, history, session) dict
    }

    User "1" --> "*" ResearchSession : creates
    User "1" --> "*" Bookmark : saves
    ResearchSession "1" --> "0..1" UploadedDocument : attaches
    ResearchSession "1" --> "*" Judgment : contains
    Judgment "1" --> "*" Bookmark : bookmarked_in
    LegalIntelligenceService --> ResearchSession : analyzes
```

#### b) Sequence Diagram (Step-by-Step Flow)
This diagram shows how data moves between the user, the server, the background worker, and the AI model:

```mermaid
sequenceDiagram
    autonumber
    actor User as Advocate (Browser)
    participant API as FastAPI Gateway
    participant Redis as Redis Queue
    participant Worker as Celery Worker
    participant Search as Legal Database
    participant AI as AI Model (Llama 3.3)
    participant DB as Database

    User->>API: 1. Submit Case Facts (POST /api/research)
    API->>DB: 2. Save Session Record (status = 'idle')
    API->>Redis: 3. Add Research Task to Queue
    API-->>User: 4. Return Session Created (HTTP 201)

    User->>API: 5. Open Live Event Stream (SSE /events)
    Worker->>Redis: 6. Pick up Task from Queue
    Worker->>DB: 7. Update status = 'understanding' (10%)
    Worker-->>User: 8. Progress Event: "Understanding case..."

    Worker->>AI: 9. Extract Issues, Acts & Sections
    AI-->>Worker: 10. Return Structured Issues JSON
    Worker-->>User: 11. Progress Event: "Issues extracted" (25%)

    Worker->>Search: 12. Run Search Queries
    Search-->>Worker: 13. Return Candidate Judgments
    Worker-->>User: 14. Progress Event: "Judgments retrieved" (68%)

    loop For Each Candidate Judgment
        Worker->>AI: 15. Score Judgment & Extract Rule of Law
        AI-->>Worker: 16. Return Similarity Score & Summary
        Worker->>DB: 17. Save Judgment Record
    end

    Worker->>DB: 18. Update status = 'complete' (100%)
    Worker-->>User: 19. Complete Event: "Research Ready!"

    User->>API: 20. Request 5D Heatmap or Court Draft
    API-->>User: 21. Deliver Heatmap & Court Submissions
```

#### c) Entity-Relationship (ER) Diagram
This diagram shows the 6 tables in the database and how they connect to each other:

```mermaid
erDiagram
    USERS ||--o{ RESEARCH_SESSIONS : "starts (1 to many)"
    USERS ||--o{ BOOKMARKS : "creates (1 to many)"
    
    RESEARCH_SESSIONS ||--o| UPLOADED_DOCUMENTS : "contains (1 to 1)"
    RESEARCH_SESSIONS ||--o{ JUDGMENTS : "retrieves (1 to many)"
    RESEARCH_SESSIONS ||--o{ BOOKMARKS : "contains (1 to many)"
    
    JUDGMENTS ||--o{ BOOKMARKS : "referenced in (1 to many)"
    RESEARCH_SESSIONS ||--o{ API_CALL_LOGS : "tracks (1 to many)"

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
        string provider
        string call_type
        string status
        float latency_ms
        int total_tokens
        string session_id FK
        datetime created_at
    }
```

---

### 8.2 Low Level Design (LLD)

#### a) Flowchart of System Logic
This flowchart illustrates the step-by-step decision making process inside the application:

```mermaid
flowchart TD
    Start([User Types Story or Uploads Brief]) --> CheckLength{Is Text at least 50 Characters?}
    CheckLength -- No --> ShowError[Show Error: Please provide more details]
    CheckLength -- Yes --> CreateSessionInDB[Create Session in Database with Status 'idle']

    CreateSessionInDB --> CheckRedis{Is Background Queue Online?}
    CheckRedis -- Yes --> SendToQueue[Add Task to Celery Queue]
    CheckRedis -- No --> RunDirect[Run Pipeline Directly on Server]

    SendToQueue --> AI_Extract[AI Step: Extract Issues, Acts & Sections]
    RunDirect --> AI_Extract

    AI_Extract --> BuildQueries[Build Multiple Targeted Search Queries]
    BuildQueries --> RunSearch[Query Legal Database for Judgments]

    RunSearch --> RankCourtAuthority[Rank by Court Hierarchy: Supreme Court first]
    RankCourtAuthority --> AI_Summarize[AI Step: Extract Rule of Law & Summarize]

    AI_Summarize --> SaveInDB[(Save Judgments & Set Status to 'complete')]
    SaveInDB --> SendUpdateToBrowser[Send Live 'complete' Event to Browser]

    SendUpdateToBrowser --> UserChoice{What does the lawyer want to do?}
    UserChoice -->|View Breakdown| ComputeHeatmap[Calculate 5D Similarity Scores]
    UserChoice -->|Ask Questions| RunGroundedRAG[Answer using ONLY Retrieved Text]
    UserChoice -->|Download Brief| DraftCourtMemo[Generate Court-Ready Written Brief]

    ComputeHeatmap --> Done([Display Results on Dashboard])
    RunGroundedRAG --> Done
    DraftCourtMemo --> Done
```

#### b) Core Algorithms (Explained in Simple Words)

##### Algorithm 1: Authority-Aware Precedent Ranking (WLPI)
- **Goal**: Make sure that decisions from the Supreme Court appear higher than High Court decisions, even if a High Court judgment shares a few more words with the story.
- **The Formula**:
  $$\text{Final Score} = (0.50 \times \text{Word Match}) + (0.35 \times \text{Court Power}) + (0.15 \times \text{Year Score})$$
- **How it Works**:
  1. *Word Match*: How closely the facts and words match (0 to 100).
  2. *Court Power*:
     - Supreme Court Constitution Bench (5 or more judges) = 100 points.
     - Supreme Court Full Bench (3 judges) = 90 points.
     - Supreme Court Division Bench (2 judges) = 85 points.
     - State High Court = 70 points.
     - Lower District Court = 50 points.
  3. *Year Score*: Newer cases receive slightly higher weight, but landmark constitutional cases are always protected.
  4. The system combines these three parts to produce a fair, authority-first ranking.

##### Algorithm 2: The 5-Dimensional Similarity Heatmap
- **Goal**: Explain to the lawyer *why* a case is relevant instead of giving a single confusing number.
- **The 5 Factors**:
  1. **Factual Match (25%)**: Did the two cases involve similar events, parties, and actions?
  2. **Statutory Match (25%)**: Are both cases arguing under the exact same legal sections (e.g., Section 438 CrPC for anticipatory bail)?
  3. **Case Stage (15%)**: Is the case at the same stage of court proceedings (e.g., FIR registration, framing of charges, trial, or appeal)?
  4. **Relief Match (15%)**: Is the client asking for the same remedy (e.g., quashing of FIR, grant of bail, or permanent injunction)?
  5. **Rule of Law Match (20%)**: Does the core holding of the judge apply directly to the client's problem?
- **Outcome**: The lawyer can see: *"This case has a 95% statutory match because of Section 438, but a 60% factual match because the other case was a bank dispute while this case is a family dispute."*

##### Algorithm 3: Safe, Grounded Legal Chat (RAG)
- **Goal**: Let lawyers ask questions about past cases without worrying that the AI will make up fake information.
- **How it Works**:
  1. When the user asks a question, the system collects the real text of the top retrieved court judgments.
  2. It gives these judgments to the AI model with a strict rule:
     > *"You are an Indian legal assistant. You must answer the question using ONLY the court judgments provided below. If the answer is not in these judgments, you must state: 'The retrieved court records do not mention this issue.' Never make up case names or citations."*
  3. The AI answers using the provided text.
  4. The system automatically turns case titles into clickable links so that the lawyer can open and read the original judgment directly.

---

## 9. Facilities Required

### 9.1 Hardware Requirements
- **Development Laptop / PC**:
  - Processor: Intel Core i5 or AMD Ryzen 5 or higher.
  - RAM: 16 GB RAM.
  - Storage: 256 GB SSD (minimum 15 GB free space for project files).
  - Internet: Active broadband connection (minimum 10 Mbps).
- **Cloud Server**:
  - 1 CPU core and 1 GB RAM on Render PaaS (runs the FastAPI server and Celery background worker).
- **Client Devices**:
  - Any desktop computer, laptop, tablet, or smartphone with a modern web browser (Google Chrome, Microsoft Edge, Safari, or Mozilla Firefox).

### 9.2 Software Requirements
- **Operating System**: Windows 10/11, Linux (Ubuntu), or macOS.
- **Programming Languages**:
  - Python 3.12+ (Backend server and AI pipelines).
  - Node.js 20+ (Frontend website build tools).
- **Core Software Packages**:
  - `fastapi`: High-speed web server for Python.
  - `celery` & `redis`: Background task runner and message queue.
  - `sqlalchemy`: Database connector for SQLite and PostgreSQL.
  - `groq`: Fast AI inference client for the Llama 3.3 model.
  - `react` (v19) & `tailwindcss` (v4): Modern frontend website libraries.
  - `reportlab` & `pymupdf`: PDF creation tools.

### 9.3 Cloud Services & External APIs
1. **Groq Cloud AI**: Provides ultra-fast AI inference using the open-weights Llama 3.3 70B model.
2. **Legal Search API**: Connects to verified Indian judicial search engines to fetch real judgments.
3. **Cloudflare Pages**: Global content delivery network (CDN) that hosts the frontend website.
4. **Cloudflare R2**: Secure cloud storage for uploaded petition PDFs.

---

## 10. Bibliography / References

### 10.1 Key Research Papers
1. I. Chalkidis, M. Fergadiotis, P. Malakasiotis, N. Aletras, and I. Androutsopoulos, "LEGAL-BERT: The Muppets straight out of Law School," *Findings of ACL*, 2020.
2. P. Lewis et al., "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks," *NeurIPS*, vol. 33, 2020.
3. P. Bhattacharya, K. Hiware, S. Rajgaria, N. Pochhi, K. Ghosh, and S. Ghosh, "A Comparative Study of Precedent Retrieval Approaches in the Indian Legal Domain," in *Proceedings of ACM SIGIR*, 2019.
4. L. K. Branting, B. Pfeifer, B. Brown, L. Merkhofer, and C. Lungwitz, "Scalable and Explainable Legal Attribute Evaluation," *Artificial Intelligence and Law*, vol. 29, 2021.
5. A. Joshi, R. Shrivastava, and K. Ghosh, "Automated Rhetorical Role Labeling in Indian Legal Judgments," *IEEE Transactions on Computational Social Systems*, vol. 10, 2023.
6. A. Vaswani et al., "Attention Is All You Need," *NeurIPS*, vol. 30, 2017.

### 10.2 Books
1. D. D. Basu, *Introduction to the Constitution of India*, 26th ed. LexisNexis, 2022.
2. R. V. Kelkar, *Lectures on Criminal Procedure*, 7th ed. Eastern Book Company, 2021.
3. S. Russell and P. Norvig, *Artificial Intelligence: A Modern Approach*, 4th ed. Pearson, 2020.

### 10.3 Landmark Supreme Court Cases Cited
1. *Arnesh Kumar v. State of Bihar*, (2014) 8 SCC 273 (Supreme Court guidelines protecting against unnecessary arrest in Section 438 CrPC / Section 35 BNSS matters).
2. *Maneka Gandhi v. Union of India*, AIR 1978 SC 597 (Right to Life, Personal Liberty, and Fair Procedure under Article 21).
3. *Kesavananda Bharati v. State of Kerala*, (1973) 4 SCC 225 (Basic Structure Doctrine of the Constitution of India).
4. *Satender Kumar Antil v. Central Bureau of Investigation*, (2022) 10 SCC 51 (Guidelines for bail and custody procedures).

---
*Report prepared and submitted for Major Project 2027 by Partha Shankar.*
