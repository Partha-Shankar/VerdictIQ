<div align="center">

# VerdictIQ

**AI-assisted precedent research for Indian law: grounded in real judgments, checked before it answers.**

[Portal](https://verdictiq-portal.pages.dev) · [Web app](https://verdictiq-app.pages.dev) · [API health](https://verdictiq-api.onrender.com/health)

![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-async-009688?logo=fastapi&logoColor=white)
![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5.6-3178C6?logo=typescript&logoColor=white)
![Astro](https://img.shields.io/badge/Astro-7-FF5D01?logo=astro&logoColor=white)
![Qdrant](https://img.shields.io/badge/Qdrant-hybrid_search-DC244C)
![Cloudflare](https://img.shields.io/badge/Cloudflare-Pages_%26_Workers_AI-F38020?logo=cloudflare&logoColor=white)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)

</div>

---

Describe a matter in plain language, or upload a petition PDF. VerdictIQ extracts the legal issues, retrieves the closest Supreme Court and High Court precedents, and explains *why* each one matches on five measured dimensions. You can then work the matter: ask grounded questions, trace the citation network, surface adverse precedents, compare judgments side by side and draft written submissions.

> **One rule above all: never fabricate legal content.** No invented cases, citations, section numbers, quotations or scores. When a language model or a data source is unavailable, the API says so (`503 AI_UNAVAILABLE`, "not found", "unchecked") instead of returning something that only looks like an answer.

## Contents

- [Features](#features)
- [How it works](#how-it-works)
- [Tech stack](#tech-stack)
- [Retrieval quality](#retrieval-quality)
- [Repository layout](#repository-layout)
- [Getting started](#getting-started)
- [Configuration](#configuration)
- [API](#api)
- [Deployment](#deployment)
- [Data sources](#data-sources)
- [Disclaimer](#disclaimer)
- [License](#license)

## Features

| | |
|---|---|
| **Precedent research** | LLM issue extraction → hybrid search over VerdictIQ's own Supreme Court index (plus Indian Kanoon for High Courts) → a summary of each judgment written from its stored passages → a measured similarity score. Progress is shown live, stage by stage. |
| **Explained similarity** | Five dimensions: factual 25%, statutory 25%, ratio 20%, procedural 15%, relief 15%. Each score states how it was measured; `n/a` means the dimension could not be measured, never a guess. |
| **Matter workspace** | A ranked docket and reader, a similarity matrix, *Ask the matter* (answers only from the matter's own precedents), the citation network, adverse precedents and side-by-side comparison. |
| **JurisConsult agent** | A tool-calling agent: case search, judgment reader, statute lookup, IPC↔BNS mapping and matter context. A verification pass flags any case its tools did not actually retrieve. |
| **Find cases** | One search box for keywords, parties, judges, case numbers, CNR and neutral / SCR / SCC / AIR citations. It covers 38,293 reported Supreme Court judgments since 1950 plus Indian Kanoon, re-ranks results with Workers AI and opens official PDFs and translations. |
| **Citation Verifier** | Checks the case names, reporter citations, quotations and section numbers in any text or PDF, including another AI's answer. |
| **BNS transition engine** | A deterministic engine (no AI) for the 1 July 2024 changeover: IPC↔BNS, CrPC↔BNSS and IEA↔BSA mappings, and which code applies given the offence, FIR and proceeding dates. |
| **Statutes** | Full text of the Constitution, IPC / BNS, CrPC / BNSS, IEA / BSA, CPC and the NI Act (3,177 provisions); 1,576 Central Acts linked to their official text on India Code; plain-language summaries of key digital laws. |
| **Drafts and submissions** | Bail, quashing, writ, cheque-dishonour notice and commercial-suit drafts, plus written submissions. Unknown facts stay as blanks, only the matter's own precedents are cited, and each draft can be exported as an A4 PDF. |

## How it works

```mermaid
flowchart LR
    U([User]) --> P["Portal<br/>Astro · Cloudflare Pages"]
    U --> A["Web app<br/>React 19 · Cloudflare Pages"]
    A -->|"/api/*"| F["Pages Function<br/>same-origin proxy + edge cache"]
    F --> B["FastAPI backend<br/>Python 3.12"]
    B --> DB[("PostgreSQL<br/>SQLite locally")]
    B --> Q[("Qdrant<br/>sc_judgments_v1 · sc_catalogue_v1")]
    B --> L["LLM chain<br/>Groq → OpenRouter → Cerebras → Workers AI"]
    B --> W["AI Worker<br/>rerank · embed · fallback LLM"]
    B --> K["Indian Kanoon API"]
    B --> R2[("Cloudflare R2<br/>uploaded PDFs")]
    I["indexer/ (offline)<br/>Supreme Court judgments"] -.-> Q
```

One research request, end to end:

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant App as Web app
    participant API as Backend
    participant AI as LLM chain
    participant IDX as Qdrant
    participant IK as Indian Kanoon
    U->>App: Describes the facts (or uploads a PDF)
    App->>API: POST /api/research
    API-->>App: sessionId
    API->>AI: Extract issues, provisions, stage, relief, search queries
    API->>IDX: Hybrid search (dense + BM25, fused with RRF)
    API->>IK: Supplementary High Court search (tolerated if down)
    API->>API: Score five similarity dimensions
    API->>AI: Summarise each judgment from its stored passages
    loop every 2.5 s until done
        App->>API: GET /api/research/{id}
    end
    App->>U: Docket, reader, similarity, Q&A, network, adverse, compare
```

The research pipeline runs as an in-process asyncio task and stores its progress in the database, which the app polls, so there is no separate queue or worker to run. The browser only ever talks to its own origin: a Cloudflare Pages Function proxies `/api/*` to the backend, keeps the refresh cookie first-party, rides out free-tier cold starts and edge-caches public reference data.

## Tech stack

| Layer | Technology |
|---|---|
| Portal (`/`) | Astro 7, Tailwind CSS 4, View Transitions |
| Web app (`app/`) | React 19, TypeScript 5.6, Vite 6, React Router 7, TanStack Query 5 (persisted cache), framer-motion, Tailwind CSS 4, Radix primitives, Workbox PWA |
| API (`backend/`) | FastAPI, Pydantic 2, SQLAlchemy 2.0 (async), Alembic, SlowAPI, httpx, structlog, PyMuPDF, JWT + bcrypt |
| Retrieval | Qdrant: dense `BAAI/bge-small-en-v1.5` (384-d, fastembed / ONNX) + sparse BM25, fused with Reciprocal Rank Fusion; `bge-reranker-base` on Workers AI re-ranks Find cases |
| Language models | One OpenAI-compatible client with tool calling and per-model failover: Groq → OpenRouter → Cerebras → Cloudflare Workers AI (last resort, no tool calls). Ollama for local, key-free development |
| Data | PostgreSQL in production, SQLite locally and in tests; Cloudflare R2 for uploaded files |
| Offline indexer (`indexer/`) | PyMuPDF, rhetorical-role segmentation (Facts / Issues / Ratio / Ruling), provision extraction, fastembed, qdrant-client |
| CI | GitHub Actions: backend tests, migration check, app typecheck and build, portal build |

## Retrieval quality

The passage index holds **40,691 passages from 10,190 Supreme Court judgments** (1985–2025). The catalogue used by Find cases covers **38,293 reported Supreme Court judgments since 1950**.

Measured on 31 fact-pattern queries across 17 areas of law (bail, cheque dishonour, constitutional writs, dowry, arbitration and others). Relevance is judged by whether a retrieved judgment applies the provisions the facts raise:

| Mode | Precision@5 | MRR@10 | Median latency |
|---|---|---|---|
| BM25 only | 0.832 | 0.903 | 132 ms |
| Dense only | 0.826 | 0.930 | 127 ms |
| **Hybrid (RRF)** | **0.877** | **0.919** | 130 ms |

Reproduce with `indexer/eval/hand_check.py`; per-query results are in `indexer/eval/results/`.

## Repository layout

```
├── app/                    React web app
│   ├── functions/api/      Cloudflare Pages Function: the /api proxy and edge cache
│   └── src/                pages, components, lib (api client, auth, query cache, motion), styles
├── backend/                FastAPI service
│   ├── app/                api/v1/endpoints, core, db, models, schemas, services, bundled source data
│   ├── alembic/            database migrations
│   ├── data/statutes/      statute texts and mappings, with SOURCES.md
│   ├── scripts/            statute seeder, Supreme Court catalogue and India Code index builders
│   └── tests/              unit and integration tests (no network)
├── indexer/                offline Supreme Court passage indexer and retrieval evaluation
├── workers/verdictiq-ai/   Cloudflare Worker over Workers AI
├── src/, public/           Astro portal
├── render.yaml             backend deployment blueprint
└── .github/workflows/      CI
```

## Getting started

**Prerequisites:** Python 3.12, Node.js ≥ 22.12. Optional: [Ollama](https://ollama.com) for a key-free local LLM, [uv](https://docs.astral.sh/uv/) for the indexer.

### 1. Backend (http://127.0.0.1:8002)

```bash
cd backend
python3.12 -m venv .venv               # Windows: py -3.12 -m venv .venv
source .venv/bin/activate              # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                   # Windows: copy .env.example .env
python scripts/seed_statutes.py        # loads the statute database into local SQLite
uvicorn app.main:app --reload --host 127.0.0.1 --port 8002
```

The template works as-is: with no `DATABASE_URL` the backend uses a local SQLite file and creates its tables at startup. Interactive API docs are served at `http://127.0.0.1:8002/api/docs` in development.

### 2. Web app (http://localhost:5173)

```bash
cd app
npm install
npm run dev                            # proxies /api to http://127.0.0.1:8002
```

### 3. Portal (http://localhost:4321)

```bash
npm install                            # at the repository root
npm run dev
```

### 4. Tests and checks

```bash
cd backend && pip install pytest pytest-asyncio pytest-cov && python -m pytest -q
cd app && npm run typecheck && npm run lint && npm run build
```

The backend suite runs entirely offline, with an in-memory database, a fake LLM and stubbed search services.

### What works without keys

| Missing | Behaviour |
|---|---|
| Every LLM key | AI features return `503 AI_UNAVAILABLE`, never a template answer. Set `LLM_PROVIDERS=ollama` and run Ollama locally to try them offline. |
| Qdrant | Research and Find cases use Indian Kanoon only; features that need the own index say it is unavailable. |
| Indian Kanoon | High Court coverage and Kanoon full texts are unavailable; the Supreme Court index and catalogue still work. |
| R2 storage | Uploaded PDFs are read and researched, but the original file is not kept. |

## Configuration

Settings are read from the environment or a `.env` file. The annotated templates are the reference:

- [`backend/.env.example`](backend/.env.example): database, auth, LLM providers, case index, Indian Kanoon, Workers AI, R2, rate limits and the demo account
- [`app/.env.example`](app/.env.example): API base path and optional build-time switches
- [`indexer/.env.example`](indexer/.env.example): Qdrant target for index builds and evaluation

The most important backend variables:

| Variable | Purpose |
|---|---|
| `APP_ENV` | `production` enables secure cross-site cookies and HSTS, hides `/api/docs` and disables Ollama |
| `DATABASE_URL` | `postgresql+asyncpg://…` in production; unset for local SQLite |
| `JWT_SECRET_KEY` | At least 32 random characters |
| `LLM_PROVIDERS` + `*_API_KEY` | Failover order and keys for Groq, OpenRouter, Cerebras or OpenAI |
| `QDRANT_URL`, `QDRANT_API_KEY` | The case index and catalogue collections |
| `INDIAN_KANOON_API_KEY` | High Court search, full texts and the cited-by graph, with a daily spending guard |
| `CORS_ORIGINS` | The web app and portal origins |

Never commit `.env` files; they are git-ignored.

## API

56 routes under `/api` in 13 routers, plus `/health`. Authentication uses a short-lived JWT access token (Bearer) and an HTTP-only refresh cookie.

| Router | Covers |
|---|---|
| `auth` | Register, login, logout, refresh, current user, change password |
| `research` | Create matters from text or PDF, status, similarity matrix, grounded chat, written submissions, citation network, adverse precedents, comparison, the uploaded document |
| `cases` | Find cases: search, Supreme Court catalogue and Kanoon readers, add a judgment to a matter |
| `chat` | JurisConsult agent and prompt starters |
| `statutes` | Provision search and text, section mapping, the BNS transition engine |
| `verify` | Citation verification of text or PDF |
| `drafts` | Templates, generation and PDF export |
| `sources` | Central Acts on India Code, digital-law summaries |
| `public` | Recent judgments feed for the portal |
| `bookmarks`, `dashboard`, `profile`, `analytics` | Account features and API usage telemetry |

The full, live schema is at `/api/docs` when the backend runs in development.

## Deployment

| Component | Target | How |
|---|---|---|
| Backend | Render web service | [`render.yaml`](render.yaml) blueprint, deployed on push. The build pre-downloads the embedding models; startup runs `alembic upgrade head` |
| Web app | Cloudflare Pages | `npm run build` in `app/`, then `wrangler pages deploy dist` from `app/` so the `/api` proxy function is included. Set the `BACKEND_URL` secret on the Pages project |
| Portal | Cloudflare Pages | `npm run build` at the root, then `wrangler pages deploy dist` |
| AI Worker | Cloudflare Workers | `wrangler deploy` in `workers/verdictiq-ai/`, with the shared `VQ_KEY` secret |
| Database | PostgreSQL (Neon) | Migrations run at backend start; `scripts/seed_statutes.py --database-url …` loads statutes |
| Indexes | Qdrant Cloud | Built offline with `indexer/` and `backend/scripts/build_sc_catalogue.py` |

The free tiers sleep when idle: the first request after a quiet spell can take a minute while the backend, database and index wake. The app shows a "waking up" notice and retries rather than failing.

## Data sources

| Data | Source | Licence |
|---|---|---|
| Supreme Court judgments and reporter metadata | AWS Open Data registry: Indian Supreme Court Judgments | CC BY 4.0 |
| Constitution of India; BNS, BNSS, BSA | Official Government of India publications | Government publication |
| IPC, CrPC, Evidence Act, CPC, NI Act | Open JSON encodings of the official texts | Open data |
| IPC↔BNS, CrPC↔BNSS, IEA↔BSA correspondence | NCRB correspondence tables | Government publication |
| Central Acts index | India Code (`indiacode.gov.in`), Act list via Open India Law | CC BY 4.0 |
| Digital laws | NyayKosh (NeGD) open API | Government open API |
| Live Supreme Court and High Court judgments | Indian Kanoon API | Paid API |

Provenance, versions and caveats for every statute file are in [`backend/data/statutes/SOURCES.md`](backend/data/statutes/SOURCES.md).

## Disclaimer

VerdictIQ is a research project, not a commercial service, and nothing it produces is legal advice. Retrieval and summaries can be incomplete or wrong: always read the judgment itself and verify every citation before relying on it or filing it.

## License

The source code is licensed under the [Apache License 2.0](LICENSE). Bundled data (statute texts, mappings, judgment metadata and the Central Acts index) keeps the licence of its source; see [Data sources](#data-sources).
