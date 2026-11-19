import { NavLink } from 'react-router-dom';
import { motion } from 'framer-motion';
import { LayoutDashboard, Plus, History, Bookmark, User } from 'lucide-react';
import { cn } from '@/lib/utils/cn';
import { prefetchRoute } from '@/router/routeModules';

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
      className="md:hidden fixed bottom-0 inset-x-0 z-50 bg-surface-container-lowest/95 backdrop-blur-md border-t border-outline-variant"
      aria-label="Mobile navigation"
      style={{ paddingBottom: 'env(safe-area-inset-bottom)' }}
    >
      <ul className="flex items-center justify-around py-1" role="list">
        {mobileNavItems.map(({ to, icon: Icon, label, primary }) => (
          <li key={to}>
            <NavLink
              to={to}
              onTouchStart={() => prefetchRoute(to)}
              onFocus={() => prefetchRoute(to)}
              className={({ isActive }) =>
                cn(
                  'relative flex flex-col items-center gap-0.5 px-3 py-2 rounded-xl text-xs font-medium transition-colors active:scale-95',
                  primary
                    ? 'text-on-primary bg-primary rounded-full p-3 shadow-[0_2px_8px_rgba(0,80,203,0.35)] -mt-3'
                    : isActive
                    ? 'text-primary'
                    : 'text-on-surface-variant hover:text-on-surface'
                )
              }
              aria-label={label}
            >
              {({ isActive }) => (
                <>
                  {!primary && isActive && (
                    <motion.span
                      layoutId="mobile-nav-active"
                      className="absolute -top-1 left-1/2 -ml-3 h-1 w-6 rounded-full bg-primary"
                      transition={{ type: 'spring', stiffness: 520, damping: 38 }}
                      aria-hidden="true"
                    />
                  )}
                  <Icon size={20} />
                  {!primary && <span>{label}</span>}
                </>
              )}
            </NavLink>
          </li>
        ))}
      </ul>
    </nav>
  );
}
