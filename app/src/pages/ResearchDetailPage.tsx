import { useEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AnimatePresence, LayoutGroup, motion } from 'framer-motion';
import {
  ArrowLeft, Bookmark, Check, ChevronDown, Columns3, Copy, ExternalLink, FileDown, FileText, GitBranch,
  LayoutGrid, Library, Loader2, MessageSquare, RotateCcw, Scale, ShieldAlert, Sparkles,
} from 'lucide-react';
import { toast } from 'sonner';
import { researchApi } from '@/lib/api/research.api';
import { bookmarksApi } from '@/lib/api/bookmarks.api';
import { chatApi, type SimilarityMatrixResponse, type SimilarityMatrixRow } from '@/lib/api/chat.api';
import { queryKeys } from '@/lib/query/queryClient';
import { describeApiError } from '@/lib/utils/apiError';
import { formatCaseTitle, formatDate, formatRelativeDate } from '@/lib/utils/format';
import { cn } from '@/lib/utils/cn';
import { CourtMemoModal } from '@/components/research/CourtMemoModal';
import { SimilarityHeatmap } from '@/components/research/SimilarityHeatmap';
import { SessionRAGChat } from '@/components/research/SessionRAGChat';
import { CitationNetworkPanel, AdversePrecedentsPanel, ComparePanel } from '@/components/research/InsightsPanels';
import { CaseSearch } from '@/components/cases/CaseSearch';
import { CountUp } from '@/components/motion/CountUp';
import { SlideSwitch } from '@/components/motion/SlideSwitch';
import { EASE, spring } from '@/lib/motion';
import { RESEARCH_STATUS_PROGRESS } from '@/types';
import type { Judgment, ResearchSession, ResearchStatus } from '@/types';

type Tab = 'judgments' | 'heatmap' | 'ragChat' | 'network' | 'adverse' | 'compare' | 'findCases';
const TABS: { id: Tab; label: string; icon: React.ElementType }[] = [
  { id: 'judgments', label: 'Precedents', icon: Scale },
  { id: 'heatmap', label: 'Similarity', icon: LayoutGrid },
  { id: 'ragChat', label: 'Ask the matter', icon: MessageSquare },
  { id: 'network', label: 'Citation network', icon: GitBranch },
  { id: 'adverse', label: 'Adverse', icon: ShieldAlert },
  { id: 'compare', label: 'Compare', icon: Columns3 },
  { id: 'findCases', label: 'Find cases', icon: Library },
];
const TAB_ORDER = TABS.map((t) => t.id);

/** Where a stored precedent came from (shown in the docket and the reader). */
const SOURCE_LABELS: Record<string, string> = {
  case_index: 'VerdictIQ index',
  kanoon: 'Indian Kanoon',
  sc_user: 'Supreme Court Reports · added by you',
  kanoon_user: 'Indian Kanoon · added by you',
};
const sourceLabel = (s?: string) => SOURCE_LABELS[s ?? ''] ?? 'Indian Kanoon';

const STAGES: { key: ResearchStatus; label: string }[] = [
  { key: 'understanding', label: 'Reading the facts' },
  { key: 'extracting', label: 'Finding the issues' },
  { key: 'querying', label: 'Writing the searches' },
  { key: 'searching', label: 'Searching the index' },
  { key: 'retrieving', label: 'Gathering judgments' },
  { key: 'ranking', label: 'Measuring similarity' },
  { key: 'summarizing', label: 'Summarising' },
];

const scoreTone = (s: number) => (s >= 70 ? 'text-primary' : s >= 50 ? 'text-gold-ink' : 'text-outline');
const barTone = (s: number) => (s >= 70 ? 'bg-primary' : s >= 50 ? 'bg-gold' : 'bg-outline-variant');
const year = (d?: string | null) => (d ? d.slice(0, 4) : '');
const SHORT: Record<string, string> = { factual: 'Factual', statutory: 'Statutory', procedural: 'Procedural', relief: 'Relief', ratio: 'Ratio' };

