import { useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useMutation, useQuery } from '@tanstack/react-query';
import { AnimatePresence, motion } from 'framer-motion';
import { ArrowRight, Check, ExternalLink, MessageSquareText, RotateCcw, Sparkles, X } from 'lucide-react';
import { toolsApi } from '@/lib/api/tools.api';
import { chatApi, type SimilarityMatrixRow } from '@/lib/api/chat.api';
import type { Judgment } from '@/types';
import { describeApiError } from '@/lib/utils/apiError';
import { formatCaseTitle } from '@/lib/utils/format';
import { cn } from '@/lib/utils/cn';
import { MethodTag } from '@/components/research/SimilarityHeatmap';
import { enter } from '@/lib/motion';

/* ── shared bits ─────────────────────────────────────────────── */

const shortCourt = (c?: string | null) => (c === 'Supreme Court of India' ? 'Supreme Court' : c ?? '');
const yearOf = (d?: string | null) => (d ? String(d).slice(0, 4) : '');
const kanoonSearch = (q: string) => `https://indiankanoon.org/search/?formInput=${encodeURIComponent(q)}`;
const askUrl = (q: string) => `/chat?q=${encodeURIComponent(q)}`;

function Loading({ label, rows = 4 }: { label: string; rows?: number }) {
  return (
    <div className="paper-card p-5" role="status">
      <p className="flex items-center gap-3 text-[14px] text-on-surface-variant">
        <span className="ink-dots"><i /><i /><i /></span>
        {label}
      </p>
      <div className="mt-4 space-y-2">
        {Array.from({ length: rows }).map((_, i) => (
          <div key={i} className="h-10 skeleton-shimmer" style={{ animationDelay: `${i * 120}ms` }} />
        ))}
      </div>
    </div>
  );
}

