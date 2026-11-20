import { Link, useLocation } from 'react-router-dom';
import { AnimatePresence, motion } from 'framer-motion';
import { Search } from 'lucide-react';
import { OPEN_COMMAND_EVENT } from '@/components/command/CommandPalette';
import { Logo } from '@/components/shared/Logo';
import { cn } from '@/lib/utils/cn';

interface TopNavProps {
  sidebarCollapsed: boolean;
}

const TITLES: [RegExp, string][] = [
  [/^\/dashboard/, 'Dashboard'],
  [/^\/research\/new/, 'New research'],
  [/^\/research\//, 'Research matter'],
  [/^\/history/, 'Matters'],
  [/^\/bookmarks/, 'Bookmarks'],
  [/^\/chat/, 'JurisConsult'],
  [/^\/verify/, 'Citation Verifier'],
  [/^\/tools\/bns-converter/, 'BNS converter'],
  [/^\/statutes/, 'Statutes'],
  [/^\/cases/, 'Find cases'],
  [/^\/drafts/, 'Legal drafts'],
  [/^\/analytics/, 'Telemetry'],
  [/^\/profile/, 'Profile'],
  [/^\/settings/, 'Settings'],
  [/^\/help/, 'Help'],
];

const today = () =>
  new Date().toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' });

/** Height of the masthead (mobile / desktop), for pages that size themselves to the viewport. */
export const MASTHEAD_H = { base: 60, md: 92 } as const;

/**
 * The masthead, as on a newspaper's front page: the VerdictIQ nameplate centred across the full
 * width with its motto beneath, an "ear" either side (section and dateline left, search right),
 * and one double rule under it all.
 */
export function TopNav({ sidebarCollapsed: _ }: TopNavProps) {
  const { pathname } = useLocation();
  const page = TITLES.find(([re]) => re.test(pathname))?.[1] ?? '';
  const isMac = typeof navigator !== 'undefined' && /Mac|iPhone|iPad/.test(navigator.platform);

  return (
    <header className="relative shrink-0 bg-background/95 backdrop-blur-md">
      <div className="grid grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] items-center gap-4 px-4 md:px-8 h-[57px] md:h-[89px]">
        {/* Left ear: the section you are in, and today's date */}
        <nav aria-label="Current section" className="hidden md:block min-w-0">
          <AnimatePresence mode="wait" initial={false}>
            <motion.p
              key={page}
              initial={{ opacity: 0, y: 5, filter: 'blur(3px)' }}
              animate={{ opacity: 1, y: 0, filter: 'blur(0px)', transitionEnd: { filter: 'none' } }}
              exit={{ opacity: 0, y: -5, filter: 'blur(2px)' }}
              transition={{ duration: 0.22 }}
              className="truncate font-headline italic font-black text-[19px] leading-tight text-on-surface"
            >
              {page}
            </motion.p>
          </AnimatePresence>
          <p className="mt-1 truncate font-serif-body italic text-[13.5px] text-outline">{today()}</p>
        </nav>

        {/* Nameplate */}
        <Link to="/dashboard" aria-label="VerdictIQ — dashboard" className="col-start-2 flex flex-col items-center outline-none focus-visible:ring-2 focus-visible:ring-primary">
          <Logo size="md" className="ink-in md:text-[30px] lg:text-[34px]" />
          <span className="hidden md:flex mt-2 items-center gap-2.5 font-condensed text-[10.5px] font-medium uppercase tracking-[0.3em] text-on-surface-variant whitespace-nowrap">
            Measured <i className="block h-[5px] w-[5px] rotate-45 bg-gold" /> Explained <i className="block h-[5px] w-[5px] rotate-45 bg-gold" /> Verified
          </span>
        </Link>

        {/* Right ear: search or ask */}
        <div className="col-start-3 flex items-center justify-end min-w-0">
          <button
            type="button"
            onClick={() => window.dispatchEvent(new Event(OPEN_COMMAND_EVENT))}
            className={cn(
              'press flex items-center gap-2 h-9 rounded-sm border border-outline-variant bg-surface-container-lowest pl-3 pr-2',
              'text-[13px] text-on-surface-variant hover:border-ink hover:text-on-surface transition-colors',
            )}
            aria-label="Search or ask (Ctrl K)"
          >
            <Search size={14} />
            <span className="hidden lg:inline pr-4 font-serif-body italic text-[14px]">Search or ask…</span>
            <kbd className="hidden sm:inline kicker text-[10.5px] text-outline border border-outline-variant px-1.5 py-0.5">{isMac ? '⌘' : 'Ctrl'} K</kbd>
          </button>
        </div>
      </div>
      {/* One double rule, printed in from the centre */}
      <div aria-hidden="true" className="rule-print border-t-[3px] border-double border-rule" />
    </header>
  );
}