// ── Pieces ───────────────────────────────────────────────────── //
function Skeleton() {
  return (
    <div className="max-w-[1400px] mx-auto px-5 md:px-8 py-8 space-y-5" aria-busy="true">
      <div className="h-3 w-28 skeleton-shimmer" />
      <div className="h-9 w-2/3 skeleton-shimmer" />
      <div className="h-20 w-full skeleton-shimmer" />
      <div className="grid lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] gap-6">
        <div className="space-y-2">{[0, 1, 2, 3, 4].map((i) => <div key={i} className="h-16 skeleton-shimmer" />)}</div>
        <div className="h-96 skeleton-shimmer" />
      </div>
    </div>
  );
}

function PipelineTracker({ status, createdAt }: { status: ResearchStatus; createdAt: string }) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    const t = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(t);
  }, []);
  const idx = Math.max(0, STAGES.findIndex((s) => s.key === status));
  const pct = RESEARCH_STATUS_PROGRESS[status] ?? 5;
  const secs = Math.max(0, Math.round((now - new Date(createdAt).getTime()) / 1000));
  return (
    <motion.section initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="paper-card overflow-hidden">
      <div className="flex items-center justify-between gap-3 border-b border-outline-variant bg-surface-container-low px-5 py-3">
        <div className="flex items-center gap-3">
          <span className="ink-dots"><i /><i /><i /></span>
          <span className="kicker text-[12px] text-primary">Researching your matter</span>
        </div>
        <span className="font-mono text-[11.5px] text-outline">{secs < 600 ? `${secs}s` : 'still working'} · {pct}%</span>
      </div>
      <div className="h-[3px] bg-surface-container">
        <motion.div className="h-full bg-primary" animate={{ width: `${pct}%` }} transition={{ duration: 0.8, ease: [0.16, 1, 0.3, 1] }} />
      </div>
      <ol className="grid grid-cols-2 md:grid-cols-4 xl:grid-cols-7">
        {STAGES.map((s, i) => {
          const done = i < idx;
          const active = i === idx;
          return (
            <li key={s.key} className={cn('flex items-center gap-2.5 px-4 py-3 border-b border-r border-outline-variant text-[13px] transition-colors', active && 'bg-surface-container-lowest')}>
              <span className={cn('flex h-5 w-5 shrink-0 items-center justify-center rounded-full border text-[10px]', done ? 'border-primary bg-primary text-white' : active ? 'border-primary text-primary' : 'border-outline-variant text-outline')}>
                {done ? <Check size={11} strokeWidth={3} /> : active ? <Loader2 size={11} className="animate-spin" /> : i + 1}
              </span>
              <span className={cn(done ? 'text-on-surface' : active ? 'text-on-surface font-semibold' : 'text-outline')}>{s.label}</span>
            </li>
          );
        })}
      </ol>
    </motion.section>
  );
}

// The brief reads as three newspaper columns divided by column rules.
const BRIEF_COL = 'py-3 md:py-1 md:px-6 md:first:pl-0 md:last:pr-0';
const BRIEF_LABEL = 'kicker text-[11px] text-outline mb-2';

/** Open the matter's uploaded PDF: fetch a short-lived link with the session's token, then show it in a new tab. */
async function openUploadedPdf(sessionId: string): Promise<void> {
  const tab = window.open('', '_blank'); // opened inside the click, so pop-up blockers allow it
  try {
    const { url } = await researchApi.documentLink(sessionId);
    if (tab) {
      tab.opener = null;
      tab.location.href = url;
    } else {
      window.location.assign(url);
    }
  } catch (err) {
    tab?.close();
    toast.error(describeApiError(err, 'The original PDF could not be opened.'));
  }
}

