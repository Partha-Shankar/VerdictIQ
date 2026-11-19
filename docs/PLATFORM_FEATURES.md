# VerdictIQ — Platform Features

What each feature does, where it lives, and how it avoids inventing legal content. Matches `v3/core` on 2026-11-19. AI internals are in [AI_AND_PIPELINE.md](AI_AND_PIPELINE.md).

All app pages need a signed-in account. Every AI feature returns **HTTP 503 `AI_UNAVAILABLE`** (shown as an error in the UI) when no language model answers. There are no template or "demo" answers.

## Contents
1. [Precedent research](#1-precedent-research-researchnew-researchid)
2. [Research workspace tabs](#2-research-workspace-tabs-researchid)
3. [Court memo (written submissions)](#3-court-memo-written-submissions)
4. [JurisConsult assistant](#4-jurisconsult-assistant-chat-and-floating-copilot)
5. [Citation Verifier](#5-citation-verifier-verify)
6. [BNS Converter and transition engine](#6-bns-converter-and-transition-engine-toolsbns-converter)
7. [Statute Explorer](#7-statute-explorer-statutes)
8. [Legal drafts](#8-legal-drafts-drafts)
9. [Account, history, bookmarks, dashboard and analytics](#9-account-history-bookmarks-dashboard-and-analytics)
10. [Page and endpoint map](#10-page-and-endpoint-map)

---

## 1. Precedent research (`/research/new`, `/research/:id`)

- **Input:** typed case facts, or a PDF (petition, FIR, brief; up to 20 MB). PDF text is extracted with PyMuPDF; the file goes to Cloudflare R2 when R2 is configured.
- **Intake (`/research/new`):** one focused brief — write the facts or upload a PDF. A live checklist (who, what happened, sections, stage, relief) hints at what makes a sharper search; nothing is required beyond 50 characters. Facts can arrive prefilled from the portal, the dashboard or the command palette (`?facts=`). Filing the matter goes straight to its workspace.
- **Process:** LLM issue extraction → search of VerdictIQ's own Supreme Court index (hybrid dense + BM25) → Indian Kanoon as a supplement → passages → LLM summary with a relevance label → measured 5-D similarity. The workspace polls the session and shows the seven pipeline stages live, with elapsed time.
- **Output (up to 6 judgments):** title, court, date, citation, bench, AI summary of the stored excerpt, "why it matches", key passages (labelled Facts / Ratio / Operative order for index cases), a source badge (VerdictIQ index or Indian Kanoon) and a composite score with a per-dimension breakdown.
- **Honest outcomes:** "No judgments matched this matter." is a valid result. If the AI or both search services are down, the session ends in `error` with the reason.
- **Quota:** each research run uses one credit (100 per account by default).

## 2. Research workspace (`/research/:id`)

One page per matter: a **brief strip** (facts, issues found, law in play — provisions link to the Statute Explorer), the live pipeline while it runs, an honest error with **Run it again** if it stops, then the sections below. The **Precedents** section is a master–detail reader: a ranked docket on the left (score, court, year, citation; ↑/↓ or j/k to move) and the selected judgment on the right — five measured dimensions, what the Court decided, why it matches, the Court's own passages, and actions (Ask JurisConsult about it, bookmark, open the full text). The selection lives in the URL (`?p=`), the section in `?tab=`.


| Tab | Endpoint | What it shows |
|---|---|---|
| Precedents | `GET /api/research/{id}`, `/similarity-matrix` | The docket and reader described above. Written submissions and drafts open from the header |
| Similarity | `GET /api/research/{id}/similarity-matrix` | Factual 25%, Statutory 25%, Ratio 20%, Procedural 15%, Relief 15%. Cells are measured, or "n/a" if not measurable. A method note explains the measures, each row shows its method (semantic or lexical), and the evidence lists shared provisions, stages and terms |
| Ask the matter | `POST /api/research/{id}/chat` | Answers only from this matter's precedents. If they do not cover the point, it says so. Citation chips link to the cited judgments |
| Citation Network | `GET /api/research/{id}/citation-network` | Authorities that the retrieved index judgments themselves cite, and how many of them cite each one. No LLM |
| Adverse | `GET /api/research/{id}/adverse-precedents` | Similar Supreme Court cases where comparable relief was refused, each with an outcome line, ways to distinguish it, and a confidence. This is an AI reading of the stored passages and is labelled as such |
| Compare | `POST /api/research/{id}/compare` | 2–3 judgments side by side: measured scores, summaries and key passages, plus a labelled AI comparison |

## 3. Court memo (written submissions)

`POST /api/research/{id}/court-memo` (modal on the research page).

- Sections: court header, cause title, synopsis, list of dates (only dates stated in the facts, otherwise "Not stated"), questions of law, grounds with a cited precedent, precedents distinguished, and prayer.
- The model may cite **only** the matter's retrieved precedents. After generation, each cited precedent is matched to a stored judgment and its quoted holding is searched for in the stored text. Failures are listed as `warnings` and the citation is marked unverified.
- Copy, Markdown download and print are available in the modal.

## 4. JurisConsult assistant (`/chat` and floating copilot)

- **Where:** the full page at `/chat` and a floating drawer on every app page (`FloatingCopilot`). It can be bound to a research matter and to a focus precedent.
- **How:** a tool-using agent (`search_case_law`, `read_judgment`, `get_statute`, `map_section`, `get_matter`, up to 5 steps). Statutes cited in the question are fetched from the statute DB first.
- **Verification:** each case named in the draft answer must match a source a tool retrieved. Otherwise the model gets one revision round; anything still unmatched is shown under "⚠️ Not verified by VerdictIQ" and returned in `unverifiedCitations`.
- **UI:** markdown answers, verified-citation chips ("Read by VerdictIQ before answering" or "Found in search results"), the agent's tool steps, a "Not verified" notice for unmatched names, statute cards and prompt starters (`GET /api/chat/starters`).

## 5. Citation Verifier (`/verify`)

Paste text (`POST /api/verify/citations`) or upload a PDF (`POST /api/verify/upload`): a petition, a draft or another AI's answer.

| Check | Against | Possible results |
|---|---|---|
| Case names and reporter citations (SCC, AIR, SCR, INSC, SCC OnLine) | VerdictIQ index, then Indian Kanoon | verified (with link; a note if the citation in the text differs from the one on record) / not found / unchecked when the search services are down |
| Quotations near a verified case | Stored passages of that case in the VerdictIQ index | found / not found in available text (the index holds key passages, not full judgments) / unchecked for Kanoon-only matches |
| Section and article references | Statute DB | valid / not found (for example "Section 999 IPC") |

A "not found" case carries the note that it may be a High Court or unreported case, a misspelling, or a fabricated citation, and should be checked before filing. It is not treated as proof of fabrication.

## 6. BNS Converter and transition engine (`/tools/bns-converter`)

- **Quick map:** `GET /api/statutes/map?act=ipc&number=302` → BNS 103, with the mapping's `verified` flag and note.
- **Which code applies:** `POST /api/statutes/transition` with offence date, FIR date, stage, proceeding start date and sections. The engine applies the 1 July 2024 commencement of BNS/BNSS/BSA, converts sections, names the provision behind each conclusion, and returns contested points (where High Courts differ) as warnings that recommend dual citation.

## 7. Statute Explorer (`/statutes`)

- Search provisions by words in the heading or text, with legal synonyms (`GET /api/statutes/search?q=`).
- Open a result to read the full provision text and its IPC↔BNS / CrPC↔BNSS / IEA↔BSA mappings. A single provision is also available directly at `GET /api/statutes/{act}/{number}` (e.g. `constitution/21a`, `ipc/498a`, `bns/103`).
- Coverage: the **complete Constitution** (Preamble + 506 articles, as on 1 May 2024), IPC, BNS, CrPC, BNSS, Evidence Act, BSA, CPC (sections only) and NI Act. Sources: [`backend/data/statutes/SOURCES.md`](../backend/data/statutes/SOURCES.md).

## 8. Legal drafts (`/drafts`)

- Templates (`GET /api/drafts/templates`): anticipatory bail, regular bail, quashing petition, writ petition (Art. 226/32), NI Act s.138 demand notice, commercial suit.
- `POST /api/drafts/generate` builds an editable draft from the user's facts and, optionally, a research matter's precedents. **Nothing is invented:** missing facts, dates, FIR numbers and advocate details are left as `______` blanks to fill in. Sections are dual-cited across the 2023 changeover (for example "Section 438 CrPC (now Section 482 BNSS)"); unverified mappings are marked "(verify)".
- `POST /api/drafts/pdf` renders an A4 PDF with PyMuPDF.

## 9. Account, history, bookmarks, dashboard and analytics

| Page | Endpoint(s) | Notes |
|---|---|---|
| `/login`, `/register` | `/api/auth/register`, `/login`, `/logout`, `/refresh`, `/me` | Self-hosted JWT + bcrypt; refresh token in an HTTP-only cookie |
| `/dashboard` | `GET /api/dashboard` | “The desk”: a facts box that opens New Research prefilled, the four instruments, counts, recent matters, bookmarks and a daily note from the archive of iconic judgments |
| `/history` | `GET /api/research`, `DELETE /api/research/{id}`, `DELETE /api/research/all/clear` | Paginated past matters |
| `/bookmarks` | `GET/POST /api/bookmarks`, `DELETE /api/bookmarks/{id}` | Saved judgments with a note and collection |
| `/analytics` | `GET /api/analytics/api-usage` | LLM and Kanoon call counters, latency and tokens since the last restart (real telemetry, starting at zero) |
| `/profile`, `/settings` | `GET/PUT /api/profile`, `GET /api/profile/credits` | Name, organisation, practice area, quota |
| `/help` | none | How to use the features and how the scores are measured |

## 10. Everywhere in the app

- **Command palette** (Ctrl/⌘ K, or `/`): jump to any page or recent matter, ask JurisConsult (`/chat?q=`), research the typed facts (`/research/new?facts=`) or search the statutes (`/statutes?q=`).
- **JurisConsult** (`/chat`): a conversation column (answers in serif, revealed paragraph by paragraph; verified authorities, unverified warnings, the step-by-step trace and quoted statute text under each answer; one-click retry on errors) and a sources rail that gathers every authority and statute cited in the conversation. `/chat?q=` asks immediately.

## 11. Portal (Astro, marketing)

Front page with a “File your facts” form that opens New Research prefilled; The product; **Iconic judgments** (`/judgments`, 23 landmark Supreme Court judgments with citation and one-line holding, filterable by area, each linking to the full text and to JurisConsult); **Judgment watch** (`/judgments/upcoming`: links to the official and independent sources that list upcoming pronouncements, plus a live feed of the newest judgments in VerdictIQ's index from `GET /api/public/judgments/recent`); The method; Columns; About; **The masthead** (`/masthead`, the team — names appear only there); access, legal and contact pages.

## 12. Page and endpoint map

| Page | Main endpoints |
|---|---|
| `/dashboard` | `/api/dashboard` |
| `/research/new` | `POST /api/research`, `POST /api/research/upload` |
| `/research/:id` | `/api/research/{id}`, `/similarity-matrix`, `/chat`, `/court-memo`, `/citation-network`, `/adverse-precedents`, `/compare`, `/document/download` |
| `/chat` (and floating copilot) | `POST /api/chat`, `GET /api/chat/starters` |
| `/verify` | `POST /api/verify/citations`, `POST /api/verify/upload` |
| `/tools/bns-converter` | `GET /api/statutes/map`, `POST /api/statutes/transition` |
| `/statutes` | `GET /api/statutes/search` |
| `/drafts` | `/api/drafts/templates`, `/generate`, `/pdf` |
| `/history`, `/bookmarks`, `/analytics`, `/profile`, `/settings`, `/help` | see §9 |

The `/api/chat/statute/*` endpoints (`search`, `mapping`, `{act}/{provision_type}/{number}`) expose the same statute DB to the chat UI. The backend serves OpenAPI docs at `/api/docs` in development only.
