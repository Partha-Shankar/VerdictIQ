import { useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { motion } from 'framer-motion';
import { ArrowRight, ChevronLeft, ChevronRight, Hash, Loader2, Scale, Search } from 'lucide-react';
import { casesApi, type CaseResult, type CaseSearchParams } from '@/lib/api/cases.api';
import { describeApiError } from '@/lib/utils/apiError';
import { formatCaseTitle } from '@/lib/utils/format';
import { cn } from '@/lib/utils/cn';
import { CaseReader, SOURCE_LABEL, matchLabel } from './CaseReader';
import { enter } from '@/lib/motion';

const EXAMPLES = [
  'anticipatory bail 498A in-laws',
  'Arnesh Kumar v. State of Bihar',
  'Criminal Appeal No. 1277 of 2014',
  '(2014) 8 SCC 273',
  '2023 INSC 1047',
  'judge: Arijit Pasayat',
];

const SOURCE_NAMES: Record<string, string> = {
  catalogue: 'Supreme Court Reports catalogue',
  kanoon: 'Indian Kanoon',
  index: 'VerdictIQ index',
  reranker: 'Cloudflare AI re-ranking',
};

function parseInput(raw: string): { q: string; judge?: string } {
  const m = raw.match(/^\s*(?:judge|bench|author)\s*:\s*(.+)$/i);
  return m ? { q: '', judge: m[1].trim() } : { q: raw.trim() };
}

interface CaseSearchProps {
  /** When set, results can be added to this research matter. */
  sessionId?: string;
  /** Quick searches shown under the box (e.g. the matter's sections). */
  suggestions?: string[];
  /** Keep the query in the page URL (?q=). */
  syncUrl?: boolean;
  onAdded?: (judgmentId: string) => void;
}

/** One search box for keywords, party names, judges, case numbers and citations. */
export function CaseSearch({ sessionId, suggestions = [], syncUrl = false, onAdded }: CaseSearchProps) {
  const [urlParams, setUrlParams] = useSearchParams();
  const [input, setInput] = useState(() => (syncUrl ? urlParams.get('q') ?? '' : ''));
  const [court, setCourt] = useState(() => (syncUrl ? urlParams.get('court') ?? 'sc_hc' : 'sc_hc'));
  const [yearFrom, setYearFrom] = useState('');
  const [yearTo, setYearTo] = useState('');
  const [params, setParams] = useState<CaseSearchParams | null>(null);
  const [selected, setSelected] = useState<CaseResult | null>(null);
  const readerRef = useRef<HTMLDivElement>(null);
  const queryClient = useQueryClient();
  // Supreme Court records are free and edge-cached: fetch one under the pointer so it opens instantly.
  // (Indian Kanoon documents cost money per fetch, so they load only when opened.)
  const warm = (r: CaseResult) => {
    const key = r.catalogueKey && (r.source === 'sc_catalogue' || r.source === 'case_index') ? r.catalogueKey : '';
    if (key) void queryClient.prefetchQuery({ queryKey: ['cases', 'sc', key], queryFn: () => casesApi.scCase(key), staleTime: Infinity });
  };

  const courts = useQuery({ queryKey: ['cases', 'courts'], queryFn: casesApi.courts, staleTime: Infinity });
  const search = useQuery({
    queryKey: ['cases', 'search', params],
    queryFn: () => casesApi.search(params!),
    enabled: !!params,
    staleTime: 1000 * 60 * 30,
    retry: false,
  });

  const run = (raw: string, page = 0) => {
    const parsed = parseInput(raw);
    if (!parsed.q && !parsed.judge) return;
    const p: CaseSearchParams = {
      q: parsed.q,
      court,
      judge: parsed.judge,
      yearFrom: /^\d{4}$/.test(yearFrom) ? Number(yearFrom) : undefined,
      yearTo: /^\d{4}$/.test(yearTo) ? Number(yearTo) : undefined,
      page,
    };
    setParams(p);
    setSelected(null);
    if (syncUrl) {
      const next = new URLSearchParams(urlParams);
      next.set('q', raw.trim());
      next.set('court', court);
      setUrlParams(next, { replace: true });
    }
  };

  // Page mode: a ?q= in the URL runs on arrival (e.g. from the command palette).
  useEffect(() => {
    if (syncUrl && urlParams.get('q')) run(urlParams.get('q') ?? '');
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const results = search.data?.results ?? [];
  useEffect(() => {
    if (results.length && !selected && typeof window !== 'undefined' && window.innerWidth >= 1024) setSelected(results[0]);
  }, [search.data]); // eslint-disable-line react-hooks/exhaustive-deps

  const choose = (r: CaseResult) => {
    setSelected(r);
    if (window.innerWidth < 1024) requestAnimationFrame(() => readerRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }));
  };

  const page = params?.page ?? 0;
  const keywordsForFragments = search.data?.keywords || '';

  return (
    <div>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          run(input);
        }}
        className="rounded-sm border-[1.5px] border-ink bg-surface-container-lowest transition-shadow focus-within:shadow-[4px_4px_0_var(--color-primary)]"
      >
        <div className="flex items-center gap-2 px-4">
          <Search size={17} className="shrink-0 text-outline" />
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Keywords, party names, a case number or a citation…"
            aria-label="Search cases"
            className="h-12 flex-1 min-w-0 bg-transparent font-serif-body text-[17px] outline-none placeholder:italic placeholder:text-[#9a9283]"
          />
          <button
            type="submit"
            disabled={!input.trim() || search.isFetching}
            className="letterpress hidden sm:inline-flex items-center gap-2 h-9 px-4 rounded-sm bg-primary font-condensed text-[12.5px] font-semibold uppercase tracking-[0.1em] text-white hover:bg-primary-hover disabled:opacity-60 disabled:hover:transform-none disabled:hover:shadow-none"
          >
            {search.isFetching ? <Loader2 size={14} className="animate-spin" /> : null} Search
          </button>
        </div>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2 border-t border-dashed border-outline-variant px-4 py-2.5">
          <label className="flex items-center gap-2 text-[12.5px] text-on-surface-variant">
            <Scale size={13} className="text-outline" />
            <select value={court} onChange={(e) => setCourt(e.target.value)} className="h-8 rounded-sm border border-outline-variant bg-surface-container-lowest px-2 text-[12.5px] text-on-surface outline-none focus:border-primary" aria-label="Court">
              {(courts.data ?? [{ id: 'sc_hc', label: 'Supreme Court + High Courts' }]).map((c) => (
                <option key={c.id} value={c.id}>{c.label}</option>
              ))}
            </select>
          </label>
          <label className="flex items-center gap-1.5 text-[12.5px] text-on-surface-variant">
            Years
            <input value={yearFrom} onChange={(e) => setYearFrom(e.target.value.replace(/\D/g, '').slice(0, 4))} placeholder="from" inputMode="numeric" aria-label="From year" className="h-8 w-16 rounded-sm border border-outline-variant bg-surface-container-lowest px-2 text-[12.5px] outline-none focus:border-primary" />
            –
            <input value={yearTo} onChange={(e) => setYearTo(e.target.value.replace(/\D/g, '').slice(0, 4))} placeholder="to" inputMode="numeric" aria-label="To year" className="h-8 w-16 rounded-sm border border-outline-variant bg-surface-container-lowest px-2 text-[12.5px] outline-none focus:border-primary" />
          </label>
          <button type="submit" disabled={!input.trim() || search.isFetching} className="sm:hidden ml-auto inline-flex items-center gap-1.5 h-8 px-3 rounded-sm bg-primary text-white text-[12.5px] font-semibold disabled:opacity-60">
            Search <ArrowRight size={13} />
          </button>
        </div>
      </form>

      <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
        {(suggestions.length ? suggestions : EXAMPLES).slice(0, 6).map((s) => (
          <button
            key={s}
            type="button"
            onClick={() => {
              setInput(s);
              run(s);
            }}
            className="rounded-sm border border-dashed border-outline-variant px-2.5 py-1 text-[12px] text-on-surface-variant transition-colors hover:border-solid hover:border-primary hover:text-primary"
          >
            {s}
          </button>
        ))}
      </div>

      {search.data && (
        <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-1 text-[12px] text-on-surface-variant">
          {search.data.recognised.length > 0 && (
            <span className="inline-flex items-center gap-1.5">
              <Hash size={12} className="text-primary" /> Recognised: <b className="font-semibold text-on-surface">{search.data.recognised.map((r) => r.display).join(' · ')}</b>
            </span>
          )}
          <span>
            Searched:{' '}
            {Object.entries(search.data.sources).map(([k, v], i) => (
              <span key={k} className={cn(v !== 'ok' && 'text-danger')}>
                {i > 0 && ' · '}
                {SOURCE_NAMES[k] ?? k}
                {v === 'unavailable' ? ' (unavailable)' : v === 'limit' ? ' (limit reached)' : ''}
              </span>
            ))}
          </span>
        </div>
      )}
      {search.data?.notes?.map((n) => <p key={n} className="mt-1.5 font-serif-body italic text-[14px] text-on-surface-variant">{n}</p>)}

      {search.isError && <p className="mt-4 font-serif-body italic text-[15px] text-danger">{describeApiError(search.error)}</p>}

      {search.isFetching && !search.data && (
        <div className="mt-5 grid lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] gap-6" aria-busy="true">
          <div className="space-y-2">{[0, 1, 2, 3].map((i) => <div key={i} className="h-20 skeleton-shimmer" style={{ animationDelay: `${i * 120}ms` }} />)}</div>
          <div className="hidden lg:block h-80 skeleton-shimmer" />
        </div>
      )}

      {search.data && results.length === 0 && !search.isFetching && (
        <p className="mt-8 text-center font-serif-body italic text-[16px] text-on-surface-variant">
          No judgments matched. Try fewer words, a party name, or widen the court and years.
        </p>
      )}

      {results.length > 0 && (
        <div className="mt-5 grid lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] gap-6 items-start">
          <div className="lg:sticky lg:top-4">
            <ol className={cn('paper-card divide-y divide-outline-variant overflow-hidden lg:max-h-[calc(100dvh-260px)] lg:overflow-y-auto', search.isFetching && 'opacity-60')}>
              {results.map((r, i) => {
                const active = selected?.id === r.id;
                const hasHindi = r.languages.some((l) => l.code === 'HIN') || r.links.translations?.some((t) => t.code === 'HIN');
                return (
                  <motion.li key={r.id} initial={{ opacity: 0, x: -6 }} animate={{ opacity: 1, x: 0 }} transition={enter(Math.min(i, 10) * 0.03)}>
                    <button
                      onClick={() => choose(r)}
                      onMouseEnter={() => warm(r)}
                      onFocus={() => warm(r)}
                      aria-current={active ? 'true' : undefined}
                      className={cn('relative w-full text-left px-4 py-3.5 transition-colors', active ? 'bg-surface-container-lowest' : 'hover:bg-surface-container-low')}
                    >
                      {active && <motion.span layoutId="case-active" className="absolute left-0 top-0 bottom-0 w-[3px] bg-gold" />}
                      <span className="flex items-start justify-between gap-3">
                        <span className={cn('font-serif-body italic font-bold text-[15.5px] leading-snug', active ? 'text-primary' : 'text-on-surface')}>{formatCaseTitle(r.title)}</span>
                        {matchLabel(r.matchedOn) && <span className="shrink-0 rounded-sm border border-primary/40 px-1.5 py-0.5 font-condensed text-[10px] font-semibold uppercase tracking-[0.08em] text-primary">{matchLabel(r.matchedOn)}</span>}
                      </span>
                      <span className="mt-1 block text-[12px] text-outline">
                        {r.court === 'Supreme Court of India' ? 'Supreme Court' : r.court}
                        {r.decisionDate && <span className="whitespace-nowrap">{r.court ? ' · ' : ''}{r.decisionDate.slice(0, 10)}</span>}
                        {r.neutralCitation && <span className="font-mono whitespace-nowrap"> · {r.neutralCitation}</span>}
                        {r.scrCitation && <span className="font-mono whitespace-nowrap"> · {r.scrCitation}</span>}
                        {!r.neutralCitation && r.otherCitations && <span className="font-mono"> · {r.otherCitations.slice(0, 40)}</span>}
                      </span>
                      {r.caseNumbers.length > 0 && <span className="mt-0.5 block text-[12px] text-on-surface-variant">{r.caseNumbers.slice(0, 2).join('; ')}</span>}
                      {r.snippet && <span className="mt-1 block font-serif-body text-[13.5px] leading-snug text-on-surface-variant line-clamp-2">{r.snippet}</span>}
                      <span className="mt-1.5 flex flex-wrap gap-1.5">
                        <span className="kicker text-[9.5px] text-outline">{[r.source, ...r.alsoIn].map((s) => SOURCE_LABEL[s] ?? s).join(' + ')}</span>
                        {hasHindi && <span className="kicker text-[9.5px] text-gold-ink">· Hindi available</span>}
                        {r.numCitedBy > 0 && <span className="kicker text-[9.5px] text-outline">· cited by {r.numCitedBy.toLocaleString('en-IN')}</span>}
                      </span>
                    </button>
                  </motion.li>
                );
              })}
            </ol>
            {(page > 0 || results.length >= 10) && params && (
              <div className="mt-2 flex items-center justify-between text-[12.5px]">
                <button disabled={page === 0 || search.isFetching} onClick={() => setParams({ ...params, page: page - 1 })} className="inline-flex items-center gap-1 text-primary disabled:text-outline">
                  <ChevronLeft size={14} /> Previous
                </button>
                <span className="text-outline">Page {page + 1}</span>
                <button disabled={search.isFetching} onClick={() => setParams({ ...params, page: page + 1 })} className="inline-flex items-center gap-1 text-primary disabled:text-outline">
                  More from Indian Kanoon <ChevronRight size={14} />
                </button>
              </div>
            )}
          </div>
          <div ref={readerRef} className="min-w-0 scroll-mt-20">
            {selected ? (
              <CaseReader result={selected} query={keywordsForFragments} sessionId={sessionId} onAdded={onAdded} />
            ) : (
              <p className="hidden lg:block py-16 text-center font-serif-body italic text-[15px] text-outline">Choose a judgment to read it.</p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