function Brief({ session }: { session: ResearchSession }) {
  const [open, setOpen] = useState(false);
  const a = session.aiAnalysis;
  const provisions = [...(a?.relevantSections ?? []), ...(a?.relevantActs ?? [])];
  return (
    <section className="grid md:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)_minmax(0,1fr)] border-t border-rule pt-4 divide-y divide-outline-variant md:divide-y-0 md:divide-x">
      <div className={BRIEF_COL}>
        <p className={BRIEF_LABEL}>Facts</p>
        {session.caseFacts ? (
          <>
            <p className={cn('font-serif-body text-[15.5px] leading-relaxed text-on-surface', !open && 'line-clamp-3')}>{session.caseFacts}</p>
            {session.caseFacts.length > 220 && (
              <button onClick={() => setOpen(!open)} className="mt-1 inline-flex items-center gap-1 text-[12.5px] font-medium text-primary">
                {open ? 'Show less' : 'Read all'} <ChevronDown size={13} className={cn('transition-transform', open && 'rotate-180')} />
              </button>
            )}
          </>
        ) : (
          <p className="font-serif-body italic text-[15px] text-on-surface-variant">From the uploaded petition.</p>
        )}
        {session.uploadedDocument &&
          (session.uploadedDocument.stored === false ? (
            <span className="mt-2 inline-flex items-center gap-1.5 text-[12.5px] text-on-surface-variant" title="Only the extracted text was kept for this upload.">
              <FileText size={13} /> {session.uploadedDocument.fileName}
            </span>
          ) : (
            <button type="button" onClick={() => openUploadedPdf(session.id)} className="mt-2 inline-flex items-center gap-1.5 text-[12.5px] font-medium text-primary hover:underline">
              <FileText size={13} /> {session.uploadedDocument.fileName}
            </button>
          ))}
      </div>
      <div className={BRIEF_COL}>
        <p className={BRIEF_LABEL}>Issues</p>
        {a?.legalIssues?.length ? (
          <ol className="space-y-1">
            {a.legalIssues.slice(0, open ? 8 : 3).map((iss, i) => (
              <li key={i} className="flex gap-2 text-[13.5px] leading-snug">
                <span className="font-headline font-black text-gold-ink">{i + 1}</span>
                <span>{iss}</span>
              </li>
            ))}
          </ol>
        ) : (
          <p className="text-[13.5px] text-outline">{session.status === 'complete' || session.status === 'error' ? 'None extracted.' : 'Being read…'}</p>
        )}
      </div>
      <div className={BRIEF_COL}>
        <p className={BRIEF_LABEL}>Law in play</p>
        <div className="flex flex-wrap gap-1.5">
          {provisions.length ? provisions.slice(0, 8).map((p) => (
            <Link key={p} to={`/statutes?q=${encodeURIComponent(p)}`} className="rounded-sm border border-outline-variant bg-surface-container-lowest px-2 py-0.5 text-[12px] text-on-surface-variant hover:border-primary hover:text-primary transition-colors">{p}</Link>
          )) : <span className="text-[13.5px] text-outline">—</span>}
        </div>
        {a?.caseType && <p className="mt-2 text-[12.5px] text-on-surface-variant">Type: <span className="font-semibold text-on-surface">{a.caseType}</span></p>}
      </div>
    </section>
  );
}

function DocketRow({ j, rank, active, onSelect }: { j: Judgment; rank: number; active: boolean; onSelect: () => void }) {
  return (
    <motion.button
      layout="position"
      initial={{ opacity: 0, x: -10, filter: 'blur(3px)' }}
      animate={{ opacity: 1, x: 0, filter: 'blur(0px)', transitionEnd: { filter: 'none' } }}
      transition={{ x: spring.smooth, opacity: { duration: 0.4, ease: EASE.out }, filter: { duration: 0.4 }, delay: Math.min(rank, 8) * 0.045 }}
      onClick={onSelect}
      aria-current={active ? 'true' : undefined}
      className={cn('group relative w-full text-left flex gap-3 px-4 py-3.5 border-b border-outline-variant transition-colors', active ? 'bg-surface-container-lowest' : 'hover:bg-surface-container-low')}
    >
      {active && <motion.span layoutId="docket-active" className="absolute left-0 top-0 bottom-0 w-[3px] bg-gold" transition={spring.snappy} />}
      <span className={cn('font-headline font-black text-[22px] leading-none w-7 pt-0.5 transition-colors', active ? 'text-gold-ink' : 'text-outline-variant group-hover:text-gold-ink')}>{String(rank).padStart(2, '0')}</span>
      <span className="min-w-0 flex-1">
        <span className={cn('block font-serif-body italic font-bold text-[15.5px] leading-snug line-clamp-2', active ? 'text-primary' : 'text-on-surface')}>{formatCaseTitle(j.title)}</span>
        <span className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[11.5px] text-outline">
          <span>{j.court === 'Supreme Court of India' ? 'Supreme Court' : j.court}</span>
          {year(j.decisionDate) && <span>· {year(j.decisionDate)}</span>}
          {j.citation && <span className="font-mono">· {j.citation}</span>}
          {j.bookmarked && <Bookmark size={11} className="fill-primary text-primary" />}
        </span>
      </span>
      <span className="shrink-0 w-12 text-right">
        <CountUp value={Math.round(j.similarityScore)} className={cn('block font-headline font-black text-[20px] leading-none', scoreTone(j.similarityScore))} />
        <span className="mt-1.5 block h-[3px] bg-surface-container-high overflow-hidden">
          <motion.span
            className={cn('block h-full origin-left', barTone(j.similarityScore))}
            style={{ width: `${Math.max(4, Math.min(100, j.similarityScore))}%` }}
            initial={{ scaleX: 0 }}
            animate={{ scaleX: 1 }}
            transition={{ ...spring.gentle, delay: 0.15 + Math.min(rank, 8) * 0.045 }}
          />
        </span>
      </span>
    </motion.button>
  );
}