function Failed({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  return (
    <div className="paper-card p-6">
      <p className="font-serif-body text-[16px] text-on-surface">{describeApiError(error)}</p>
      {onRetry && (
        <button onClick={onRetry} className="press mt-3 inline-flex items-center gap-1.5 h-8 px-3 rounded-md border border-outline-variant text-[13px] font-medium hover:border-primary hover:text-primary">
          <RotateCcw size={13} /> Try again
        </button>
      )}
    </div>
  );
}

function Rank({ n, active }: { n: number; active?: boolean }) {
  return (
    <span className={cn('inline-flex h-6 min-w-6 shrink-0 items-center justify-center rounded-sm px-1 text-[11.5px] font-bold tabular-nums transition-colors', active ? 'bg-primary text-white' : 'bg-surface-container text-on-surface-variant')}>
      {n}
    </span>
  );
}

function ActionLink({ to, href, onClick, icon, children }: { to?: string; href?: string; onClick?: () => void; icon: React.ReactNode; children: React.ReactNode }) {
  const cls = 'press inline-flex items-center gap-1.5 h-8 px-3 rounded-md border border-outline-variant bg-surface-container-lowest text-[12.5px] font-medium hover:border-primary hover:text-primary transition-colors';
  if (to) return <Link to={to} className={cls}>{icon}{children}</Link>;
  if (href) return <a href={href} target="_blank" rel="noreferrer noopener" className={cls}>{icon}{children}</a>;
  return <button onClick={onClick} className={cls}>{icon}{children}</button>;
}

/* ── Citation network ────────────────────────────────────────── */

type Focus = { kind: 'p' | 'a'; id: string };
const LH = 56; // precedent row height
const RH = 40; // authority row height
const LIMIT = 12;
const SVG_W = 170;

export function CitationNetworkPanel({ sessionId, judgments }: { sessionId: string; judgments: Judgment[] }) {
  const [, setParams] = useSearchParams();
  const [hover, setHover] = useState<Focus | null>(null);
  const [pinned, setPinned] = useState<Focus | null>(null);
  const [showAll, setShowAll] = useState(false);
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['citationNetwork', sessionId],
    queryFn: () => toolsApi.citationNetwork(sessionId),
    staleTime: 10 * 60_000,
    retry: false,
  });

  const model = useMemo(() => {
    if (!data) return null;
    const rank = new Map(judgments.map((j, i) => [j.id, i + 1]));
    const precedents = data.nodes
      .filter((n) => n.kind === 'retrieved')
      .sort((a, b) => (rank.get(a.id) ?? 99) - (rank.get(b.id) ?? 99));
    const retrieved = new Set(precedents.map((p) => p.id));
    const authorities = data.nodes
      .filter((n) => n.kind === 'cited')
      .sort((a, b) => (b.citedBy ?? 0) - (a.citedBy ?? 0) || a.label.localeCompare(b.label));
    const outOf = new Map<string, string[]>();
    const into = new Map<string, string[]>();
    for (const e of data.edges) {
      if (!outOf.has(e.from)) outOf.set(e.from, []);
      outOf.get(e.from)!.push(e.to);
      if (!into.has(e.to)) into.set(e.to, []);
      into.get(e.to)!.push(e.from);
    }
    const label = new Map(data.nodes.map((n) => [n.id, n.label]));
    return { rank, precedents, retrieved, authorities, outOf, into, label };
  }, [data, judgments]);

  if (isLoading) return <Loading label="Reading the authorities each precedent relies on…" />;
  if (error || !data || !model) return <Failed error={error} onRetry={() => void refetch()} />;

  const { rank, precedents, retrieved, authorities, outOf, into, label } = model;
  const withData = data.coverage?.withCitationData ?? precedents.filter((p) => (outOf.get(p.id) ?? []).length > 0).length;
  const shared = authorities.filter((a) => (a.citedBy ?? 0) >= 2);

  if (!data.edges.length) {
    return (
      <div className="paper-card p-6 md:p-8 max-w-2xl">
        <h3 className="font-headline font-black text-[24px] leading-tight">No citation lists for these precedents.</h3>
        <p className="mt-2 font-serif-body text-[16px] text-on-surface-variant leading-relaxed">
          Citation lists come from Supreme Court judgments in the VerdictIQ index. Results found on Indian Kanoon don’t include them, so there is nothing to draw — rather than guess, the map stays empty.
        </p>
      </div>
    );
  }

  const visible = showAll ? authorities : authorities.slice(0, LIMIT);
  const visibleIds = new Set(visible.map((a) => a.id));
  const leftH = precedents.length * LH;
  const rightH = visible.length * RH;
  const H = Math.max(leftH, rightH);
  const leftTop = (H - leftH) / 2;
  const rightTop = (H - rightH) / 2;
  const yL = new Map(precedents.map((p, i) => [p.id, leftTop + i * LH + LH / 2]));
  const yR = new Map(visible.map((a, i) => [a.id, rightTop + i * RH + RH / 2]));

  const focus = pinned ?? hover;
  const activeP = new Set<string>();
  const activeA = new Set<string>();
  if (focus?.kind === 'p') {
    activeP.add(focus.id);
    (outOf.get(focus.id) ?? []).forEach((t) => (retrieved.has(t) ? activeP.add(t) : activeA.add(t)));
  } else if (focus?.kind === 'a') {
    activeA.add(focus.id);
    (into.get(focus.id) ?? []).forEach((f) => activeP.add(f));
  }
  const dimP = (id: string) => !!focus && !activeP.has(id);
  const dimA = (id: string) => !!focus && !activeA.has(id);
  const pin = (f: Focus) => setPinned((cur) => (cur && cur.kind === f.kind && cur.id === f.id ? null : f));

  const edges = data.edges.filter((e) => yL.has(e.from) && yR.has(e.to));
  const top = shared[0];

  return (
    <section className="space-y-4">
      {/* Summary */}
      <div className="flex flex-wrap items-stretch gap-3">
        <div className="paper-card px-4 py-3 flex-1 min-w-[220px]">
          <p className="text-[12px] text-outline">Coverage</p>
          <p className="font-headline font-black text-[22px] leading-tight">{withData} <span className="text-[15px] font-bold text-on-surface-variant">of {precedents.length} precedents</span></p>
          <p className="text-[12.5px] text-on-surface-variant">carry a citation list · {authorities.length} authorities</p>
        </div>
        {top ? (
          <button
            onClick={() => pin({ kind: 'a', id: top.id })}
            className="press paper-card px-4 py-3 flex-[2] min-w-[260px] text-left hover:border-primary transition-colors group"
          >
            <p className="text-[12px] text-outline">Most relied on</p>
            <p className="font-serif-body italic font-bold text-[17px] leading-snug line-clamp-1 group-hover:text-primary">{top.label}</p>
            <p className="text-[12.5px] text-on-surface-variant">cited by {top.citedBy} of your precedents{shared.length > 1 ? ` · ${shared.length - 1} more shared` : ''}</p>
          </button>
        ) : (
          <div className="paper-card px-4 py-3 flex-[2] min-w-[260px]">
            <p className="text-[12px] text-outline">Shared authorities</p>
            <p className="font-serif-body text-[15px] text-on-surface-variant mt-0.5">No authority is cited by more than one of your precedents.</p>
          </div>
        )}
      </div>

      {/* Map */}
      <div className="paper-card p-3 md:p-5" onMouseLeave={() => setHover(null)}>
        <div className="hidden md:flex items-center justify-between pb-3 text-[12px] text-outline">
          <span>Your precedents</span>
          <span className="inline-flex items-center gap-3">
            <span className="inline-flex items-center gap-1.5"><span className="h-0.5 w-5 bg-gold" /> shared</span>
            <span className="inline-flex items-center gap-1.5"><span className="h-px w-5 bg-outline" /> cited once</span>
          </span>
          <span>Authorities they cite</span>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-[minmax(0,1fr)_170px_minmax(0,1fr)] gap-y-4">
          {/* precedents */}
          <div className="md:pt-[var(--lt)]" style={{ ['--lt' as string]: `${leftTop}px` }}>
            <p className="md:hidden text-[12px] text-outline mb-1.5">Your precedents</p>
            {precedents.map((p) => {
              const n = rank.get(p.id) ?? 0;
              const count = (outOf.get(p.id) ?? []).length;
              const isPinned = pinned?.kind === 'p' && pinned.id === p.id;
              return (
                <button
                  key={p.id}
                  onMouseEnter={() => setHover({ kind: 'p', id: p.id })}
                  onFocus={() => setHover({ kind: 'p', id: p.id })}
                  onClick={() => pin({ kind: 'p', id: p.id })}
                  aria-pressed={isPinned}
                  style={{ height: LH }}
                  className={cn(
                    'relative w-full flex items-center gap-2.5 rounded-md px-2 text-left transition-all duration-200',
                    isPinned ? 'bg-primary/[0.07]' : 'hover:bg-surface-container-low',
                    dimP(p.id) && 'opacity-35',
                  )}
                >
                  <Rank n={n} active={activeP.has(p.id)} />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate font-serif-body italic font-bold text-[14.5px] text-on-surface">{formatCaseTitle(p.label)}</span>
                    <span className="block truncate text-[11.5px] text-outline">
                      {[shortCourt(p.court), yearOf(p.date)].filter(Boolean).join(' · ')}
                      {' · '}
                      {count ? `cites ${count}` : <span className="italic">no citation list</span>}
                    </span>
                  </span>
                  <span className={cn('hidden md:block absolute -right-1 h-2 w-2 rounded-full border-2 border-surface-container-lowest', count ? 'bg-primary' : 'bg-outline-variant')} />
                </button>
              );
            })}
          </div>

          {/* edges */}
          <svg className="hidden md:block" width={SVG_W} height={H} viewBox={`0 0 ${SVG_W} ${H}`} aria-hidden="true">
            {edges.map((e, i) => {
              const y1 = yL.get(e.from)!;
              const y2 = yR.get(e.to)!;
              const isShared = (authorities.find((a) => a.id === e.to)?.citedBy ?? 0) >= 2;
              const on = !!focus && activeP.has(e.from) && activeA.has(e.to);
              const off = !!focus && !on;
              return (
                <motion.path
                  key={`${e.from}-${e.to}`}
                  d={`M 2 ${y1} C ${SVG_W / 2} ${y1}, ${SVG_W / 2} ${y2}, ${SVG_W - 2} ${y2}`}
                  fill="none"
                  initial={{ pathLength: 0, opacity: 0 }}
                  animate={{ pathLength: 1, opacity: off ? 0.06 : 1 }}
                  transition={{ pathLength: { duration: 0.6, delay: Math.min(i, 40) * 0.012 }, opacity: { duration: 0.2 } }}
                  stroke={on ? '#0038A8' : isShared ? '#D0A050' : '#7a7466'}
                  strokeOpacity={on ? 0.95 : isShared ? 0.75 : 0.28}
                  strokeWidth={on ? 1.8 : isShared ? 1.5 : 1}
                />
              );
            })}
          </svg>

          {/* authorities */}
          <div className="md:pt-[var(--rt)]" style={{ ['--rt' as string]: `${rightTop}px` }}>
            <p className="md:hidden text-[12px] text-outline mb-1.5">Authorities they cite</p>
            {visible.map((a) => {
              const citers = (into.get(a.id) ?? []).map((id) => rank.get(id) ?? 0).filter(Boolean).sort((x, y) => x - y);
              const isPinned = pinned?.kind === 'a' && pinned.id === a.id;
              const isShared = (a.citedBy ?? 0) >= 2;
              return (
                <button
                  key={a.id}
                  onMouseEnter={() => setHover({ kind: 'a', id: a.id })}
                  onFocus={() => setHover({ kind: 'a', id: a.id })}
                  onClick={() => pin({ kind: 'a', id: a.id })}
                  aria-pressed={isPinned}
                  style={{ height: RH }}
                  title={a.label}
                  className={cn(
                    'relative w-full flex items-center gap-2 rounded-md pl-3 pr-2 text-left transition-all duration-200',
                    isPinned ? 'bg-primary/[0.07]' : 'hover:bg-surface-container-low',
                    dimA(a.id) && 'opacity-30',
                  )}
                >
                  <span className={cn('hidden md:block absolute -left-1 h-2 w-2 rounded-full border-2 border-surface-container-lowest', isShared ? 'bg-gold' : 'bg-outline')} />
                  <span className={cn('min-w-0 flex-1 truncate text-[13px]', isShared ? 'font-semibold text-on-surface' : 'text-on-surface-variant', activeA.has(a.id) && 'text-primary')}>{a.label}</span>
                  <span className="flex shrink-0 gap-0.5">
                    {citers.slice(0, 4).map((n) => (
                      <span key={n} className={cn('inline-flex h-[18px] min-w-[18px] items-center justify-center rounded-[2px] text-[10.5px] font-bold tabular-nums', isShared ? 'bg-gold-tint text-gold-ink' : 'bg-surface-container text-outline')}>{n}</span>
                    ))}
                  </span>
                </button>
              );
            })}
            {authorities.length > LIMIT && (
              <button onClick={() => setShowAll((v) => !v)} className="mt-2 ml-3 text-[12.5px] font-medium text-primary hover:underline">
                {showAll ? 'Show fewer' : `Show all ${authorities.length} authorities`}
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Detail for the pinned item */}
      <AnimatePresence mode="wait" initial={false}>
        {pinned && (
          <motion.div
            key={`${pinned.kind}:${pinned.id}`}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -4 }}
            transition={{ duration: 0.2 }}
            className="paper-card p-5 border-l-[3px] border-l-primary"
          >
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <p className="text-[12px] text-outline">{pinned.kind === 'p' ? `Precedent ${rank.get(pinned.id)}` : 'Authority'}</p>
                <h4 className="font-serif-body italic font-bold text-[19px] leading-snug">
                  {pinned.kind === 'p' ? formatCaseTitle(label.get(pinned.id) ?? '') : label.get(pinned.id)}
                </h4>
              </div>
              <button onClick={() => setPinned(null)} className="w-8 h-8 shrink-0 rounded flex items-center justify-center text-outline hover:bg-surface-container" aria-label="Close">
                <X size={15} />
              </button>
            </div>

            {pinned.kind === 'p' ? (
              <>
                {(outOf.get(pinned.id) ?? []).length ? (
                  <>
                    <p className="mt-3 text-[13px] text-on-surface-variant">Relies on {(outOf.get(pinned.id) ?? []).length} authorities{(outOf.get(pinned.id) ?? []).some((t) => (into.get(t) ?? []).length > 1) ? ' — shared ones first' : ''}:</p>
                    <ul className="mt-2 grid sm:grid-cols-2 gap-x-6 gap-y-1">
                      {[...(outOf.get(pinned.id) ?? [])]
                        .sort((x, y) => (into.get(y) ?? []).length - (into.get(x) ?? []).length)
                        .map((t) => (
                          <li key={t} className="flex items-baseline gap-2 text-[13.5px]">
                            <span className={cn('h-1.5 w-1.5 shrink-0 rounded-full translate-y-[-2px]', retrieved.has(t) ? 'bg-primary' : (into.get(t) ?? []).length > 1 ? 'bg-gold' : 'bg-outline-variant')} />
                            {retrieved.has(t) ? (
                              <button onClick={() => setParams({ p: t })} className="text-left text-primary hover:underline">
                                {formatCaseTitle(label.get(t) ?? '')} <span className="text-outline">(also in your results)</span>
                              </button>
                            ) : (
                              <a href={kanoonSearch(label.get(t) ?? '')} target="_blank" rel="noreferrer noopener" className="text-on-surface hover:text-primary hover:underline">{label.get(t)}</a>
                            )}
                          </li>
                        ))}
                    </ul>
                  </>
                ) : (
                  <p className="mt-3 font-serif-body text-[15px] text-on-surface-variant">This judgment came from Indian Kanoon, which carries no citation list here.</p>
                )}
                <div className="mt-4 flex flex-wrap gap-2">
                  <ActionLink onClick={() => setParams({ p: pinned.id })} icon={<ArrowRight size={13} />}>Open in reader</ActionLink>
                </div>
              </>
            ) : (
              <>
                <p className="mt-3 text-[13px] text-on-surface-variant">Cited by {(into.get(pinned.id) ?? []).length} of your precedents:</p>
                <div className="mt-2 flex flex-wrap gap-2">
                  {(into.get(pinned.id) ?? [])
                    .sort((x, y) => (rank.get(x) ?? 0) - (rank.get(y) ?? 0))
                    .map((pid) => (
                      <button key={pid} onClick={() => setParams({ p: pid })} className="press inline-flex items-center gap-2 rounded-md border border-outline-variant bg-surface-container-lowest pl-1.5 pr-3 py-1 text-[13px] hover:border-primary hover:text-primary">
                        <Rank n={rank.get(pid) ?? 0} />
                        <span className="font-serif-body italic font-semibold">{formatCaseTitle(label.get(pid) ?? '')}</span>
                      </button>
                    ))}
                </div>
                <div className="mt-4 flex flex-wrap gap-2">
                  <ActionLink to={askUrl(`What did the Supreme Court hold in ${label.get(pinned.id)}, and how is it applied today?`)} icon={<MessageSquareText size={13} />}>Ask JurisConsult</ActionLink>
                  <ActionLink href={kanoonSearch(label.get(pinned.id) ?? '')} icon={<ExternalLink size={13} />}>Find on Indian Kanoon</ActionLink>
                </div>
              </>
            )}
          </motion.div>
        )}
      </AnimatePresence>

      <p className="text-[12px] text-outline">{data.note}</p>
    </section>
  );
}

