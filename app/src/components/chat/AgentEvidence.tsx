import { useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { AlertTriangle, BadgeCheck, BookOpen, ChevronDown, ExternalLink, FileSearch, Map, Search, ShieldCheck } from 'lucide-react';
import type { AgentCitation, AgentTraceStep } from '@/lib/api/chat.api';
import { cn } from '@/lib/utils/cn';
import { formatCaseTitle } from '@/lib/utils/format';
import { enter } from '@/lib/motion';

export const TOOL_LABELS: Record<string, string> = {
  search_case_law: 'Searched the case law',
  read_judgment: 'Read a judgment',
  get_statute: 'Looked up the statute',
  map_section: 'Mapped old ↔ new code',
  get_matter: 'Opened your research matter',
  verify: 'Checked every case named',
};

const TOOL_ICONS: Record<string, React.ElementType> = {
  search_case_law: Search,
  read_judgment: FileSearch,
  get_statute: BookOpen,
  map_section: Map,
  get_matter: FileSearch,
  verify: ShieldCheck,
};

/** How the agent reached its answer, and which authorities were verified against what it retrieved. */
export function AgentEvidence({
  trace,
  citations,
  unverified,
  compact = false,
  onAskAbout,
}: {
  trace?: AgentTraceStep[];
  citations?: AgentCitation[];
  unverified?: string[];
  compact?: boolean;
  onAskAbout?: (title: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const steps = trace ?? [];
  const cites = citations ?? [];
  const bad = unverified ?? [];
  if (!steps.length && !cites.length && !bad.length) return null;

  return (
    <div className="mt-4 space-y-3">
      {cites.length > 0 && (
        <div>
          <p className="kicker text-[12px] text-tertiary flex items-center gap-1.5 mb-1.5">
            <BadgeCheck size={12} /> Authorities verified · {cites.length}
          </p>
          <ul className={cn('border-t border-outline-variant', compact && 'text-[13px]')}>
            {cites.map((c, i) => (
              <motion.li
                key={c.title}
                initial={{ opacity: 0, y: 4 }}
                animate={{ opacity: 1, y: 0 }}
                transition={enter(0.1 + i * 0.05)}
                className="group flex items-center gap-2.5 border-b border-outline-variant py-2"
              >
                <span className="min-w-0 flex-1">
                  <span className="font-serif-body italic font-semibold text-on-surface">{formatCaseTitle(c.title)}</span>
                  <span className="text-[12px] text-outline ml-1.5">
                    {[c.court, c.date?.slice(0, 4)].filter(Boolean).join(' · ')}
                  </span>
                </span>
                <span className="kicker text-[10.5px] text-outline hidden sm:inline">{c.read ? 'read' : 'found'}</span>
                {/* Rubber stamp: this authority was retrieved by the agent's own tools */}
                <span className="stamp stamp--green shrink-0" style={{ ['--stamp-rot' as string]: i % 2 ? '-3deg' : '-6deg', animationDelay: `${0.25 + i * 0.08}s` }} title="Retrieved by VerdictIQ's own tools">
                  Verified
                </span>
                {onAskAbout && !compact && (
                  <button onClick={() => onAskAbout(c.title)} className="text-[12px] text-primary opacity-0 group-hover:opacity-100 transition-opacity whitespace-nowrap">
                    Ask about it
                  </button>
                )}
                {c.url && (
                  <a href={c.url} target="_blank" rel="noreferrer noopener" className="text-outline hover:text-primary" aria-label={`Open ${c.title}`}>
                    <ExternalLink size={13} />
                  </a>
                )}
              </motion.li>
            ))}
          </ul>
        </div>
      )}

      {bad.length > 0 && (
        <div className="flex items-start gap-2.5 rounded-md border border-warning/30 bg-warning-bg px-3 py-2.5 text-[13px] text-warning">
          <AlertTriangle size={15} className="mt-0.5 shrink-0" />
          <span>
            <strong className="font-semibold">Not verified:</strong> {bad.join('; ')}. VerdictIQ could not retrieve {bad.length > 1 ? 'these' : 'this'} — check before relying on {bad.length > 1 ? 'them' : 'it'}.
          </span>
        </div>
      )}

      {steps.length > 0 && !compact && (
        <div>
          <button
            onClick={() => setOpen(!open)}
            className="group inline-flex items-center gap-2 text-[12.5px] font-medium text-on-surface-variant hover:text-on-surface"
            aria-expanded={open}
          >
            <span className="kicker text-[12px] text-outline group-hover:text-primary transition-colors">How I found this</span>
            <span className="text-outline">· {steps.length} step{steps.length > 1 ? 's' : ''}</span>
            <ChevronDown size={14} className={cn('transition-transform duration-300', open && 'rotate-180')} />
          </button>
          <AnimatePresence initial={false}>
            {open && (
              <motion.ol
                initial={{ height: 0, opacity: 0 }}
                animate={{ height: 'auto', opacity: 1 }}
                exit={{ height: 0, opacity: 0 }}
                transition={{ duration: 0.3, ease: [0.2, 0.7, 0.2, 1] }}
                className="overflow-hidden mt-2 ml-1.5 border-l border-outline-variant"
              >
                {steps.map((s, i) => {
                  const Icon = TOOL_ICONS[s.tool] ?? Search;
                  const failed = s.summary === 'error';
                  return (
                    <motion.li
                      key={i}
                      initial={{ opacity: 0, x: -4 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={enter(i * 0.04)}
                      className="relative pl-5 py-1.5 text-[13px]"
                    >
                      <span className={cn('absolute -left-[9px] top-2 w-[17px] h-[17px] rounded-full border flex items-center justify-center bg-surface-container-lowest', failed ? 'border-warning text-warning' : 'border-outline-variant text-primary')}>
                        <Icon size={9} />
                      </span>
                      <span className={cn('font-medium', failed ? 'text-warning' : 'text-on-surface')}>{TOOL_LABELS[s.tool] ?? s.tool}</span>
                      {s.summary && s.summary !== 'ok' && <span className="text-on-surface-variant"> — {s.summary}</span>}
                    </motion.li>
                  );
                })}
              </motion.ol>
            )}
          </AnimatePresence>
        </div>
      )}
    </div>
  );
}

export default AgentEvidence;
