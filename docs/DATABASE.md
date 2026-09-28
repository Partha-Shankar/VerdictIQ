# LawAssist.ai — Cloudflare D1 Database Schema Specification

The database uses **Cloudflare D1** (SQLite dialect at the edge). All primary keys use string UUIDs generated via `crypto.randomUUID()`.

---

## D1 Table Inventory & Relationships

```mermaid
erDiagram
    users ||--o{ user_credits : "has balance"
    users ||--o{ credit_transactions : "records"
    users ||--o{ subscriptions : "maintains"
    users ||--o{ research_sessions : "owns"
    users ||--o{ bookmarks : "saves"
    users ||--o{ usage_events : "logs"
    users ||--o{ audit_logs : "records"
    
    research_sessions ||--o{ uploaded_documents : "contains"
    research_sessions ||--o{ judgments : "retrieves"
    research_sessions ||--o{ search_results : "ranks"
    research_sessions ||--o{ citation_nodes : "graphs"
    research_sessions ||--o{ citation_edges : "connects"
    research_sessions ||--o{ risk_analyses : "evaluates"
    research_sessions ||--o{ case_comparisons : "compares"

    judgments ||--o{ search_results : "referenced_in"
    judgments ||--o{ bookmarks : "bookmarked_as"
```

---

## Complete D1 SQL DDL

