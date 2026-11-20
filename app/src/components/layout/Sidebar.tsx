import { NavLink, useNavigate } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  ArrowRightLeft, BookOpen, Bookmark, ChevronsLeft, ChevronsRight, FileText,
  History, LayoutDashboard, Library, LogOut, Plus, ShieldCheck, Sparkles,
} from 'lucide-react';
import { prefetchRoute } from '@/router/routeModules';
import { useAuth } from '@/lib/auth/useAuth';
import { spring } from '@/lib/motion';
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
    { to: '/cases', icon: Library, label: 'Find cases' },
    { to: '/verify', icon: ShieldCheck, label: 'Verify citations' },
    { to: '/tools/bns-converter', icon: ArrowRightLeft, label: 'BNS converter' },
    { to: '/statutes', icon: BookOpen, label: 'Statutes' },
    { to: '/drafts', icon: FileText, label: 'Legal drafts' },
  ] },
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
          'group relative flex items-center gap-3 rounded-[12px] px-3 h-9 text-[14px] outline-none transition-colors duration-200',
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
              className="absolute inset-0 rounded-[12px] bg-sidebar-item-active border border-sidebar-border shadow-[0_6px_14px_-10px_rgba(60,40,10,0.45)]"
              transition={spring.snappy}
              aria-hidden="true"
            >
              <span className="absolute left-1 top-2 bottom-2 w-[3px] rounded-full bg-gold" />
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

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  return (
    <div className="flex flex-col h-full">
      {/* Primary action (the nameplate sits centred in the full-width masthead above) */}
      <div className={cn('flex items-center gap-2 pt-4 pb-2 shrink-0', collapsed ? 'justify-center px-2' : 'px-4')}>
        <NavLink
          to="/research/new"
          onMouseEnter={() => prefetchRoute('/research/new')}
          aria-label="New research"
          title={collapsed ? 'New research' : undefined}
          className={cn(
            'press group flex items-center justify-center gap-2 h-10 rounded-[14px] bg-primary text-white shadow-[0_10px_20px_-12px_rgba(0,56,168,0.9)]',
            'font-condensed text-[12.5px] font-semibold uppercase tracking-[0.12em] hover:bg-primary-hover',
            collapsed ? 'w-10' : 'flex-1',
          )}
        >
          <Plus size={16} className="transition-transform duration-300 group-hover:rotate-90" />
          {!collapsed && <span>New research</span>}
        </NavLink>
        {!collapsed && (
          <button onClick={onToggle} className="w-7 h-7 rounded-full flex items-center justify-center text-outline hover:text-on-surface hover:bg-sidebar-item-hover transition-colors" aria-label="Collapse sidebar">
            <ChevronsLeft size={15} />
          </button>
        )}
      </div>

      {/* Index */}
      <nav className={cn('flex-1 overflow-y-auto pt-2 pb-3', collapsed ? 'px-2' : 'px-3')} aria-label="Primary navigation">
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

      {/* Foot: you. Allowance, settings, telemetry and help live on the Profile page. */}
      <div className={cn('border-t border-sidebar-border pt-2 pb-3', collapsed ? 'px-2' : 'px-3')}>
        {collapsed && (
          <button onClick={onToggle} className="mb-1 w-full h-9 rounded-[12px] flex items-center justify-center text-outline hover:text-on-surface hover:bg-sidebar-item-hover" aria-label="Expand sidebar">
            <ChevronsRight size={16} />
          </button>
        )}
        <div className={cn('flex items-center gap-2.5', collapsed && 'flex-col')}>
          <NavLink
            to="/profile"
            onMouseEnter={() => prefetchRoute('/profile')}
            title="Profile"
            className={({ isActive }) =>
              cn(
                'group flex min-w-0 items-center gap-2.5 rounded-[12px] p-1.5 transition-colors',
                collapsed ? 'justify-center' : 'flex-1',
                isActive ? 'bg-sidebar-item-active' : 'hover:bg-sidebar-item-hover',
              )
            }
          >
            <span className="w-8 h-8 rounded-full bg-primary text-white flex items-center justify-center text-[12px] font-semibold shrink-0">
              {user ? (user.firstName?.charAt(0) ?? '') + (user.lastName?.charAt(0) ?? '') : '·'}
            </span>
            {user && !collapsed && (
              <span className="min-w-0 flex-1">
                <span className="block text-[13px] font-semibold text-on-surface truncate group-hover:text-primary">{user.fullName}</span>
                <span className="block text-[11.5px] text-outline truncate">Profile &amp; settings</span>
              </span>
            )}
          </NavLink>
          <button onClick={handleLogout} className="w-8 h-8 shrink-0 rounded-full flex items-center justify-center text-outline hover:text-danger hover:bg-danger-bg transition-colors" aria-label="Sign out" title="Sign out">
            <LogOut size={15} />
          </button>
        </div>
      </div>
    </div>
  );
}