/* ── Adverse precedents ──────────────────────────────────────── */

const CONFIDENCE: Record<string, string> = {
  high: 'bg-danger-bg text-danger border-danger/25',
  medium: 'bg-warning-bg text-warning border-warning/25',
  low: 'bg-surface-container text-on-surface-variant border-outline-variant',
};

export function AdversePrecedentsPanel({ sessionId }: { sessionId: string }) {
  const { data, isLoading, error, refetch, isFetching } = useQuery({
    queryKey: ['adversePrecedents', sessionId],
    queryFn: () => toolsApi.adversePrecedents(sessionId),
    staleTime: 10 * 60_000,
    retry: false,
  });
  if (isLoading || isFetching) return <Loading label="Looking for precedents that went the other way…" />;
  if (error || !data) return <Failed error={error} onRetry={() => void refetch()} />;

  if (!data.items.length) {
    return (
      <div className="paper-card p-6 md:p-8 max-w-2xl">
        <h3 className="font-headline font-black text-[24px] leading-tight">Nothing adverse found.</h3>
        <p className="mt-2 font-serif-body text-[16px] text-on-surface-variant">No Supreme Court precedent in the index refused comparable relief on these facts.</p>
        <p className="mt-3 text-[12px] text-outline">{data.note}</p>
      </div>
    );
  }

  return (
    <section className="space-y-4">
      <p className="text-[14px] text-on-surface-variant">
        <span className="font-headline font-black text-[22px] text-on-surface align-[-2px] mr-1.5">{data.items.length}</span>
        precedent{data.items.length === 1 ? '' : 's'} went against comparable relief — and how to answer {data.items.length === 1 ? 'it' : 'them'}.
      </p>
      {data.items.map((a, i) => (
        <motion.article
          key={a.title}
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={enter(i * 0.06)}
          className="paper-card p-5 border-l-[3px] border-l-danger/70"
        >
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0">
              <h4 className="font-serif-body italic font-bold text-[18px] leading-snug">{formatCaseTitle(a.title)}</h4>
              <p className="text-[12px] text-outline mt-0.5">{[shortCourt(a.court), yearOf(a.date), a.citation].filter(Boolean).join(' · ')}</p>
            </div>
            <span className={cn('shrink-0 rounded-sm border px-2 py-0.5 text-[11.5px] font-semibold capitalize', CONFIDENCE[a.confidence] ?? CONFIDENCE.low)}>
              {a.confidence} confidence
            </span>
          </div>
          <p className="mt-3 font-serif-body text-[16px] leading-relaxed text-on-surface">{a.outcome}</p>
          {a.howToDistinguish.length > 0 && (
            <div className="mt-3 rounded-md bg-surface-container-low px-4 py-3">
              <p className="text-[12.5px] font-semibold text-on-surface mb-1.5">How to distinguish it</p>
              <ol className="space-y-1.5">
                {a.howToDistinguish.map((d, k) => (
                  <li key={d} className="flex gap-2.5 text-[14px] text-on-surface">
                    <span className="mt-[1px] inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-tertiary/12 text-[11px] font-bold text-tertiary">{k + 1}</span>
                    <span>{d}</span>
                  </li>
                ))}
              </ol>
            </div>
          )}
          <div className="mt-4 flex flex-wrap gap-2">
            {a.url && <ActionLink href={a.url} icon={<ExternalLink size={13} />}>Read the judgment</ActionLink>}
            <ActionLink to={askUrl(`How can ${formatCaseTitle(a.title)} be distinguished on facts like mine?`)} icon={<MessageSquareText size={13} />}>Ask JurisConsult</ActionLink>
          </div>
        </motion.article>
      ))}
      <p className="text-[12px] text-outline">{data.note}</p>
    </section>
  );
}

