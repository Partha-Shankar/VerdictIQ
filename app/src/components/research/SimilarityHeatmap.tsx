import { useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { AnimatePresence, motion } from 'framer-motion';
import { ArrowDown, ArrowRight, ArrowUp, ChevronDown, Info } from 'lucide-react';
import { chatApi, type SimilarityMatrixRow } from '@/lib/api/chat.api';
import { formatCaseTitle } from '@/lib/utils/format';
import { cn } from '@/lib/utils/cn';
import { enter } from '@/lib/motion';

type DimKey = keyof SimilarityMatrixRow['scores'];
type SortField = 'compositeScore' | DimKey;

const SHORT: Record<string, string> = { factual: 'Facts', statutory: 'Statute', procedural: 'Stage', relief: 'Relief', ratio: 'Ratio' };
const ORDER: DimKey[] = ['factual', 'statutory', 'ratio', 'procedural', 'relief'];

/** Tile colour: paper → brand blue with the score; text flips to white on dark tiles. */
function tile(v: number | null) {
  if (v === null) return { style: undefined, cls: 'text-outline bg-[repeating-linear-gradient(135deg,transparent_0_4px,rgba(36,34,30,0.06)_4px_5px)]' };
  const pct = Math.round(8 + (Math.max(0, Math.min(100, v)) / 100) * 82);
  return {
    style: { background: `color-mix(in srgb, #0038A8 ${pct}%, #FFFDF8)` },
    cls: v >= 55 ? 'text-white' : 'text-on-surface',
  };
}

/** Which comparison produced the Facts / Ratio scores for a row. */
export function MethodTag({ method }: { method?: string | null }) {
  if (!method) return null;
  const semantic = method.startsWith('embedding');
  return (
    <span
      title={semantic ? 'Facts and ratio compared by meaning (sentence embeddings)' : 'Facts and ratio compared by shared words only — treat as a rough guide'}
      className={cn(
        'inline-flex items-center gap-1 rounded-sm px-1.5 py-px text-[10.5px] font-medium align-middle',
        semantic ? 'bg-tertiary/10 text-tertiary' : 'bg-gold/15 text-secondary',
      )}
    >
      <span className={cn('h-1.5 w-1.5 rounded-full', semantic ? 'bg-tertiary' : 'bg-gold')} />
      {semantic ? 'by meaning' : 'word overlap'}
    </span>
  );
}

const GRID = 'grid grid-cols-[minmax(0,1fr)_64px] md:grid-cols-[minmax(0,1fr)_72px_repeat(5,64px)_28px] items-center gap-x-2';

export function SimilarityHeatmap({ sessionId }: { sessionId: string }) {
  const [, setParams] = useSearchParams();
  const [sort, setSort] = useState<{ field: SortField; asc: boolean }>({ field: 'compositeScore', asc: false });
  const [open, setOpen] = useState<string | null>(null);
  const [showMethod, setShowMethod] = useState(false);

  const { data, isLoading, error } = useQuery({
    queryKey: ['similarityMatrix', sessionId],
    queryFn: () => chatApi.getSimilarityMatrix(sessionId),
    enabled: !!sessionId,
    staleTime: 1000 * 60 * 10,
  });

  const dims = useMemo(() => {
    const byKey = new Map((data?.dimensions ?? []).map((d) => [d.key, d]));
    return ORDER.filter((k) => byKey.has(k)).map((k) => ({ key: k, weight: byKey.get(k)!.weight }));
  }, [data]);

  const rows = useMemo(() => {
    const list = [...(data?.matrix ?? [])];
    const val = (r: SimilarityMatrixRow) => (sort.field === 'compositeScore' ? r.compositeScore : r.scores[sort.field] ?? -1);
    list.sort((a, b) => (sort.asc ? val(a) - val(b) : val(b) - val(a)));
    return list;
  }, [data, sort]);

  const toggleSort = (field: SortField) => setSort((s) => (s.field === field ? { field, asc: !s.asc } : { field, asc: false }));
  const openInReader = (id: string) => setParams({ p: id });

  if (isLoading) {
    return <div className="paper-card p-4 space-y-2">{[0, 1, 2, 3, 4].map((i) => <div key={i} className="h-12 skeleton-shimmer" />)}</div>;
  }
  if (error || !data) {
    return <p className="paper-card p-6 font-serif-body italic text-on-surface-variant">The similarity scores could not be loaded. Please try again.</p>;
  }

  const SortHead = ({ field, children, className }: { field: SortField; children: React.ReactNode; className?: string }) => {
    const active = sort.field === field;
    return (
      <button onClick={() => toggleSort(field)} className={cn('group inline-flex items-center justify-center gap-1 kicker text-[11.5px] transition-colors', active ? 'text-primary' : 'text-outline hover:text-on-surface', className)}>
        {children}
        {active ? (sort.asc ? <ArrowUp size={10} /> : <ArrowDown size={10} />) : <ArrowDown size={10} className="opacity-0 group-hover:opacity-40" />}
      </button>
    );
  };

  return (
    <section>
      <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
        <p className="text-[12.5px] text-on-surface-variant">
          {(() => {
            const sem = rows.filter((r) => r.evidence?.method?.startsWith('embedding')).length;
            const lex = rows.length - sem;
            if (!lex) return `${rows.length} precedents · all compared by meaning`;
            if (!sem) return `${rows.length} precedents · compared by shared words (rough guide)`;
            return `${sem} compared by meaning · ${lex} by shared words`;
          })()}
        </p>
        <button onClick={() => setShowMethod((v) => !v)} className="inline-flex items-center gap-1.5 text-[12.5px] text-on-surface-variant hover:text-primary" aria-expanded={showMethod}>
          <Info size={13} /> How it’s measured
        </button>
      </div>
      <AnimatePresence initial={false}>
        {showMethod && (
          <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden">
            <div className="mb-3 rounded-md border border-outline-variant bg-surface-container-lowest px-4 py-3 text-[13px] leading-relaxed text-on-surface-variant">
              <p>Overall = weighted average of the measured dimensions (Facts 25 · Statute 25 · Ratio 20 · Stage 15 · Relief 15). “—” means the dimension could not be measured and is left out.</p>
              {data.methodNote && <p className="mt-1.5 text-outline">{data.methodNote}</p>}
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      <div className="paper-card overflow-hidden">
        {/* Header */}
        <div className={cn(GRID, 'px-4 py-2.5 border-b border-rule/70 bg-surface-container-low')}>
          <span className="kicker text-[11.5px] text-outline">Precedent</span>
          <SortHead field="compositeScore">Overall</SortHead>
          {dims.map((d) => (
            <SortHead key={d.key} field={d.key} className="hidden md:inline-flex">
              {SHORT[d.key]}<span className="normal-case tracking-normal font-normal opacity-70">{d.weight <= 1 ? Math.round(d.weight * 100) : d.weight}%</span>
            </SortHead>
          ))}
          <span className="hidden md:block" />
        </div>

        {/* Rows */}
        {rows.map((r, i) => {
          const isOpen = open === r.judgmentId;
          const ev = r.evidence;
          return (
            <div key={r.judgmentId} className="border-b border-outline-variant last:border-b-0">
              <motion.button
                layout="position"
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                transition={enter(Math.min(i, 10) * 0.035)}
                onClick={() => setOpen(isOpen ? null : r.judgmentId)}
                aria-expanded={isOpen}
                className={cn(GRID, 'w-full text-left px-4 py-3 transition-colors', isOpen ? 'bg-surface-container-lowest' : 'hover:bg-surface-container-low')}
              >
                <span className="min-w-0">
                  <span className="block truncate font-serif-body italic font-bold text-[15px] text-on-surface">{formatCaseTitle(r.title)}</span>
                  <span className="flex items-center gap-2 min-w-0 mt-0.5">
                    <span className="truncate text-[11.5px] text-outline">{[r.court === 'Supreme Court of India' ? 'Supreme Court' : r.court, r.judgmentDate?.slice(0, 4), r.citation].filter(Boolean).join(' · ')}</span>
                    <MethodTag method={r.evidence?.method} />
                  </span>
                  {/* compact dimension strip on phones */}
                  <span className="mt-1.5 flex gap-1 md:hidden">
                    {dims.map((d) => {
                      const v = r.scores[d.key];
                      const t = tile(v);
                      return <span key={d.key} title={`${SHORT[d.key]}: ${v === null ? 'not measurable' : Math.round(v)}`} className={cn('h-2 flex-1 rounded-[1px]', t.cls)} style={t.style} />;
                    })}
                  </span>
                </span>
                <span className="text-center">
                  <span className="block font-headline font-black text-[22px] leading-none text-on-surface">{Math.round(r.compositeScore)}</span>
                </span>
                {dims.map((d) => {
                  const v = r.scores[d.key];
                  const t = tile(v);
                  return (
                    <span key={d.key} className="hidden md:flex justify-center">
                      <motion.span
                        initial={{ scale: 0.6, opacity: 0 }}
                        animate={{ scale: 1, opacity: 1 }}
                        transition={{ delay: 0.05 + Math.min(i, 10) * 0.035, type: 'spring', stiffness: 400, damping: 28 }}
                        className={cn('flex h-9 w-[52px] items-center justify-center rounded-sm text-[13px] font-semibold tabular-nums', t.cls)}
                        style={t.style}
                        title={v === null ? 'Could not be measured' : `${SHORT[d.key]}: ${Math.round(v)}`}
                      >
                        {v === null ? '—' : Math.round(v)}
                      </motion.span>
                    </span>
                  );
                })}
                <ChevronDown size={15} className={cn('hidden md:block justify-self-end text-outline transition-transform duration-300', isOpen && 'rotate-180')} />
              </motion.button>

              <AnimatePresence initial={false}>
                {isOpen && (
                  <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }} transition={{ duration: 0.25 }} className="overflow-hidden">
                    <div className="px-4 pb-4 pt-1 grid sm:grid-cols-[1fr_1fr_1fr_auto] gap-4 text-[13px]">
                      <div>
                        <p className="kicker text-[11.5px] text-outline mb-1">Shared provisions</p>
                        <p className="text-on-surface">{ev?.sharedProvisions?.length ? ev.sharedProvisions.slice(0, 6).join(', ') : '—'}</p>
                      </div>
                      <div>
                        <p className="kicker text-[11.5px] text-outline mb-1">Shared terms</p>
                        <p className="text-on-surface">{ev?.sharedTerms?.length ? ev.sharedTerms.slice(0, 8).join(', ') : '—'}</p>
                      </div>
                      <div>
                        <p className="kicker text-[11.5px] text-outline mb-1">Stage</p>
                        <p className="text-on-surface">
                          {ev?.userStage?.length || ev?.precedentStage?.length
                            ? `Yours: ${ev?.userStage?.join(', ') || '—'} · Theirs: ${ev?.precedentStage?.join(', ') || '—'}`
                            : '—'}
                        </p>
                      </div>
                      <div className="flex sm:justify-end items-start">
                        <button onClick={() => openInReader(r.judgmentId)} className="press inline-flex items-center gap-1.5 h-8 px-3 rounded-md border border-outline-variant text-[12.5px] font-medium hover:border-primary hover:text-primary">
                          Open in reader <ArrowRight size={13} />
                        </button>
                      </div>
                      {r.keyDistinction && <p className="sm:col-span-4 font-serif-body text-[14.5px] text-on-surface-variant border-l-2 border-gold pl-3">{r.keyDistinction}</p>}
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          );
        })}
      </div>

      {/* Scale */}
      <div className="mt-2 flex items-center justify-end gap-2 text-[11px] text-outline">
        <span>0</span>
        <span className="h-2 w-28 rounded-[1px]" style={{ background: 'linear-gradient(90deg, color-mix(in srgb, #0038A8 8%, #FFFDF8), #0038A8)' }} />
        <span>100</span>
        <span className="ml-3 inline-flex items-center gap-1"><span className={cn('h-2 w-4 rounded-[1px] border border-outline-variant', tile(null).cls)} /> not measurable</span>
      </div>
    </section>
  );
}
