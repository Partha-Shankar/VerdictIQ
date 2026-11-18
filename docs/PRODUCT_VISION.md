# VerdictIQ — Academic Project Specification & System Vision

## 1. Project Motivation & Problem Statement

In the Indian judicial ecosystem, legal research relies heavily on manual Boolean keyword queries against large judgment archives (such as Indian Kanoon, SCC Online and Manupatra). Advocates and judicial interns spend many hours reading long judgments to find the relevant precedents (*ratio decidendi*) and to work out whether an authority supports or cuts against their position. Since 1 July 2024 they must also handle two parallel sets of criminal codes (IPC/CrPC/IEA and BNS/BNSS/BSA).

**VerdictIQ** is a **college major project** that shows how retrieval-augmented NLP can help with this, measurably and without fabrication. It turns plain-language case facts into legal issues, retrieves similar Supreme Court judgments from its own index, explains why each one matches, and checks every citation it presents. It is aimed at junior litigators, law students, legal researchers and academics. It is a research prototype, not legal advice and not a commercial service.

---

## 2. Core Research & Engineering Objectives

1. **Semantic fact-to-precedent mapping:**
   Take a plain-language factual narrative and extract the legal issues and provisions, without requiring the user to know the statutory citations.
2. **Own, measurable retrieval:**
   Build an offline-processed Supreme Court corpus (rhetorical-role passages, extracted provisions and cited precedents) with hybrid dense + sparse search, and evaluate it with Recall@k and MRR ([EVALUATION.md](EVALUATION.md)).
3. **Explainable similarity:**
   Replace a single opaque percentage with five measured dimensions (factual, statutory, ratio, procedural, relief), each with its method and evidence.
4. **Grounded, verified answers:**
   Answer legal questions with a tool-using agent that cites only what its tools retrieved, and flag anything it could not verify. Provide a citation verifier for any text.
5. **Code-transition support:**
   Map IPC↔BNS, CrPC↔BNSS and IEA↔BSA from official correspondence tables, and decide deterministically which code applies across the 2024 changeover.
6. **Adverse precedent identification:**
   Find similar cases where comparable relief was refused, and outline grounds to distinguish them.

---

## 3. Target User Roles & Academic Evaluation Personas

| Role | Operational Needs | Evaluated System Features |
| :--- | :--- | :--- |
| **Junior Litigators & Interns** | Fast orientation in case law, citation checking, first drafts | Precedent research, court memo, legal drafts, Citation Verifier |
| **Judicial Researchers & Law Clerks** | Statutory mapping, citation analysis, similarity decomposition | Statute Explorer, BNS Converter, citation network, 5-D heatmap, case comparison |
| **Advocates & Legal Counsel** | Strategy, adverse-authority risk, questioning precedents | JurisConsult agent, session chat, adverse precedents |
| **Academic Faculty & Evaluators** | Groundedness, explainability, source attribution, measured accuracy | Agent trace and verified citations, similarity evidence, retrieval evaluation |

---

## 4. Technical Modules Overview

### Module 1: Precedent Research
- Extracts issues, provisions and search queries from the facts (LLM, facts only).
- Retrieves from VerdictIQ's own Supreme Court index (Qdrant, hybrid bge-small + BM25), with Indian Kanoon as a supplement.
- Summarises each judgment from its stored passages, with a relevance label and key passages.

### Module 2: Citation Network
- Shows which authorities the retrieved judgments themselves cite, and how often, from the citations extracted offline. It does not label treatment (followed / overruled).

### Module 3: Adverse Precedents
- Searches for similar cases where comparable relief was refused.
- Suggests concrete differences to distinguish them, labelled as an AI reading of the stored passages.

### Module 4: Legal Draft Generator
- Templates: anticipatory bail, regular bail, quashing petition, writ petition, NI Act s.138 notice, commercial suit.
- Uses only the user's facts; missing details are left as blanks; sections are dual-cited (old and new codes). A4 PDF export.

### Module 5: Court-Ready Written Submissions (Court Memo)
- Synopsis, list of dates (only dates in the facts), questions of law, grounds citing retrieved precedents, precedents distinguished, prayer.
- Each cited precedent and quoted holding is checked against the stored judgments; mismatches are flagged.

### Module 6: Multidimensional Similarity Heatmap
- Factual (25%), Statutory (25%), Ratio (20%), Procedural (15%), Relief (15%).
- Factual and ratio scores use embeddings between the user's facts or issues and each judgment's FACTS or RATIO passage. Statutory measures coverage of the user's provisions. Procedural and relief use stage and remedy cues. Unmeasurable cells show "n/a".

### Module 7: Grounded Chat & JurisConsult Agent
- **Session chat:** answers only from the matter's retrieved precedents, with citation chips.
- **JurisConsult:** a tool-using agent (case search, judgment reader, statute lookup, section mapping), available at `/chat` and as a floating copilot. A verification pass flags case names not retrieved by its tools.

### Module 8: Statutes, Transition Engine & Citation Verifier
- Own statute DB (complete Constitution, IPC/BNS, CrPC/BNSS, IEA/BSA, CPC, NI Act) with NCRB-sourced mappings and a `verified` flag.
- Transition engine for matters that straddle 1 July 2024.
- Citation Verifier for case names, quotations and section references in any text or PDF.

---

## 5. Comparative Evaluation

| Evaluation Metric | Keyword search engines | VerdictIQ (major project) |
| :--- | :---: | :---: |
| **Natural-language fact input** | ❌ Keyword query required | ✅ LLM issue extraction from facts |
| **Semantic retrieval** | ❌ Mostly lexical | ✅ Hybrid dense + BM25 over role-labelled passages |
| **Ratio / facts separation** | ❌ Manual reading | ✅ Offline rhetorical-role segmentation (heuristic) |
| **Explainable similarity** | ❌ None or a single score | ✅ Five measured dimensions with evidence |
| **Grounded answers** | ❌ Not available | ✅ Agent with tool trace and citation verification |
| **Citation checking** | ❌ Manual | ✅ Citation Verifier (cases, quotes, sections) |
| **IPC → BNS transition** | Separate lookup tools | ✅ Mapping table + transition engine + dual citation |
| **Adverse precedents** | ❌ Manual discovery | ✅ Index search with grounds to distinguish |
| **Measured accuracy** | — | ✅ Recall@k / MRR evaluation ([EVALUATION.md](EVALUATION.md)) |
| **Deployment** | — | Free tiers: Render, Neon, Qdrant Cloud, Cloudflare Pages |

**Limits:** the own index covers the Supreme Court only (High Court authority comes from Indian Kanoon when it is reachable). The index stores key passages, not full judgments. The segmentation is heuristic. All AI output still needs a lawyer's review.
