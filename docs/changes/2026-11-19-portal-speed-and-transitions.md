# 2026-11-19 — Portal: speed, caching and direction-aware transitions

**Prompt (user):** "cache every page, it should load very fast, blazing fast; add beautiful … animations on next page, previous page, redirecting …; nowhere the UI/UX should be broken." (Started by a sub-agent, which the user then asked the captain to replace; the captain reviewed every change, removed a custom in-memory HTML cache as unnecessary risk, and finished it.)

- **No splash screen:** the ~1 s session splash is gone; the page shows as soon as it is parsed.
- **Prefetch:** `prefetch: { prefetchAll: true, defaultStrategy: 'viewport' }` — internal links are fetched once visible (works on touch devices; Astro skips Save-Data/2G; the cross-origin app links are untouched).
- **Caching (`public/_headers`):** `/_astro/*` immutable for a year; HTML `max-age=0, must-revalidate` (new deploys show immediately); images/favicons a day + stale-while-revalidate.
- **Fonts:** the three text faces in one non-blocking request with a preload; Material Symbols subset to the 9 icons the site uses (≈15 KB instead of ≈4 MB) — add new icon names to `MATERIAL_ICONS_USED` in `Layout.astro`.
- **Transitions:** View Transitions keyed on `html[data-astro-transition]`: forward = old page drifts left/blurs, new glides in from the right; Back mirrored; header bar has its own transition name so it stays put; slim progress bar only if a navigation takes > 150 ms; `prefers-reduced-motion` → instant swap.
- **Robustness:** scroll-reveal re-initialises on every swap and reveals on-screen content before the transition snapshot (Back shows the page as it was left); header listeners are aborted/re-bound per page (no duplicates), mobile menu closes before navigating; smooth scrolling disabled during swaps so Back lands on the saved position.
- **Fix:** an unescaped apostrophe in `research-lab.astro` (from an earlier edit) broke that page's content in the previous deploy.

**Verified (headless Microsoft Edge against `astro preview`):** home first heading 546 ms, no splash; 8 pages 200 with headings; client-side nav forward/back with directions `forward,back`; Sign In → app `/login`; no on-screen reveal element left hidden after navigation; mobile menu opens/closes (Escape); no JS errors.
