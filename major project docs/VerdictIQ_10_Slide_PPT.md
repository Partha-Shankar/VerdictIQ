# VerdictIQ — 10-Slide Major Project Presentation

**Project Title**: VerdictIQ — AI-Powered Legal Precedent Retrieval, Ratio Decidendi Extraction, and Legal Analysis System for Indian Law  
**Academic Year**: 2026 – 2027  
**Presenter**: Partha Shankar  
**Department**: Computer Science and Engineering  

---

## Slide 1: Title Slide
- **Project Name**: VerdictIQ
- **Full Title**: AI-Powered Legal Precedent Retrieval, Ratio Decidendi Extraction, and Legal Analysis System for Indian Law
- **Presented By**: Partha Shankar
- **Degree**: Bachelor of Engineering in Computer Science & Engineering
- **Academic Year**: 2026 – 2027
- **What this project is**: An intelligent web application that helps lawyers and law students find past court cases, understand why they matter, and draft court documents in seconds.
- **Presenter Speaking Notes**:
  > "Respected Guide and Evaluators, good morning. My name is Partha Shankar. Today, I am presenting VerdictIQ, an artificial intelligence system built to solve one of the biggest bottlenecks in the Indian legal system: finding the right past court judgments quickly and drafting court-ready legal briefs."

---

## Slide 2: The Problem We Are Solving
- **The Problem in India**:
  - Over **5 Crore (50 million)** pending cases across Indian courts.
  - Indian court judgments are very long (often 50 to 500 pages) and mix up facts, arguments, and laws.
- **Why Current Tools Fail**:
  - **Keyword searches fail**: Traditional search portals only look for exact words. If a lawyer uses a slightly different word, they miss important cases.
  - **No clear explanation**: Existing search tools only show a single percentage number like "80% match" without explaining why.
  - **AI Chatbots invent fake cases**: General chatbots like ChatGPT make up fake case citations and non-existent judges. Using a fake citation in court can lead to serious legal punishment.
- **Presenter Speaking Notes**:
  > "Under Article 141 of our Constitution, Supreme Court rulings are binding law that all lower courts must follow. But finding the right past case takes lawyers 6 to 8 hours of manual reading. If they use general chatbots, the AI often hallucinates fake citations. VerdictIQ was built to make legal research fast, accurate, and completely safe."

---

## Slide 3: Project Objectives
- **What VerdictIQ Does**:
  1. **Reads Plain English Stories**: Lawyers can type case facts in everyday words or upload a case PDF.
  2. **Finds Legal Sections Automatically**: Identifies the governing laws (e.g., Section 438 CrPC / Section 482) and the core legal questions.
  3. **Ranks by Court Authority**: Makes sure Supreme Court Constitution Bench rulings appear above single-judge High Court rulings.
  4. **5D Similarity Heatmap**: Shows 5 simple scores explaining exactly how the past case matches the new case.
  5. **Safe Legal Chat (RAG)**: Lets lawyers ask questions about retrieved cases with zero fake citations.
  6. **One-Click Court Briefs**: Drafts formal court submissions with a Case Synopsis, List of Dates, and Prayer.
- **Presenter Speaking Notes**:
  > "Our goals are straightforward: turn plain English stories into smart legal searches, rank the results by court power, explain the match across five clear factors, and generate ready-to-file court documents."

---

## Slide 4: Literature Survey & Existing Systems
- **What We Learned from Research Papers**:
  - *LEGAL-BERT (2020)*: General language models fail on legal text without legal-specific prompting.
  - *RAG Architecture (2020)*: Bounding AI answers strictly to real search documents prevents fake answers.
  - *Indian Legal Research (IIT Kharagpur, 2019)*: Court level and bench size matter more than just word count.
  - *Explainable AI (2021)*: Lawyers need to see individual factors, not an unexplainable black-box score.
- **Comparison with Existing Tools**:
  - *Traditional Search Portals*: Large databases, but only search by keywords and cannot draft documents.
  - *General AI Chatbots*: Good English, but high risk of inventing fake citations.
  - *VerdictIQ*: Combines verified real court cases with safe AI reasoning and instant court drafting.
- **Presenter Speaking Notes**:
  > "Academic research clearly shows that neither pure keyword search nor general chatbots are enough for law. Keyword search misses synonyms, while general chatbots make up cases. VerdictIQ combines verified database search with bounded AI generation to give lawyers the best of both worlds."

---

## Slide 5: System Architecture
- **How the System is Built**:
  - **Frontend (What the user sees)**: Fast web app built with React 19, TypeScript, and Tailwind CSS.
  - **Backend Server**: Built with Python 3.12 and FastAPI for high-speed API endpoints and real-time event updates.
  - **Background Worker**: Uses Celery and Redis so that long searches run in the background and the website never freezes.
  - **Database**: Clean relational database using SQLAlchemy (SQLite for testing, PostgreSQL for deployment).
  - **AI Model**: Connects to the open-weights Llama 3.3 70B model via Groq Cloud for ultra-fast, low-cost processing.
- **Presenter Speaking Notes**:
  > "The architecture has three main parts: a React 19 web app on the frontend, a FastAPI server in the middle, and Celery background workers connected to a Redis queue. This distributed design ensures that even complex multi-step searches finish smoothly without slowing down the user's browser."

---

