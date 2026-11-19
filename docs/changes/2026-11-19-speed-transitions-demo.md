# 2026-11-19 — Speed (caching everywhere), page transitions, demo account

**Prompts (user):** "cache every page, it should load very fast, blazing fast; add beautiful complex state of the art animations on next page, previous page, redirecting…; cache everything…; nowhere the user experience and design, UI/UX should be broken" · "add a demo user below in the sign in and autofill the credentials if the user selects that option" · "do everything fast and deploy".

## Speed / caching (app)
- **Bundle:** vendor libraries split into long-lived chunks (`vendor-react`, `vendor-core`, `vendor-motion`, `vendor-query`, `vendor-icons`); the floating copilot (and the Markdown renderer) is lazy → app code chunk 55 KB (was 840 KB, everything in one file).
- **Prefetch:** every page chunk is downloaded in the background after the first screen (skipped on data-saver/2G); sidebar/mobile links prefetch their page + list data on hover/focus/touch; research rows in History/Dashboard prefetch the session on hover.
- **Persisted query cache:** TanStack Query results are saved to **sessionStorage** (`vq.query-cache`, 12 h max age, cache buster) — reload/back renders from cache, then refreshes in the background (stale-while-revalidate). Research sessions still running are never persisted. Logout clears it.
- **Service worker** (vite-plugin-pwa, Workbox): precaches the app shell and assets (32 files); Google Fonts cached; `/api` never cached by the SW. New deploys show a "new version ready — Reload" toast (never a forced reload).
- **HTTP caching:** `/assets/*` immutable for a year; `sw.js` no-cache. Backend marks user-independent reference data `public` (statute search/lookup/map, chat starters: `max-age=3600, s-maxage=86400`); the Pages proxy edge-caches only such responses (200, `public` + `s-maxage`, no Set-Cookie). Errors are never cached.

## Transitions / animations (app)
- Direction-aware page transitions (`components/motion/PageTransition.tsx`): forward = new page glides in from the right (spring, slight blur), Back = mirrored, redirects = soft cross-fade with depth. Direction comes from the history index, so browser Back/Forward animate correctly. The leaving page keeps its own route/location while it animates out (no flashes of the next page's state).
- Sign-in ↔ app section transition (blur/scale), route progress bar, sliding active-nav highlight (sidebar + mobile, shared `layoutId`), scroll position restored on Back/Forward, new pages start at the top. `MotionConfig reducedMotion="user"`. Animations leave no transform/filter behind (fixed-position modals unaffected).

## Demo account
- Backend `app/services/demo_account.py`: `demo@verdictiq.app` / `VerdictIQ-Demo-2026` (public), created on startup if missing (password restored if it drifted); password and profile are read-only (403); 30 research sessions per day (daily reset, honest "try tomorrow" message); `isDemo` on the user object. Tests: `tests/integration/test_demo_account.py`.
- Sign-in page: "Try the demo account" card with the credentials and a **Use demo account** button that fills the form (no auto-submit); notes that it is shared and not for real client data. Settings shows a read-only note for the demo account.

## Verification
- Backend: 141 passed. App: `tsc -b --noEmit` 0; build ✓.
- Headless Microsoft Edge walkthrough against the production build (vite preview + local API): demo autofill + sign-in (1.7 s), History/Statutes navigation, browser Back/Forward land on the right pages, Back animates in the opposite direction (transform samples), no leftover transform/filter after transitions, `/legal-draft` → `/drafts`, Settings `?tab=security` read-only for demo, query cache persisted, reload to first heading < 1 s, service worker registered, logout clears `vq.*` storage. Only console messages: expected 401s from the session check on the sign-in page.
