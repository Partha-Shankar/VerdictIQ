# VerdictIQ — Frontend, Design System and UI

As built on `v3/core`, 2026-11-19. The portal (Astro, `src/`) and the web app (React, `app/`) share one visual language: a **broadsheet** — a law-report newspaper on ivory paper. Light theme only.

## 1. Design language

| Element | Value |
|---|---|
| Paper / ink | `#FAF7EF` background, `#FFFDF8` cards, `#17181C` ink, hairline rules `#24221E` / `#DCD3C1` |
| Brand | Blue `#0038A8`, gold `#D0A050` (gold ink `#8F6419` for text) — sampled from the brand logo |
| Type | Playfair Display (headlines), Newsreader (reading text, answers), IBM Plex Sans (app UI), IBM Plex Sans Condensed (small meta labels), IBM Plex Mono (citations, numbers), Outfit (the wordmark) |
| Signatures | Whitespace and soft cards instead of rules (hairline rings, radii 8–26 px, soft shadows), no labels above headings, sentence-case UI text, gold accents, paper grain in the background |
| Logo | The bookmark-V mark, vectorised from the brand PNG (`BrandMark.tsx`, `LogoSprite.astro`, `public/favicon.svg`). It can animate: the pages fan open and the gold check is drawn (loader, sign-in, chat) |

Copy rule: marketing pages may be playful; the app is terse. Neither may claim anything the system does not do (see `AGENTS.md`).

## 2. Portal (`src/`)

- `layouts/Layout.astro` — fonts, SEO, view transitions, scroll reveal; `Header.astro` (one compact sticky bar: logo, six links, Sign in, Open the app; a hairline appears after scrolling; full-screen menu on mobile with the bar kept pinned); `Footer.astro` (four link columns and the copyright; no personal names).
- `styles/global.css` — the whole design system as named classes (`.hdr`, `.hero`, `.headline`, `.sec-title`, `.btn`, `.feats`, `.panel`, `.faq`, `.cta`, `.entry`, `.feed`, `.prose` …) plus direction-aware view transitions.
- Components: `FactsForm.astro` (GET form to the app's `/research/new?facts=`; works without JS), `LatestFeed.astro` (live list from `GET /api/public/judgments/recent` through the app's `/api` proxy, with loading, waking-up and error states), `PageHead.astro`.
- Data: `data/iconic.ts` (23 iconic judgments: citation, bench where notable, one-line holding), `data/columns.ts` (column metadata; bodies in `pages/blog/*.astro`, rendered by `layouts/Article.astro`), legal pages via `layouts/FinePrint.astro`.
- Pages: `/`, `/intelligence`, `/judgments`, `/judgments/upcoming`, `/research-lab`, `/blog` (+6), `/about`, `/masthead` (the only page with team names), `/access`, `/contact`, `/changelog`, `/press`, `/security`, `/privacy`, `/terms`, `/cookies`, 404. `/showcase`, `/pricing`, `/get-access`, `/login`, `/register` redirect.

## 3. App shell (`app/src/components/layout/`)

- **Sidebar** grouped like a newspaper index — *The desk* (Dashboard, Matters, Bookmarks), *Counsel* (JurisConsult), *Instruments* (Verify citations, BNS converter, Statutes, Legal drafts) — with the research allowance and the account at the foot. Collapses to icons (remembered for the tab).
- **TopNav**: section › page title, today's date, the command-palette trigger and New research.
- **Command palette** (`components/command/CommandPalette.tsx`, Ctrl/⌘ K or `/`): pages, recent matters, and actions on the typed text (ask JurisConsult, research these facts, search the statutes).
- **Motion**: direction-aware page transitions (`components/motion/PageTransition.tsx`), spring-animated active markers (`layoutId`), typeset headlines, staggered lists. `MotionConfig reducedMotion="user"` and a CSS reduced-motion block turn it all off for users who ask.
- Tokens live in `app/src/styles/index.css` under the old names (`--color-primary`, `--color-surface-container-*` …), so every page shares the palette; `PageHeader.tsx` gives pages the same headline + optional standfirst; the `kicker` utility is a quiet sentence-case label.
- Note: a nested `<AnimatePresence mode="wait">` inside a page must set `initial={false}`; otherwise its first child can stay at its `initial` style under the page-transition presence.

## 4. Research workspace

- `/research/new` (`NewResearchPage.tsx`): the brief (serif textarea, samples, live checklist), PDF upload, allowance, "how the desk works", recent matters. Filing navigates to the matter.
- `/research/:id` (`ResearchDetailPage.tsx`): header actions, brief strip, live pipeline tracker (polls every 2.5 s), error with **Run it again**, and sections (`?tab=`): Precedents (docket + reader, `?p=` selects; ↑/↓ or j/k), Similarity (`SimilarityHeatmap`), Ask the matter (`SessionRAGChat`), Citation network, Adverse, Compare (`InsightsPanels`). Written submissions open `CourtMemoModal`.

## 5. JurisConsult (`/chat`) and the copilot

- Conversation column: question blocks, answers in serif revealed paragraph by paragraph (`Markdown.tsx`), then `AgentEvidence` (verified authorities, unverified warning, "How I found this" trace) and `StatuteCard`s; follow-ups; errors render as a card with **Try again**.
- Matter bar: bind a research matter and focus one of its precedents (both in the URL).
- Sources rail (xl screens): every authority and statute cited so far, and the last answer's steps.
- `/chat?q=` asks immediately (used by the portal, dashboard and command palette).
- `FloatingCopilot.tsx`: a quick-question panel on other pages; hidden on `/chat` and inside a matter, which have their own Ask actions.

## 6. Authentication

Unchanged: access token in memory, refresh token in an HTTP-only cookie through the same-origin `/api` proxy; `AuthGuard` keeps the full return path (including `?facts=` / `?q=`) through sign-in. `AuthPanel.tsx` is the front-page panel beside the sign-in and registration forms.