function Dimensions({ row, matrix }: { row?: SimilarityMatrixRow; matrix?: SimilarityMatrixResponse }) {
  if (!row || !matrix) {
    return <div className="grid grid-cols-5 gap-2">{[0, 1, 2, 3, 4].map((i) => <div key={i} className="h-10 skeleton-shimmer" />)}</div>;
  }
  return (
    <div>
      <div className="grid grid-cols-5 gap-3">
        {matrix.dimensions.map((d, i) => {
          const v = row.scores[d.key as keyof SimilarityMatrixRow['scores']];
          return (
            <div key={d.key} title={`${d.label} · weight ${d.weight}%`}>
              <p className="kicker text-[11.5px] text-outline truncate">{SHORT[d.key] ?? d.label}</p>
              <p className={cn('font-headline font-black text-[18px] leading-none mt-1', v === null ? 'text-outline-variant' : 'text-on-surface')}>{v === null ? 'n/a' : <CountUp value={Math.round(v)} duration={0.8} />}</p>
              <div className="mt-1.5 h-[3px] bg-surface-container-high overflow-hidden">
                {v !== null && <motion.div className={cn('h-full origin-left', barTone(v))} style={{ width: `${v}%` }} initial={{ scaleX: 0 }} animate={{ scaleX: 1 }} transition={{ ...spring.gentle, delay: 0.1 + i * 0.06 }} />}
              </div>
            </div>
          );
        })}
      </div>
      {row.evidence?.sharedProvisions?.length ? (
        <p className="mt-3 text-[12px] text-on-surface-variant">Shared provisions: {row.evidence.sharedProvisions.slice(0, 6).join(', ')}</p>
      ) : null}
      {matrix.methodNote && <p className="mt-1 text-[11.5px] text-outline">{matrix.methodNote}</p>}
    </div>
  );
}

