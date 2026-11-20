import { lazy, Suspense, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { AnimatePresence, MotionConfig, motion } from 'framer-motion';
import { useAuth } from '@/lib/auth/useAuth';
import { useSlowFlag } from '@/lib/hooks/useSlowFlag';
import { Sidebar } from './Sidebar';
import { TopNav } from './TopNav';
import { MobileNav } from './MobileNav';
import { CommandPalette } from '@/components/command/CommandPalette';
import { AnimatedOutlet, RouteProgressBar, type NavDirection } from '@/components/motion/PageTransition';
import { prefetchAllRoutes } from '@/router/routeModules';
import { EASE, spring } from '@/lib/motion';

/** Default for every animation that does not set its own timing: a smooth spring that settles
 *  without overshoot, with opacity and blur on a gentle tween. */
const DEFAULT_TRANSITION = {
  ...spring.smooth,
  opacity: { duration: 0.35, ease: EASE.out },
  filter: { duration: 0.35, ease: EASE.out },
  backgroundColor: { duration: 0.25, ease: EASE.apple },
  color: { duration: 0.25, ease: EASE.apple },
};
import { cn } from '@/lib/utils/cn';

// The copilot (and the Markdown renderer it needs) loads after the shell is on screen.
const FloatingCopilot = lazy(() =>
  import('@/components/chat/FloatingCopilot').then((m) => ({ default: m.FloatingCopilot })),
);

/**
 * Authenticated layout:  [Masthead, full width]  over  [Sidebar 248px | 68px collapsed]  [page]
 * Mobile (<768px): no sidebar, bottom navigation instead.
 */
const PAGE_TITLES: [RegExp, string][] = [
  [/^\/dashboard/, 'Dashboard'],
  [/^\/research\/new/, 'New research'],
  [/^\/research\//, 'Research matter'],
  [/^\/chat/, 'JurisConsult'],
  [/^\/drafts/, 'Legal drafts'],
  [/^\/verify/, 'Citation Verifier'],
  [/^\/tools\/bns-converter/, 'BNS converter'],
  [/^\/statutes/, 'Statutes'],
  [/^\/cases/, 'Find cases'],
  [/^\/history/, 'Matters'],
  [/^\/bookmarks/, 'Bookmarks'],
  [/^\/analytics/, 'Telemetry'],
  [/^\/profile/, 'Profile'],
  [/^\/settings/, 'Settings'],
  [/^\/help/, 'Help'],
];

const COLLAPSE_KEY = 'vq.sidebar.collapsed';

/** Shown only if a page chunk is still downloading (rare: chunks are prefetched). */
function ContentFallback() {
  return (
    <div className="p-6 md:p-10 max-w-5xl mx-auto space-y-4" aria-busy="true" aria-label="Loading page">
      <div className="h-3 w-28 skeleton-shimmer" />
      <div className="h-9 w-72 max-w-full skeleton-shimmer" />
      <div className="h-4 w-96 max-w-full skeleton-shimmer" />
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 pt-4">
        {[0, 1, 2].map((i) => <div key={i} className="h-28 rounded-xl skeleton-shimmer" style={{ animationDelay: `${i * 120}ms` }} />)}
      </div>
    </div>
  );
}

export function AppShell() {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(() => {
    try { return sessionStorage.getItem(COLLAPSE_KEY) === '1'; } catch { return false; }
  });
  const location = useLocation();
  const { isRestoring } = useAuth();
  // The desk is already on screen from the cached session; say so only if the server is slow to wake.
  const wakingNotice = useSlowFlag(isRestoring, 3000);
  const mainRef = useRef<HTMLElement>(null);
  const scrollByEntry = useRef(new Map<string, number>());
  const currentKey = useRef(location.key);
  currentKey.current = location.key;

  useEffect(() => {
    try { sessionStorage.setItem(COLLAPSE_KEY, sidebarCollapsed ? '1' : '0'); } catch { /* storage unavailable */ }
  }, [sidebarCollapsed]);

  // Remember where the user was on each history entry, so Back returns to the same spot.
  useLayoutEffect(() => {
    const key = location.key;
    const main = mainRef.current;
    return () => {
      if (main) scrollByEntry.current.set(key, main.scrollTop);
    };
  }, [location.key]);

  useEffect(() => {
    const title = PAGE_TITLES.find(([re]) => re.test(location.pathname))?.[1];
    document.title = title ? `${title} · VerdictIQ` : 'VerdictIQ';
  }, [location.pathname]);

  useEffect(() => {
    prefetchAllRoutes();
  }, []);

  const handleSwap = (direction: NavDirection) => {
    const main = mainRef.current;
    if (!main) return;
    const saved = scrollByEntry.current.get(currentKey.current);
    const top = direction === 'back' || (direction === 'forward' && saved !== undefined) ? saved ?? 0 : 0;
    main.scrollTo({ top, behavior: 'instant' });
    if (top > 0) requestAnimationFrame(() => main.scrollTo({ top, behavior: 'instant' }));
  };

  // The quick-question pill is hidden where a page has its own Ask actions (and sticky footers it would cover).
  const hideCopilot = /^\/(chat|profile)/.test(location.pathname) || /^\/research\/(?!new)/.test(location.pathname);

  return (
    <MotionConfig reducedMotion="user" transition={DEFAULT_TRANSITION}>
      <RouteProgressBar />
      {/* Like a front page: the masthead spans the full width; the index (sidebar) and the page sit beneath it. */}
      <div className="flex h-screen flex-col overflow-hidden">
        <TopNav sidebarCollapsed={sidebarCollapsed} scrollRef={mainRef} />
        <AnimatePresence initial={false}>
          {wakingNotice && (
            <motion.p
              role="status"
              initial={{ height: 0, opacity: 0 }}
              animate={{ height: 'auto', opacity: 1 }}
              exit={{ height: 0, opacity: 0 }}
              className="shrink-0 overflow-hidden border-b border-outline-variant bg-surface-container-low text-center font-serif-body italic text-[13.5px] text-on-surface-variant"
            >
              <span className="inline-flex items-center gap-2.5 py-1.5">
                <span className="ink-dots"><i /><i /><i /></span>
                Waking the server — your desk is ready; fresh data arrives in a moment.
              </span>
            </motion.p>
          )}
        </AnimatePresence>

        <div className="flex flex-1 min-h-0">
          {/* The index floats on the page: an inset, curved sheet with a soft shadow. */}
          <aside
            className={cn(
              'hidden md:flex flex-shrink-0 flex-col h-full py-3 pl-3',
              'transition-[width] duration-500 ease-[cubic-bezier(0.32,0.72,0,1)]',
              sidebarCollapsed ? 'w-[80px]' : 'w-[260px]',
            )}
            aria-label="Main navigation"
          >
            <div className="flex h-full flex-col overflow-hidden rounded-[22px] border border-sidebar-border bg-sidebar/95 shadow-[0_28px_56px_-34px_rgba(60,40,10,0.5),0_2px_8px_-3px_rgba(60,40,10,0.14)] backdrop-blur-xl">
              <Sidebar collapsed={sidebarCollapsed} onToggle={() => setSidebarCollapsed((p) => !p)} />
            </div>
          </aside>

          <main ref={mainRef} id="main-content" tabIndex={-1} className="flex-1 min-w-0 overflow-y-auto overflow-x-hidden focus:outline-none">
            <AnimatedOutlet onSwap={handleSwap} fallback={<ContentFallback />} />
          </main>
        </div>

        <MobileNav />
        <CommandPalette />
        {!hideCopilot && (
          <Suspense fallback={null}>
            <FloatingCopilot />
          </Suspense>
        )}
      </div>
    </MotionConfig>
  );
}
