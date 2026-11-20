import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AnimatePresence, motion } from 'framer-motion';
import {
  ArrowRightLeft, BookOpen, Bookmark, CornerDownLeft, FileText, HelpCircle, History, LayoutDashboard,
  Library, MessageSquareText, Plus, Search, Settings, ShieldCheck, Sparkles, User,
} from 'lucide-react';
import { queryClient, queryKeys } from '@/lib/query/queryClient';
import { prefetchRoute } from '@/router/routeModules';
import type { DashboardData } from '@/types';
import { cn } from '@/lib/utils/cn';
import { enter } from '@/lib/motion';

/** Open the palette from anywhere: window.dispatchEvent(new Event(OPEN_COMMAND_EVENT)). */
export const OPEN_COMMAND_EVENT = 'vq:open-command';

interface Item {
  id: string;
  group: 'Do' | 'Go to' | 'Recent matters';
  label: string;
  hint?: string;
  icon: React.ElementType;
  to: string;
}

const PAGES: Omit<Item, 'group'>[] = [
  { id: 'p-dash', label: 'Dashboard', icon: LayoutDashboard, to: '/dashboard' },
  { id: 'p-new', label: 'New research', icon: Plus, to: '/research/new' },
  { id: 'p-chat', label: 'JurisConsult', icon: Sparkles, to: '/chat' },
  { id: 'p-cases', label: 'Find cases', icon: Library, to: '/cases' },
  { id: 'p-verify', label: 'Citation Verifier', icon: ShieldCheck, to: '/verify' },
  { id: 'p-bns', label: 'BNS converter', icon: ArrowRightLeft, to: '/tools/bns-converter' },
  { id: 'p-stat', label: 'Statute explorer', icon: BookOpen, to: '/statutes' },
  { id: 'p-drafts', label: 'Legal drafts', icon: FileText, to: '/drafts' },
  { id: 'p-hist', label: 'History', icon: History, to: '/history' },
  { id: 'p-book', label: 'Bookmarks', icon: Bookmark, to: '/bookmarks' },
  { id: 'p-prof', label: 'Profile', icon: User, to: '/profile' },
  { id: 'p-set', label: 'Settings', icon: Settings, to: '/settings' },
  { id: 'p-help', label: 'Help', icon: HelpCircle, to: '/help' },
];

