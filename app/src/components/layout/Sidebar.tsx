import { NavLink, useNavigate } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  ArrowRightLeft, Activity, BookOpen, Bookmark, ChevronsLeft, ChevronsRight, FileText, HelpCircle,
  History, LayoutDashboard, LogOut, Plus, Settings, ShieldCheck, Sparkles,
} from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import { prefetchRoute } from '@/router/routeModules';
import { Logo } from '@/components/shared/Logo';
import { useAuth } from '@/lib/auth/useAuth';
import { profileApi } from '@/lib/api/profile.api';
import { queryKeys } from '@/lib/query/queryClient';
import { cn } from '@/lib/utils/cn';

interface SidebarProps {
  collapsed: boolean;
  onToggle: () => void;
}

interface NavItem { to: string; icon: React.ElementType; label: string }

const GROUPS: { title: string; items: NavItem[] }[] = [
  { title: 'The desk', items: [
    { to: '/dashboard', icon: LayoutDashboard, label: 'Dashboard' },
    { to: '/history', icon: History, label: 'Matters' },
    { to: '/bookmarks', icon: Bookmark, label: 'Bookmarks' },
  ] },
  { title: 'Counsel', items: [
    { to: '/chat', icon: Sparkles, label: 'JurisConsult' },
  ] },
  { title: 'Instruments', items: [
    { to: '/verify', icon: ShieldCheck, label: 'Verify citations' },
    { to: '/tools/bns-converter', icon: ArrowRightLeft, label: 'BNS converter' },
    { to: '/statutes', icon: BookOpen, label: 'Statutes' },
    { to: '/drafts', icon: FileText, label: 'Legal drafts' },
  ] },
];

const FOOT: NavItem[] = [
  { to: '/analytics', icon: Activity, label: 'Telemetry' },
  { to: '/settings', icon: Settings, label: 'Settings' },
  { to: '/help', icon: HelpCircle, label: 'Help' },
];

function Item({ to, icon: Icon, label, collapsed }: NavItem & { collapsed: boolean }) {
  return (
    <NavLink
      to={to}
      onMouseEnter={() => prefetchRoute(to)}
      onFocus={() => prefetchRoute(to)}
      title={collapsed ? label : undefined}
      aria-label={collapsed ? label : undefined}
      className={({ isActive }) =>
        cn(
          'group relative flex items-center gap-3 rounded-md px-3 h-9 text-[14px] outline-none transition-colors duration-150',
          'focus-visible:ring-2 focus-visible:ring-primary',
          collapsed && 'justify-center px-0',
          isActive ? 'text-on-surface font-semibold' : 'text-on-surface-variant hover:text-on-surface hover:bg-sidebar-item-hover',
        )
      }
    >
      {({ isActive }) => (
        <>
          {isActive && (
            <motion.span
              layoutId="sidebar-active"
              className="absolute inset-0 rounded-md bg-sidebar-item-active border border-sidebar-border shadow-[0_1px_0_rgba(36,34,30,0.04)]"
              transition={{ type: 'spring', stiffness: 520, damping: 40, mass: 0.6 }}
              aria-hidden="true"
            >
              <span className="absolute left-0 top-1.5 bottom-1.5 w-[3px] rounded-r bg-gold" />
            </motion.span>
          )}
          <Icon size={17} strokeWidth={isActive ? 2.1 : 1.8} className={cn('relative shrink-0 transition-colors', isActive ? 'text-primary' : 'text-outline group-hover:text-on-surface')} />
          {!collapsed && <span className="relative truncate">{label}</span>}
        </>
      )}
    </NavLink>
  );
}

