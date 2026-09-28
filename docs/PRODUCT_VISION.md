# VerdictIQ — Academic Project Specification & System Vision

## 1. Project Motivation & Problem Statement

In the Indian judicial ecosystem, legal research relies heavily on manual Boolean keyword queries against vast corpus archives (such as Indian Kanoon, SCC Online, and Manupatra). Advocates and judicial interns spend dozens of hours reviewing voluminous judgments to extract relevant legal precedents (*ratio decidendi*) and discern whether an authority has been followed, distinguished, or overruled.

**VerdictIQ** is engineered as a **College Major Project** to demonstrate how advanced Natural Language Processing (NLP) and Retrieval-Augmented Generation (RAG) can bridge this computational divide. By decomposing raw case facts into semantic legal issues and dynamically querying judicial repositories, VerdictIQ democratizes precision research for junior litigators, legal researchers, and academics.

---

## 2. Core Research & Engineering Objectives

1. **Semantic Fact-to-Precedent Mapping**:
   Develop an automated pipeline that ingests plain-language factual narratives and extracts core legal disputes without requiring prior knowledge of specific statutory citations.
2. **Multi-Pass Query Synthesis**:
   Formulate multi-perspective search queries targeting distinct legal facets (cause of action, statutory definitions, jurisdictional authorities).
3. **Authority-Aware Precedent Reranking**:
   Implement a weighted reranking algorithm that scores retrieved judgments based on both factual-semantic similarity and constitutional court hierarchy (Supreme Court of India > High Courts > Subordinate Tribunals).
4. **Adverse Precedent & Risk Identification**:
   Provide automated counter-argument detection by analyzing opposing authorities and outlining factual grounds for distinguishing adverse case law.
5. **Zero-Retention Ethical Architecture**:
   Ensure that user-provided confidential legal drafts are processed in a transient, zero-retention environment with verifiable cryptographic handling.

---

## 3. Target User Roles & Academic Evaluation Personas

| Role | Operational Needs | Evaluated System Features |
| :--- | :--- | :--- |
| **Junior Litigators & Interns** | Rapid case law orientation, precedent verification | Research Copilot, Ratio Decidendi Extraction |
| **Judicial Researchers** | Structured statutory mapping, citation graph analysis | Interactive Citation Graph, Case Comparison |
| **Academic Faculty & Evaluators** | Verification of RAG groundedness and source attribution | Multi-pass Kanoon Harvester, Kanoon Deep-links |

---

## 4. Technical Modules Overview

### Module 1: AI Legal Research Copilot
- Synthesizes user factual submissions into specialized query variants.
- Fetches real-time judgments from Indian Kanoon REST endpoints.
- Constructs structured research syntheses with direct citations.

### Module 2: Interactive Precedent Citation Graph
- Visualizes citation topologies (`FOLLOWED`, `REFERRED`, `DISTINGUISHED`, `OVERRULED`).
- Maps foundational constitutional authorities versus single-bench rulings.

### Module 3: Precedent Risk & Vulnerability Analyzer
- Scans retrieved judgments for contrary rulings that could undermine the user's legal proposition.
- Formulates automated distinguishing arguments.

### Module 4: Pleading & Brief Draft Generator
- Generates structured court pleadings (Legal Notice, Consumer Complaint, Written Statement, Writ Petition skeleton).

---

## 5. Comparative Evaluation

| Evaluation Metric | Legacy Keyword Engines (Kanoon / SCC) | VerdictIQ (Major Project) |
| :--- | :---: | :---: |
| **Natural Language Fact Ingestion** | ❌ Keyword query required | ✅ Automated issue decomposition |
| **Semantic & Dense Embeddings** | ❌ Pure lexical matching | ✅ Contextual RAG pipeline |
| **Ratio Decidendi Extraction** | ❌ Manual reading required | ✅ Real-time LLM extraction |
| **Citation Hierarchy Reranker** | ❌ Chronological / TF-IDF | ✅ Authority-First Weighted Ranking |
| **Adverse Precedent Analysis** | ❌ Manual discovery | ✅ Automated Risk Assessment |
| **Deployment Architecture** | Centralized legacy servers | Hybrid Cloud (Render Backend + Cloudflare Edge) |
