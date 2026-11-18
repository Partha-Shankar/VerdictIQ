import { useState } from 'react';
import { AlertTriangle, BadgeCheck, ChevronDown, ChevronRight, ExternalLink, Search } from 'lucide-react';
import type { AgentCitation, AgentTraceStep } from '@/lib/api/chat.api';
import { cn } from '@/lib/utils/cn';

const TOOL_LABELS: Record<string, string> = {
  search_case_law: 'Searched case law',
  read_judgment: 'Read judgment',
  get_statute: 'Looked up statute',
  map_section: 'Mapped section (old ↔ new code)',
  get_matter: 'Opened your research matter',
  verify: 'Verified citations',
};

/** Shows how the agent reached its answer and which authorities were verified against retrieved sources. */
export function AgentEvidence({
  trace,
  citations,
  unverified,
  compact = false,
}: {
  trace?: AgentTraceStep[];
  citations?: AgentCitation[];
  unverified?: string[];
  compact?: boolean;
}) {
  const [open, setOpen] = useState(false);
  const steps = trace ?? [];
  const cites = citations ?? [];
  const bad = unverified ?? [];
  if (!steps.length && !cites.length && !bad.length) return null;

  return (
    <div className="mt-2 w-full space-y-2">
      {cites.length > 0 && (
        <div className="flex flex-wrap gap-1.5 items-center">
          <span className="text-[10px] font-bold text-on-surface-variant mr-1">Verified authorities:</span>
          {cites.map((c) => (
            <a
              key={c.title}
              href={c.url || undefined}
              target="_blank"
              rel="noreferrer noopener"
              title={c.read ? 'Read by VerdictIQ before answering' : 'Found in search results'}
              className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] border border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 hover:bg-emerald-500/20"
            >
              <BadgeCheck size={11} />
              <span className="max-w-[260px] truncate">{c.title}</span>
              {c.date && <span className="opacity-70">({c.date.slice(0, 4)})</span>}
              {c.url && <ExternalLink size={10} className="opacity-70" />}
            </a>
          ))}
        </div>
      )}

      {bad.length > 0 && (
        <div className="flex items-start gap-2 rounded-lg border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-[11px] text-amber-800 dark:text-amber-300">
          <AlertTriangle size={13} className="mt-0.5 shrink-0" />
          <span>
            <strong>Not verified:</strong> {bad.join('; ')}. VerdictIQ could not retrieve these authorities — check them before relying on them.
          </span>
        </div>
      )}

      {steps.length > 0 && !compact && (
        <div className="rounded-lg border border-outline-variant/70">
          <button
            onClick={() => setOpen(!open)}
            className="w-full flex items-center gap-1.5 px-3 py-1.5 text-[11px] font-semibold text-on-surface-variant hover:text-on-surface"
          >
            {open ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
            <Search size={11} /> How I found this ({steps.length} step{steps.length > 1 ? 's' : ''})
          </button>
          {open && (
            <ol className="px-4 pb-2 space-y-1 text-[11px] text-on-surface-variant list-decimal list-inside">
              {steps.map((s, i) => (
                <li key={i} className={cn(s.summary === 'error' && 'text-amber-700 dark:text-amber-400')}>
                  <span className="font-medium text-on-surface">{TOOL_LABELS[s.tool] ?? s.tool}</span>
                  {s.summary && s.summary !== 'ok' ? ` — ${s.summary}` : ''}
                </li>
              ))}
            </ol>
          )}
        </div>
      )}
    </div>
  );
}

export default AgentEvidence;
