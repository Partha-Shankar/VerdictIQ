import { useRef, useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { BadgeCheck, FileUp, Loader2, ShieldCheck, XCircle, AlertTriangle, ExternalLink } from 'lucide-react';
import { toolsApi, type VerifyResponse } from '@/lib/api/tools.api';
import { describeApiError } from '@/lib/utils/apiError';
import { cn } from '@/lib/utils/cn';

const SAMPLE = `The applicant relies on Arnesh Kumar v. State of Bihar (2014) 8 SCC 273 and Sushila Aggarwal v. State (NCT of Delhi) (2020) 5 SCC 1.
Reliance is also placed on Sharma v. Union of India (2023) 9 SCC 999.
The application is filed under Section 438 CrPC read with Section 498A IPC and Section 999 IPC.`;

function Stat({ label, value, tone }: { label: string; value: number; tone: 'ok' | 'bad' | 'neutral' }) {
  return (
    <div className={cn('rounded-xl border px-4 py-3', tone === 'bad' && value > 0 ? 'border-red-500/30 bg-red-500/5' : 'border-outline-variant')}>
      <p className="text-2xl font-bold text-on-surface">{value}</p>
      <p className="text-[11px] text-on-surface-variant">{label}</p>
    </div>
  );
}

export function VerifyPage() {
  const [text, setText] = useState('');
  const fileRef = useRef<HTMLInputElement>(null);
  const textMut = useMutation({ mutationFn: (t: string) => toolsApi.verifyText(t) });
  const pdfMut = useMutation({ mutationFn: (f: File) => toolsApi.verifyPdf(f) });
  const result: VerifyResponse | undefined = pdfMut.data ?? textMut.data;
  const pending = textMut.isPending || pdfMut.isPending;
  const error = textMut.error ?? pdfMut.error;

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      <div>
        <h1 className="text-xl font-bold text-on-surface flex items-center gap-2"><ShieldCheck size={20} className="text-primary" /> Citation Verifier</h1>
        <p className="text-sm text-on-surface-variant mt-1">
          Check a petition, draft or AI-generated text before filing: every case is looked up in VerdictIQ&apos;s Supreme Court index and
          Indian Kanoon, quotations are compared with the judgment text we hold, and section numbers are checked against the statute database.
        </p>
      </div>

      <div className="card-surface rounded-2xl p-5 space-y-3">
        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          rows={9}
          placeholder="Paste text containing case citations and statutory references…"
          className="w-full rounded-xl border border-outline-variant bg-surface p-3 text-sm text-on-surface focus:outline-none focus:ring-2 focus:ring-primary/40"
        />
        <div className="flex flex-wrap items-center gap-2">
          <button
            disabled={text.trim().length < 20 || pending}
            onClick={() => { pdfMut.reset(); textMut.mutate(text); }}
            className="px-4 py-2 rounded-lg bg-primary text-white text-sm font-semibold disabled:opacity-50"
          >
            Verify text
          </button>
          <button onClick={() => fileRef.current?.click()} disabled={pending} className="px-4 py-2 rounded-lg border border-outline-variant text-sm font-semibold flex items-center gap-1.5">
            <FileUp size={14} /> Upload PDF
          </button>
          <input
            ref={fileRef}
            type="file"
            accept="application/pdf"
            className="hidden"
            onChange={(e) => { const f = e.target.files?.[0]; if (f) { textMut.reset(); pdfMut.mutate(f); } e.target.value = ''; }}
          />
          <button onClick={() => setText(SAMPLE)} className="text-xs text-primary underline ml-auto">Try a sample</button>
        </div>
        {pending && <p className="text-xs text-on-surface-variant flex items-center gap-1.5"><Loader2 size={13} className="animate-spin" /> Checking each citation…</p>}
        {error && <p className="text-xs text-red-600">{describeApiError(error)}</p>}
      </div>

      {result && (
        <div className="space-y-5">
          {result.fileName && <p className="text-xs text-on-surface-variant">File: {result.fileName}</p>}
          <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
            <Stat label="cases checked" value={result.summary.casesChecked} tone="neutral" />
            <Stat label="cases verified" value={result.summary.casesVerified} tone="ok" />
            <Stat label="cases NOT found" value={result.summary.casesNotFound} tone="bad" />
            <Stat label="quotes not matched" value={result.summary.quotesNotFound} tone="bad" />
            <Stat label="sections NOT found" value={result.summary.statutesNotFound} tone="bad" />
          </div>

          <div className="card-surface rounded-2xl p-5 space-y-3">
            <h2 className="text-sm font-bold text-on-surface">Case authorities</h2>
            {result.cases.length === 0 && <p className="text-xs text-on-surface-variant">No case names were detected.</p>}
            {result.cases.map((c) => (
              <div key={c.name} className={cn('rounded-xl border p-3.5 space-y-1.5', c.status === 'verified' ? 'border-emerald-500/30' : 'border-red-500/30 bg-red-500/5')}>
                <div className="flex items-start gap-2">
                  {c.status === 'verified' ? <BadgeCheck size={16} className="text-emerald-600 mt-0.5" /> : <XCircle size={16} className="text-red-600 mt-0.5" />}
                  <div className="flex-1">
                    <p className="text-sm font-semibold text-on-surface">{c.name}{c.citation_in_text && <span className="font-mono text-xs text-on-surface-variant"> · {c.citation_in_text}</span>}</p>
                    {c.status === 'verified' ? (
                      <p className="text-xs text-on-surface-variant">
                        Matched: {c.matched_title} — {c.court}{c.date ? `, ${c.date}` : ''}{c.reporter_citation ? ` · ${c.reporter_citation}` : ''} ({c.source})
                        {c.url && <a href={c.url} target="_blank" rel="noreferrer noopener" className="ml-1 inline-flex items-center gap-0.5 text-primary"><ExternalLink size={10} />open</a>}
                      </p>
                    ) : null}
                    {c.note && <p className={cn('text-xs', c.status === 'verified' ? 'text-amber-700 dark:text-amber-400' : 'text-red-700 dark:text-red-400')}>{c.note}</p>}
                    {c.quotes.map((q) => (
                      <p key={q.quote} className="text-[11px] mt-1">
                        <span className={q.status === 'found' ? 'text-emerald-700 dark:text-emerald-400' : 'text-amber-700 dark:text-amber-400'}>
                          {q.status === 'found' ? '✓ Quote found in judgment text' : '⚠ Quote not found in available text'}
                        </span>
                        <span className="text-on-surface-variant italic"> — “{q.quote.slice(0, 160)}{q.quote.length > 160 ? '…' : ''}”</span>
                        {q.note && <span className="block text-on-surface-variant">{q.note}</span>}
                      </p>
                    ))}
                  </div>
                </div>
              </div>
            ))}
          </div>

          <div className="card-surface rounded-2xl p-5 space-y-2">
            <h2 className="text-sm font-bold text-on-surface">Statutory references</h2>
            {result.statutes.length === 0 && <p className="text-xs text-on-surface-variant">No section/article references detected.</p>}
            {result.statutes.map((s) => (
              <div key={s.reference} className="flex items-start gap-2 text-xs">
                {s.status === 'valid' ? <BadgeCheck size={14} className="text-emerald-600" /> : <XCircle size={14} className="text-red-600" />}
                <span className="font-mono">{s.reference}</span>
                <span className="text-on-surface-variant">{s.status === 'valid' ? s.heading : s.note}</span>
              </div>
            ))}
          </div>

          <div className="flex items-start gap-2 rounded-xl border border-outline-variant p-3 text-[11px] text-on-surface-variant">
            <AlertTriangle size={13} className="mt-0.5 shrink-0" />
            <div>{result.limitations.map((l) => <p key={l}>{l}</p>)}</div>
          </div>
        </div>
      )}
    </div>
  );
}

export default VerifyPage;
