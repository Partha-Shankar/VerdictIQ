# LawAssist.ai — Frontend & UI Architecture Specification

## 1. Overview

The frontend architecture consists of two co-existing web applications:
1. **Authenticated Web App (`/app`)**: Built with React 19, TypeScript, Vite 6, Tailwind CSS v4, React Router v7, and TanStack Query v5. Deployed to Cloudflare Pages (Port 5173 local).
2. **Public Marketing Site (`/`)**: Built with Astro 7, HTML, and Vanilla CSS. Deployed to Cloudflare Pages (Port 4321 local).

---

## 2. Authenticated App Component Hierarchy

```
app/src/
├── components/
│   ├── auth/                       # AuthGuard, LoginForm, RegisterForm
│   ├── layout/                     # AppShell, Sidebar, Header, UserMenu
│   └── shared/                     # PageLoader, Badge, Modal, Button
├── hooks/                          # Custom hooks (useAuth, useResearch, useCopilot)
├── lib/
│   ├── api/                        # Axios & Hono RPC clients (auth, research, admin, copilot, drafts)
│   ├── query/                      # TanStack Query Client configuration
│   └── utils/                      # Formatting & CSS utility helpers
├── pages/
│   ├── DashboardPage.tsx           # Advocates Dashboard & recent research sessions
│   ├── NewResearchPage.tsx         # Manual fact input & PDF file upload
│   ├── ResearchDetailPage.tsx      # Ranked judgments, similarity scores, ratio summaries, PDF download
│   ├── CopilotPage.tsx             # Natural language AI Copilot research memo generator
│   ├── CitationGraphPage.tsx       # Precedent relationship visualizer (CITED, FOLLOWED, OVERRULED)
│   ├── DraftGeneratorPage.tsx      # AI Pleading Draft Generator & R2 export downloader
│   ├── RiskAnalysisPage.tsx        # Adverse precedent risk score & counter-arguments
│   ├── CaseComparisonPage.tsx      # Side-by-side case match percentages
│   ├── HistoryPage.tsx             # Past research sessions history
│   ├── BookmarksPage.tsx           # Bookmarked judgments & notes
│   ├── ProfilePage.tsx             # User profile & credit balance
│   └── admin/                      # Enterprise Admin Portal
│       ├── AdminLogin.tsx          # Admin portal login
│       ├── AdminDashboard.tsx      # User, Research, Revenue, Credit metrics
│       ├── AdminUsers.tsx          # User management grid, role promotion, credit adjustment
│       ├── AdminApis.tsx           # Kanoon, Workers AI, Auth telemetry
│       ├── AdminSystemHealth.tsx   # Edge service status indicators (D1, KV, R2, AI)
│       └── AdminAuditLogs.tsx      # Security & compliance audit log viewer
└── router/
    └── index.tsx                   # React Router v7 route definitions
```

---

## 3. Route Inventory

| Path | Page View | Access | Description |
| :--- | :--- | :--- | :--- |
| `/auth/login` | `LoginPage` | Public | Advocate authentication view |
| `/auth/register` | `RegisterPage` | Public | New advocate registration view |
| `/dashboard` | `DashboardPage` | Auth | User dashboard, credit balance, recent research |
| `/research/new` | `NewResearchPage` | Auth | Fact input & PDF petition upload form |
| `/research/copilot` | `CopilotPage` | Auth | AI Copilot research memo generator |
| `/research/:id` | `ResearchDetailPage` | Auth | Ranked judgments & ratio summaries view |
| `/research/:id/citation-graph` | `CitationGraphPage` | Auth | Visual citation relationship graph |
| `/research/:id/draft` | `DraftGeneratorPage` | Auth | Pleading draft generator & HTML/R2 downloader |
| `/research/:id/risk-analysis` | `RiskAnalysisPage` | Auth | Adverse precedent risk score & counter-arguments |
| `/research/:id/compare` | `CaseComparisonPage` | Auth | Side-by-side case comparison workspace |
| `/history` | `HistoryPage` | Auth | Research history list |
| `/bookmarks` | `BookmarksPage` | Auth | Saved judgments collection |
| `/admin/login` | `AdminLogin` | Public | Admin portal login |
| `/admin/dashboard` | `AdminDashboard` | Admin | Enterprise metrics & MRR analytics |
| `/admin/users` | `AdminUsers` | Admin | User management & credit allocation |
| `/admin/apis` | `AdminApis` | Admin | Real-time API latency & token counts |
| `/admin/system-health` | `AdminSystemHealth` | Admin | Edge infrastructure status indicators |
| `/admin/audit-logs` | `AdminAuditLogs` | Admin | Security audit trail viewer |

---

## 4. Authentication Architecture & Token Lifecycle

- **Provider**: `<ClerkProvider publishableKey={PUBLISHABLE_KEY}>` wraps the React root in [`app/src/main.tsx`](file:///d:/LawAssist/app/src/main.tsx).
- **Embedded Components**: Custom styled `<SignIn />` and `<SignUp />` components rendered at `/auth/login` and `/auth/register`.
- **Token Injection**: [`app/src/lib/api/client.ts`](file:///d:/LawAssist/app/src/lib/api/client.ts) request interceptor automatically calls `await (window as any).Clerk.session.getToken()` before sending HTTP requests, ensuring fresh Bearer JWT tokens without manual expiration handling.
- **Rendering Barrier**: `AuthContext` provides a `tokenReady` barrier that holds `isLoading: true` until Clerk JWT acquisition completes, ensuring UI components never fire unauthenticated 401 API calls.

---

## 5. Self-Hosted PDF Text Extraction Engine

- **Script**: Client-side PDF text parsing using `pdfjsLib`.
- **Worker Configuration**: `pdfjsLib.GlobalWorkerOptions.workerSrc = "/pdf.worker.min.mjs"`.
- **Hosting**: Direct origin serving from `app/public/pdf.worker.min.mjs` (compiled into `dist/pdf.worker.min.mjs`). This eliminates external CDN dependencies, version mismatch 404s, and cross-origin CORS blocks.

---

## 6. Design System & Aesthetics

- **Styling**: Tailwind CSS v4 with custom dark mode glassmorphism surfaces (`bg-slate-950`, `bg-slate-900/80`, `border-slate-800`).
- **Icons**: Lucide React (`Bot`, `Scale`, `FileText`, `Sparkles`, `GitFork`, `AlertTriangle`, `Columns`, `ShieldCheck`).
- **Typography**: Inter / Outfit Google Fonts with monospace code snippets (`font-mono`).