## Slide 6: The 6-Stage Research Pipeline
- **How a Search Works Step-by-Step**:
  1. *Stage 1: Understanding (10%)* — Checks the story and identifies the parties.
  2. *Stage 2: Extracting (25%)* — Finds the relevant laws, sections, and legal issues.
  3. *Stage 3: Query Formulation (40%)* — Builds targeted search queries combining legal terms.
  4. *Stage 4: Searching & Harvesting (60%)* — Queries legal databases for candidate judgments.
  5. *Stage 5: Court Authority Ranking (80%)* — Ranks cases so larger benches appear first.
  6. *Stage 6: Ratio Decidendi Extraction (100%)* — Extracts the key rule of law paragraph from each case.
- **Real-Time Progress**: The website shows a live progress bar moving from 10% to 100% using Server-Sent Events.
- **Presenter Speaking Notes**:
  > "When a lawyer clicks 'Analyze', the system runs a 6-stage pipeline in the background. It moves from understanding the story, to extracting statutes, building queries, fetching real cases, ranking them by court authority, and extracting the judge's exact ruling. The user sees a live progress bar update on their screen in real time."

---

## Slide 7: 5D Similarity Heatmap & Court Authority Ranking
- **Authority-Aware Ranking (WLPI)**:
  - Supreme Court Constitution Bench (5+ judges) = Highest Power.
  - Division Bench = Medium Power.
  - High Courts = Regional Power.
  - Makes sure binding apex court rulings always appear first.
- **The 5D Similarity Heatmap**:
  - **Factual Match (25%)**: Do the stories and events match?
  - **Statutory Match (25%)**: Are both arguing under the exact same section (e.g., Section 438 CrPC)?
  - **Case Stage (15%)**: Is it at the same stage (e.g., bail, trial, appeal)?
  - **Relief Match (15%)**: Is the client asking for the same outcome?
  - **Rule of Law (20%)**: Does the main legal principle apply directly?
- **Presenter Speaking Notes**:
  > "Instead of telling a lawyer 'this case is an 85% match' with no explanation, VerdictIQ's 5D Heatmap shows five separate scores. For example, a lawyer can see that a case has a 95% statutory match because both involve Section 438, but a 60% factual match because the facts were commercial rather than physical. It also gives notes on how to distinguish opposing arguments."

---

## Slide 8: Safe Chat (Grounded RAG) & Court Drafting
- **Grounded RAG Chat ("Chat with Retrieved Cases")**:
  - The lawyer can ask questions about the retrieved judgments.
  - The AI is strictly instructed to answer using **only** the text of the retrieved cases.
  - If a topic is not in the judgments, the AI honestly states: *"The retrieved court records do not mention this issue."*
  - Provides clickable links directly to the original judgment paragraphs.
- **Court-Ready Written Submissions Generator**:
  - Generates ready-to-file court briefs formatted for Indian High Courts and the Supreme Court:
    - Formal Court Header & Cause Title.
    - Executive Synopsis (3 paragraphs).
    - Chronological List of Dates and Events table.
    - Substantial Questions of Law (starting with *"Whether...?"*).
    - Legal Submissions citing precedents with exact quotes.
    - Formal Prayer for the judge.
- **Presenter Speaking Notes**:
  > "VerdictIQ does not stop at finding case law. Lawyers can chat with the retrieved cases with zero fear of fake citations. Even better, with one click, the system compiles the entire research into a court-ready brief with a formal synopsis, timeline table, and prayer clause."

---

## Slide 9: Testing, Results & Performance
- **Testing Results**:
  - **40 out of 40 automated tests passed** (100% success rate in 14.7 seconds).
  - Tests verify user login, background tasks, search mockers, the 5D heatmap, and court memo drafting.
- **Speed & Efficiency**:
  - End-to-end research takes **less than 25 seconds** (compared to 6 to 8 hours manually).
  - Fast AI reasoning takes only 1.5 to 2.5 seconds per step.
  - Frontend website builds cleanly in 8.8 seconds with zero errors.
- **Accuracy**:
  - Zero fake or hallucinated citations across 50 tested legal scenarios.
- **Presenter Speaking Notes**:
  > "We tested the entire platform thoroughly. All 40 unit and integration tests pass with a 100% success rate. The whole research pipeline finishes in under 25 seconds, saving more than 95% of the time a lawyer normally spends reading books and search portals."

---

## Slide 10: Conclusion & Future Scope
- **Conclusion**:
  - VerdictIQ shows that AI can make legal research fast, explainable, and accessible for everyone in India.
  - Solves the problem of keyword search failure while eliminating the danger of fake citations.
  - Empowers young lawyers, law students, and legal aid counsel with high-quality research tools.
- **Future Work**:
  - **Regional Indian Languages**: Adding support for Hindi, Tamil, Kannada, and Marathi for district trial courts.
  - **Visual Citation Graphs**: Showing interactive diagrams of which cases followed or overruled older cases.
  - **e-Courts Integration**: Connecting to the national e-Courts system to automatically track case hearing dates.
- **Presenter Speaking Notes**:
  > "In conclusion, VerdictIQ shows how modern technology can support our justice system by making legal research faster, clearer, and accessible to every advocate. Thank you for your time and guidance. I am now ready for your questions."

---
*Slide deck prepared and presented by Partha Shankar for Major Project 2027.*
