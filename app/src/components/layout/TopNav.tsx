import { useLocation, useNavigate } from 'react-router-dom';
import { AnimatePresence, motion } from 'framer-motion';
import { Plus, Search } from 'lucide-react';
import { OPEN_COMMAND_EVENT } from '@/components/command/CommandPalette';
import { Logo } from '@/components/shared/Logo';
import { cn } from '@/lib/utils/cn';

interface TopNavProps {
  sidebarCollapsed: boolean;
}

const SECTIONS: [RegExp, string, string][] = [
  [/^\/dashboard/, 'The desk', 'Dashboard'],
  [/^\/research\/new/, 'The desk', 'New research'],
  [/^\/research\//, 'Matters', 'Research matter'],
  [/^\/history/, 'The desk', 'Matters'],
  [/^\/bookmarks/, 'The desk', 'Bookmarks'],
  [/^\/chat/, 'Counsel', 'JurisConsult'],
  [/^\/verify/, 'Instruments', 'Citation Verifier'],
  [/^\/tools\/bns-converter/, 'Instruments', 'BNS converter'],
  [/^\/statutes/, 'Instruments', 'Statutes'],
  [/^\/drafts/, 'Instruments', 'Legal drafts'],
  [/^\/analytics/, 'System', 'Telemetry'],
  [/^\/profile/, 'Account', 'Profile'],
  [/^\/settings/, 'Account', 'Settings'],
  [/^\/help/, 'Account', 'Help'],
];

const today = () =>
  new Date().toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' });

export function TopNav({ sidebarCollapsed: _ }: TopNavProps) {
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const match = SECTIONS.find(([re]) => re.test(pathname));
  const page = match ? match[2] : '';
  const isMac = typeof navigator !== 'undefined' && /Mac|iPhone|iPad/.test(navigator.platform);

  return (
    <header className="relative flex items-center justify-between gap-4 px-4 md:px-7 h-[60px] shrink-0 border-b border-outline-variant bg-background/85 backdrop-blur-md">
      <div className="flex items-center gap-3 min-w-0">
        <span className="md:hidden"><Logo size="sm" collapsed /></span>
        <nav aria-label="Breadcrumb" className="min-w-0">
          <ol className="flex items-center gap-1.5 min-w-0">
            <li className="min-w-0">
              <AnimatePresence mode="wait" initial={false}>
                <motion.span
                  key={page}
                  initial={{ opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -6 }}
                  transition={{ duration: 0.18 }}
                  className="block truncate font-headline text-[17px] font-extrabold text-on-surface"
                >
                  {page}
                </motion.span>
              </AnimatePresence>
            </li>
          </ol>
        </nav>
      </div>

      <div className="flex items-center gap-2">
        <span className="kicker text-[12px] text-outline hidden xl:block mr-2">{today()}</span>
        <button
          type="button"
          onClick={() => window.dispatchEvent(new Event(OPEN_COMMAND_EVENT))}
          className={cn(
            'press flex items-center gap-2 h-9 rounded-md border border-outline-variant bg-surface-container-lowest pl-3 pr-2',
            'text-[13px] text-on-surface-variant hover:border-outline hover:text-on-surface transition-colors',
          )}
          aria-label="Search or ask (Ctrl K)"
        >
          <Search size={14} />
          <span className="hidden sm:inline pr-6">Search or ask…</span>
          <kbd className="hidden sm:inline kicker text-[11.5px] text-outline border border-outline-variant rounded px-1.5 py-0.5">{isMac ? '⌘' : 'Ctrl'} K</kbd>
        </button>
        <button
          onClick={() => navigate('/research/new')}
          className="press hidden sm:flex items-center gap-1.5 h-9 px-3.5 rounded-md text-[13px] font-semibold text-primary border border-primary/25 bg-primary/[0.06] hover:bg-primary/10 transition-colors"
          aria-label="Start new research"
        >
          <Plus size={14} /> New research
        </button>
      </div>
    </header>
  );
}
