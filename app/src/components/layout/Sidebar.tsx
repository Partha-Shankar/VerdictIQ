import { NavLink, useNavigate } from 'react-router-dom';
import { ShieldCheck, ArrowRightLeft, BookOpen } from 'lucide-react';
import {
  LayoutDashboard,
  Plus,
  History,
  Bookmark,
  Activity,
  User,
  Settings,
  HelpCircle,
  ChevronLeft,
  ChevronRight,
  Zap,
  LogOut,
  Sparkles,
  FileText,
} from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';
import { prefetchRoute } from '@/router/routeModules';
import { Logo } from '@/components/shared/Logo';
import { useAuth } from '@/lib/auth/useAuth';
import { useQuery } from '@tanstack/react-query';
import { profileApi } from '@/lib/api/profile.api';
import { queryKeys } from '@/lib/query/queryClient';
import { cn } from '@/lib/utils/cn';
import { PLAN_LABELS, PLAN_COLORS } from '@/lib/utils/format';

interface SidebarProps {
  collapsed: boolean;
  onToggle: () => void;
}

interface NavItem {
  to: string;
  icon: React.ElementType;
  label: string;
}

const navItems: NavItem[] = [
  { to: '/dashboard',     icon: LayoutDashboard, label: 'Dashboard' },
  { to: '/chat',          icon: Sparkles,        label: 'JurisConsult AI' },
  { to: '/drafts',        icon: FileText,        label: 'Legal Drafts' },
  { to: '/verify',        icon: ShieldCheck,     label: 'Verify Citations' },
  { to: '/tools/bns-converter', icon: ArrowRightLeft, label: 'BNS Converter' },
  { to: '/statutes',      icon: BookOpen,        label: 'Statutes' },
  { to: '/research/new',  icon: Plus,            label: 'New Research' },
  { to: '/history',       icon: History,         label: 'History' },
  { to: '/bookmarks',     icon: Bookmark,        label: 'Bookmarks' },
  { to: '/analytics',     icon: Activity,        label: 'API Analytics' },
];

const bottomNavItems: NavItem[] = [
  { to: '/profile',  icon: User,        label: 'Profile' },
  { to: '/settings', icon: Settings,    label: 'Settings' },
  { to: '/help',     icon: HelpCircle,  label: 'Help' },
];