function Reader({ j, rank, total, sessionId, matrix }: { j: Judgment; rank: number; total: number; sessionId: string; matrix?: SimilarityMatrixResponse }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [allPassages, setAllPassages] = useState(false);
  const row = matrix?.matrix.find((r) => String(r.judgmentId) === String(j.id)) ?? matrix?.matrix.find((r) => r.title === j.title);
  const bookmark = useMutation({
    mutationFn: () => bookmarksApi.add({ sessionId, judgmentId: j.id }),
    onSuccess: () => {
      toast.success('Bookmarked', { action: { label: 'Open bookmarks', onClick: () => navigate('/bookmarks') } });
      void queryClient.invalidateQueries({ queryKey: queryKeys.bookmarks.all });
      void queryClient.invalidateQueries({ queryKey: queryKeys.research.detail(sessionId) });
      void queryClient.invalidateQueries({ queryKey: queryKeys.dashboard.all });
    },
    onError: (e) => toast.error(describeApiError(e)),
  });
  const passages = j.importantParagraphs ?? [];
  const shown = allPassages ? passages : passages.slice(0, 2);
  const copyCitation = async () => {
    try {
      await navigator.clipboard.writeText([formatCaseTitle(j.title), j.citation].filter(Boolean).join(', '));
      toast.success('Citation copied');
    } catch {
      toast.error('Could not copy');
    }
  };

  return (
    <motion.article
      key={j.id}
      initial={{ opacity: 0, y: 12, scale: 0.995, filter: 'blur(4px)' }}
      animate={{ opacity: 1, y: 0, scale: 1, filter: 'blur(0px)', transitionEnd: { filter: 'none' } }}
      exit={{ opacity: 0, y: -6, filter: 'blur(2px)', transition: { duration: 0.14, ease: EASE.in } }}
      transition={{ y: spring.smooth, scale: spring.smooth, opacity: { duration: 0.3, ease: EASE.out }, filter: { duration: 0.3 } }}
      className="paper-card"
    >
      <header className="px-6 pt-5 pb-4 border-b-2 border-ink">
        <div className="flex items-start justify-between gap-4">
          <h2 className="ink-in font-headline font-extrabold italic text-[26px] leading-tight">{formatCaseTitle(j.title)}</h2>
          <span className="shrink-0 text-right">
            <span className={cn('block font-headline font-black text-[32px] leading-none', scoreTone(j.similarityScore))} title="Composite similarity (0–100)"><CountUp value={Math.round(j.similarityScore)} duration={0.7} /></span>
            <span className="kicker text-[10px] text-outline">of 100</span>
          </span>
        </div>
        {/* Dateline, below the headline */}
        <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 font-serif-body italic text-[14.5px] text-on-surface-variant">
          <span>{j.court}</span>
          {j.decisionDate && <span>· {formatDate(j.decisionDate)}</span>}
          <span className="not-italic kicker text-[10.5px] text-outline">{rank} of {total} · {sourceLabel(j.source)}</span>
          {j.citation && (
            <button onClick={copyCitation} className="not-italic inline-flex items-center gap-1.5 font-mono text-[12px] text-on-surface hover:text-primary" title="Copy citation">
              {j.citation} <Copy size={12} />
            </button>
          )}
        </div>
      </header>

      <div className="px-6 py-5 space-y-6">
        <section>
          <p className="kicker text-[12px] text-primary mb-2.5">Similarity, measured</p>
          <Dimensions row={row} matrix={matrix} />
        </section>

        {j.aiSummary && (
          <section>
            <p className="kicker text-[12px] text-primary mb-1.5">What the Court decided</p>
            <p className="dropcap font-serif-body text-[16.5px] leading-[1.7] text-on-surface">{j.aiSummary}</p>
          </section>
        )}

        {j.whyItMatches && (
          <section className="border-l-[3px] border-gold bg-gold-tint/50 px-4 py-3">
            <p className="kicker text-[12px] text-gold-ink mb-1">Why it matches your matter</p>
            <p className="font-serif-body text-[15.5px] leading-relaxed text-on-surface">{j.whyItMatches}</p>
          </section>
        )}

        {passages.length > 0 && (
          <section>
            <p className="kicker text-[12px] text-primary mb-2">In the Court’s words</p>
            <div className="space-y-3">
              {shown.map((p) => (
                <blockquote key={p.id ?? p.paragraphNumber} className="border-l-2 border-outline-variant pl-4">
                  {p.relevanceNote && <p className="font-serif-body italic text-[13.5px] text-outline mb-1">{p.relevanceNote}</p>}
                  <p className="font-serif-body text-[15px] leading-relaxed text-on-surface/90 whitespace-pre-line">{p.text}</p>
                </blockquote>
              ))}
            </div>
            {passages.length > 2 && (
              <button onClick={() => setAllPassages(!allPassages)} className="mt-2 inline-flex items-center gap-1 text-[13px] font-medium text-primary">
                {allPassages ? 'Fewer passages' : `All ${passages.length} passages`} <ChevronDown size={13} className={cn('transition-transform', allPassages && 'rotate-180')} />
              </button>
            )}
          </section>
        )}

        {j.legalIssues?.length > 0 && (
          <section>
            <p className="kicker text-[12px] text-outline mb-2">Issues it addresses</p>
            <div className="flex flex-wrap gap-1.5">
              {j.legalIssues.map((iss) => <span key={iss} className="rounded-sm bg-surface-container px-2.5 py-1 text-[12.5px] text-on-surface-variant">{iss}</span>)}
            </div>
          </section>
        )}
      </div>

      <footer className="sticky bottom-0 flex flex-wrap items-center gap-2 border-t border-outline-variant bg-surface-container-lowest/95 backdrop-blur px-6 py-3">
        <button
          onClick={() => navigate(`/chat?sessionId=${sessionId}&precedentId=${j.id}`)}
          className="letterpress inline-flex items-center gap-1.5 h-9 px-3.5 rounded-sm bg-primary text-white text-[13px] font-semibold hover:bg-primary-hover"
        >
          <Sparkles size={14} /> Ask JurisConsult about it
        </button>
        <button
          onClick={() => bookmark.mutate()}
          disabled={j.bookmarked || bookmark.isPending}
          className={cn('press inline-flex items-center gap-1.5 h-9 px-3 rounded-md border text-[13px] font-medium transition-colors', j.bookmarked ? 'border-primary/30 text-primary' : 'border-outline-variant text-on-surface hover:border-outline')}
        >
          <Bookmark size={14} className={j.bookmarked ? 'fill-primary' : ''} /> {j.bookmarked ? 'Bookmarked' : 'Bookmark'}
        </button>
        <a href={j.indianKanoonUrl} target="_blank" rel="noreferrer noopener" className="ml-auto inline-flex items-center gap-1.5 text-[13px] font-medium text-primary hover:underline">
          {j.source === 'case_index' ? 'Find the full text' : j.source === 'sc_user' && /.pdf$/i.test(j.indianKanoonUrl || '') ? 'Official PDF' : 'Open the full text'} <ExternalLink size={13} />
        </a>
      </footer>
    </motion.article>
  );
}

