# VerdictIQ — Frontend & UI Architecture Specification

## 1. Overview

The frontend architecture consists of two interconnected, complementary layers:
1. **Authenticated Web Application (`/app`)**: Built with React 19, TypeScript, Vite 6, Tailwind CSS v4, React Router v7, and TanStack Query v5. Deployed to Cloudflare Pages (Port 5173 local, proxied to port 8002).
2. **Public Research & Marketing Portal (`/`)**: Built with Astro v7 and Tailwind CSS v4. Deployed to Cloudflare Pages (Port 4321 local).

---

## 2. Authenticated App Component Hierarchy

```
app/src/
├── components/
│   ├── auth/                       # AuthGuard, LoginForm, RegisterForm
│   ├── chat/                       # FloatingCopilot (Omnipresent AI drawer)
│   ├── layout/                     # AppShell, Sidebar, TopNav, MobileNav
│   ├── research/                   # Legal Intelligence Subsystem components:
│   │   ├── CourtMemoModal.tsx      # Formal court written submissions brief modal
│   │   ├── SimilarityHeatmap.tsx   # 5D explainable precedent similarity heatmap
│   │   └── SessionRAGChat.tsx      # Grounded precedent conversational RAG chat
│   └── shared/                     # Logo, PageLoader, Badge, Modal, Button
├── hooks/                          # Custom hooks (useSSEResearch, useAuth)
├── lib/
│   ├── api/                        # Axios HTTP clients:
│   │   ├── client.ts               # Base Axios client with silent 401 refresh interceptor
│   │   ├── auth.api.ts             # Login, register, refresh, me, logout
│   │   ├── chat.api.ts             # JurisConsult chat, starters, court memo, similarity matrix, RAG
│   │   ├── research.api.ts         # Session CRUD, PDF upload, download
│   │   ├── bookmarks.api.ts        # Judgment bookmarking & notes
│   │   ├── dashboard.api.ts        # Metrics & summary
│   │   ├── analytics.api.ts        # API tracker latency & telemetry
│   │   └── profile.api.ts          # Advocate profile & credit balance
│   ├── auth/                       # AuthContext, AuthProvider, useAuth
│   ├── query/                      # TanStack Query Client & standardized queryKeys
│   └── utils/                      # cn, formatting, zod validation schemas
├── pages/
│   ├── DashboardPage.tsx           # Advocate dashboard & research activity
│   ├── NewResearchPage.tsx         # Case fact input & PDF petition upload
│   ├── ResearchDetailPage.tsx      # Precedent viewer with 3-way view switcher (Precedents, Heatmap, RAG)
│   ├── JurisConsultPage.tsx        # Dedicated conversational legal copilot workbench (/chat)
│   ├── HistoryPage.tsx             # Past research sessions archive
│   ├── BookmarksPage.tsx           # Saved legal judgments with notes
│   ├── AnalyticsPage.tsx           # API telemetry, Groq latency, and token charts
│   ├── ProfilePage.tsx             # Advocate profile & plan credit limits
│   ├── SettingsPage.tsx            # Application preferences
│   ├── HelpPage.tsx                # Documentation & legal research guide
│   └── auth/                       # LoginPage.tsx, RegisterPage.tsx
└── router/
    └── index.tsx                   # React Router v7 routes & lazy load definitions
```

---

## 3. Route Inventory

| Path | Page View | Access | Description |
| :--- | :--- | :--- | :--- |
| `/login` | `LoginPage` | Public | Native in-app login with seeded test credential autofill |
| `/register` | `RegisterPage` | Public | Advocate registration with practice area selection |
| `/dashboard` | `DashboardPage` | Authenticated | User dashboard, credit balance, and recent research sessions |
| `/chat` | `JurisConsultPage` | Authenticated | **JurisConsult AI**: Dedicated conversational legal copilot workbench |
| `/research/new` | `NewResearchPage` | Authenticated | Case fact text input & PDF petition file upload form |
| `/research/:id` | `ResearchDetailPage`| Authenticated | Multi-mode workbench: Controlling Precedents, 5D Similarity Heatmap, Precedent RAG Chat, and Court Memo Generator |
| `/history` | `HistoryPage` | Authenticated | Chronological archive of past research sessions |
| `/bookmarks` | `BookmarksPage` | Authenticated | Saved judgments with advocate annotations |
| `/analytics` | `AnalyticsPage` | Authenticated | Real-time Groq LLM latency, token counts, and API telemetry |
| `/profile` | `ProfilePage` | Authenticated | Advocate profile, firm designation, and credit usage |
| `/settings` | `SettingsPage` | Authenticated | Application preferences and notifications |
| `/help` | `HelpPage` | Authenticated | Legal research documentation & user manual |

