# VerdictIQ — Relational Database Architecture & Schema Specification

**Project**: VerdictIQ — AI-Powered Legal Precedent Retrieval & Jurisprudential Analysis  
**Context**: College Major Project / Capstone Engineering System  
**Lead Engineer**: Partha Shankar  

The VerdictIQ persistence layer is engineered with **SQLAlchemy 2.0** in full asynchronous mode (`AsyncSession`). It supports a dual-dialect strategy: **PostgreSQL** (via `asyncpg` on Render PaaS) for production, and **SQLite** (via `aiosqlite` on `verdictiq.db`) for zero-friction local development and integration testing.

---

## 1. Entity-Relationship Architecture

```mermaid
erDiagram
    users ||--o{ research_sessions : "initiates"
    users ||--o{ bookmarks : "saves"
    
    research_sessions ||--o| uploaded_documents : "attaches"
    research_sessions ||--o{ judgments : "retrieves & ranks"
    research_sessions ||--o{ bookmarks : "contains"
    
    judgments ||--o{ bookmarks : "target_precedent"

    users ||--o{ api_call_logs : "triggers (contextual)"
    research_sessions ||--o{ api_call_logs : "associated_with"
```

---

## 2. Table Inventory & Schema Definitions

All entities inherit from `Base`, `UUIDMixin` (providing a string UUID primary key formatted as a 36-character canonical string), and `TimestampMixin` (providing `created_at` and `updated_at` timezone-aware timestamps).

### 2.1 `users` Table
Stores advocate identity, cryptographic password hash (`bcrypt`), practice domain, and subscription usage metrics.

```sql
CREATE TABLE IF NOT EXISTS users (
    id VARCHAR(36) PRIMARY KEY NOT NULL,
    email VARCHAR(255) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    email_verified BOOLEAN NOT NULL DEFAULT 0,
    first_name VARCHAR(100) NOT NULL,
    last_name VARCHAR(100) NOT NULL,
    organization VARCHAR(200) NOT NULL DEFAULT '',
    practice_area VARCHAR(50) NOT NULL DEFAULT 'litigation', -- 'litigation', 'corporate', 'criminal', 'family', 'ip', 'tax', 'real_estate', 'other'
    avatar_url VARCHAR(500),
    plan VARCHAR(50) NOT NULL DEFAULT 'free', -- 'free', 'pro', 'max', 'enterprise'
    credits_used INTEGER NOT NULL DEFAULT 0,
    credits_reset_at VARCHAR(30),
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_users_email UNIQUE (email)
);
CREATE UNIQUE INDEX IF NOT EXISTS ix_users_email ON users(email);
```

### 2.2 `research_sessions` Table
The central aggregate root for legal inquiries. Stores factual legal narratives, multi-stage pipeline state, structured AI analysis (issues, acts, sections, keywords), and aggregate precedent counts.

```sql
CREATE TABLE IF NOT EXISTS research_sessions (
    id VARCHAR(36) PRIMARY KEY NOT NULL,
    user_id VARCHAR(36) NOT NULL,
    title VARCHAR(500) NOT NULL DEFAULT '',
    status VARCHAR(50) NOT NULL DEFAULT 'idle', 
    -- Status states: 'idle', 'understanding', 'extracting', 'querying', 'searching', 'retrieving', 'ranking', 'summarizing', 'complete', 'error'
    error_message TEXT,
    case_facts TEXT,
    ai_analysis_json TEXT, -- Serialized JSON: caseType, legalIssues, relevantActs, relevantSections, keywords, optimizedQuery
    judgment_count INTEGER NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_research_sessions_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS ix_research_sessions_user_id ON research_sessions(user_id);
CREATE INDEX IF NOT EXISTS ix_research_sessions_status ON research_sessions(status);
CREATE INDEX IF NOT EXISTS ix_research_sessions_created_at ON research_sessions(created_at);
```

### 2.3 `uploaded_documents` Table
Stores transient metadata and extracted text from legal briefs, FIRs, charge sheets, or court petitions uploaded by advocates for automated ratio and fact extraction.

```sql
CREATE TABLE IF NOT EXISTS uploaded_documents (
    id VARCHAR(36) PRIMARY KEY NOT NULL,
    session_id VARCHAR(36) NOT NULL UNIQUE,
    file_name VARCHAR(500) NOT NULL,
    file_size INTEGER NOT NULL,
    mime_type VARCHAR(100) NOT NULL,
    storage_key VARCHAR(500) NOT NULL, -- R2 object key or local path
    extracted_text TEXT,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_uploaded_documents_session FOREIGN KEY (session_id) REFERENCES research_sessions(id) ON DELETE CASCADE
);
```

### 2.4 `judgments` Table
Stores authoritative precedents retrieved from Indian Kanoon or the landmark precedent registry. Contains court hierarchy data, extracted ratio decidendi paragraphs, legal issues, and explainable match justifications.

