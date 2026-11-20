import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { AnimatePresence, motion } from 'framer-motion';
import { ExternalLink, Library, Loader2, Search } from 'lucide-react';
import { Link } from 'react-router-dom';
import { toolsApi } from '@/lib/api/tools.api';
import { sourcesApi } from '@/lib/api/sources.api';
import type { StatutoryProvisionItem } from '@/lib/api/chat.api';
import { describeApiError } from '@/lib/utils/apiError';
import { cn } from '@/lib/utils/cn';
import { PageHeader } from '@/components/shared/PageHeader';
import { IndiaCodeFinder } from '@/components/statutes/IndiaCodeFinder';
import { NyayKoshLaws } from '@/components/statutes/NyayKoshLaws';
import { Reveal } from '@/components/motion/Reveal';
import { enter } from '@/lib/motion';

const EXAMPLES = ['Article 21', 'anticipatory bail', 'Section 302 IPC', 'dowry death', 'cheating', 'personal liberty'];

export function StatutesPage() {
  // The search lives in the URL (?q=…): shareable, survives Back/Forward, and the command palette can open it.
  const [params, setParams] = useSearchParams();
  const submitted = params.get('q') ?? '';
  const [q, setQ] = useState(submitted);
  const [selected, setSelected] = useState<StatutoryProvisionItem | null>(null);
  useEffect(() => setQ(submitted), [submitted]);

  const { data, isFetching, error } = useQuery({
    queryKey: ['statuteSearch', submitted],
    queryFn: () => toolsApi.searchStatutes(submitted),
    enabled: submitted.trim().length >= 2,
  });
  useEffect(() => {
    setSelected(data?.results?.[0] ?? null);
  }, [data]);

  const search = (text: string) => {
    const t = text.trim();
    if (t) setParams({ q: t }, { replace: false });
  };
  const kind = (p: StatutoryProvisionItem) => (p.provision_type === 'article' ? 'Article' : 'Section');
  const official = useQuery({
    queryKey: ['sources', 'official', selected?.act_id],
    queryFn: () => sourcesApi.officialLink(selected!.act_id),
    enabled: !!selected?.act_id,
    staleTime: Infinity,
    retry: false,
  });

  return (
    <div className="max-w-6xl mx-auto px-5 md:px-10 py-8 md:py-10 pb-28 md:pb-12">
      <PageHeader title="Statutes" />

      <form onSubmit={(e) => { e.preventDefault(); search(q); }} className="flex gap-2">
        <div className="relative flex-1">
          <Search size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-outline" />
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search by number or words — “Article 21”, “anticipatory bail”, “302 IPC”…"
            className="w-full h-12 rounded-md border border-outline bg-surface-container-lowest pl-10 pr-3 font-serif-body text-[16px] outline-none focus:border-primary focus:shadow-[0_0_0_3px_rgba(0,56,168,0.12)]"
            aria-label="Search statutes"
          />
        </div>
        <button className="press h-12 px-5 rounded-md bg-primary text-white text-[13px] font-semibold hover:bg-primary-hover">Search</button>
      </form>
      <div className="mt-3 flex flex-wrap gap-1.5">
        {EXAMPLES.map((ex) => (
          <button key={ex} onClick={() => search(ex)} className="rounded-full border border-outline-variant px-3 py-1 text-[12.5px] text-on-surface-variant hover:border-primary hover:text-primary transition-colors">{ex}</button>
        ))}
      </div>
      {error && <p className="mt-3 text-[13px] text-danger">{describeApiError(error)}</p>}

      <div className="mt-6 grid md:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] gap-6">
        <div className="md:max-h-[68vh] md:overflow-y-auto border-t-2 border-rule">
          {isFetching && <p className="py-3 text-[13px] text-on-surface-variant flex items-center gap-1.5"><Loader2 size={13} className="animate-spin" /> Searching the statute book…</p>}
          {!submitted && <p className="py-6 font-serif-body italic text-on-surface-variant">Search for a provision to begin.</p>}
          {data && data.results.length === 0 && <p className="py-6 font-serif-body italic text-on-surface-variant">No provisions matched “{submitted}”.</p>}
          {data?.results.map((p, i) => {
            const active = selected?.act_id === p.act_id && selected?.number === p.number;
            return (
              <motion.button
                key={p.act_id + p.number}
                initial={{ opacity: 0, x: -6 }}
                animate={{ opacity: 1, x: 0 }}
                transition={enter(Math.min(i, 12) * 0.025)}
                onClick={() => setSelected(p)}
                className={cn('relative w-full text-left border-b border-outline-variant px-3 py-2.5 transition-colors', active ? 'bg-surface-container-lowest' : 'hover:bg-surface-container-low')}
              >
                {active && <motion.span layoutId="statute-active" className="absolute left-0 top-0 bottom-0 w-[3px] bg-gold" />}
                <p className="kicker text-[11.5px] text-outline">{p.act_title}</p>
                <p className="text-[14px] text-on-surface mt-0.5"><span className="font-semibold">{kind(p)} {p.number}</span> — <span className="font-serif-body">{p.heading}</span></p>
              </motion.button>
            );
          })}
        </div>

        <AnimatePresence mode="wait" initial={false}>
          {selected ? (
            <motion.article
              key={selected.act_id + selected.number}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.25 }}
              className="paper-card border-t-[3px] border-t-rule p-6"
            >
              <p className="kicker text-[12px] text-primary">
                {selected.act_title}
                {selected.in_force === false && <span className="ml-2 text-warning">· repealed code — see correspondence</span>}
              </p>
              <h2 className="font-headline font-black text-[28px] leading-tight mt-2">{kind(selected)} {selected.number}</h2>
              <p className="font-serif-body italic text-[18px] text-on-surface-variant">{selected.heading}</p>
              <p className="mt-4 font-serif-body text-[16.5px] leading-[1.75] text-on-surface whitespace-pre-line">{selected.text}</p>
              {selected.mappings && selected.mappings.length > 0 && (
                <div className="mt-5 border-t border-outline-variant pt-3">
                  <p className="kicker text-[12px] text-gold-ink mb-1.5">Corresponds to</p>
                  <div className="flex flex-wrap gap-2">
                    {selected.mappings.map((m) => (
                      <button
                        key={`${m.to_act}${m.to_number}`}
                        onClick={() => search(`${String(m.to_act).toUpperCase()} ${m.to_number}`)}
                        className="rounded-sm border border-outline-variant px-2.5 py-1 text-[13px] hover:border-primary hover:text-primary"
                        title={m.note || undefined}
                      >
                        {String(m.to_act).toUpperCase()} {m.to_number} {m.verified ? '✓' : <span className="text-warning">· unverified</span>}
                      </button>
                    ))}
                  </div>
                </div>
              )}
              <div className="mt-5 flex flex-wrap items-center gap-x-4 gap-y-2 border-t border-outline-variant pt-3 text-[13px]">
                {official.data?.url && (
                  <a href={official.data.url} target="_blank" rel="noreferrer noopener" className="inline-flex items-center gap-1.5 font-semibold text-primary hover:underline">
                    Official text · {official.data.source} <ExternalLink size={12} />
                  </a>
                )}
                <Link
                  to={`/cases?q=${encodeURIComponent(`${kind(selected)} ${selected.number} ${selected.act_title.replace(/^The\s+/i, '').replace(/,\s*\d{4}$/, '')}`)}`}
                  className="inline-flex items-center gap-1.5 text-on-surface-variant hover:text-primary"
                >
                  <Library size={13} /> Judgments on this provision
                </Link>
              </div>
            </motion.article>
          ) : (
            <div className="paper-card p-10 text-center font-serif-body italic text-on-surface-variant">Select a provision to read its text.</div>
          )}
        </AnimatePresence>
      </div>

      <div className="mt-14 grid gap-10 md:grid-cols-2">
        <Reveal><IndiaCodeFinder /></Reveal>
        <Reveal delay={0.08}><NyayKoshLaws /></Reveal>
      </div>
    </div>
  );
}

export default StatutesPage;
