# LawAssist.ai — AI & Processing Pipeline Specification

## 1. AI Provider Abstraction Architecture

To ensure zero vendor lock-in, all AI capabilities in LawAssist.ai depend on the `AIProvider` interface defined in [`worker/src/services/ai/types.ts`](file:///D:/LawAssist/worker/src/services/ai/types.ts).

```typescript
export interface AIProvider {
  extractLegalIssues(caseFacts: string): Promise<LegalExtractionResult>;
  summarizeJudgment(
    caseFacts: string,
    judgmentText: string,
    judgmentTitle: string
  ): Promise<JudgmentSummaryResult>;
  generateEmbedding(text: string): Promise<number[]>;
  generateCopilotStrategy(userPrompt: string): Promise<CopilotStrategyResult>;
  analyzePrecedentRisk(caseFacts: string, judgmentTitles: string[]): Promise<PrecedentRiskResult>;
  compareCases(caseFacts: string, judgmentTitle: string, judgmentText: string): Promise<CaseComparisonResult>;
  generateLegalDraft(
    draftType: string,
    caseFacts: string,
    judgmentsText: string,
    lawyerInstructions?: string
  ): Promise<LegalDraftResult>;
}
```

The underlying implementation [`CloudflareWorkersAIProvider`](file:///D:/LawAssist/worker/src/services/ai/workers-ai.ts) executes co-located GPU inference inside Cloudflare data centers using:
- **LLM Engine**: `@cf/google/gemma-4-26b-a4b-it`
- **Embedding Engine**: `@cf/baai/bge-large-en-v1.5`

---

## 2. Authority-First Research & Retrieval Pipeline Flow

```mermaid
flowchart TD
    Facts["User Case Facts / PDF Petition"] --> GemmaExtract["Gemma 4: Legal Issue, Acts & 10-15 Statutory Query Expansion"]
    GemmaExtract --> LandmarkInjection["Landmark Precedent Registry Injection (Sibbia, Sushila, Bhajan Lal, etc.)"]
    
    LandmarkInjection & GemmaExtract --> MultiPassHarvester["Multi-Pass Parallel Kanoon Harvester (50-150 Candidates Pool)"]
    MultiPassHarvester --> TopCandidates["Full Judgment Text Fetch & Parsing"]
    
    TopCandidates --> WLPIEngine["Authority-First WLPI Reranker (30% Court Authority Weighting)"]
    WLPIEngine --> Explainability["Explainability Layer (✓ SC Authority, ✓ Statutory Overlap, ✓ Match Index)"]
    
    Explainability --> GemmaSummary["Gemma 4: Ratio Decidendi & Senior Associate Research Memo"]
    GemmaSummary --> D1Write["Persist Results in D1 (judgments, search_results, citation_nodes, citation_edges)"]
```

---

## 3. Weighted Legal Precedent Authority Index (WLPI) Formula

Vector similarity alone is insufficient for Indian legal research. LawAssist.ai implements the **Weighted Legal Precedent Authority Index (WLPI)**:

$$\text{WLPI Score} = 0.30 W_{\text{authority}} + 0.25 S_{\text{issue}} + 0.20 S_{\text{statutory}} + 0.20 S_{\text{fact}} + 0.05 S_{\text{recency}}$$

| Component | Weight | Description |
|-----------|--------|-------------|
| **1. Court Authority ($W_{\text{authority}}$)** | **30%** | Supreme Court Constitution Bench = 1.00, Supreme Court Bench = 0.95, High Court = 0.75, Subordinate Court = 0.50 |
| **2. Legal Issue Match ($S_{\text{issue}}$)** | **25%** | Overlap of extracted questions of law |
| **3. Statutory Overlap ($S_{\text{statutory}}$)** | **20%** | Exact match of statutory Acts & Sections (e.g. `Section 438 CrPC`) |
| **4. Fact Vector Cosine Similarity ($S_{\text{fact}}$)** | **20%** | Cosine similarity between fact embeddings and judgment text embeddings |
| **5. Recency Decay ($S_{\text{recency}}$)** | **5%** | Precedent currency & active precedent weight |

---

## 4. Multi-Pass Kanoon Harvester & Landmark Injection

The harvester in [`worker/src/services/kanoon.ts`](file:///D:/LawAssist/worker/src/services/kanoon.ts) implements:
1. **Landmark Precedent Injection**: Automatically injects canonical Supreme Court Kanoon IDs for statutory provisions (`Sec 438 CrPC`, `Sec 482 CrPC`, `Sec 498A IPC`, `Consumer Protection Act`, `Sec 11 Arbitration Act`).
2. **Multi-Pass Parallel Harvesting**: Executes 10–15 parallel search queries and unions candidates into a pool of **50–150 unique judgments** deduplicated by `kanoonId`.
3. **KV Caching**: Cache keys hashed via SHA-256 (`kanoon:search:{hashHex}`) with a 7-day TTL (604,800s).
4. **Exponential Backoff**: Automatic retry (3 attempts, doubling delay on HTTP 429 rate limits).

---

## 5. Zero Generic AI Fallbacks & Audit Logging

- All generic legal filler strings (`"Legal issue under Indian Law"`, `"Ratio decidendi for XYZ"`) are strictly removed.
- If data cannot be reliably extracted from source materials, the system outputs:
  > `Unable to determine reliably from retrieved legal materials.`
- Triggers a `HALLUCINATION_PREVENTION_TRIGGER` event logged directly to D1 `audit_logs`.
