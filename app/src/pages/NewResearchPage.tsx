import { useEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { AnimatePresence, motion } from 'framer-motion';
import { ArrowRight, Check, CheckCircle2, CircleAlert, FileUp, Loader2, X } from 'lucide-react';
import { toast } from 'sonner';
import { researchApi } from '@/lib/api/research.api';
import { dashboardApi } from '@/lib/api/dashboard.api';
import { profileApi } from '@/lib/api/profile.api';
import { queryKeys } from '@/lib/query/queryClient';
import { useSessionState } from '@/lib/hooks/useSessionState';
import { describeApiError } from '@/lib/utils/apiError';
import { formatFileSize, formatRelativeDate } from '@/lib/utils/format';
import { prefetchResearch } from '@/router/routeModules';
import { cn } from '@/lib/utils/cn';
import { PageHeader } from '@/components/shared/PageHeader';

const MIN = 50;
const MAX = 10_000;
const MAX_PDF = 20 * 1024 * 1024;

const SAMPLES: [string, string][] = [
  ['Anticipatory bail · 498A', 'My clients are the in-laws named in an FIR under Section 498A IPC after a matrimonial dispute between their son and his wife. They live in another city and have not been arrested. They want anticipatory bail under Section 438 CrPC and ask how long the protection can last.'],
  ['Cheque dishonour · s.138', 'My client lent ₹4,50,000 to a friend, who gave a cheque that was returned unpaid for insufficient funds. A legal notice under Section 138 of the NI Act was served, but no payment was made within 15 days. The drawer now says the cheque was only a security cheque.'],
  ['Quashing · s.482 CrPC', 'A commercial dispute over unpaid invoices between two companies was turned into an FIR for cheating and criminal breach of trust under Sections 420 and 406 IPC. The parties have since settled. The accused director wants the High Court to quash the FIR under Section 482 CrPC.'],
];

/** Light, honest hints about what a good brief contains — they never block filing. */
const CHECKS: { key: string; label: string; test: (t: string) => boolean }[] = [
  { key: 'parties', label: 'Who is involved', test: (t) => /\b(my client|client|accused|petitioner|respondent|complainant|husband|wife|in-laws|company|employer|employee|tenant|landlord|buyer|seller|director|police)\b/i.test(t) },
  { key: 'facts', label: 'What happened', test: (t) => t.trim().length >= 160 },
  { key: 'law', label: 'Sections or articles', test: (t) => /\b(section|sec\.|s\.|u\/s|article|art\.)\s*\d+|\b(ipc|crpc|bns|bnss|bsa|ni act|cpc|evidence act)\b/i.test(t) },
  { key: 'stage', label: 'Stage of the matter', test: (t) => /\b(fir|bail|anticipatory|charge-?sheet|trial|appeal|revision|writ|quash|notice|suit|complaint|arrest|summons|conviction|acquittal)\b/i.test(t) },
  { key: 'relief', label: 'Relief you need', test: (t) => /\b(seek|seeks|want|wants|relief|quash|bail|compensation|refund|injunction|acquittal|stay|discharge|recover|damages)\b|\?/i.test(t) },
];

const STEPS = [
  ['Read', 'The facts are read and the issues, sections, stage and relief extracted.'],
  ['Search', 'VerdictIQ’s Supreme Court index first, Indian Kanoon as a supplement.'],
  ['Measure', 'Each precedent is scored on five stated dimensions.'],
  ['Explain', 'A summary and the reason it matches — from the judgment’s own text.'],
];

export function NewResearchPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [params, setParams] = useSearchParams();
  const [facts, setFacts] = useSessionState<string>('vq.research.facts', params.get('facts') ?? '');
  const [mode, setMode] = useState<'text' | 'pdf'>('text');
  const [file, setFile] = useState<File | null>(null);
  const [dragging, setDragging] = useState(false);
  const [filing, setFiling] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);
  const textRef = useRef<HTMLTextAreaElement>(null);

  // Facts handed over by the portal, the dashboard or the command palette (?facts=…).
  useEffect(() => {
    // Old links kept a running session on this page (?session=…); matters now live at /research/:id.
    const legacy = params.get('session');
    if (legacy) {
      navigate(`/research/${legacy}`, { replace: true });
      return;
    }
    const incoming = params.get('facts');
    if (incoming === null) return;
    setFacts(incoming);
    const next = new URLSearchParams(params);
    next.delete('facts');
    setParams(next, { replace: true });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const ta = textRef.current;
    if (!ta) return;
    ta.style.height = 'auto';
    ta.style.height = `${Math.max(300, ta.scrollHeight)}px`;
  }, [facts, mode]);

  const { data: dash } = useQuery({ queryKey: queryKeys.dashboard.all, queryFn: dashboardApi.get, staleTime: 60_000 });
  const { data: credits } = useQuery({ queryKey: queryKeys.profile.credits, queryFn: profileApi.getCredits, staleTime: 60_000 });
  const left = credits ? Math.max(0, credits.total - credits.used) : null;

  const checks = useMemo(() => CHECKS.map((c) => ({ ...c, ok: c.test(facts) })), [facts]);
  const ready = mode === 'text' ? facts.trim().length >= MIN : !!file;

  const pickFile = (f: File | undefined | null) => {
    if (!f) return;
    if (f.type !== 'application/pdf' && !f.name.toLowerCase().endsWith('.pdf')) {
      toast.error('Please choose a PDF file.');
      return;
    }
    if (f.size > MAX_PDF) {
      toast.error('The PDF is larger than 20 MB.');
      return;
    }
    setFile(f);
  };

  const fileMatter = async () => {
    if (!ready || filing) return;
    setFiling(true);
    try {
      const { sessionId } = mode === 'text' ? await researchApi.createFromText({ caseFacts: facts.trim() }) : await researchApi.createFromUpload(file!);
      void queryClient.invalidateQueries({ queryKey: queryKeys.dashboard.all });
      void queryClient.invalidateQueries({ queryKey: queryKeys.profile.credits });
      setFacts('');
      setFile(null);
      navigate(`/research/${sessionId}`);
    } catch (err) {
      toast.error(describeApiError(err));
      setFiling(false);
    }
  };

  return (
    <div className="max-w-6xl mx-auto px-5 md:px-10 py-8 md:py-10 pb-28 md:pb-12">
      <PageHeader title="New research" />

      <div className="grid lg:grid-cols-[minmax(0,1fr)_300px] gap-8">
        {/* ── Intake ───────────────────────────────────── */}
        <div>
          <div className="flex items-end gap-1 border-b border-rule/60 mb-4">
            {(['text', 'pdf'] as const).map((m) => (
              <button
                key={m}
                onClick={() => setMode(m)}
                className={cn('-mb-px px-3.5 py-2.5 border-b-2 text-[13.5px] font-medium transition-colors', mode === m ? 'border-gold text-on-surface font-semibold' : 'border-transparent text-on-surface-variant hover:text-on-surface')}
              >
                {m === 'text' ? 'Write the facts' : 'Upload a petition (PDF)'}
              </button>
            ))}
          </div>

          <AnimatePresence mode="wait" initial={false}>
            {mode === 'text' ? (
              <motion.div key="text" initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }} transition={{ duration: 0.2 }}>
                <div className="paper-card overflow-hidden shadow-[8px_8px_0_var(--color-surface-container)] focus-within:border-primary transition-colors">
                  <div className="flex items-center justify-between border-b border-outline-variant bg-surface-container-low px-5 py-2.5">
                    <span className="kicker text-[12px] text-primary">The brief</span>
                    <span className="font-mono text-[11px] text-outline">{facts.length.toLocaleString()} / {MAX.toLocaleString()}</span>
                  </div>
                  <textarea
                    ref={textRef}
                    value={facts}
                    onChange={(e) => setFacts(e.target.value.slice(0, MAX))}
                    onKeyDown={(e) => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) void fileMatter(); }}
                    placeholder={'Who is involved, what happened and when, which sections apply, where the matter stands, and what relief you need.\n\nExample: My clients are the in-laws named in an FIR under Section 498A IPC…'}
                    className="block w-full resize-none bg-transparent px-6 py-5 font-serif-body text-[18px] leading-[1.75] outline-none min-h-[300px]"
                    aria-label="Case facts"
                    autoFocus
                  />
                  <div className="flex flex-wrap items-center gap-1.5 border-t border-outline-variant px-5 py-3">
                    <span className="kicker text-[11.5px] text-outline mr-1">Samples</span>
                    {SAMPLES.map(([label, text]) => (
                      <button key={label} onClick={() => setFacts(text)} className="rounded-sm border border-dashed border-outline-variant px-2.5 py-1 text-[12px] text-on-surface-variant hover:border-solid hover:border-primary hover:text-primary transition-colors">
                        {label}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="mt-4 flex flex-wrap gap-2" aria-label="What your brief covers">
                  {checks.map((c) => (
                    <span
                      key={c.key}
                      className={cn(
                        'inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-[12.5px] transition-colors duration-300',
                        c.ok ? 'border-tertiary/40 bg-tertiary/[0.07] text-tertiary' : 'border-outline-variant text-outline',
                      )}
                    >
                      {c.ok ? (
                        <motion.span initial={{ scale: 0, rotate: -30 }} animate={{ scale: 1, rotate: 0 }} transition={{ type: 'spring', stiffness: 600, damping: 22 }}>
                          <Check size={12} strokeWidth={3} />
                        </motion.span>
                      ) : (
                        <span className="block h-1.5 w-1.5 rounded-full bg-outline-variant" />
                      )}
                      {c.label}
                    </span>
                  ))}
                </div>
                <p className="mt-2 text-[12.5px] text-outline font-serif-body italic">Hints for a sharper search — none of them is required. Use anonymised facts.</p>
              </motion.div>
            ) : (
              <motion.div key="pdf" initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }} transition={{ duration: 0.2 }}>
                <div
                  onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
                  onDragLeave={() => setDragging(false)}
                  onDrop={(e) => { e.preventDefault(); setDragging(false); pickFile(e.dataTransfer.files?.[0]); }}
                  onClick={() => fileInput.current?.click()}
                  role="button"
                  tabIndex={0}
                  onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') fileInput.current?.click(); }}
                  className={cn('paper-card flex min-h-[300px] cursor-pointer flex-col items-center justify-center gap-3 border-2 border-dashed px-6 text-center transition-colors', dragging ? 'border-primary bg-primary/[0.04]' : 'border-outline-variant hover:border-outline')}
                >
                  <input ref={fileInput} type="file" accept="application/pdf,.pdf" className="hidden" onChange={(e) => pickFile(e.target.files?.[0])} />
                  {file ? (
                    <>
                      <FileUp size={28} className="text-primary" />
                      <p className="font-serif-body text-[17px] font-semibold">{file.name}</p>
                      <p className="text-[12.5px] text-outline">{formatFileSize(file.size)} · PDF</p>
                      <button onClick={(e) => { e.stopPropagation(); setFile(null); }} className="inline-flex items-center gap-1 text-[12.5px] text-danger hover:underline"><X size={12} /> Remove</button>
                    </>
                  ) : (
                    <>
                      <FileUp size={28} className="text-outline" />
                      <p className="font-headline font-extrabold text-[20px]">Drop the petition here</p>
                      <p className="font-serif-body italic text-[15px] text-on-surface-variant">or click to choose a PDF · up to 20 MB · its text is extracted and researched</p>
                    </>
                  )}
                </div>
              </motion.div>
            )}
          </AnimatePresence>

          <div className="mt-6 flex flex-wrap items-center justify-between gap-4 border-t-[3px] border-double border-rule pt-4">
            <p className="text-[13px] text-on-surface-variant">
              {left !== null ? <>Uses one research session · <strong className="text-on-surface">{left}</strong> left</> : 'Uses one research session'}
              <span className="hidden sm:inline text-outline"> · Ctrl + Enter</span>
            </p>
            <motion.button
              whileTap={{ scale: 0.97 }}
              onClick={() => void fileMatter()}
              disabled={!ready || filing || left === 0}
              className="inline-flex items-center gap-2 h-12 px-6 rounded-md bg-primary text-white text-[14px] font-semibold shadow-[0_10px_22px_-12px_rgba(0,56,168,0.9)] hover:bg-primary-hover disabled:bg-surface-container-high disabled:text-outline disabled:shadow-none transition-colors"
            >
              {filing ? <><Loader2 size={16} className="animate-spin" /> Filing the matter…</> : <>Find precedents <ArrowRight size={16} /></>}
            </motion.button>
          </div>
          {mode === 'text' && facts.length > 0 && facts.trim().length < MIN && (
            <p className="mt-2 text-right text-[12.5px] text-warning">A few more words, please — at least {MIN} characters.</p>
          )}
        </div>

        {/* ── Rail ─────────────────────────────────────── */}
        <aside className="space-y-8">
          <div>
            <p className="kicker text-[12px] text-gold-ink border-b border-rule pb-2">How the desk works</p>
            <ol className="mt-1">
              {STEPS.map(([h, p], i) => (
                <li key={h} className="flex gap-3 border-b border-outline-variant py-3">
                  <span className="font-headline font-black text-[20px] text-gold-ink w-6">{i + 1}</span>
                  <span>
                    <span className="block font-semibold text-[14px]">{h}</span>
                    <span className="block font-serif-body text-[14px] text-on-surface-variant leading-snug">{p}</span>
                  </span>
                </li>
              ))}
            </ol>
            <p className="mt-2 text-[12.5px] text-outline font-serif-body italic">Usually 20–60 seconds. You can leave the page; the matter keeps going.</p>
          </div>

          {dash?.recentSessions && dash.recentSessions.length > 0 && (
            <div>
              <div className="flex items-baseline justify-between border-b border-rule pb-2">
                <p className="kicker text-[12px] text-on-surface">Recent matters</p>
                <Link to="/history" className="text-[12px] font-semibold text-primary hover:underline">All</Link>
              </div>
              <ul>
                {dash.recentSessions.slice(0, 5).map((s) => (
                  <li key={s.id}>
                    <Link to={`/research/${s.id}`} onMouseEnter={() => prefetchResearch(s.id)} className="group block border-b border-outline-variant py-2.5">
                      <span className="block truncate font-serif-body font-semibold text-[14.5px] group-hover:text-primary transition-colors">{s.title || 'Untitled matter'}</span>
                      <span className="flex items-center gap-2 text-[11.5px] text-outline mt-0.5">
                        {s.status === 'complete' ? <CheckCircle2 size={11} className="text-tertiary" /> : s.status === 'error' ? <CircleAlert size={11} className="text-danger" /> : <Loader2 size={11} className="animate-spin text-primary" />}
                        {formatRelativeDate(s.createdAt)}
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </aside>
      </div>
    </div>
  );
}
