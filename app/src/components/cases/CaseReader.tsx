import { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useMutation, useQuery } from '@tanstack/react-query';
import { AnimatePresence, motion } from 'framer-motion';
import { ArrowLeft, BookOpen, Check, Copy, ExternalLink, FileText, Languages, Loader2, Plus, Quote, Search, Sparkles } from 'lucide-react';
import { toast } from 'sonner';
import { casesApi, type CaseRefItem, type CaseResult, type CaseText } from '@/lib/api/cases.api';
import { describeApiError } from '@/lib/utils/apiError';
import { formatCaseTitle, formatDate } from '@/lib/utils/format';
import { cn } from '@/lib/utils/cn';

type Opened = { kind: 'result'; result: CaseResult } | { kind: 'kanoon'; tid: string; title: string };

export const SOURCE_LABEL: Record<string, string> = {
  sc_catalogue: 'Supreme Court Reports',
  kanoon: 'Indian Kanoon',
  case_index: 'VerdictIQ index',
};

const MATCH_LABEL: Record<string, string> = {
  citation: 'Exact citation',
  case_number: 'Case number',
  cnr: 'CNR',
  party: 'Party name',
  judge: 'Judge',
  keywords: '',
};

export function matchLabel(m: string): string {
  return MATCH_LABEL[m] ?? '';
}

function citationLine(r: { neutralCitation?: string; scrCitation?: string; otherCitations?: string; citation?: string }): string {
  return [r.neutralCitation, r.scrCitation, r.otherCitations || r.citation].filter(Boolean).join(' · ');
}

/** Official citations first; the long tail of parallel reporters folds away. */
function Citations({ line }: { line: string }) {
  const [all, setAll] = useState(false);
  const parts = useMemo(() => {
    const seen = new Set<string>();
    return line
      .split(/\s*[·,]\s*/)
      .map((x) => x.trim())
      .filter((x) => x && !seen.has(x.toLowerCase()) && seen.add(x.toLowerCase()));
  }, [line]);
  const shown = all ? parts : parts.slice(0, 4);
  return (
    <p className="mt-1 font-mono text-[12px] leading-relaxed text-on-surface">
      {shown.map((c, i) => (
        <span key={c} className="whitespace-nowrap">
          {c}
          {i < shown.length - 1 && <span className="text-outline"> · </span>}
        </span>
      ))}
      {parts.length > 4 && (
        <button onClick={() => setAll(!all)} className="ml-2 font-sans text-[12px] font-medium text-primary hover:underline">
          {all ? 'fewer' : `+${parts.length - 4} parallel citations`}
        </button>
      )}
    </p>
  );
}

function highlight(text: string, needle: string) {
  if (!needle.trim()) return text;
  const safe = needle.trim().replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const parts = text.split(new RegExp(`(${safe})`, 'ig'));
  return parts.map((p, i) => (i % 2 ? <mark key={i} className="bg-gold/35 text-on-surface px-0.5">{p}</mark> : p));
}

interface CaseReaderProps {
  result: CaseResult;
  query?: string;
  sessionId?: string;
  onAdded?: (judgmentId: string) => void;
}

