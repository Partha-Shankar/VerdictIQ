# 2026-11-20 — Apple-smooth motion, floating sidebar, Profile holds the desk

**Prompts (user):** "make the transitions and animations / add more and more effects transitions and animations / make it smooth like apple" · "remove the old ui elements … [four helper lines]" · "put all in profile page" (research allowance, Telemetry, Settings, Help) · "make the sidebar floating and curved".

## Motion system (app)
- `lib/motion.ts`: springs defined SwiftUI-style, by response and damping fraction (`snappy`, `smooth`, `gentle`, `bouncy`), plus easing curves (Apple's `0.32, 0.72, 0, 1`), `reveal` and `stagger` variants, and an `enter(delay)` helper.
  - `<MotionConfig>` makes the smooth, no-overshoot spring the default for every animation.
  - The 13 hand-written staggers that set only a delay now use `enter()`.
  - Tailwind's default transition curve is the Apple curve, so every hover and colour change glides the same way.
- **Page turns:** springs carry the motion, so a turn can be interrupted. Only transform and opacity animate; there are no whole-page filters. The exit takes 160 ms. Nothing is left on the page wrapper at rest.
- **Masthead:** compacts on scroll, Apple-nav style.
  - The bar goes from 89 to 60 px, the nameplate scales to 0.8, the motto and dateline fold away, and a soft shadow appears.
  - Thresholds at 56 and 12 px stop it flickering on pages that barely scroll.
- **Scroll reveals:** `Reveal`, `Stagger` and `StaggerItem` lift content 14 px with a 4 px focus pull as it enters view, once. They are used on the dashboard (tools, numbers, recent matters, bookmarks), Statutes, Profile, Matters and Bookmarks. A CSS `rise-children` stagger handles static grids (Telemetry, Verify).
- **Tabs:** `SlideSwitch` slides matter tab panels in the direction you move, crossfading the old and new panels together. The gold underline uses the snappy spring.
- **Numbers:** `CountUp` rolls the dashboard figures, similarity scores, dimension scores, Verify counts and the Profile allowance. It writes to the DOM directly, with no re-render per frame. Score bars grow from the left on a spring.
- **Details:**
  - Presses dip quickly (90 ms) and ease back slowly.
  - Letterpress lifts move on the Apple curve.
  - Rows nudge 3 px on hover.
  - Focus rings ease in.
  - With the command palette open, the page behind recedes (scale 0.985, dimmed), like an iOS sheet.
- "Reduce motion" is respected everywhere: `MotionConfig reducedMotion="user"` plus the CSS media query.

## Motion (portal)
- The shared curve is now Apple's.
- Reveals add a 5 px focus pull.
- The page turn is smoother: 620 ms in, a lighter rotation, and a hint of scale.
- In browsers with scroll-driven animations, the front-page nameplate recedes slightly as you scroll.
- Buttons get a press response.

## Cleaner pages
- Removed four lines:
  - the Find cases sources/disclaimer line;
  - "Hints for a sharper search…";
  - "Uses one research session · N left · Ctrl + Enter". A line now appears only when no sessions are left.
  - "Usually 20–60 seconds…", on both the New research rail and the progress card.
- **Profile** is rebuilt in the broadsheet style:
  - your name as the headline, with email and plan beneath;
  - the **research allowance**, with its reset time;
  - professional details;
  - **Your desk**: Settings, Telemetry, Help and Sign out.
- **Sidebar:**
  - Allowance, Telemetry, Settings and Help were removed; the foot is now you (Profile & settings) and sign out.
  - It is now a **floating, curved sheet**: inset 12 px, 22 px corners, a soft shadow and a frosted background. Its items and active highlight are rounded to match.
  - Collapsed, it becomes an 80 px floating rail.
- The JurisConsult pill is hidden on Profile, where it covered Save on phones.

## Caching ("also cache and test")
- **Edge-cached and public**, like the statute endpoints, so repeat requests come from Cloudflare's edge with a week-long stale copy and never wait for the backend to wake:
  - `/cases/courts`;
  - `/cases/sc/{key}`, the AWS Open Data catalogue record;
  - `/sources/acts`, `/sources/acts/official/{id}` (India Code);
  - `/sources/nyaykosh/laws` and `/sources/nyaykosh/laws/{slug}`.

  Errors are never cached.
- **Endpoints that spend Indian Kanoon budget** (search, full text, Kanoon detail, fragments) still require sign-in and are marked `private` (1 hour; 10 minutes for search).
  - Whole search answers (merged, re-ranked) are cached server-side for 30 minutes. Only complete answers are kept; one with a source down or out of budget is retried next time.
- **Browser:** hovering a Supreme Court result prefetches its free record, so it opens instantly. Indian Kanoon documents load only when opened, because they cost money.
- NyayKosh's live API gets 4 s before the bundled copy is served (was 8 s).
- New tests: `tests/integration/test_reference_caching.py` (6 tests).

## Verification
- App: `tsc -b --noEmit` 0; oxlint 0 errors (the 9 warnings are in files this change does not touch); build ✓. Portal: build ✓.
- Headless Edge at 1440 px and 390 px:
  - **0 elements left invisible** after scrolling Dashboard, Statutes, Telemetry, Bookmarks, Matters, the matter page and Profile;
  - the masthead compacts on scroll and restores at the top;
  - the page wrapper has `transform: none` after every turn;
  - the sheet effect applies and clears;
  - tab panels switch;
  - page-turn frames have a median of 16.7 ms (60 fps), even in headless Edge with the GPU off;
  - there is no horizontal overflow at 390 px;
  - the removed lines are absent.