```sql
CREATE TABLE IF NOT EXISTS judgments (
    id VARCHAR(36) PRIMARY KEY NOT NULL,
    session_id VARCHAR(36) NOT NULL,
    kanoon_id VARCHAR(100) NOT NULL,
    title VARCHAR(1000) NOT NULL,
    court VARCHAR(300) NOT NULL,
    judges_json TEXT NOT NULL DEFAULT '[]', -- JSON array of judge names
    citation VARCHAR(500) NOT NULL DEFAULT '',
    decision_date VARCHAR(30) NOT NULL DEFAULT '',
    indian_kanoon_url VARCHAR(500) NOT NULL DEFAULT '',
    similarity_score REAL NOT NULL DEFAULT 0.0,
    ai_summary TEXT NOT NULL DEFAULT '',
    important_paragraphs_json TEXT NOT NULL DEFAULT '[]', -- JSON array: [{paragraph_number, text, relevance_note}]
    legal_issues_json TEXT NOT NULL DEFAULT '[]', -- JSON array of string issues
    why_it_matches TEXT NOT NULL DEFAULT '',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_judgments_session FOREIGN KEY (session_id) REFERENCES research_sessions(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS ix_judgments_session_id ON judgments(session_id);
CREATE INDEX IF NOT EXISTS ix_judgments_kanoon_id ON judgments(kanoon_id);
CREATE INDEX IF NOT EXISTS ix_judgments_similarity_score ON judgments(similarity_score);
```

### 2.5 `bookmarks` Table
Enables advocates to bookmark authoritative precedents across research sessions into curated collections with legal annotations.

```sql
CREATE TABLE IF NOT EXISTS bookmarks (
    id VARCHAR(36) PRIMARY KEY NOT NULL,
    user_id VARCHAR(36) NOT NULL,
    session_id VARCHAR(36) NOT NULL,
    judgment_id VARCHAR(36) NOT NULL,
    note TEXT,
    collection VARCHAR(200),
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_bookmarks_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_bookmarks_session FOREIGN KEY (session_id) REFERENCES research_sessions(id) ON DELETE CASCADE,
    CONSTRAINT fk_bookmarks_judgment FOREIGN KEY (judgment_id) REFERENCES judgments(id) ON DELETE CASCADE,
    CONSTRAINT uq_bookmarks_user_judgment UNIQUE (user_id, judgment_id)
);
CREATE INDEX IF NOT EXISTS ix_bookmarks_user_id ON bookmarks(user_id);
CREATE INDEX IF NOT EXISTS ix_bookmarks_judgment_id ON bookmarks(judgment_id);
```

### 2.6 `api_call_logs` Table
Persists telemetry for all external AI and legal data API calls (Groq Llama 3.3 and Indian Kanoon API). Tracks execution latency, token accounting, and cost estimation for academic benchmarking.

```sql
CREATE TABLE IF NOT EXISTS api_call_logs (
    id VARCHAR(36) PRIMARY KEY NOT NULL,
    provider VARCHAR(50) NOT NULL, -- 'groq', 'indian_kanoon'
    call_type VARCHAR(100) NOT NULL, -- e.g. 'extract_issues', 'search_kanoon', 'court_memo'
    endpoint VARCHAR(500) NOT NULL,
    status VARCHAR(20) NOT NULL, -- 'success', 'error'
    latency_ms REAL NOT NULL DEFAULT 0.0,
    model VARCHAR(100),
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    total_tokens INTEGER,
    estimated_cost_usd REAL,
    session_id VARCHAR(36),
    purpose VARCHAR(200),
    query_or_doc_id TEXT,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_api_call_logs_provider ON api_call_logs(provider);
CREATE INDEX IF NOT EXISTS ix_api_call_logs_session_id ON api_call_logs(session_id);
CREATE INDEX IF NOT EXISTS ix_api_call_logs_created_at ON api_call_logs(created_at);
```

---

## 3. Query Optimization & ORM Loading Strategies

To prevent N+1 query bottlenecks during legal analysis retrieval, `ResearchSession` utilizes optimized loading strategies:

1. **`joinedload`**: Employed for the 1-to-1 relationship with `UploadedDocument` to hydrate document metadata in a single SQL `LEFT OUTER JOIN`.
2. **`selectinload`**: Employed for the 1-to-many relationship with `Judgment` records to fetch all associated precedents in a single secondary `SELECT ... WHERE session_id IN (...)` statement.
3. **Cascading Deletions**: Configured with `cascade="all, delete-orphan"` and SQL-level `ON DELETE CASCADE` on all foreign keys so that purging a research session cleanly removes all associated judgments, uploaded documents, and bookmarks.

---

## 4. Database Migrations & Session Factory

- **Session Provider**: `backend/app/db/session.py` initializes the async engine using `create_async_engine(settings.database_url, echo=settings.is_development)`.
- **FastAPI Dependency**: Injected per request via `get_db() -> AsyncGenerator[AsyncSession, None]`.
- **Automatic DDL Initialization**: In local mode, `init_db()` invokes `Base.metadata.create_all(bind=engine)` ensuring zero-configuration startup for student and researcher evaluation.
