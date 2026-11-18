# 2026-09-29 — System Design Diagrams Export

## Prompt
> "give the usecase diagram, high level design, ER diagram, Low level design — it is in major project docs, and also if required modify and give the mermaid code"

## Source
All diagrams sourced from `major project docs/VerdictIQ_Major_Project_Report.md` (Section 7 & 8).

## Actions Performed
- Read the full major project report (645 lines)
- Extracted and verified all Mermaid diagram code blocks
- Fixed syntax issues (flowchart node labels with parentheses, actor arrows, loop blocks)
- Enhanced HLD with 2 additional diagrams not present in original:
  - System Architecture Overview (layered flowchart)
  - Court Memo Generation Pipeline
- Created artifact: `verdictiq-system-design.md`

## Diagrams Included
1. **Use Case Diagram** — 2 actors (Advocate, Student), 2 external systems, 8 UCs with «include»/«enable» relationships
2. **HLD Class Diagram** — 6 DB model classes + LegalIntelligenceService + GroqProvider
3. **HLD Sequence Diagram** — 21-step full research flow with SSE progress events
4. **ER Diagram** — 6 tables: USERS, RESEARCH_SESSIONS, UPLOADED_DOCUMENTS, JUDGMENTS, BOOKMARKS, API_CALL_LOGS
5. **LLD Flowchart** — Full decision logic from input validation through pipeline to 3 output paths
6. **WLPI Algorithm** — Court authority ranking formula and scoring table
7. **5D Heatmap Algorithm** — Composite score formula with colour coding table
8. **Grounded RAG Flowchart** — Hallucination-prevention pipeline
9. **Court Memo Pipeline** — 7-section document generation flow
