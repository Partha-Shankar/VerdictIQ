import { NavLink } from 'react-router-dom';
import { LayoutDashboard, Plus, History, Bookmark, User } from 'lucide-react';
import { cn } from '@/lib/utils/cn';

const mobileNavItems = [
  { to: '/dashboard',    icon: LayoutDashboard, label: 'Dashboard' },
  { to: '/history',      icon: History,         label: 'History' },
  { to: '/research/new', icon: Plus,            label: 'Research',  primary: true },
  { to: '/bookmarks',    icon: Bookmark,        label: 'Bookmarks' },
  { to: '/profile',      icon: User,            label: 'Profile' },
];

export function MobileNav() {
  return (
    <nav
      className="md:hidden fixed bottom-0 inset-x-0 z-50 bg-surface-container-lowest border-t border-outline-variant"
      aria-label="Mobile navigation"
      style={{ paddingBottom: 'env(safe-area-inset-bottom)' }}
    >
      <ul className="flex items-center justify-around py-1" role="list">
        {mobileNavItems.map(({ to, icon: Icon, label, primary }) => (
          <li key={to}>
            <NavLink
              to={to}
              className={({ isActive }) =>
                cn(
                  'flex flex-col items-center gap-0.5 px-3 py-2 rounded-xl text-xs font-medium transition-colors',
                  primary
                    ? 'text-on-primary bg-primary rounded-full p-3 shadow-[0_2px_8px_rgba(0,80,203,0.35)] -mt-3'
                    : isActive
                    ? 'text-primary'
                    : 'text-on-surface-variant hover:text-on-surface'
                )
              }
              aria-label={label}
            >
              <Icon size={primary ? 20 : 20} />
              {!primary && <span>{label}</span>}
            </NavLink>
          </li>
        ))}
      </ul>
    </nav>
  );
}
