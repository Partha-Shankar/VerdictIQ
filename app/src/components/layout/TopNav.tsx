import { useLocation, useNavigate } from 'react-router-dom';
import { Plus, Bell, ChevronRight } from 'lucide-react';
import { useAuth } from '@/lib/auth/useAuth';
import { cn } from '@/lib/utils/cn';

interface TopNavProps {
  sidebarCollapsed: boolean;
}

// Map routes to breadcrumb labels
const ROUTE_LABELS: Record<string, string> = {
  '/dashboard':    'Dashboard',
  '/analytics':    'API Telemetry & Analytics',
  '/research/new': 'New Research',
  '/history':      'Research History',
  '/bookmarks':    'Bookmarks',
  '/profile':      'Profile',
  '/settings':     'Settings',
  '/help':         'Help',
};

function useBreadcrumb() {
  const location = useLocation();
  const path = location.pathname;

  if (path.startsWith('/research/') && path !== '/research/new') {
    return [{ label: 'History', href: '/history' }, { label: 'Research Session' }];
  }

  const label = ROUTE_LABELS[path];
  return label ? [{ label }] : [];
}

export function TopNav({ sidebarCollapsed: _ }: TopNavProps) {
  const crumbs = useBreadcrumb();
  const { user } = useAuth();
  const navigate = useNavigate();

  return (
    <header
      className="flex items-center justify-between px-6 h-14 border-b border-outline-variant bg-surface-container-lowest flex-shrink-0"
      style={{ boxShadow: '0 1px 0 var(--color-outline-variant)' }}
    >
      {/* ── Breadcrumb ──────────────────────────────────────── */}
      <nav aria-label="Breadcrumb">
        <ol className="flex items-center gap-1.5 text-sm">
          {crumbs.map((crumb, i) => (
            <li key={i} className="flex items-center gap-1.5">
              {i > 0 && <ChevronRight size={13} className="text-outline" />}
              {crumb.href ? (
                <button
                  onClick={() => navigate(crumb.href!)}
                  className="text-on-surface-variant hover:text-on-surface transition-colors font-medium"
                >
                  {crumb.label}
                </button>
              ) : (
                <span
                  className={cn(
                    'font-semibold',
                    i === crumbs.length - 1 ? 'text-on-surface' : 'text-on-surface-variant'
                  )}
                  style={{ fontFamily: 'var(--font-display)' }}
                >
                  {crumb.label}
                </span>
              )}
            </li>
          ))}
        </ol>
      </nav>

      {/* ── Right Actions ────────────────────────────────────── */}
      <div className="flex items-center gap-2">
        {/* Quick New Research */}
        <button
          onClick={() => navigate('/research/new')}
          className="hidden sm:flex items-center gap-2 h-8 px-4 rounded-lg
            text-xs font-semibold text-primary bg-primary/8
            hover:bg-primary/15 transition-colors"
          aria-label="Start new research"
        >
          <Plus size={13} />
          New Research
        </button>

        {/* Notifications placeholder */}
        <button
          className="w-9 h-9 rounded-xl flex items-center justify-center
            text-on-surface-variant hover:bg-surface-container
            transition-colors relative"
          aria-label="Notifications"
        >
          <Bell size={17} />
          {/* Unread dot */}
          <span className="absolute top-2 right-2 w-2 h-2 rounded-full bg-primary" />
        </button>

        {/* User avatar */}
        {user && (
          <button
            onClick={() => navigate('/profile')}
            className="w-9 h-9 rounded-xl flex items-center justify-center
              bg-primary/10 text-primary font-semibold text-sm
              hover:bg-primary/20 transition-colors"
            aria-label="Go to profile"
          >
            {user.firstName.charAt(0)}{user.lastName.charAt(0)}
          </button>
        )}
      </div>
    </header>
  );
}