// ── Page ─────────────────────────────────────────────────────── //
export function ResearchDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [params, setParams] = useSearchParams();
  const tabParam = params.get('tab') as Tab | null;
  const tab: Tab = tabParam && TABS.some((t) => t.id === tabParam) ? tabParam : 'judgments';
  const [isMemoOpen, setIsMemoOpen] = useState(false);
  const [refiling, setRefiling] = useState(false);
  const readerRef = useRef<HTMLDivElement>(null);

  const setParam = (key: string, value: string | null, replace = false) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value); else next.delete(key);
    setParams(next, { replace });
  };

  const { data: session, isLoading, error } = useQuery({
    queryKey: queryKeys.research.detail(id!),
    queryFn: () => researchApi.getSession(id!),
    enabled: !!id,
    refetchInterval: (q) => {
      const s = q.state.data?.status;
      return s && !['complete', 'error'].includes(s) ? 2500 : false;
    },
  });
  const judgments = useMemo(() => session?.judgments ?? [], [session]);
  const complete = session?.status === 'complete';

  const { data: matrix } = useQuery({
    queryKey: ['similarityMatrix', id],
    queryFn: () => chatApi.getSimilarityMatrix(id!),
    enabled: !!id && complete && judgments.length > 0,
    staleTime: 1000 * 60 * 10,
  });

  // When the pipeline finishes, the dashboard and allowance are stale.
  const wasRunning = useRef(false);
  useEffect(() => {
    if (!session) return;
    if (!complete && session.status !== 'error') wasRunning.current = true;
    else if (wasRunning.current) {
      wasRunning.current = false;
      void queryClient.invalidateQueries({ queryKey: queryKeys.dashboard.all });
      if (complete) toast.success(`${judgments.length} precedent${judgments.length === 1 ? '' : 's'} found`);
    }
  }, [session, complete, judgments.length, queryClient]);

  const selectedId = params.get('p');
  const selectedIdx = Math.max(0, judgments.findIndex((j) => String(j.id) === selectedId));
  const selected = judgments[selectedIdx];
  const select = (idx: number) => {
    const j = judgments[idx];
    if (!j) return;
    setParam('p', String(j.id), true);
    if (window.innerWidth < 1024) requestAnimationFrame(() => readerRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }));
  };

  // ↑/↓ or j/k move through the docket.
  useEffect(() => {
    if (tab !== 'judgments' || judgments.length < 2) return;
    const onKey = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement | null)?.closest('input, textarea, select, [contenteditable="true"]') || e.metaKey || e.ctrlKey || e.altKey) return;
      if (e.key === 'ArrowDown' || e.key === 'j') { e.preventDefault(); select(Math.min(judgments.length - 1, selectedIdx + 1)); }
      if (e.key === 'ArrowUp' || e.key === 'k') { e.preventDefault(); select(Math.max(0, selectedIdx - 1)); }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  });

  const refile = async () => {
    if (!session?.caseFacts) return;
    setRefiling(true);
    try {
      const { sessionId } = await researchApi.createFromText({ caseFacts: session.caseFacts });
      void queryClient.invalidateQueries({ queryKey: queryKeys.profile.credits });
      navigate(`/research/${sessionId}`);
    } catch (e) {
      toast.error(describeApiError(e));
    } finally {
      setRefiling(false);
    }
  };

  if (isLoading) return <Skeleton />;
  if (error || !session) {
    return (
      <div className="max-w-xl mx-auto px-6 py-20 text-center">
        <h1 className="ink-in font-headline font-black text-[32px]">This matter isn’t on the desk.</h1>
        <p className="font-serif-body italic text-[16px] text-on-surface-variant mt-2">It may have been deleted, or it belongs to another account.</p>
        <Link to="/history" className="press mt-6 inline-flex items-center gap-2 h-10 px-4 rounded-md bg-primary text-white text-[13px] font-semibold"><ArrowLeft size={14} /> All matters</Link>
      </div>
    );
  }

  const running = !complete && session.status !== 'error';

  return (
    <div className="max-w-[1400px] mx-auto px-5 md:px-8 py-6 md:py-8 pb-28 md:pb-12">
      {/* Header */}
      <motion.header initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="flex flex-wrap items-end justify-between gap-4 pb-4">
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2 text-[12.5px] text-on-surface-variant">
            <Link to="/history" className="inline-flex items-center gap-1.5 hover:text-primary"><ArrowLeft size={13} /> All matters</Link>
            <span className="text-outline">· {formatRelativeDate(session.createdAt)}</span>
          </div>
          <h1 className="ink-in font-headline font-black text-[26px] md:text-[34px] leading-[1.08] mt-2 line-clamp-2">{session.title}</h1>
        </div>
        {complete && (
          <div className="flex flex-wrap items-center gap-2">
            <button onClick={() => navigate(`/chat?sessionId=${session.id}`)} className="letterpress inline-flex items-center gap-1.5 h-10 px-3.5 rounded-sm border border-rule/70 bg-surface-container-lowest text-[13px] font-semibold">
              <Sparkles size={14} className="text-primary" /> Ask about this matter
            </button>
            <button onClick={() => navigate(`/drafts?sessionId=${session.id}`)} className="letterpress inline-flex items-center gap-1.5 h-10 px-3.5 rounded-sm border border-rule/70 bg-surface-container-lowest text-[13px] font-semibold">
              <FileDown size={14} className="text-gold-ink" /> Draft
            </button>
            <button onClick={() => setIsMemoOpen(true)} className="letterpress inline-flex items-center gap-1.5 h-10 px-4 rounded-sm bg-primary text-white text-[13px] font-semibold hover:bg-primary-hover">
              <FileText size={14} /> Written submissions
            </button>
          </div>
        )}
      </motion.header>

      <Brief session={session} />

      <div className="mt-6">
        {running && <PipelineTracker status={session.status} createdAt={session.createdAt} />}

        {session.status === 'error' && (
          <motion.section initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="rounded-md border border-danger/25 bg-danger-bg px-5 py-4 flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="kicker text-[12px] text-danger">This run stopped</p>
              <p className="mt-1 text-[14.5px] text-on-surface">{session.errorMessage ?? 'The research could not be completed.'}</p>
            </div>
            {session.caseFacts && (
              <button onClick={() => void refile()} disabled={refiling} className="press inline-flex items-center gap-1.5 h-10 px-4 rounded-md bg-primary text-white text-[13px] font-semibold hover:bg-primary-hover disabled:opacity-60">
                {refiling ? <Loader2 size={14} className="animate-spin" /> : <RotateCcw size={14} />} Run it again
              </button>
            )}
          </motion.section>
        )}

        {complete && judgments.length === 0 && (
          <section className="py-14 text-center">
            <Scale size={26} className="mx-auto text-outline-variant" />
            <h2 className="font-headline font-extrabold text-[22px] mt-3">No precedents matched this matter.</h2>
            <p className="font-serif-body italic text-[16px] text-on-surface-variant mt-1 max-w-md mx-auto">{session.errorMessage ?? 'Try adding the sections involved, the stage of the case and the relief you need.'}</p>
            <div className="mt-5 flex flex-wrap justify-center gap-2">
              <Link to="/research/new" className="letterpress inline-flex items-center gap-2 h-10 px-4 rounded-sm bg-primary text-white text-[13px] font-semibold">File it again</Link>
              <Link to={`/cases?q=${encodeURIComponent((session.aiAnalysis?.keywords ?? []).slice(0, 3).join(' ') || '')}`} className="letterpress inline-flex items-center gap-2 h-10 px-4 rounded-sm border border-rule/70 bg-surface-container-lowest text-[13px] font-semibold">
                <Library size={14} className="text-primary" /> Search case law yourself
              </Link>
            </div>
          </section>
        )}

        {complete && judgments.length > 0 && (
          <>
            {/* Sections */}
            <nav className="flex items-end gap-0.5 overflow-x-auto border-b border-rule/60 mb-5 [scrollbar-width:none]" aria-label="Matter sections">
              <LayoutGroup>
                {TABS.map((t) => {
                  const Icon = t.icon;
                  const active = tab === t.id;
                  return (
                    <button
                      key={t.id}
                      onClick={() => setParam('tab', t.id === 'judgments' ? null : t.id)}
                      className={cn('relative shrink-0 inline-flex items-center gap-2 px-3.5 py-2.5 text-[13.5px] transition-colors', active ? 'text-on-surface font-semibold' : 'text-on-surface-variant hover:text-on-surface')}
                    >
                      <Icon size={14} className={active ? 'text-primary' : ''} />
                      {t.label}{t.id === 'judgments' && <span className="text-outline">({judgments.length})</span>}
                      {active && <motion.span layoutId="matter-tab" className="absolute inset-x-2 -bottom-px h-[2px] bg-gold" transition={spring.snappy} />}
                    </button>
                  );
                })}
              </LayoutGroup>
            </nav>

            <SlideSwitch activeKey={tab} order={TAB_ORDER}>
            {tab === 'judgments' && selected && (
              <div className="grid lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] gap-6 items-start">
                <div className="lg:sticky lg:top-4">
                  <div className="flex items-center justify-between px-1 pb-2">
                    <p className="kicker text-[12px] text-outline">Ranked by relevance and measured similarity</p>
                    <p className="kicker text-[11.5px] text-outline hidden lg:block">↑ ↓ to move</p>
                  </div>
                  <div className="paper-card overflow-hidden lg:max-h-[calc(100dvh-252px)] lg:overflow-y-auto">
                    {judgments.map((j, i) => (
                      <DocketRow key={j.id} j={j} rank={i + 1} active={i === selectedIdx} onSelect={() => select(i)} />
                    ))}
                  </div>
                </div>
                <div ref={readerRef} className="min-w-0 scroll-mt-20">
                  <AnimatePresence mode="wait" initial={false}>
                    <Reader key={selected.id} j={selected} rank={selectedIdx + 1} total={judgments.length} sessionId={session.id} matrix={matrix} />
                  </AnimatePresence>
                </div>
              </div>
            )}

            {tab === 'heatmap' && <SimilarityHeatmap sessionId={session.id} />}
            {tab === 'ragChat' && <SessionRAGChat session={session} />}
            {tab === 'network' && <CitationNetworkPanel sessionId={session.id} judgments={judgments} />}
            {tab === 'adverse' && <AdversePrecedentsPanel sessionId={session.id} />}
            {tab === 'compare' && <ComparePanel sessionId={session.id} judgments={judgments} />}
            {tab === 'findCases' && (
              <CaseSearch
                sessionId={session.id}
                suggestions={[...(session.aiAnalysis?.relevantSections ?? []), ...(session.aiAnalysis?.keywords ?? [])].slice(0, 6)}
                onAdded={() => {
                  void queryClient.invalidateQueries({ queryKey: queryKeys.research.detail(session.id) });
                  void queryClient.invalidateQueries({ queryKey: ['similarityMatrix', session.id] });
                  void queryClient.invalidateQueries({ queryKey: queryKeys.dashboard.all });
                }}
              />
            )}
            </SlideSwitch>
          </>
        )}

        {running && (
          <div className="mt-6 grid lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] gap-6" aria-hidden="true">
            <div className="space-y-2">{[0, 1, 2, 3, 4].map((i) => <div key={i} className="h-16 skeleton-shimmer" style={{ animationDelay: `${i * 120}ms` }} />)}</div>
            <div className="h-80 skeleton-shimmer" />
          </div>
        )}
      </div>

      <CourtMemoModal sessionId={session.id} sessionTitle={session.title} isOpen={isMemoOpen} onClose={() => setIsMemoOpen(false)} />
    </div>
  );
}