export function Sidebar({ collapsed, onToggle }: SidebarProps) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const { data: credits } = useQuery({ queryKey: queryKeys.profile.credits, queryFn: profileApi.getCredits, staleTime: 1000 * 60 * 5 });
  const left = credits && Number.isFinite(credits.total) && Number.isFinite(credits.used) ? Math.max(0, credits.total - credits.used) : null;
  const pct = credits && left !== null && credits.total > 0 ? Math.min(100, (left / credits.total) * 100) : 0;

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  return (
    <div className="flex flex-col h-full">
      {/* Masthead */}
      <div className={cn('flex items-center h-[60px] border-b border-sidebar-border shrink-0', collapsed ? 'justify-center px-2' : 'justify-between px-4')}>
        <NavLink to="/dashboard" aria-label="VerdictIQ dashboard" className="outline-none focus-visible:ring-2 focus-visible:ring-primary rounded">
          <Logo size="sm" collapsed={collapsed} />
        </NavLink>
        {!collapsed && (
          <button onClick={onToggle} className="w-7 h-7 rounded flex items-center justify-center text-outline hover:text-on-surface hover:bg-sidebar-item-hover transition-colors" aria-label="Collapse sidebar">
            <ChevronsLeft size={15} />
          </button>
        )}
      </div>

      {/* Primary action */}
      <div className={cn('pt-4 pb-2', collapsed ? 'px-2' : 'px-4')}>
        <NavLink
          to="/research/new"
          onMouseEnter={() => prefetchRoute('/research/new')}
          aria-label="New research"
          className={cn(
            'press group flex items-center justify-center gap-2 h-10 rounded-md bg-primary text-white text-[13px] font-semibold tracking-wide',
            'hover:bg-primary-hover transition-colors shadow-[0_6px_16px_-8px_rgba(0,56,168,0.8)]',
          )}
        >
          <Plus size={16} className="transition-transform duration-300 group-hover:rotate-90" />
          {!collapsed && <span>New research</span>}
        </NavLink>
      </div>

      {/* Index */}
      <nav className={cn('flex-1 overflow-y-auto pb-3', collapsed ? 'px-2' : 'px-3')} aria-label="Primary navigation">
        {GROUPS.map((g) => (
          <div key={g.title} className="mt-3">
            <AnimatePresence initial={false}>
              {!collapsed && (
                <motion.p initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="kicker text-[12px] text-outline px-3 pb-1.5">
                  {g.title}
                </motion.p>
              )}
            </AnimatePresence>
            {collapsed && <div className="mx-3 mb-1.5 border-t border-sidebar-border" />}
            <div className="space-y-0.5">
              {g.items.map((it) => <Item key={it.to} {...it} collapsed={collapsed} />)}
            </div>
          </div>
        ))}
      </nav>

      {/* Allowance */}
      {left !== null && !collapsed && credits && (
        <div className="mx-4 mb-3 rounded-md border border-sidebar-border bg-surface-container-lowest p-3">
          <p className="kicker text-[12px] text-outline">Research allowance</p>
          <div className="flex items-baseline gap-1.5 mt-1">
            <span className="font-headline text-[24px] font-black leading-none text-on-surface">{left}</span>
            <span className="text-[12px] text-on-surface-variant">of {credits.total} left</span>
          </div>
          <div className="mt-2 h-[3px] bg-surface-container-high overflow-hidden">
            <motion.div className="h-full bg-primary" initial={{ width: 0 }} animate={{ width: `${pct}%` }} transition={{ duration: 0.9, ease: [0.16, 1, 0.3, 1] }} />
          </div>
        </div>
      )}

      {/* Foot */}
      <div className={cn('border-t border-sidebar-border pt-2 pb-3 space-y-0.5', collapsed ? 'px-2' : 'px-3')}>
        {FOOT.map((it) => <Item key={it.to} {...it} collapsed={collapsed} />)}
        {collapsed && (
          <button onClick={onToggle} className="w-full h-9 rounded-md flex items-center justify-center text-outline hover:text-on-surface hover:bg-sidebar-item-hover" aria-label="Expand sidebar">
            <ChevronsRight size={16} />
          </button>
        )}
        <div className={cn('mt-2 pt-2 border-t border-sidebar-border flex items-center gap-2.5', collapsed ? 'flex-col' : 'px-1')}>
          <NavLink to="/profile" title="Profile" className="press w-8 h-8 rounded-full bg-primary/10 text-primary flex items-center justify-center text-[12px] font-semibold shrink-0 hover:bg-primary/15">
            {user ? `${user.firstName?.charAt(0) ?? ''}${user.lastName?.charAt(0) ?? ''}` : '·'}
          </NavLink>
          {user && !collapsed && (
            <div className="flex-1 min-w-0">
              <p className="text-[13px] font-semibold text-on-surface truncate">{user.fullName}</p>
              <p className="text-[11.5px] text-outline truncate">{user.email}</p>
            </div>
          )}
          <button onClick={handleLogout} className="w-8 h-8 rounded flex items-center justify-center text-outline hover:text-danger hover:bg-danger-bg transition-colors" aria-label="Sign out" title="Sign out">
            <LogOut size={15} />
          </button>
        </div>
      </div>
    </div>
  );
}