---

## 4. Legal Intelligence UI Subsystems

### A. Court-Ready Written Submissions Modal (`CourtMemoModal.tsx`)
- **Invocation**: Triggered via the "Court Written Submissions" action button in `ResearchDetailPage.tsx`.
- **Customization Controls**: Forum selector (Supreme Court, High Court, Sessions Court, NCLT) and Side selector (Petitioner/Appellant, Respondent/State).
- **Typesetting**: Authentic Indian legal brief formatting with uppercase headings, indented argument blocks, and blockquotes for judicial ratio excerpts.
- **Export Actions**:
  - `Copy Submissions`: Full plain text/markdown copied to clipboard.
  - `Download (.md)`: Formatted markdown file saved to disk.
  - `Print / Save PDF`: Clean `@media print` styling configured for Indian legal paper margins with page breaks.

### B. Multidimensional Similarity Heatmap (`SimilarityHeatmap.tsx`)
- **Invocation**: Embedded as Tab 2 in `ResearchDetailPage.tsx`.
- **Visual Matrix**: Grid displaying each retrieved judgment across 5 dimensions (Factual, Statutory, Procedural, Relief, Ratio) with color-intensity scaling.
- **Interactivity**:
  - Column sorting: Re-ranks all precedents by clicking any dimension header.
  - Row expansion: Reveals the **Explainable Jurisprudential Distinction** note and mini-gauge breakdown.
  - View switcher: Toggles between **Heatmap Grid** and **Dimension Bars** comparative charts.

### C. Grounded Precedent RAG Chat (`SessionRAGChat.tsx`)
- **Invocation**: Embedded as Tab 3 in `ResearchDetailPage.tsx`.
- **Experience**: Multi-turn dialogue bounded strictly by the active session's retrieved precedents. Includes clickable citation badges and probing follow-up suggestion chips.

### D. JurisConsult AI Copilot (`JurisConsultPage.tsx` & `FloatingCopilot.tsx`)
- **Full Workbench (`/chat`)**: Multi-turn chat interface with categorized starter prompt collections (Bail & Criminal, BNS Reform, Constitutional Law, Commercial Litigation), context session switcher, and chat history export.
- **Omnipresent Floating Drawer (`FloatingCopilot.tsx`)**: Mounted globally in `AppShell.tsx`, allowing advocates to consult JurisConsult AI from any screen in the application without leaving their current task.

---

## 5. Authentication Architecture & Token Lifecycle

- **Protocol**: Self-hosted JWT authentication via FastAPI backend.
- **Access Token**: Short-lived (15 minutes) bearer token stored in memory (`tokenStore.get()`), never exposed in `localStorage`.
- **Refresh Token**: Long-lived (7 days) HTTP-only cookie (`verdictiq_rt`) with `SameSite=Lax` (Dev) / `SameSite=None` (Prod) and `Secure` flag in production.
- **Silent 401 Refresh Interceptor**: Axios response interceptor in [`client.ts`](file:///c:/Users/ParthaShankar/Projects/LawAssist-clone/app/src/lib/api/client.ts) catches expired token errors, queues pending requests, requests a fresh access token via `POST /api/auth/refresh`, and replays requests seamlessly.

---

## 6. Design System & Motion Architecture

- **Aesthetic**: Premium legal engineering standard comparable to top-tier developer tools (Linear, Raycast). Structured card surfaces (`card-surface`), soft-rounded rectangular geometry (`rounded-xl`, `rounded-2xl`), and crisp typography.
- **Animations**: Powered by `framer-motion` for smooth modal transitions, drawer slide-overs, and progress bars with `prefers-reduced-motion` compliance.
- **Dark Mode Support**: Deep slate tones with high-contrast text and accessible WCAG 2.1 AA color contrast ratios.
