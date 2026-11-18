import { useState } from 'react';
import { Outlet } from 'react-router-dom';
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
export function AppShell() {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);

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
          id="main-content"
          tabIndex={-1}
          className="flex-1 overflow-y-auto overflow-x-hidden focus:outline-none"
        >
          <Outlet />
        </main>
      </div>

      {/* ── Bottom nav (mobile) ─────────────────────────────── */}
      <MobileNav />

      {/* ── Omnipresent JurisConsult AI Floating Copilot ───── */}
      <FloatingCopilot />
    </div>
  );
}