export function Sidebar({ collapsed, onToggle }: SidebarProps) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const { data: credits } = useQuery({
    queryKey: queryKeys.profile.credits,
    queryFn: profileApi.getCredits,
    staleTime: 1000 * 60 * 5,
  });

  const handleLogout = async () => {
    await logout();
    navigate('/auth/login');
  };

  return (
    <div className="flex flex-col h-full py-4">

      {/* ── Logo + Collapse Toggle ──────────────────────────── */}
      <div className={cn('flex items-center mb-6 px-3', collapsed ? 'justify-center' : 'justify-between')}>
        <NavLink to="/dashboard" aria-label="Go to dashboard">
          <Logo size="sm" collapsed={collapsed} />
        </NavLink>
        <button
          onClick={onToggle}
          className={cn(
            'w-7 h-7 rounded-lg flex items-center justify-center',
            'text-on-surface-variant hover:text-on-surface',
            'hover:bg-surface-container transition-colors',
            collapsed && 'hidden'
          )}
          aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
        >
          {collapsed ? <ChevronRight size={14} /> : <ChevronLeft size={14} />}
        </button>
      </div>

      {/* ── New Research CTA ─────────────────────────────────── */}
      {!collapsed && (
        <div className="px-3 mb-4">
          <NavLink
            to="/research/new"
            onMouseEnter={() => prefetchRoute('/research/new')}
            className="flex items-center justify-center gap-2 w-full h-9 rounded-xl
              bg-primary text-white text-sm font-semibold
              hover:bg-primary-hover active:scale-[0.97]
              transition-all duration-150 shadow-[0_2px_8px_rgba(0,80,203,0.25)]"
          >
            <Plus size={15} />
            New Research
          </NavLink>
        </div>
      )}
      {collapsed && (
        <div className="px-2 mb-4">
          <NavLink
            to="/research/new"
            className="flex items-center justify-center w-10 h-10 rounded-xl
              bg-primary text-white hover:bg-primary-hover
              transition-all duration-150 shadow-[0_2px_8px_rgba(0,80,203,0.25)]"
            aria-label="New Research"
          >
            <Plus size={16} />
          </NavLink>
        </div>
      )}

      {/* ── Primary Navigation ───────────────────────────────── */}
      <nav className="flex-1 px-2 space-y-0.5" aria-label="Primary navigation">
        {navItems.map(({ to, icon: Icon, label }) => (
          <NavLink
            key={to}
            to={to}
            onMouseEnter={() => prefetchRoute(to)}
            onFocus={() => prefetchRoute(to)}
            className={({ isActive }) =>
              cn(
                'relative flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium',
                'transition-colors duration-150 outline-none focus-visible:ring-2 focus-visible:ring-primary',
                collapsed ? 'justify-center px-2' : '',
                isActive
                  ? 'text-primary font-semibold'
                  : 'text-on-surface-variant hover:bg-surface-container-low hover:text-on-surface'
              )
            }
            aria-label={collapsed ? label : undefined}
          >
            {({ isActive }) => (
              <>
                {isActive && <ActiveNavHighlight />}
                <Icon size={18} className="relative flex-shrink-0" />
            <AnimatePresence>
              {!collapsed && (
                <motion.span
                  initial={{ opacity: 0, width: 0 }}
                  animate={{ opacity: 1, width: 'auto' }}
                  exit={{ opacity: 0, width: 0 }}
                  transition={{ duration: 0.2 }}
                  className="relative overflow-hidden whitespace-nowrap"
                >
                  {label}
                </motion.span>
              )}
            </AnimatePresence>
              </>
            )}
          </NavLink>
        ))}
      </nav>

      {/* ── Research-session allowance (enforced by POST /research) ── */}
      {credits && typeof credits.total === 'number' && typeof credits.used === 'number' && !isNaN(credits.total) && !isNaN(credits.used) && !collapsed && (
        <div className="mx-3 mb-3 p-3 rounded-xl bg-surface-container border border-surface-container-high">
          <div className="flex items-center gap-2 mb-2">
            <Zap size={13} className="text-primary" />
            <span className="text-xs font-semibold text-on-surface">Research sessions</span>
          </div>
          <div className="flex items-baseline gap-1 mb-2">
            <span className="text-lg font-bold text-on-surface" style={{ fontFamily: 'var(--font-display)' }}>
              {String(Math.max(0, credits.total - credits.used))}
            </span>
            <span className="text-xs text-on-surface-variant">/ {credits.total} remaining</span>
          </div>
          <div className="w-full h-1.5 rounded-sm bg-surface-container-high overflow-hidden">
            <div
              className="h-full rounded-sm bg-primary transition-all duration-500"
              style={{ width: `${credits.total > 0 ? Math.max(0, Math.min(100, ((credits.total - credits.used) / credits.total) * 100)) : 0}%` }}
            />
          </div>
          <div className="mt-2">
            <span
              className={cn(
                'text-[11px] px-2 py-0.5 rounded-md font-medium border border-current/15',
                PLAN_COLORS[credits.plan]
              )}
            >
              {PLAN_LABELS[credits.plan]}
            </span>
          </div>
        </div>
      )}

      {/* ── Bottom Navigation ────────────────────────────────── */}
      <nav className="px-2 space-y-0.5 border-t border-sidebar-border pt-3 mt-1" aria-label="Account navigation">
        {bottomNavItems.map(({ to, icon: Icon, label }) => (
          <NavLink
            key={to}
            to={to}
            onMouseEnter={() => prefetchRoute(to)}
            onFocus={() => prefetchRoute(to)}
            className={({ isActive }) =>
              cn(
                'relative flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium',
                'transition-colors duration-150 outline-none focus-visible:ring-2 focus-visible:ring-primary',
                collapsed ? 'justify-center px-2' : '',
                isActive
                  ? 'text-primary font-semibold'
                  : 'text-on-surface-variant hover:bg-surface-container-low hover:text-on-surface'
              )
            }
            aria-label={collapsed ? label : undefined}
          >
            {({ isActive }) => (
              <>
                {isActive && <ActiveNavHighlight />}
                <Icon size={18} className="relative flex-shrink-0" />
                {!collapsed && <span className="relative">{label}</span>}
              </>
            )}
          </NavLink>
        ))}

        {/* User / Logout */}
        <div className={cn('flex items-center gap-3 rounded-xl px-3 py-2.5 mt-2 border-t border-sidebar-border pt-3', collapsed && 'flex-col gap-2')}>
          {user && !collapsed && (
            <div className="flex-1 min-w-0">
              <p className="text-sm font-semibold text-on-surface truncate">{user.fullName}</p>
              <p className="text-xs text-on-surface-variant truncate">{user.email}</p>
            </div>
          )}
          <button
            onClick={handleLogout}
            className="flex items-center justify-center w-8 h-8 rounded-lg text-on-surface-variant hover:text-danger hover:bg-danger-bg transition-colors"
            aria-label="Sign out"
            title="Sign out"
          >
            <LogOut size={16} />
          </button>
        </div>
      </nav>
    </div>
  );
}

/** The active-page highlight. One shared layoutId, so it glides from item to item on navigation. */
function ActiveNavHighlight() {
  return (
    <motion.span
      layoutId="sidebar-active-highlight"
      className="absolute inset-0 rounded-xl bg-primary/10 ring-1 ring-primary/15"
      transition={{ type: 'spring', stiffness: 520, damping: 40, mass: 0.6 }}
      aria-hidden="true"
    />
  );
}