```sql
-- 1. Users Table
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    email_verified INTEGER NOT NULL DEFAULT 0,
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,
    organization TEXT NOT NULL DEFAULT '',
    practice_area TEXT NOT NULL DEFAULT 'litigation',
    avatar_url TEXT,
    role TEXT NOT NULL DEFAULT 'USER', -- 'USER', 'ADMIN', 'SUPER_ADMIN'
    plan TEXT NOT NULL DEFAULT 'free', -- 'free', 'pro', 'max', 'ultra'
    credits_used INTEGER NOT NULL DEFAULT 0,
    credits_reset_at TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE UNIQUE INDEX IF NOT EXISTS ix_users_email ON users(email);

-- 2. User Credits Ledger
CREATE TABLE IF NOT EXISTS user_credits (
    user_id TEXT PRIMARY KEY NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    credits_balance INTEGER NOT NULL DEFAULT 100,
    credits_used INTEGER NOT NULL DEFAULT 0,
    last_reset_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- 3. Credit Transactions
CREATE TABLE IF NOT EXISTS credit_transactions (
    id TEXT PRIMARY KEY NOT NULL,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    amount INTEGER NOT NULL,
    transaction_type TEXT NOT NULL, -- 'RESEARCH_SEARCH', 'DOCUMENT_UPLOAD', 'SUMMARY_GENERATION', 'ADMIN_ADJUSTMENT', 'BONUS_CREDIT'
    description TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS ix_credit_transactions_user_id ON credit_transactions(user_id);

-- 4. Subscriptions Table
CREATE TABLE IF NOT EXISTS subscriptions (
    id TEXT PRIMARY KEY NOT NULL,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    plan_type TEXT NOT NULL DEFAULT 'FREE', -- 'FREE', 'PRO', 'MAX', 'ULTRA'
    status TEXT NOT NULL DEFAULT 'ACTIVE',
    monthly_credits INTEGER NOT NULL DEFAULT 100,
    current_period_start INTEGER NOT NULL,
    current_period_end INTEGER NOT NULL,
    created_at INTEGER NOT NULL DEFAULT (unixepoch())
);
CREATE INDEX IF NOT EXISTS ix_subscriptions_user ON subscriptions(user_id);

-- 5. Research Sessions Table
CREATE TABLE IF NOT EXISTS research_sessions (
    id TEXT PRIMARY KEY NOT NULL,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'queued', -- 'queued', 'processing', 'reranking', 'summarizing', 'completed', 'failed'
    error_message TEXT,
    case_facts TEXT,
    ai_analysis_json TEXT,
    judgment_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS ix_research_sessions_user_id ON research_sessions(user_id);
CREATE INDEX IF NOT EXISTS ix_research_sessions_status ON research_sessions(status);
CREATE INDEX IF NOT EXISTS ix_research_sessions_created_at ON research_sessions(created_at);

-- 6. Uploaded Documents Table
CREATE TABLE IF NOT EXISTS uploaded_documents (
    id TEXT PRIMARY KEY NOT NULL,
    session_id TEXT NOT NULL REFERENCES research_sessions(id) ON DELETE CASCADE,
    file_name TEXT NOT NULL,
    file_size INTEGER NOT NULL,
    mime_type TEXT NOT NULL,
    storage_key TEXT NOT NULL,
    extracted_text TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS ix_uploaded_documents_session ON uploaded_documents(session_id);

-- 7. Judgments Table
CREATE TABLE IF NOT EXISTS judgments (
    id TEXT PRIMARY KEY NOT NULL,
    session_id TEXT NOT NULL REFERENCES research_sessions(id) ON DELETE CASCADE,
    kanoon_id TEXT NOT NULL,
    title TEXT NOT NULL,
    court TEXT NOT NULL,
    judges_json TEXT NOT NULL DEFAULT '[]',
    citation TEXT NOT NULL DEFAULT '',
    decision_date TEXT NOT NULL DEFAULT '',
    indian_kanoon_url TEXT NOT NULL DEFAULT '',
    similarity_score REAL NOT NULL DEFAULT 0,
    ai_summary TEXT NOT NULL DEFAULT '',
    important_paragraphs_json TEXT NOT NULL DEFAULT '[]',
    legal_issues_json TEXT NOT NULL DEFAULT '[]',
    why_it_matches TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS ix_judgments_session_id ON judgments(session_id);
CREATE INDEX IF NOT EXISTS ix_judgments_kanoon_id ON judgments(kanoon_id);
CREATE INDEX IF NOT EXISTS ix_judgments_citation ON judgments(citation);
CREATE INDEX IF NOT EXISTS ix_judgments_similarity_score ON judgments(similarity_score);

-- 8. Search Results Table
CREATE TABLE IF NOT EXISTS search_results (
    id TEXT PRIMARY KEY NOT NULL,
    session_id TEXT NOT NULL REFERENCES research_sessions(id) ON DELETE CASCADE,
    judgment_id TEXT NOT NULL REFERENCES judgments(id) ON DELETE CASCADE,
    rank INTEGER NOT NULL,
    similarity_score REAL NOT NULL,
    summary TEXT NOT NULL DEFAULT '',
    relevance_reason TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS ix_search_results_session_rank ON search_results(session_id, rank);
CREATE INDEX IF NOT EXISTS ix_search_results_judgment ON search_results(judgment_id);

-- 9. Copilot Sessions Table
CREATE TABLE IF NOT EXISTS copilot_sessions (
    id TEXT PRIMARY KEY NOT NULL,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    user_prompt TEXT NOT NULL,
    search_variants_json TEXT NOT NULL DEFAULT '[]',
    extracted_issues_json TEXT NOT NULL DEFAULT '[]',
    research_memo TEXT NOT NULL DEFAULT '',
    recommended_arguments_json TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL DEFAULT 'completed',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS ix_copilot_sessions_user_id ON copilot_sessions(user_id);

-- 10. Draft Generations Table
CREATE TABLE IF NOT EXISTS draft_generations (
    id TEXT PRIMARY KEY NOT NULL,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    session_id TEXT REFERENCES research_sessions(id) ON DELETE SET NULL,
    draft_type TEXT NOT NULL,
    title TEXT NOT NULL,
    facts_text TEXT NOT NULL DEFAULT '',
    grounds_json TEXT NOT NULL DEFAULT '[]',
    prayer_text TEXT NOT NULL DEFAULT '',
    draft_html TEXT NOT NULL DEFAULT '',
    r2_storage_key TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS ix_draft_generations_user_id ON draft_generations(user_id);
CREATE INDEX IF NOT EXISTS ix_draft_generations_session_id ON draft_generations(session_id);

-- 11. Citation Nodes & Edges Tables
CREATE TABLE IF NOT EXISTS citation_nodes (
    id TEXT PRIMARY KEY NOT NULL,
    session_id TEXT NOT NULL REFERENCES research_sessions(id) ON DELETE CASCADE,
    kanoon_id TEXT NOT NULL,
    title TEXT NOT NULL,
    court TEXT NOT NULL,
    decision_year INTEGER NOT NULL DEFAULT 2024,
    citation_count INTEGER NOT NULL DEFAULT 1,
    is_landmark INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS ix_citation_nodes_session ON citation_nodes(session_id);

CREATE TABLE IF NOT EXISTS citation_edges (
    id TEXT PRIMARY KEY NOT NULL,
    session_id TEXT NOT NULL REFERENCES research_sessions(id) ON DELETE CASCADE,
    source_node_id TEXT NOT NULL,
    target_node_id TEXT NOT NULL,
    relationship_type TEXT NOT NULL,
    strength_score REAL NOT NULL DEFAULT 1.0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS ix_citation_edges_session ON citation_edges(session_id);

-- 12. Risk Analyses Table
CREATE TABLE IF NOT EXISTS risk_analyses (
    id TEXT PRIMARY KEY NOT NULL,
    session_id TEXT NOT NULL REFERENCES research_sessions(id) ON DELETE CASCADE,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    risk_score INTEGER NOT NULL DEFAULT 50,
    supporting_authorities_json TEXT NOT NULL DEFAULT '[]',
    contrary_authorities_json TEXT NOT NULL DEFAULT '[]',
    distinguishing_arguments_json TEXT NOT NULL DEFAULT '[]',
    confidence_score REAL NOT NULL DEFAULT 0.85,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS ix_risk_analyses_session ON risk_analyses(session_id);

-- 13. Case Comparisons Table
CREATE TABLE IF NOT EXISTS case_comparisons (
    id TEXT PRIMARY KEY NOT NULL,
    session_id TEXT NOT NULL REFERENCES research_sessions(id) ON DELETE CASCADE,
    judgment_id TEXT NOT NULL REFERENCES judgments(id) ON DELETE CASCADE,
    fact_similarity REAL NOT NULL DEFAULT 0,
    issue_similarity REAL NOT NULL DEFAULT 0,
    legal_similarity REAL NOT NULL DEFAULT 0,
    overall_match REAL NOT NULL DEFAULT 0,
    differences_json TEXT NOT NULL DEFAULT '[]',
    strengths_json TEXT NOT NULL DEFAULT '[]',
    weaknesses_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS ix_case_comparisons_session ON case_comparisons(session_id);

-- 14. Bookmarks Table
CREATE TABLE IF NOT EXISTS bookmarks (
    id TEXT PRIMARY KEY NOT NULL,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    judgment_id TEXT NOT NULL REFERENCES judgments(id) ON DELETE CASCADE,
    session_id TEXT NOT NULL,
    note TEXT,
    collection TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS ix_bookmarks_user_id ON bookmarks(user_id);
CREATE INDEX IF NOT EXISTS ix_bookmarks_judgment_id ON bookmarks(judgment_id);

-- 15. Usage Events Table
CREATE TABLE IF NOT EXISTS usage_events (
    id TEXT PRIMARY KEY NOT NULL,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    event_type TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    timestamp TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS ix_usage_events_user_id ON usage_events(user_id);
CREATE INDEX IF NOT EXISTS ix_usage_events_timestamp ON usage_events(timestamp);

-- 16. Audit Logs Table
CREATE TABLE IF NOT EXISTS audit_logs (
    id TEXT PRIMARY KEY NOT NULL,
    actor_id TEXT,
    action TEXT NOT NULL,
    resource TEXT,
    ip_address TEXT,
    metadata_json TEXT,
    timestamp TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS ix_audit_logs_actor ON audit_logs(actor_id);
CREATE INDEX IF NOT EXISTS ix_audit_logs_action ON audit_logs(action);
CREATE INDEX IF NOT EXISTS ix_audit_logs_timestamp ON audit_logs(timestamp);
```