/* ── Compare ─────────────────────────────────────────────────── */

const DIMS: { key: keyof SimilarityMatrixRow['scores']; label: string }[] = [
  { key: 'factual', label: 'Facts' },
  { key: 'statutory', label: 'Statute' },
  { key: 'ratio', label: 'Ratio' },
  { key: 'procedural', label: 'Stage' },
  { key: 'relief', label: 'Relief' },
];

function Meter({ v, best }: { v: number | null | undefined; best: boolean }) {
  if (v === null || v === undefined) return <span className="text-[13px] text-outline" title="Could not be measured">—</span>;
  const n = Math.round(v);
  return (
    <span className="flex items-center gap-2">
      <span className={cn('w-8 text-[14px] tabular-nums', best ? 'font-bold text-primary' : 'text-on-surface')}>{n}</span>
      <span className="h-1.5 flex-1 max-w-[120px] rounded-full bg-surface-container overflow-hidden">
        <motion.span
          className={cn('block h-full rounded-full', best ? 'bg-primary' : 'bg-outline')}
          initial={{ width: 0 }}
          animate={{ width: `${Math.max(2, Math.min(100, n))}%` }}
          transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1] }}
        />
      </span>
    </span>
  );
}

export function ComparePanel({ sessionId, judgments }: { sessionId: string; judgments: Judgment[] }) {
  const [, setParams] = useSearchParams();
  const [selected, setSelected] = useState<string[]>(judgments.slice(0, 2).map((j) => j.id));
  const { data: sim, isLoading: simLoading } = useQuery({
    queryKey: ['similarityMatrix', sessionId],
    queryFn: () => chatApi.getSimilarityMatrix(sessionId),
    staleTime: 10 * 60_000,
  });
  const mutation = useMutation({ mutationFn: (ids: string[]) => toolsApi.compare(sessionId, ids) });

  const rank = useMemo(() => new Map(judgments.map((j, i) => [j.id, i + 1])), [judgments]);
  const rowById = useMemo(() => new Map((sim?.matrix ?? []).map((r) => [r.judgmentId, r])), [sim]);
  const cols = judgments.filter((j) => selected.includes(j.id));
  const toggle = (id: string) =>
    setSelected((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : prev.length >= 3 ? prev : [...prev, id]));

  const compared = mutation.variables;
  const fresh = !!mutation.data && !!compared && compared.length === selected.length && compared.every((id) => selected.includes(id));
  const analysis = fresh ? mutation.data!.analysis : null;
  const strongestId = analysis?.strongest?.id || null;

  const best = (vals: (number | null | undefined)[]) => {
    const nums = vals.filter((v): v is number => typeof v === 'number');
    return nums.length > 1 ? Math.max(...nums) : null;
  };

  const template = { gridTemplateColumns: `112px repeat(${Math.max(cols.length, 1)}, minmax(200px, 1fr))` };
  const Row = ({ label, children, className }: { label: React.ReactNode; children: React.ReactNode; className?: string }) => (
    <div className={cn('grid gap-x-4 border-t border-outline-variant py-3', className)} style={template}>
      <div className="text-[12.5px] font-semibold text-on-surface-variant pt-0.5">{label}</div>
      {children}
    </div>
  );

  return (
    <section className="space-y-4">
      {/* Picker */}
      <div>
        <p className="text-[13px] text-on-surface-variant mb-2">Pick two or three precedents.</p>
        <div className="flex flex-wrap gap-2">
          {judgments.map((j) => {
            const on = selected.includes(j.id);
            const full = !on && selected.length >= 3;
            const r = rowById.get(j.id);
            return (
              <button
                key={j.id}
                onClick={() => toggle(j.id)}
                disabled={full}
                aria-pressed={on}
                title={full ? 'Up to three at a time' : j.title}
                className={cn(
                  'press inline-flex max-w-[340px] items-center gap-2 rounded-md border pl-1.5 pr-3 py-1.5 text-[13px] transition-all',
                  on ? 'border-primary bg-primary/[0.06] text-on-surface shadow-[0_0_0_1px_var(--color-primary)]' : 'border-outline-variant bg-surface-container-lowest text-on-surface-variant hover:border-outline',
                  full && 'opacity-45 cursor-not-allowed',
                )}
              >
                <span className={cn('inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-sm border text-[11px] font-bold', on ? 'border-primary bg-primary text-white' : 'border-outline-variant')}>
                  {on ? <Check size={12} strokeWidth={3} /> : rank.get(j.id)}
                </span>
                <span className="truncate font-serif-body italic font-semibold">{formatCaseTitle(j.title)}</span>
                {r && <span className="shrink-0 text-[12px] tabular-nums text-outline">{Math.round(r.compositeScore)}</span>}
              </button>
            );
          })}
        </div>
      </div>

      {cols.length < 2 ? (
        <p className="paper-card p-6 font-serif-body text-[16px] text-on-surface-variant">Choose at least two to see them side by side.</p>
      ) : (
        <div className="paper-card overflow-x-auto">
          <div className="min-w-fit px-4 md:px-5 pb-2">
            {/* Column heads */}
            <div className="grid gap-x-4 pt-4 pb-3" style={template}>
              <div />
              {cols.map((j) => {
                const r = rowById.get(j.id);
                const isBest = strongestId === j.id;
                return (
                  <motion.div key={j.id} layout initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} className={cn('relative min-w-0 rounded-md p-2 -m-2', isBest && 'bg-gold-tint/70 ring-1 ring-gold')}>
                    {isBest && <span className="absolute -top-2.5 left-2 rounded-sm bg-gold px-1.5 py-px text-[10.5px] font-bold text-white">Most useful for you</span>}
                    <div className="flex items-start gap-2">
                      <Rank n={rank.get(j.id) ?? 0} active />
                      <div className="min-w-0">
                        <button onClick={() => setParams({ p: j.id })} className="block text-left font-serif-body italic font-bold text-[16px] leading-snug hover:text-primary line-clamp-2">{formatCaseTitle(j.title)}</button>
                        <p className="mt-0.5 text-[11.5px] text-outline">{[shortCourt(j.court), yearOf(j.decisionDate), j.citation].filter(Boolean).join(' · ')}</p>
                        <div className="mt-1"><MethodTag method={r?.evidence?.method} /></div>
                      </div>
                    </div>
                  </motion.div>
                );
              })}
            </div>

            {simLoading ? (
              <div className="space-y-2 py-3">{[0, 1, 2].map((i) => <div key={i} className="h-8 skeleton-shimmer" />)}</div>
            ) : (
              <>
                {(() => {
                  const b = best(cols.map((j) => rowById.get(j.id)?.compositeScore));
                  return (
                    <Row label="Overall">
                      {cols.map((j) => {
                        const v = rowById.get(j.id)?.compositeScore;
                        return (
                          <div key={j.id} className="flex items-baseline gap-2">
                            <span className={cn('font-headline font-black text-[28px] leading-none tabular-nums', b !== null && v === b ? 'text-primary' : 'text-on-surface')}>{v === undefined ? '—' : Math.round(v)}</span>
                            {b !== null && v === b && <span className="text-[11px] font-semibold text-primary">closest</span>}
                          </div>
                        );
                      })}
                    </Row>
                  );
                })()}
                {DIMS.map((d) => {
                  const vals = cols.map((j) => rowById.get(j.id)?.scores[d.key]);
                  const b = best(vals);
                  return (
                    <Row key={d.key} label={d.label} className="py-2.5">
                      {cols.map((j, k) => <Meter key={j.id} v={vals[k]} best={b !== null && vals[k] === b} />)}
                    </Row>
                  );
                })}
                <Row label="Shared provisions">
                  {cols.map((j) => {
                    const sp = rowById.get(j.id)?.evidence?.sharedProvisions ?? [];
                    return (
                      <div key={j.id} className="flex flex-wrap gap-1">
                        {sp.length ? sp.slice(0, 6).map((p) => <span key={p} className="rounded-sm bg-primary/[0.07] px-1.5 py-0.5 text-[12px] text-primary">{p}</span>) : <span className="text-[13px] text-outline">—</span>}
                      </div>
                    );
                  })}
                </Row>
              </>
            )}

            <Row label="Summary">
              {cols.map((j) => <p key={j.id} className="font-serif-body text-[14.5px] leading-relaxed text-on-surface line-clamp-6">{j.aiSummary || '—'}</p>)}
            </Row>
            <Row label="Key passage">
              {cols.map((j) => {
                const kp = j.importantParagraphs?.[0];
                return kp ? (
                  <div key={j.id}>
                    <p className="font-serif-body text-[14px] leading-relaxed text-on-surface-variant line-clamp-5 border-l-2 border-gold pl-3">
                      <span className="font-semibold text-on-surface not-italic">¶{kp.paragraphNumber} </span>{kp.text}
                    </p>
                    <button onClick={() => setParams({ p: j.id })} className="mt-1.5 inline-flex items-center gap-1 text-[12.5px] font-medium text-primary hover:gap-2 transition-all">
                      Open in reader <ArrowRight size={12} />
                    </button>
                  </div>
                ) : <span key={j.id} className="text-[13px] text-outline">—</span>;
              })}
            </Row>

            {/* AI reading, aligned to the same columns */}
            <AnimatePresence initial={false}>
              {analysis && (
                <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
                  <div className="border-t-[3px] border-double border-rule mt-1 pt-3 pb-1 flex items-center gap-2 text-[12.5px] font-semibold text-on-surface">
                    <Sparkles size={13} className="text-gold-ink" /> Reading of the passages <span className="font-normal text-outline">· AI, verify in the judgment</span>
                  </div>
                  {analysis.commonGround && (
                    <Row label="Common ground">
                      <p className="font-serif-body text-[15px] leading-relaxed text-on-surface" style={{ gridColumn: `2 / span ${cols.length}` }}>{analysis.commonGround}</p>
                    </Row>
                  )}
                  {(analysis.differences ?? []).map((d) => (
                    <Row key={d.aspect} label={<span className="capitalize">{d.aspect}</span>}>
                      {cols.map((j) => <p key={j.id} className={cn('text-[13.5px] leading-relaxed', d.notes?.[j.id] && d.notes[j.id] !== 'not stated' ? 'text-on-surface' : 'text-outline italic')}>{d.notes?.[j.id] ?? 'not stated'}</p>)}
                    </Row>
                  ))}
                  {strongestId && analysis.strongest?.reason && (
                    <Row label="Most useful">
                      <p className="text-[14px] leading-relaxed text-on-surface" style={{ gridColumn: `2 / span ${cols.length}` }}>
                        <span className="font-serif-body italic font-bold">{formatCaseTitle(cols.find((c) => c.id === strongestId)?.title ?? '')}</span> — {analysis.strongest.reason}
                      </p>
                    </Row>
                  )}
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        </div>
      )}

      {/* Run the AI reading */}
      {cols.length >= 2 && !analysis && (
        <div className="flex flex-wrap items-center gap-3">
          {mutation.isPending ? (
            <p className="flex items-center gap-3 text-[14px] text-on-surface-variant"><span className="ink-dots"><i /><i /><i /></span> Reading the passages side by side…</p>
          ) : (
            <>
              <button onClick={() => mutation.mutate([...selected])} className="press inline-flex items-center gap-2 h-10 px-4 rounded-md bg-primary text-white text-[13.5px] font-semibold hover:bg-primary-hover">
                <Sparkles size={14} /> {mutation.data ? 'Compare again' : 'Compare the reasoning'}
              </button>
              <span className="text-[12.5px] text-outline">{mutation.data ? 'Your selection changed.' : 'Adds where they agree, where they differ, and which helps you most.'}</span>
            </>
          )}
          {mutation.error && !mutation.isPending && <p className="w-full text-[13px] text-danger">{describeApiError(mutation.error)}</p>}
        </div>
      )}
      <p className="text-[12px] text-outline">Scores are measured — the same numbers as the Similarity tab. The reading is AI-written from the stored passages.</p>
    </section>
  );
}
