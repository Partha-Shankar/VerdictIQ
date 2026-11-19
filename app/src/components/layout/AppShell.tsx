import { lazy, Suspense, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { MotionConfig } from 'framer-motion';
import { Sidebar } from './Sidebar';
import { TopNav } from './TopNav';
import { MobileNav } from './MobileNav';
import { AnimatedOutlet, RouteProgressBar, type NavDirection } from '@/components/motion/PageTransition';
import { prefetchAllRoutes } from '@/router/routeModules';
import { cn } from '@/lib/utils/cn';

// The copilot (and the Markdown renderer it needs) loads after the shell is on screen.
const FloatingCopilot = lazy(() =>
  import('@/components/chat/FloatingCopilot').then((m) => ({ default: m.FloatingCopilot })),
);

/**
 * Root authenticated layout:
 *   [Sidebar 240px] [TopNav 56px + Main Content]
 *
 * Sidebar collapses to 64px icon-only mode on desktop.
 * On mobile (<768px): sidebar hidden, bottom nav shown.
 */
const PAGE_TITLES: [RegExp, string][] = [
  [/^\/dashboard/, 'Dashboard'],
  [/^\/research\/new/, 'New research'],
  [/^\/research\//, 'Research'],
  [/^\/chat/, 'JurisConsult'],
  [/^\/drafts/, 'Legal drafts'],
  [/^\/verify/, 'Citation verifier'],
  [/^\/tools\/bns-converter/, 'BNS converter'],
  [/^\/statutes/, 'Statutes'],
  [/^\/history/, 'History'],
  [/^\/bookmarks/, 'Bookmarks'],
  [/^\/analytics/, 'API analytics'],
  [/^\/profile/, 'Profile'],
  [/^\/settings/, 'Settings'],
  [/^\/help/, 'Help'],
];

/** Shown only if a page chunk is still downloading (rare: chunks are prefetched). */
function ContentFallback() {
  return (
    <div className="p-6 md:p-8 max-w-5xl mx-auto space-y-4" aria-busy="true" aria-label="Loading page">
      <div className="h-7 w-48 rounded-lg bg-surface-container animate-pulse" />
      <div className="h-4 w-80 max-w-full rounded bg-surface-container animate-pulse" />
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 pt-2">
        {[0, 1, 2].map((i) => (
          <div key={i} className="h-28 rounded-2xl bg-surface-container animate-pulse" style={{ animationDelay: `${i * 120}ms` }} />
        ))}
      </div>
    </div>
  );
}

export function AppShell() {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const location = useLocation();
  const mainRef = useRef<HTMLElement>(null);
  const scrollByEntry = useRef(new Map<string, number>());
  const currentKey = useRef(location.key);
  currentKey.current = location.key;

  // Remember where the user was on each history entry, so Back returns to the same spot.
  useLayoutEffect(() => {
    const key = location.key;
    const main = mainRef.current;
    return () => {
      if (main) scrollByEntry.current.set(key, main.scrollTop);
    };
  }, [location.key]);

  // Tab title per page.
  useEffect(() => {
    const title = PAGE_TITLES.find(([re]) => re.test(location.pathname))?.[1];
    document.title = title ? `${title} · VerdictIQ` : 'VerdictIQ';
  }, [location.pathname]);

  // Once the first page is on screen, download the other pages in the background.
  useEffect(() => {
    prefetchAllRoutes();
  }, []);

  // Between the old page leaving and the new one arriving: new pages start at the top,
  // Back/Forward restores the previous position for that entry.
  const handleSwap = (direction: NavDirection) => {
    const main = mainRef.current;
    if (!main) return;
    const saved = scrollByEntry.current.get(currentKey.current);
    const top = direction === 'back' || (direction === 'forward' && saved !== undefined) ? saved ?? 0 : 0;
    main.scrollTo({ top });
    if (top > 0) requestAnimationFrame(() => main.scrollTo({ top })); // after content has laid out
  };

  return (
    <MotionConfig reducedMotion="user">
      <RouteProgressBar />
      <div className="flex h-screen bg-background overflow-hidden">
        {/* ── Left Sidebar (desktop) ──────────────────────────── */}
        <aside
          className={cn(
            'hidden md:flex flex-shrink-0 flex-col h-full',
            'bg-sidebar border-r border-sidebar-border',
            'transition-all duration-300 ease-out will-change-transform',
            sidebarCollapsed ? 'w-16' : 'w-60'
          )}
          aria-label="Main navigation"
        >
          <Sidebar
            collapsed={sidebarCollapsed}
            onToggle={() => setSidebarCollapsed((p) => !p)}
          />
        </aside>

        {/* ── Right: TopNav + Page Content ────────────────────── */}
        <div className="flex flex-col flex-1 min-w-0 overflow-hidden">
          {/* Top navigation bar */}
          <TopNav sidebarCollapsed={sidebarCollapsed} />

          {/* Page content — scrollable */}
          <main
            ref={mainRef}
            id="main-content"
            tabIndex={-1}
            className="flex-1 overflow-y-auto overflow-x-hidden focus:outline-none"
          >
            <AnimatedOutlet onSwap={handleSwap} fallback={<ContentFallback />} />
          </main>
        </div>

        {/* ── Bottom nav (mobile) ─────────────────────────────── */}
        <MobileNav />

        {/* ── Omnipresent JurisConsult AI Floating Copilot ───── */}
        <Suspense fallback={null}>
          <FloatingCopilot />
        </Suspense>
      </div>
    </MotionConfig>
  );
}
