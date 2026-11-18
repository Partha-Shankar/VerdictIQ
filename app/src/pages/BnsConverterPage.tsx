import { useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { AlertTriangle, ArrowRightLeft, BadgeCheck, Copy, Loader2, Scale } from 'lucide-react';
import { toast } from 'sonner';
import { toolsApi } from '@/lib/api/tools.api';
import { describeApiError } from '@/lib/utils/apiError';

const STAGES = [
  ['anticipatory_bail', 'Anticipatory bail'], ['bail', 'Regular bail'], ['investigation', 'Investigation'], ['quashing', 'Quashing'],
  ['trial', 'Trial'], ['appeal', 'Appeal'], ['revision', 'Revision'], ['other', 'Other'],
] as const;

export function BnsConverterPage() {
  const [offenceDate, setOffenceDate] = useState('');
  const [firDate, setFirDate] = useState('');
  const [startedOn, setStartedOn] = useState('');
  const [stage, setStage] = useState('anticipatory_bail');
  const [sections, setSections] = useState('Section 498A IPC, Section 438 CrPC');
  const [quickAct, setQuickAct] = useState('ipc');
  const [quickNum, setQuickNum] = useState('302');

  const run = useMutation({
    mutationFn: () => toolsApi.transition({
      offence_date: offenceDate,
      fir_date: firDate || null,
      proceeding_started_on: startedOn || null,
      proceeding_stage: stage,
      sections: sections.split(/[,;\n]/).map((s) => s.trim()).filter(Boolean),
    }),
  });
  const quick = useMutation({ mutationFn: () => toolsApi.mapSection(quickAct, quickNum) });
  const r = run.data;

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      <div>
        <h1 className="text-xl font-bold text-on-surface flex items-center gap-2"><ArrowRightLeft size={20} className="text-primary" /> BNS / BNSS / BSA Converter</h1>
        <p className="text-sm text-on-surface-variant mt-1">
          Which code governs a matter around the 1 July 2024 changeover — and the new-code equivalents of your sections, from the verified mapping table.
          Each conclusion cites the provision it rests on.
        </p>
      </div>

      <div className="card-surface rounded-2xl p-5 space-y-3">
        <h2 className="text-sm font-bold text-on-surface">Quick section lookup</h2>
        <div className="flex flex-wrap items-center gap-2">
          <select value={quickAct} onChange={(e) => setQuickAct(e.target.value)} className="rounded-lg border border-outline-variant bg-surface px-2 py-1.5 text-sm">
            {['ipc', 'crpc', 'iea', 'bns', 'bnss', 'bsa'].map((a) => <option key={a} value={a}>{a.toUpperCase()}</option>)}
          </select>
          <input value={quickNum} onChange={(e) => setQuickNum(e.target.value)} className="w-28 rounded-lg border border-outline-variant bg-surface px-2 py-1.5 text-sm" placeholder="e.g. 420" />
          <button onClick={() => quick.mutate()} disabled={!quickNum || quick.isPending} className="px-3 py-1.5 rounded-lg bg-primary text-white text-sm font-semibold disabled:opacity-50">Map</button>
          {quick.data && (
            <span className="text-sm text-on-surface">
              {quickAct.toUpperCase()} {quickNum} {quick.data.from?.heading ? `(${quick.data.from.heading})` : ''} →{' '}
              <strong>{quick.data.to.length ? quick.data.to.map((t) => `${t.act.toUpperCase()} ${t.number}`).join(', ') : 'no mapping found'}</strong>{' '}
              {quick.data.to.length > 0 && (quick.data.verified ? <BadgeCheck size={14} className="inline text-emerald-600" /> : <span className="text-amber-600 text-xs">(unverified)</span>)}
            </span>
          )}
          {quick.error && <span className="text-xs text-red-600">{describeApiError(quick.error, 'Section not found in the mapping table.')}</span>}
        </div>
      </div>

      <div className="card-surface rounded-2xl p-5 space-y-4">
        <h2 className="text-sm font-bold text-on-surface">Which code applies?</h2>
        <div className="grid md:grid-cols-4 gap-3 text-sm">
          <label className="space-y-1"><span className="text-xs font-semibold text-on-surface-variant">Date of offence *</span>
            <input type="date" value={offenceDate} onChange={(e) => setOffenceDate(e.target.value)} className="w-full rounded-lg border border-outline-variant bg-surface px-2 py-1.5" /></label>
          <label className="space-y-1"><span className="text-xs font-semibold text-on-surface-variant">FIR date</span>
            <input type="date" value={firDate} onChange={(e) => setFirDate(e.target.value)} className="w-full rounded-lg border border-outline-variant bg-surface px-2 py-1.5" /></label>
          <label className="space-y-1"><span className="text-xs font-semibold text-on-surface-variant">This proceeding began on</span>
            <input type="date" value={startedOn} onChange={(e) => setStartedOn(e.target.value)} className="w-full rounded-lg border border-outline-variant bg-surface px-2 py-1.5" /></label>
          <label className="space-y-1"><span className="text-xs font-semibold text-on-surface-variant">Stage</span>
            <select value={stage} onChange={(e) => setStage(e.target.value)} className="w-full rounded-lg border border-outline-variant bg-surface px-2 py-1.5">
              {STAGES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select></label>
        </div>
        <label className="block space-y-1 text-sm"><span className="text-xs font-semibold text-on-surface-variant">Sections (comma separated)</span>
          <input value={sections} onChange={(e) => setSections(e.target.value)} className="w-full rounded-lg border border-outline-variant bg-surface px-2 py-1.5" /></label>
        <button onClick={() => run.mutate()} disabled={!offenceDate || run.isPending} className="px-4 py-2 rounded-lg bg-primary text-white text-sm font-semibold disabled:opacity-50 flex items-center gap-1.5">
          {run.isPending && <Loader2 size={14} className="animate-spin" />} Determine applicable law
        </button>
        {run.error && <p className="text-xs text-red-600">{describeApiError(run.error)}</p>}
      </div>

      {r && (
        <div className="space-y-4">
          <div className="grid md:grid-cols-3 gap-3">
            {[['Substantive law', r.substantive_law], ['Procedure', r.procedural_law], ['Evidence', r.evidence_law]].map(([k, v]) => (
              <div key={k} className="card-surface rounded-xl p-4"><p className="text-[11px] text-on-surface-variant">{k}</p><p className="text-sm font-bold text-on-surface">{v}</p></div>
            ))}
          </div>

          {r.warnings.length > 0 && (
            <div className="rounded-xl border border-amber-500/40 bg-amber-500/10 p-4 space-y-1.5">
              {r.warnings.map((w) => <p key={w} className="text-xs text-amber-800 dark:text-amber-300 flex gap-1.5"><AlertTriangle size={13} className="shrink-0 mt-0.5" />{w}</p>)}
            </div>
          )}

          {r.dual_citation_text && (
            <div className="card-surface rounded-xl p-4 flex items-start justify-between gap-3">
              <div><p className="text-[11px] text-on-surface-variant">Dual citation for your pleading</p><p className="text-sm font-semibold text-on-surface">{r.dual_citation_text}</p></div>
              <button onClick={() => { navigator.clipboard.writeText(r.dual_citation_text); toast.success('Copied'); }} className="p-1.5 rounded-lg border border-outline-variant"><Copy size={13} /></button>
            </div>
          )}

          {r.converted_sections.length > 0 && (
            <div className="card-surface rounded-xl p-4">
              <p className="text-xs font-semibold text-on-surface mb-2">Section conversion</p>
              {r.converted_sections.map((c) => (
                <p key={c.from} className="text-xs text-on-surface">
                  {c.from}{c.heading ? ` (${c.heading})` : ''} → <strong>{c.to.length ? c.to.join(', ') : 'no mapping'}</strong>{' '}
                  {c.to.length > 0 && (c.verified ? <BadgeCheck size={12} className="inline text-emerald-600" /> : <span className="text-amber-600">(unverified)</span>)}
                </p>
              ))}
            </div>
          )}

          <div className="card-surface rounded-xl p-4 space-y-3">
            <p className="text-xs font-semibold text-on-surface flex items-center gap-1.5"><Scale size={13} /> Reasoning (with statutory basis)</p>
            {r.reasoning.map((step) => (
              <div key={step.rule} className="border-l-2 border-primary/40 pl-3">
                <p className="text-xs text-on-surface">{step.explanation}</p>
                <p className="text-[11px] text-primary font-semibold mt-0.5">Basis: {step.provision}</p>
                {step.provision_text?.map((pt) => (
                  <details key={pt.act + pt.number} className="mt-1">
                    <summary className="text-[11px] text-on-surface-variant cursor-pointer">Read {pt.act} {pt.number} — {pt.heading}</summary>
                    <p className="text-[11px] text-on-surface-variant whitespace-pre-line mt-1 font-serif">{pt.text}</p>
                  </details>
                ))}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

export default BnsConverterPage;