export function CommandPalette() {
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState('');
  const [active, setActive] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);
  const listRef = useRef<HTMLDivElement>(null);
  const navigate = useNavigate();

  const close = useCallback(() => setOpen(false), []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const typing = (e.target as HTMLElement | null)?.closest('input, textarea, select, [contenteditable="true"]');
      if ((e.key === 'k' || e.key === 'K') && (e.metaKey || e.ctrlKey)) {
        e.preventDefault();
        setOpen((o) => !o);
      } else if (e.key === '/' && !typing && !open) {
        e.preventDefault();
        setOpen(true);
      }
    };
    const onOpen = () => setOpen(true);
    window.addEventListener('keydown', onKey);
    window.addEventListener(OPEN_COMMAND_EVENT, onOpen);
    return () => {
      window.removeEventListener('keydown', onKey);
      window.removeEventListener(OPEN_COMMAND_EVENT, onOpen);
    };
  }, [open]);

  useEffect(() => {
    if (open) {
      setQ('');
      setActive(0);
      requestAnimationFrame(() => inputRef.current?.focus());
    }
    // The page behind recedes a little while the palette is up (see [data-sheet] in index.css).
    document.documentElement.toggleAttribute('data-sheet', open);
    return () => document.documentElement.removeAttribute('data-sheet');
  }, [open]);

  const items = useMemo<Item[]>(() => {
    const text = q.trim();
    const lower = text.toLowerCase();
    const out: Item[] = [];
    if (text) {
      out.push({ id: 'ask', group: 'Do', label: `Ask JurisConsult: “${text}”`, icon: MessageSquareText, to: `/chat?q=${encodeURIComponent(text)}`, hint: 'answer with sources' });
      out.push({ id: 'cases', group: 'Do', label: `Find cases: “${text}”`, icon: Library, to: `/cases?q=${encodeURIComponent(text)}`, hint: 'keywords, parties, numbers or citations' });
      out.push({ id: 'research', group: 'Do', label: 'Research these facts', icon: Plus, to: `/research/new?facts=${encodeURIComponent(text)}`, hint: text.length < 50 ? 'add more detail on the next page' : 'find precedents' });
      out.push({ id: 'statute', group: 'Do', label: `Find “${text}” in the statutes`, icon: BookOpen, to: `/statutes?q=${encodeURIComponent(text)}` });
    }
    PAGES.filter((p) => !lower || p.label.toLowerCase().includes(lower)).forEach((p) => out.push({ ...p, group: 'Go to' }));
    const dash = queryClient.getQueryData<DashboardData>(queryKeys.dashboard.all);
    (dash?.recentSessions ?? [])
      .filter((s) => !lower || (s.title ?? '').toLowerCase().includes(lower))
      .slice(0, 5)
      .forEach((s) => out.push({ id: `s-${s.id}`, group: 'Recent matters', label: s.title || 'Untitled matter', icon: Search, to: `/research/${s.id}` }));
    return out;
  }, [q]);

  useEffect(() => setActive(0), [q]);
  useEffect(() => {
    listRef.current?.querySelector<HTMLElement>(`[data-idx="${active}"]`)?.scrollIntoView({ block: 'nearest' });
  }, [active]);

  const go = (item: Item | undefined) => {
    if (!item) return;
    setOpen(false);
    navigate(item.to);
  };

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'ArrowDown') { e.preventDefault(); setActive((a) => Math.min(items.length - 1, a + 1)); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setActive((a) => Math.max(0, a - 1)); }
    else if (e.key === 'Enter') { e.preventDefault(); go(items[active]); }
    else if (e.key === 'Escape') { e.preventDefault(); close(); }
  };

  let lastGroup = '';
  return (
    <AnimatePresence>
      {open && (
        <motion.div
          className="fixed inset-0 z-[120] flex items-start justify-center px-4 pt-[12vh]"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.15 }}
        >
          <div className="absolute inset-0 bg-[#2a2418]/25 backdrop-blur-[2px]" onClick={close} aria-hidden="true" />
          <motion.div
            role="dialog"
            aria-modal="true"
            aria-label="Command palette"
            initial={{ opacity: 0, y: -12, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -8, scale: 0.985 }}
            transition={{ type: 'spring', stiffness: 520, damping: 38, mass: 0.7 }}
            className="relative w-full max-w-xl overflow-hidden rounded-xl border border-outline-variant bg-surface-container-lowest shadow-[0_40px_80px_-30px_rgba(40,28,8,0.55)]"
          >
            <div className="flex items-center gap-3 border-b border-outline-variant px-4">
              <Search size={17} className="text-outline shrink-0" />
              <input
                ref={inputRef}
                value={q}
                onChange={(e) => setQ(e.target.value)}
                onKeyDown={onKeyDown}
                placeholder="Search pages, ask a question, or paste facts…"
                className="h-14 w-full bg-transparent text-[16px] text-on-surface outline-none font-serif-body"
                aria-autocomplete="list"
              />
              <kbd className="kicker text-[12px] text-outline border border-outline-variant rounded px-1.5 py-0.5">Esc</kbd>
            </div>
            <div ref={listRef} className="max-h-[52vh] overflow-y-auto py-2" role="listbox">
              {items.map((item, idx) => {
                const header = item.group !== lastGroup ? item.group : null;
                lastGroup = item.group;
                const Icon = item.icon;
                return (
                  <div key={item.id}>
                    {header && <p className="kicker text-[12px] text-outline px-4 pt-3 pb-1.5">{header}</p>}
                    <motion.button
                      type="button"
                      data-idx={idx}
                      role="option"
                      aria-selected={idx === active}
                      initial={{ opacity: 0, x: -4 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={enter(Math.min(idx, 10) * 0.015)}
                      onMouseMove={() => setActive(idx)}
                      onMouseEnter={() => prefetchRoute(item.to.split('?')[0])}
                      onClick={() => go(item)}
                      className={cn(
                        'relative w-full flex items-center gap-3 px-4 py-2.5 text-left text-[14px] transition-colors',
                        idx === active ? 'bg-surface-container text-on-surface' : 'text-on-surface-variant',
                      )}
                    >
                      {idx === active && <motion.span layoutId="cmd-active" className="absolute left-0 top-1 bottom-1 w-[3px] bg-gold" transition={{ type: 'spring', stiffness: 600, damping: 40 }} />}
                      <Icon size={16} className={idx === active ? 'text-primary' : 'text-outline'} />
                      <span className="flex-1 truncate">{item.label}</span>
                      {item.hint && <span className="text-[12px] text-outline hidden sm:inline">{item.hint}</span>}
                      {idx === active && <CornerDownLeft size={14} className="text-outline" />}
                    </motion.button>
                  </div>
                );
              })}
              {items.length === 0 && <p className="px-4 py-6 text-center font-serif-body italic text-on-surface-variant">Nothing matches.</p>}
            </div>
            <div className="flex items-center justify-between border-t border-outline-variant px-4 py-2 kicker text-[12px] text-outline">
              <span>↑ ↓ to move · ↵ to open</span>
              <span>Ctrl K anywhere</span>
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
