import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { AnimatePresence, motion } from 'framer-motion';
import { ChevronDown, ExternalLink, FileCode, FileText, Loader2 } from 'lucide-react';
import { sourcesApi } from '@/lib/api/sources.api';
import { describeApiError } from '@/lib/utils/apiError';
import { cn } from '@/lib/utils/cn';

const crore = (v: number | null, unit: string) => {
  if (v === null || v === undefined || v === 0) return '—';
  if (unit !== 'crore') return `${v} ${unit}`;
  const rupees = Math.round(v * 1e7);
  if (rupees >= 1e7) return `₹${(rupees / 1e7).toLocaleString('en-IN')} crore`;
  if (rupees >= 1e5) return `₹${(rupees / 1e5).toLocaleString('en-IN')} lakh`;
  return `₹${rupees.toLocaleString('en-IN')}`;
};

/** Digital-era laws from NyayKosh (NeGD "Law as Code"): plain-language summaries, obligations and penalties. */
export function NyayKoshLaws() {
  const [open, setOpen] = useState<string | null>(null);
  const [showAll, setShowAll] = useState(false);
  const laws = useQuery({ queryKey: ['sources', 'nyaykosh'], queryFn: sourcesApi.nyaykoshLaws, staleTime: 1000 * 60 * 60 * 6 });
  const law = useQuery({
    queryKey: ['sources', 'nyaykosh', open],
    queryFn: () => sourcesApi.nyaykoshLaw(open!),
    enabled: !!open,
    staleTime: 1000 * 60 * 60 * 6,
  });

  return (
    <section>
      <div className="flex items-baseline justify-between gap-3 border-b-2 border-ink pb-2">
        <h2 className="font-headline font-extrabold text-[22px]">Digital laws</h2>
        <span className="kicker text-[10.5px] text-outline">NyayKosh · NeGD, Govt. of India</span>
      </div>
      {laws.isLoading && <p className="mt-3 flex items-center gap-1.5 text-[13px] text-on-surface-variant"><Loader2 size={13} className="animate-spin" /> Loading NyayKosh…</p>}
      {laws.isError && <p className="mt-3 text-[13px] text-danger">{describeApiError(laws.error)}</p>}
      <ul className="divide-y divide-outline-variant">
        {laws.data?.map((l) => {
          const active = open === l.slug;
          return (
            <li key={l.slug}>
              <button
                onClick={() => {
                  setOpen(active ? null : l.slug);
                  setShowAll(false);
                }}
                aria-expanded={active}
                className="group flex w-full items-start justify-between gap-3 py-3 text-left"
              >
                <span className="min-w-0">
                  <span className={cn('block font-serif-body font-semibold text-[15.5px] leading-snug transition-colors', active ? 'text-primary' : 'group-hover:text-primary')}>
                    {l.title}{l.year ? `, ${l.year}` : ''}
                  </span>
                  <span className="text-[12px] text-outline">{[l.category, l.status, `${l.sections} sections`].filter(Boolean).join(' · ')}</span>
                </span>
                <ChevronDown size={16} className={cn('mt-1 shrink-0 text-outline transition-transform', active && 'rotate-180 text-primary')} />
              </button>
              <AnimatePresence initial={false}>
                {active && (
                  <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden">
                    <div className="pb-4">
                      <p className="font-serif-body text-[14.5px] leading-relaxed text-on-surface-variant">{l.summary}</p>
                      <div className="mt-2.5 flex flex-wrap gap-2">
                        <a href={l.links.pdf} target="_blank" rel="noreferrer noopener" className="inline-flex items-center gap-1.5 rounded-sm border border-primary/40 bg-primary/[0.05] px-2.5 py-1 text-[12.5px] font-semibold text-primary"><FileText size={13} /> PDF</a>
                        <a href={l.links.xml} target="_blank" rel="noreferrer noopener" className="inline-flex items-center gap-1.5 rounded-sm border border-outline-variant px-2.5 py-1 text-[12.5px]"><FileCode size={13} /> Akoma Ntoso XML</a>
                        <a href={l.links.portal} target="_blank" rel="noreferrer noopener" className="inline-flex items-center gap-1.5 rounded-sm border border-outline-variant px-2.5 py-1 text-[12.5px]">NyayKosh <ExternalLink size={12} /></a>
                      </div>
                      {law.isLoading && <p className="mt-3 flex items-center gap-1.5 text-[13px] text-on-surface-variant"><Loader2 size={13} className="animate-spin" /> Loading sections…</p>}
                      {law.data && (
                        <>
                          {law.data.penalties.length > 0 && (
                            <div className="mt-4">
                              <p className="kicker text-[11px] text-gold-ink mb-1.5">Penalties</p>
                              <table className="w-full text-[13px]">
                                <tbody>
                                  {law.data.penalties.map((p, i) => (
                                    <tr key={i} className="border-t border-outline-variant align-top">
                                      <td className="py-1.5 pr-3">{p.breach}</td>
                                      <td className="py-1.5 font-semibold whitespace-nowrap text-right">{crore(p.maxAmount, p.unit)}</td>
                                    </tr>
                                  ))}
                                </tbody>
                              </table>
                            </div>
                          )}
                          <div className="mt-4">
                            <p className="kicker text-[11px] text-primary mb-1">Sections — plain-language summaries</p>
                            <p className="mb-2 text-[11.5px] text-outline">{law.data.note}</p>
                            <ol className={cn('space-y-2.5', showAll && 'max-h-[460px] overflow-y-auto pr-2')}>
                              {(showAll ? law.data.provisions : law.data.provisions.slice(0, 6)).map((p) => (
                                <li key={p.num} className="text-[13.5px] leading-snug">
                                  <span className="font-semibold">s.{p.num} {p.title}.</span>{' '}
                                  <span className="font-serif-body text-on-surface-variant line-clamp-3">{p.summary}</span>
                                  {p.obligations.length > 0 && (
                                    <details className="mt-0.5 group/ob">
                                      <summary className="cursor-pointer list-none text-[12px] font-medium text-primary">
                                        {p.obligations.length} compliance {p.obligations.length === 1 ? 'duty' : 'duties'}
                                      </summary>
                                      <ul className="mt-1 ml-4 list-disc space-y-0.5 text-[12.5px] text-on-surface-variant">
                                        {p.obligations.map((o) => <li key={o}>{o}</li>)}
                                      </ul>
                                    </details>
                                  )}
                                </li>
                              ))}
                            </ol>
                            {law.data.provisions.length > 6 && (
                              <button onClick={() => setShowAll(!showAll)} className="mt-2 text-[12.5px] font-medium text-primary">
                                {showAll ? 'Fewer sections' : `All ${law.data.provisions.length} sections`}
                              </button>
                            )}
                          </div>
                        </>
                      )}
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