/** Reads one judgment: official citations and copies, headnote, full text, what it cites and who cites it. */
export function CaseReader({ result, query, sessionId, onAdded }: CaseReaderProps) {
  const navigate = useNavigate();
  const [stack, setStack] = useState<Opened[]>([{ kind: 'result', result }]);
  const [find, setFind] = useState('');
  const [listTab, setListTab] = useState<'citedBy' | 'cites'>('citedBy');
  const [loadSc, setLoadSc] = useState(false);
  const [added, setAdded] = useState<string | null>(null);

  useEffect(() => {
    setStack([{ kind: 'result', result }]);
    setLoadSc(false);
    setAdded(null);
    setFind('');
  }, [result.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const cur = stack[stack.length - 1];
  const r = cur.kind === 'result' ? cur.result : null;
  const tid = cur.kind === 'kanoon' ? cur.tid : r?.kanoonId || '';
  const catKey = r?.catalogueKey && (r.source === 'sc_catalogue' || r.source === 'case_index') ? r.catalogueKey : '';

  const sc = useQuery({ queryKey: ['cases', 'sc', catKey], queryFn: () => casesApi.scCase(catKey), enabled: !!catKey, staleTime: Infinity, retry: false });
  const kanoon = useQuery({ queryKey: ['cases', 'kanoon', tid], queryFn: () => casesApi.kanoonCase(tid), enabled: !!tid, staleTime: Infinity, retry: 1 });
  const scText = useQuery({
    queryKey: ['cases', 'sc-text', catKey],
    queryFn: () => casesApi.scText(catKey),
    enabled: !!catKey && !tid && loadSc,
    staleTime: Infinity,
    retry: false,
  });
  const fragQ = (query || '').trim();
  const fragments = useQuery({
    queryKey: ['cases', 'frag', tid, fragQ],
    queryFn: () => casesApi.fragments(tid, fragQ),
    enabled: !!tid && fragQ.length > 2,
    staleTime: Infinity,
    retry: false,
  });

  const text: CaseText | undefined = kanoon.data ?? (scText.data?.found ? scText.data : undefined);
  const meta: CaseResult | undefined = sc.data ?? r ?? kanoon.data?.catalogue;
  const title = formatCaseTitle(meta?.title || text?.title || (cur.kind === 'kanoon' ? cur.title : ''));
  const court = meta?.court || text?.court || '';
  const date = meta?.decisionDate || text?.decisionDate || '';
  const cites = citationLine({ ...(meta || {}), citation: text?.citation });
  const links = { ...(text?.links || {}), ...(meta?.links || {}) };
  const headnote = sc.data?.headnote || (meta?.source === 'sc_catalogue' ? meta?.snippet : '') || '';
  const paragraphs = text?.paragraphs ?? [];
  const findCount = useMemo(
    () => (find.trim() ? paragraphs.filter((p) => p.text.toLowerCase().includes(find.trim().toLowerCase())).length : 0),
    [find, paragraphs],
  );

  const addRef: { source: 'sc' | 'kanoon'; ref: string } | null = catKey
    ? { source: 'sc', ref: catKey }
    : tid
      ? { source: 'kanoon', ref: tid }
      : null;
  const add = useMutation({
    mutationFn: () => casesApi.addToMatter({ sessionId: sessionId!, source: addRef!.source, ref: addRef!.ref }),
    onSuccess: (d) => {
      setAdded(d.judgmentId);
      if (d.alreadyInMatter) toast.message('Already in this matter');
      else toast.success('Added to the matter', { description: d.similarityScore !== undefined ? `Measured similarity ${d.similarityScore}/100` : undefined });
      onAdded?.(d.judgmentId);
    },
    onError: (e) => toast.error(describeApiError(e)),
  });

  const open = (ref: CaseRefItem) => {
    setStack((s) => [...s, { kind: 'kanoon', tid: ref.kanoonId, title: ref.title }]);
    setFind('');
  };
  const copy = async () => {
    try {
      await navigator.clipboard.writeText([title, cites].filter(Boolean).join(', '));
      toast.success('Citation copied');
    } catch {
      toast.error('Could not copy');
    }
  };
  const ask = () => {
    const q = `What did the ${court || 'Court'} hold in ${title}, and how does it apply here?`;
    navigate(`/chat?q=${encodeURIComponent(q)}${sessionId ? `&sessionId=${sessionId}` : ''}`);
  };

  const caseList = (listTab === 'citedBy' ? text?.citedBy : text?.cites?.filter((c) => c.kind !== 'statute')) ?? [];
  const statutes = text?.cites?.filter((c) => c.kind === 'statute') ?? [];

  return (
    <motion.article
      key={cur.kind === 'kanoon' ? `k${cur.tid}` : cur.result.id}
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25, ease: [0.16, 1, 0.3, 1] }}
      className="paper-card overflow-hidden"
    >
      <header className="px-5 md:px-6 pt-5 pb-4 border-b-2 border-ink">
        {stack.length > 1 && (
          <button onClick={() => setStack((s) => s.slice(0, -1))} className="mb-2 inline-flex items-center gap-1.5 text-[12.5px] font-medium text-primary hover:underline">
            <ArrowLeft size={13} /> Back
          </button>
        )}
        <h2 className="ink-in font-headline font-extrabold italic text-[22px] md:text-[25px] leading-tight">{title || 'Judgment'}</h2>
        <p className="mt-1.5 font-serif-body italic text-[14.5px] text-on-surface-variant">
          {[court, date && formatDate(date)].filter(Boolean).join(' · ')}
        </p>
        {cites && <Citations key={cites} line={cites} />}
        {(meta?.caseNumbers?.length || meta?.judges?.length) ? (
          <div className="mt-2 grid gap-0.5 text-[12.5px] text-on-surface-variant">
            {meta?.caseNumbers?.length ? <p><span className="kicker text-[10.5px] text-outline mr-2">Case no.</span>{meta.caseNumbers.join('; ')}</p> : null}
            {meta?.judges?.length ? (
              <p>
                <span className="kicker text-[10.5px] text-outline mr-2">Coram</span>
                {meta.judges.map((j) => (j === meta.author ? `${j}*` : j)).join(', ')}
                {meta.bench ? <span className="text-outline"> · {meta.bench}-judge bench</span> : null}
                {meta.author ? <span className="text-outline"> · * wrote the judgment</span> : null}
              </p>
            ) : null}
            {meta?.disposal && <p><span className="kicker text-[10.5px] text-outline mr-2">Outcome</span>{meta.disposal}</p>}
          </div>
        ) : null}

        <div className="mt-3.5 flex flex-wrap items-center gap-2">
          {sessionId && addRef && (
            <button
              onClick={() => add.mutate()}
              disabled={add.isPending || !!added}
              className="letterpress inline-flex items-center gap-1.5 h-9 px-3.5 rounded-sm bg-primary text-white text-[13px] font-semibold hover:bg-primary-hover disabled:opacity-70 disabled:hover:transform-none disabled:hover:shadow-none"
            >
              {add.isPending ? <Loader2 size={14} className="animate-spin" /> : added ? <Check size={14} /> : <Plus size={14} />}
              {added ? 'In this matter' : add.isPending ? 'Adding…' : 'Add to this matter'}
            </button>
          )}
          <button onClick={ask} className="letterpress inline-flex items-center gap-1.5 h-9 px-3.5 rounded-sm border border-rule/70 bg-surface-container-lowest text-[13px] font-semibold">
            <Sparkles size={14} className="text-primary" /> Ask JurisConsult
          </button>
          <button onClick={copy} className="letterpress inline-flex items-center gap-1.5 h-9 px-3 rounded-sm border border-rule/70 bg-surface-container-lowest text-[13px] font-medium">
            <Copy size={13} /> Copy citation
          </button>
        </div>
      </header>

      <div className="px-5 md:px-6 py-5 space-y-6">
        {/* Official copies */}
        {(links.officialPdf || links.kanoon || links.kanoonSearch) && (
          <section>
            <p className="kicker text-[11px] text-primary mb-2">Official copies & sources</p>
            <div className="flex flex-wrap gap-2">
              {links.officialPdf && (
                <a href={links.officialPdf} target="_blank" rel="noreferrer noopener" className="inline-flex items-center gap-1.5 rounded-sm border border-primary/40 bg-primary/[0.05] px-2.5 py-1.5 text-[12.5px] font-semibold text-primary hover:bg-primary/10">
                  <FileText size={13} /> Official PDF (SCR, English)
                </a>
              )}
              {links.translations?.map((t) => (
                <a key={t.code} href={t.url} target="_blank" rel="noreferrer noopener" className="inline-flex items-center gap-1.5 rounded-sm border border-outline-variant px-2.5 py-1.5 text-[12.5px] text-on-surface hover:border-primary hover:text-primary">
                  <Languages size={13} /> {t.label}
                </a>
              ))}
              {links.kanoon && (
                <a href={links.kanoon} target="_blank" rel="noreferrer noopener" className="inline-flex items-center gap-1.5 rounded-sm border border-outline-variant px-2.5 py-1.5 text-[12.5px] text-on-surface hover:border-primary hover:text-primary">
                  Indian Kanoon <ExternalLink size={12} />
                </a>
              )}
              {!links.kanoon && links.kanoonSearch && (
                <a href={links.kanoonSearch} target="_blank" rel="noreferrer noopener" className="inline-flex items-center gap-1.5 rounded-sm border border-outline-variant px-2.5 py-1.5 text-[12.5px] text-on-surface hover:border-primary hover:text-primary">
                  Find on Indian Kanoon <ExternalLink size={12} />
                </a>
              )}
              {links.scrPortal && (
                <a href={links.scrPortal} target="_blank" rel="noreferrer noopener" title={meta?.neutralCitation ? `Search the portal for ${meta.neutralCitation}` : undefined} className="inline-flex items-center gap-1.5 rounded-sm border border-outline-variant px-2.5 py-1.5 text-[12.5px] text-on-surface hover:border-primary hover:text-primary">
                  Supreme Court Reports portal <ExternalLink size={12} />
                </a>
              )}
            </div>
            {links.officialPdf && (
              <p className="mt-1.5 text-[11.5px] text-outline">Official copy from the Supreme Court Reports (eSCR), via AWS Open Data. Translations are for information; the English judgment governs.</p>
            )}
          </section>
        )}

        {headnote && (
          <section className="border-l-[3px] border-gold bg-gold-tint/40 px-4 py-3">
            <p className="kicker text-[11px] text-gold-ink mb-1">Official headnote (SCR)</p>
            <p className="font-serif-body text-[15px] leading-relaxed">{headnote}</p>
          </section>
        )}

        {/* Where the search terms appear */}
        {fragQ.length > 2 && (fragments.data?.length ?? 0) > 0 && (
          <section>
            <p className="kicker text-[11px] text-primary mb-2">Where “{fragQ}” appears</p>
            <div className="space-y-2">
              {fragments.data!.slice(0, 4).map((f, i) => (
                <blockquote key={i} className="border-l-2 border-outline-variant pl-3 font-serif-body text-[14.5px] leading-relaxed text-on-surface/90">
                  <Quote size={11} className="inline mr-1 text-outline" />
                  {f}
                </blockquote>
              ))}
            </div>
          </section>
        )}

        {/* Full text */}
        <section>
          <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
            <p className="kicker text-[11px] text-primary">The judgment</p>
            {paragraphs.length > 0 && (
              <label className="relative flex items-center">
                <Search size={13} className="absolute left-2 text-outline" />
                <input
                  value={find}
                  onChange={(e) => setFind(e.target.value)}
                  placeholder="Find in this judgment"
                  className="h-8 w-52 rounded-sm border border-outline-variant bg-surface-container-lowest pl-7 pr-2 text-[12.5px] outline-none focus:border-primary"
                />
                {find.trim() && <span className="ml-2 text-[11.5px] text-outline">{findCount} para{findCount === 1 ? '' : 's'}</span>}
              </label>
            )}
          </div>
          {kanoon.isLoading || scText.isFetching ? (
            <div className="space-y-2">{[90, 100, 84, 96].map((w, i) => <div key={i} className="h-3.5 skeleton-shimmer" style={{ width: `${w}%` }} />)}</div>
          ) : paragraphs.length > 0 ? (
            <div className="max-h-[560px] overflow-y-auto pr-2 space-y-3 font-serif-body text-[15.5px] leading-[1.7]">
              {paragraphs
                .filter((p) => !find.trim() || p.text.toLowerCase().includes(find.trim().toLowerCase()))
                .map((p) => (
                  <p key={p.n} className={cn(p.n === 1 && !find.trim() && 'dropcap')}>
                    <span className="mr-2 font-mono text-[11px] text-outline select-none">{p.n}</span>
                    {highlight(p.text, find)}
                  </p>
                ))}
            </div>
          ) : catKey && !tid && !loadSc ? (
            <button onClick={() => setLoadSc(true)} className="letterpress inline-flex items-center gap-1.5 h-9 px-3.5 rounded-sm border border-rule/70 bg-surface-container-lowest text-[13px] font-semibold">
              <BookOpen size={14} className="text-primary" /> Read the full text
            </button>
          ) : scText.data && !scText.data.found ? (
            <p className="font-serif-body italic text-[14.5px] text-on-surface-variant">
              The full text could not be located automatically — open the official PDF above.
            </p>
          ) : kanoon.isError || scText.isError ? (
            <p className="font-serif-body italic text-[14.5px] text-on-surface-variant">
              {describeApiError(kanoon.error || scText.error)} The official PDF above is always available.
            </p>
          ) : (
            <p className="font-serif-body italic text-[14.5px] text-on-surface-variant">The full text is not available here — use the links above.</p>
          )}
        </section>

        {/* Citation graph */}
        {text && (text.citedBy?.length || text.cites?.length) ? (
          <section>
            <div className="flex items-end gap-4 border-b border-outline-variant mb-2">
              {(['citedBy', 'cites'] as const).map((t) => (
                <button
                  key={t}
                  onClick={() => setListTab(t)}
                  className={cn('relative pb-1.5 text-[13px] transition-colors', listTab === t ? 'font-semibold text-on-surface' : 'text-on-surface-variant hover:text-on-surface')}
                >
                  {t === 'citedBy' ? `Cited by${text.numCitedBy ? ` (${text.numCitedBy.toLocaleString('en-IN')})` : ''}` : 'Cases it cites'}
                  {listTab === t && <motion.span layoutId="reader-list-tab" className="absolute inset-x-0 -bottom-px h-[2px] bg-gold" />}
                </button>
              ))}
            </div>
            <AnimatePresence mode="wait" initial={false}>
              <motion.ul key={listTab} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="divide-y divide-outline-variant">
                {caseList.length === 0 ? (
                  <li className="py-2 font-serif-body italic text-[14px] text-outline">None listed.</li>
                ) : (
                  caseList.slice(0, 25).map((c) => (
                    <li key={c.kanoonId}>
                      <button onClick={() => open(c)} className="group w-full text-left py-2 font-serif-body italic text-[14.5px] text-on-surface hover:text-primary">
                        {formatCaseTitle(c.title)} <span className="not-italic text-outline group-hover:text-primary">→</span>
                      </button>
                    </li>
                  ))
                )}
              </motion.ul>
            </AnimatePresence>
            {listTab === 'citedBy' && text.numCitedBy > (text.citedBy?.length ?? 0) && (
              <p className="mt-1 text-[11.5px] text-outline">Showing the first {text.citedBy.length} of {text.numCitedBy.toLocaleString('en-IN')} later judgments that cite it.</p>
            )}
            {statutes.length > 0 && (
              <p className="mt-3 text-[12.5px] text-on-surface-variant">
                <span className="kicker text-[10.5px] text-outline mr-2">Statutes cited</span>
                {statutes.map((s) => s.title).join(' · ')}
              </p>
            )}
          </section>
        ) : null}

        {text?.topics?.length ? (
          <p className="text-[12.5px] text-on-surface-variant">
            <span className="kicker text-[10.5px] text-outline mr-2">Topics</span>
            {text.topics.map((t) => t.replace(/-/g, ' ')).join(' · ')}
          </p>
        ) : null}
      </div>
    </motion.article>
  );
}
