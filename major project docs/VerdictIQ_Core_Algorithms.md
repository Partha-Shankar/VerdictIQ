# VerdictIQ — Core Algorithms & Pseudo-Code


## ⚖️ Algorithm 1: Authority-Aware Precedent Ranking (WLPI)

### 📌 Problem It Solves:
In general computer science search engines, relevance is calculated by word frequency. But in law, **court hierarchy matters more than raw word count**. A ruling by a 5-judge Supreme Court Constitution Bench has binding authority under Article 141 of the Constitution and must appear above a single-judge High Court order, even if the High Court text shares slightly more keywords.

### 📐 Mathematical Formulation:
$$\text{WLPI Score} = (0.50 \times S_{\text{semantic}}) + (0.35 \times S_{\text{court}}) + (0.15 \times S_{\text{recency}})$$

Where:
- **$S_{\text{semantic}}$**: Semantic similarity score between case facts and judgment text ($0 \le S \le 100$).
- **$S_{\text{court}}$**: Judicial authority weight based on court tier and bench strength:
  - Supreme Court Constitution Bench ($\ge 5$ judges) $\rightarrow \mathbf{100}$
  - Supreme Court Full Bench ($3$ judges) $\rightarrow \mathbf{90}$
  - Supreme Court Division Bench ($2$ judges) $\rightarrow \mathbf{85}$
  - High Court $\rightarrow \mathbf{70}$
  - Subordinate / District Court $\rightarrow \mathbf{50}$
- **$S_{\text{recency}}$**: Normalized year score giving a slight recency boost, with landmark decisions protected against degradation.

---

### 💻 Pseudo-Code for Algorithm 1:

```python
ALGORITHM RankPrecedentsByAuthority(candidate_judgments, case_facts):
    INPUT: 
        candidate_judgments : List of Judgment objects from Kanoon search
        case_facts          : String containing user case facts
    OUTPUT: 
        ranked_judgments    : List of Judgment objects sorted in descending order of authority

    current_year = 2026
    scored_list = []

    FOR EACH judgment IN candidate_judgments:
        # Step 1: Calculate semantic similarity
        semantic_score = ComputeSemanticSimilarity(case_facts, judgment.text)

        # Step 2: Determine court authority score
        IF judgment.court == "Supreme Court of India":
            IF judgment.bench_strength >= 5:
                court_score = 100        # Constitution Bench
            ELSE IF judgment.bench_strength == 3:
                court_score = 90         # Full Bench
            ELSE:
                court_score = 85         # Division Bench
        ELSE IF "High Court" IN judgment.court:
            court_score = 70
        ELSE:
            court_score = 50             # District / Trial Court

        # Step 3: Calculate recency score (protected for landmark cases)
        age = current_year - judgment.decision_year
        recency_score = MAX(50, 100 - (age * 1.5))
        IF judgment.is_landmark == TRUE:
            recency_score = 100

        # Step 4: Compute final composite WLPI score
        final_score = (0.50 * semantic_score) + (0.35 * court_score) + (0.15 * recency_score)
        
        judgment.final_score = ROUND(final_score, 2)
        scored_list.APPEND(judgment)
    END FOR

    # Step 5: Sort descending by final score
    ranked_judgments = SORT(scored_list BY final_score DESCENDING)
    RETURN ranked_judgments
END ALGORITHM
```

---

## 🌡️ Algorithm 2: Explainable 5-Dimensional Similarity Evaluation

### 📌 Problem It Solves:
Black-box AI models give an unhelpful score like `"85% match"`. In a courtroom, a judge will ask: *"Does this case match on facts, on statutes, or on the legal remedy?"* This algorithm decomposes the match into **5 distinct explainable legal dimensions** so lawyers know exactly how to argue their case.

### 📐 Mathematical Formulation:
$$\text{Composite Similarity} = 0.25 S_{\text{fact}} + 0.25 S_{\text{statute}} + 0.15 S_{\text{posture}} + 0.15 S_{\text{relief}} + 0.20 S_{\text{ratio}}$$

---

### 💻 Pseudo-Code for Algorithm 2:

```python
ALGORITHM Compute5DSimilarityMatrix(case_session, retrieved_judgments):
    INPUT: 
        case_session        : Active session containing parsed facts & legal issues
        retrieved_judgments : Top ranked judgments from Algorithm 1
    OUTPUT: 
        similarity_matrix   : List of structured 5D dimension scores with explanations

    similarity_matrix = []

    FOR EACH judgment IN retrieved_judgments:
        # Step 1: Compare factual narrative and party actions (Weight: 25%)
        s_fact = OverlapScore(case_session.facts, judgment.material_facts)

        # Step 2: Compare statutory sections (e.g. S.438 CrPC vs S.482 BNSS) (Weight: 25%)
        common_sections = INTERSECTION(case_session.sections, judgment.cited_sections)
        s_statute = (COUNT(common_sections) / MAX(1, COUNT(case_session.sections))) * 100

        # Step 3: Compare procedural stage (FIR, Bail, Trial, Appeal) (Weight: 15%)
        IF case_session.stage == judgment.stage:
            s_posture = 100
        ELSE IF case_session.stage IN judgment.related_stages:
            s_posture = 70
        ELSE:
            s_posture = 40

        # Step 4: Compare remedy sought (Bail, Quashing, Injunction) (Weight: 15%)
        s_relief = RemedyEquivalenceScore(case_session.prayer, judgment.prayer_granted)

        # Step 5: Evaluate binding applicability of core rule of law (Weight: 20%)
        s_ratio = EvaluateRatioApplicability(case_session.core_dispute, judgment.ratio_decidendi)

        # Step 6: Compute weighted composite score
        composite = (0.25 * s_fact) + (0.25 * s_statute) + (0.15 * s_posture) + (0.15 * s_relief) + (0.20 * s_ratio)

        # Step 7: Generate human-readable distinction note for court argument
        distinction_note = GenerateExplainableNote(s_fact, s_statute, judgment.ratio_decidendi)

        record = {
            "judgment_id": judgment.id,
            "title": judgment.title,
            "factual_score": ROUND(s_fact, 1),
            "statutory_score": ROUND(s_statute, 1),
            "posture_score": ROUND(s_posture, 1),
            "relief_score": ROUND(s_relief, 1),
            "ratio_score": ROUND(s_ratio, 1),
            "composite_score": ROUND(composite, 1),
            "explanation": distinction_note
        }
        similarity_matrix.APPEND(record)
    END FOR

    RETURN similarity_matrix
END ALGORITHM
```

---

### 🎯 Key Summary:
1. **Algorithm 1 (WLPI)** ensures that legal decisions are ranked by **court authority first** (Supreme Court over High Court), not just keyword matching.
2. **Algorithm 2 (5D Similarity)** ensures **Explainable AI (XAI)** — breaking down overall relevance into 5 clear legal factors so advocates can justify their reliance on the precedent in court.
