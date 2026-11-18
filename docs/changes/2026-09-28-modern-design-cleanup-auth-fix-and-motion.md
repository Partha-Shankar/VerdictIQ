# Change Record: 2026-09-28 — Modern Design Cleanup, In-Webpage Authentication, and Premium Motion System

## 1. User Prompts & Directives
1. **Design System & Feature Elimination**:
   > *"Remove all pill-shaped UI designs throughout the site. Remove the 'Evolution' and 'Roadmap' sections entirely. Add a loading animation that displays for approximately 1 second during initial page load. Fix the Sign In page which is currently returning a 404 error. Implement exceptional transitions, micro-interactions, navigation animations, page transitions, hover effects, and motion design that feel premium, polished, and state-of-the-art."*
2. **Webpage Integration Directive**:
   > *"instead of pill shape integrate with webpage onlyu"*

---

## 2. Architectural Decisions & Root Cause Analysis

### A. Authentication 404 Root Cause & Resolution
- **Problem**: Accessing `/login` or clicking "Sign In" produced a 404 error or broken redirect loop.
- **Diagnosis**:
  1. On the Astro marketing portal (`/`), `src/pages/login.astro` and `src/pages/register.astro` were previously thin shell scripts attempting to execute `window.location.replace('/app/auth/login')`. Because `/app` was not a mounted sub-path in Astro or on Cloudflare Pages (`verdictiq.pages.dev`), any access to `/login` resulted in a 404 Not Found error.
  2. In the React SPA (`app/`), the router only declared `/auth/login` and `/auth/register`. Route aliases (`/login`, `/signin`, `/register`, `/signup`) were unmapped, causing React Router's fallback to kick in.
  3. Direct URL access and browser refreshes on Cloudflare Pages for the SPA returned 404 because `app/public/_redirects` was missing.
- **Solution — Direct Webpage Integration**:
  1. Converted `src/pages/login.astro` and `src/pages/register.astro` from redirect stubs into **fully integrated, in-webpage experiences**. They now utilize `Layout.astro` (sharing the global header navigation, brand logo, neural background effects, and footer).
  2. Integrated native client-side authentication handlers that communicate directly with the FastAPI REST backend (`/api/v1/auth/login` and `/api/v1/auth/register`), store tokens in `localStorage`, provide real-time validation and error feedback, and smoothly route authenticated advocates to the research workbench console (`/dashboard`).
  3. Added comprehensive route aliases in `app/src/router/index.tsx` (`/login`, `/signin`, `/register`, `/signup`).
  4. Added `app/public/_redirects` (`/* /index.html 200`) to guarantee seamless SPA fallback on Cloudflare Pages across all direct links and browser refreshes.

### B. Global Elimination of Pill-Shaped Components
- **Problem**: Outdated pill-bubble shapes (`rounded-full`) were pervasive across badges, tags, buttons, search bars, and toggle switches.
- **Modernization**:
  1. **`src/components/ui/Badge.astro`**: Converted from `rounded-full` to modern soft-rounded rectangles (`rounded-md` / `rounded-lg`) with subtle border geometry and refined typography.
  2. **`src/components/navigation/Header.astro`**: Modernized Sign In (`rounded-xl` with surface container) and CTA buttons (`rounded-xl` with primary shadow elevation). Removed pill geometry.
  3. **`src/pages/index.astro`**: Replaced hero CTA pill container with modern `rounded-xl` button, skeleton loaders with `rounded-sm` bars, and tags with `rounded-md` rectangular chips.
  4. **`src/pages/pricing.astro`**: Overhauled the billing toggle into a modern segmented control container (`rounded-2xl`) with soft-cornered track (`rounded-lg`) and slider tab (`rounded-md`).
  5. **`src/pages/intelligence.astro`**: Converted all extraction chips, match indicators, and text mockup bars to soft-rounded rectangles (`rounded-md`, `rounded-sm`).
  6. **React Web App (`app/src/`)**: Removed `rounded-full` from `Sidebar.tsx` credit meters/plan badges, `DashboardPage.tsx` status badges/activity icons, `NewResearchPage.tsx` progress indicators/analysis chips, and `RegisterPage.tsx`.

### C. Removal of "Evolution" and "Roadmap" Sections
- **`src/pages/index.astro`**: Completely excised `const roadmapItems` and `<section id="roadmap">`.
- **`src/pages/intelligence.astro`**: Completely excised `const roadmapPhases` and the 5-phase "Evolution Roadmap" section ("Our path toward a dedicated Indian Legal LLM").
- **`src/pages/roadmap.astro`**: Deleted the obsolete standalone page file.
- **Navigation & Sitemaps**: Removed `/roadmap` from `Header.astro`, `Footer.astro`, and `public/sitemap.xml`. Updated `terms.astro` to remove phase roadmap references.

### D. 1-Second Premium Initial Loading Experience
- **Architecture**: Integrated into `src/layouts/Layout.astro`.
- **Root Cause of Sticking Loader**: When navigating via Astro's `<ClientRouter />`, new pages were injected with the loader markup into the DOM while `<script is:inline>` did not re-run without `data-astro-rerun`, leaving the loader permanently visible with `opacity: 1`.
- **Permanent Solution**:
  1. Converted the entire animation to **pure CSS keyframe animation** (`@keyframes verdictiqLoaderExit`) running on the browser compositor with `animation-fill-mode: forwards`. At 1.05s it automatically and deterministically sets `opacity: 0; visibility: hidden; pointer-events: none; display: none;` without requiring any JavaScript timers.
  2. Applied `transition:persist="initial-loader"` so Astro's View Transitions engine preserves the dismissed state and does NOT re-inject an active loader on client route changes.
  3. Integrated `sessionStorage.getItem('verdictiq_loader_shown')` so it only displays once per session (on first entry) and never re-triggers or delays internal navigation.
  4. Added multi-layer escape hatches (`onclick="this.remove()"`, a 1.15s fail-safe removal timer, and an `astro:page-load` cleanup listener).
  5. In the React app, added an 8000ms network timeout to `apiClient` and a 2500ms safety race to `AuthContext.bootstrap()` to ensure `PageLoader` never hangs if an external backend is cold-starting.

### E. Premium Motion System
- **View Transitions**: Integrated Astro View Transitions with custom cubic-bezier crossfade animations (`vt-fade-in` and `vt-fade-out`) in `src/styles/global.css`.
- **Header Scroll Elevation**: Added dynamic scroll listener in `Header.astro` that transitions `#header-inner` glass blur and shadow depth when scrolling past 20px.
- **Interactive Card Elevation**: Added `.hover-card-elevate` class for smooth lift micro-interactions.
- **Reduced Motion Support**: Fully respects WCAG accessibility standards with `prefers-reduced-motion: reduce`.

---

## 3. Verification & Build Status
- **Astro Marketing Portal**: `npm.cmd run build` compiled 24 static pages with 0 errors in 1.06s.
- **React Web App**: `npm.cmd run build` in `app/` bundled 2,375 modules with 0 errors in 7.20s.
- **SPA Fallback**: Verified presence of `app/dist/_redirects`.
