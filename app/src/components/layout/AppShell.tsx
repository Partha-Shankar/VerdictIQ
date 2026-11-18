import { useEffect, useRef, useState } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { motion, MotionConfig } from 'framer-motion';
import { Sidebar } from './Sidebar';
import { TopNav } from './TopNav';
import { MobileNav } from './MobileNav';
import { FloatingCopilot } from '@/components/chat/FloatingCopilot';
import { cn } from '@/lib/utils/cn';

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

export function AppShell() {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const location = useLocation();
  const mainRef = useRef<HTMLElement>(null);

  // New page → start at the top (the scroll container is <main>, not the window) and set the tab title.
  useEffect(() => {
    mainRef.current?.scrollTo({ top: 0 });
    const title = PAGE_TITLES.find(([re]) => re.test(location.pathname))?.[1];
    document.title = title ? `${title} · VerdictIQ` : 'VerdictIQ';
  }, [location.pathname]);

  return (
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
          <MotionConfig reducedMotion="user">
            <motion.div
              key={location.pathname}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.18, ease: 'easeOut' }}
            >
              <Outlet />
            </motion.div>
          </MotionConfig>
        </main>
      </div>

      {/* ── Bottom nav (mobile) ─────────────────────────────── */}
      <MobileNav />

      {/* ── Omnipresent JurisConsult AI Floating Copilot ───── */}
      <FloatingCopilot />
    </div>
  );
}
