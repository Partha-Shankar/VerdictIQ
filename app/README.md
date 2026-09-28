# VerdictIQ — Web Application Interface (`app/`)

> **Frontend Single Page Application (SPA)**  
> **Framework**: React 19 + TypeScript + Vite 6 + Tailwind CSS v4  
> **Deployment Target**: Cloudflare Pages (`https://verdictiq-app.pages.dev`)

---

## 1. Overview

The `app/` directory houses the interactive legal research and analysis console for **VerdictIQ**. Advocates and researchers submit factual narratives, configure court filters, review precedent citations, explore court hierarchies, bookmark judgments, and export jurisprudential research briefs.

---

## 2. Directory Structure

```text
app/
├── src/
│   ├── components/      # UI components (Layout, Header, Sidebar, Cards, Modal)
│   ├── pages/           # Application views:
│   │   ├── DashboardPage.tsx       # Research overview, activity graphs & metrics
│   │   ├── NewResearchPage.tsx     # Query input, jurisdiction filters, fact intake
│   │   ├── ResearchDetailPage.tsx  # Extracted ratio, statute map, precedent list
│   │   ├── BookmarksPage.tsx       # Saved precedents and annotations
│   │   ├── HistoryPage.tsx         # Past analysis sessions
│   │   ├── AnalyticsPage.tsx       # Court distribution & win-rate metrics
│   │   ├── ProfilePage.tsx         # User identity & practice area
│   │   ├── SettingsPage.tsx        # LLM temperature & interface preferences
│   │   └── HelpPage.tsx            # Architecture & zero-retention documentation
│   ├── lib/             # Axios client, SSE connection handlers, utilities
│   └── types/           # TypeScript interfaces matching backend API schemas
├── public/              # Static assets and icons
├── vite.config.ts       # Vite config with dynamic API proxy to port 8002
└── package.json         # React 19 dependencies & build scripts
```

---

## 3. Local Development

```powershell
cd app
npm run dev
```

- **Local URL**: [http://localhost:5173/](http://localhost:5173/)
- **API Proxy**: Automatically proxies `/api/*` to `http://127.0.0.1:8002` (configurable via `VITE_BACKEND_URL` environment variable).

---

## 4. Production Build & Deployment

```powershell
npm run build
```
- **Output Directory**: `dist/`
- **Cloudflare Pages Configuration**:
  - Build command: `npm run build`
  - Output directory: `dist`
  - Root directory: `app`
  - Environment variable: `VITE_API_BASE_URL=https://verdictiq-backend-s5xo.onrender.com/api`
