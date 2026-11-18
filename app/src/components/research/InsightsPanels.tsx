import { useState } from 'react';
import { useQuery, useMutation } from '@tanstack/react-query';
import { AlertTriangle, ExternalLink, GitBranch, Loader2, ShieldAlert, Columns3 } from 'lucide-react';
import { toolsApi } from '@/lib/api/tools.api';
import type { Judgment } from '@/types';
import { describeApiError } from '@/lib/utils/apiError';
import { Markdown } from '@/components/shared/Markdown';
import { cn } from '@/lib/utils/cn';

function Panel({ title, icon, note, children }: { title: string; icon: React.ReactNode; note?: string; children: React.ReactNode }) {
  return (
    <div className="card-surface rounded-2xl p-5 space-y-4">
      <div>
        <h3 className="text-sm font-bold text-on-surface flex items-center gap-2">{icon}{title}</h3>
        {note && <p className="text-[11px] text-on-surface-variant mt-1">{note}</p>}
      </div>
      {children}
    </div>
  );
}

function Loading({ label }: { label: string }) {
  return (
    <div className="py-10 flex flex-col items-center gap-2 text-xs text-on-surface-variant">
      <Loader2 size={18} className="animate-spin text-primary" /> {label}
    </div>
  );
}

function ErrorBox({ error }: { error: unknown }) {
  return <p className="text-xs text-amber-700 dark:text-amber-400">{describeApiError(error)}</p>;
}

// ── Citation network ─────────────────────────────────────────── //
export function CitationNetworkPanel({ sessionId, judgments }: { sessionId: string; judgments: Judgment[] }) {
  const { data, isLoading, error } = useQuery({
    queryKey: ['citationNetwork', sessionId],
    queryFn: () => toolsApi.citationNetwork(sessionId),
    staleTime: 10 * 60_000,
    retry: false,
  });
  if (isLoading) return <Loading label="Reading the authorities each precedent relies on..." />;
  if (error || !data) return <Panel title="Citation network" icon={<GitBranch size={15} className="text-primary" />}><ErrorBox error={error} /></Panel>;

  const citedByJudgment = (jid: string) =>
    data.edges.filter((e) => e.from === jid).map((e) => data.nodes.find((n) => n.id === e.to)?.label).filter(Boolean) as string[];

  return (
    <Panel title="Citation network" icon={<GitBranch size={15} className="text-primary" />} note={data.note}>
      {data.commonAuthorities.length > 0 ? (
        <div>
          <p className="text-xs font-semibold text-on-surface mb-2">Authorities relied on by several of your precedents</p>
          <div className="space-y-1.5">
            {data.commonAuthorities.map((a) => (
              <div key={a.authority} className="flex items-center justify-between gap-3 rounded-lg border border-outline-variant px-3 py-2 text-xs">
                <span className="text-on-surface">{a.authority}</span>
                <span className="shrink-0 px-2 py-0.5 rounded-md bg-primary/10 text-primary font-semibold">cited by {a.citedBy}</span>
              </div>
            ))}
          </div>
        </div>
      ) : (
        <p className="text-xs text-on-surface-variant">No authority is cited by more than one of the retrieved precedents.</p>
      )}
      <div className="space-y-3">
        {judgments.map((j) => {
          const cited = citedByJudgment(j.id);
          return (
            <div key={j.id} className="border-l-2 border-primary/40 pl-3">
              <p className="text-xs font-semibold text-on-surface">{j.title}</p>
              {cited.length ? (
                <ul className="mt-1 text-[11px] text-on-surface-variant list-disc pl-4 space-y-0.5">
                  {cited.slice(0, 8).map((c) => <li key={c}>{c}</li>)}
                  {cited.length > 8 && <li>…and {cited.length - 8} more</li>}
                </ul>
              ) : (
                <p className="text-[11px] text-on-surface-variant mt-0.5">No citation data for this judgment.</p>
              )}
            </div>
          );
        })}
      </div>
    </Panel>
  );
}

// ── Adverse precedents ───────────────────────────────────────── //
export function AdversePrecedentsPanel({ sessionId }: { sessionId: string }) {
  const { data, isLoading, error, refetch, isFetching } = useQuery({
    queryKey: ['adversePrecedents', sessionId],
    queryFn: () => toolsApi.adversePrecedents(sessionId),
    staleTime: 10 * 60_000,
    retry: false,
  });
  if (isLoading || isFetching) return <Loading label="Searching for precedents that went against comparable relief..." />;
  return (
    <Panel
      title="Adverse precedents & how to distinguish them"
      icon={<ShieldAlert size={15} className="text-amber-600" />}
      note={data?.note}
    >
      {error ? (
        <div className="space-y-2"><ErrorBox error={error} /><button onClick={() => refetch()} className="text-xs text-primary underline">Retry</button></div>
      ) : !data?.items.length ? (
        <p className="text-xs text-on-surface-variant">No adverse Supreme Court precedents were identified in the index for this matter.</p>
      ) : (
        <div className="space-y-3">
          {data.items.map((a) => (
            <div key={a.title} className="rounded-xl border border-amber-500/30 bg-amber-500/5 p-3.5 space-y-2">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <p className="text-xs font-bold text-on-surface">{a.title}</p>
                  <p className="text-[11px] text-on-surface-variant">{a.court} · {a.date}{a.citation ? ` · ${a.citation}` : ''}</p>
                </div>
                <span className="text-[10px] uppercase font-semibold text-amber-700 dark:text-amber-400 shrink-0">confidence: {a.confidence}</span>
              </div>
              <p className="text-xs text-on-surface"><span className="font-semibold">Outcome:</span> {a.outcome}</p>
              {a.howToDistinguish.length > 0 && (
                <div>
                  <p className="text-[11px] font-semibold text-on-surface">How to distinguish:</p>
                  <ul className="list-disc pl-4 text-[11px] text-on-surface-variant space-y-0.5">
                    {a.howToDistinguish.map((d) => <li key={d}>{d}</li>)}
                  </ul>
                </div>
              )}
              {a.url && (
                <a href={a.url} target="_blank" rel="noreferrer noopener" className="inline-flex items-center gap-1 text-[11px] text-primary font-semibold">
                  <ExternalLink size={10} /> Find full judgment
                </a>
              )}
            </div>
          ))}
        </div>
      )}
    </Panel>
  );
}

// ── Comparison ───────────────────────────────────────────────── //
const DIMS: { key: string; label: string }[] = [
  { key: 'factual', label: 'Factual' }, { key: 'statutory', label: 'Statutory' }, { key: 'procedural', label: 'Procedural' },
  { key: 'relief', label: 'Relief' }, { key: 'ratio', label: 'Ratio' },
];

export function ComparePanel({ sessionId, judgments }: { sessionId: string; judgments: Judgment[] }) {
  const [selected, setSelected] = useState<string[]>(judgments.slice(0, 2).map((j) => j.id));
  const mutation = useMutation({ mutationFn: () => toolsApi.compare(sessionId, selected) });
  const toggle = (id: string) =>
    setSelected((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : prev.length >= 3 ? prev : [...prev, id]));
  const data = mutation.data;

  return (
    <Panel title="Compare precedents" icon={<Columns3 size={15} className="text-primary" />} note="Pick 2 or 3 precedents. Scores are measured; the comparison text is an AI reading of the stored passages.">
      <div className="flex flex-wrap gap-2">
        {judgments.map((j) => (
          <button
            key={j.id}
            onClick={() => toggle(j.id)}
            className={cn(
              'text-[11px] px-2.5 py-1 rounded-lg border max-w-[320px] truncate',
              selected.includes(j.id) ? 'border-primary bg-primary/10 text-primary font-semibold' : 'border-outline-variant text-on-surface-variant'
            )}
            title={j.title}
          >
            {j.title}
          </button>
        ))}
      </div>
      <button
        disabled={selected.length < 2 || mutation.isPending}
        onClick={() => mutation.mutate()}
        className="px-4 py-2 rounded-lg bg-primary text-white text-xs font-semibold disabled:opacity-50"
      >
        {mutation.isPending ? 'Comparing…' : `Compare ${selected.length} precedents`}
      </button>
      {mutation.error && <ErrorBox error={mutation.error} />}
      {data && (
        <div className="space-y-4">
          <div className="overflow-x-auto rounded-lg border border-outline-variant">
            <table className="w-full text-[11px]">
              <thead>
                <tr className="bg-surface-container">
                  <th className="text-left px-2.5 py-2">Dimension</th>
                  {data.columns.map((c) => <th key={c.id} className="text-left px-2.5 py-2 max-w-[220px]">{c.title}</th>)}
                </tr>
              </thead>
              <tbody>
                <tr className="border-t border-outline-variant/60">
                  <td className="px-2.5 py-1.5 font-semibold">Court / date</td>
                  {data.columns.map((c) => <td key={c.id} className="px-2.5 py-1.5">{c.court} · {c.date}</td>)}
                </tr>
                <tr className="border-t border-outline-variant/60">
                  <td className="px-2.5 py-1.5 font-semibold">Overall match</td>
                  {data.columns.map((c) => <td key={c.id} className="px-2.5 py-1.5 font-semibold">{Math.round(c.composite)}%</td>)}
                </tr>
                {DIMS.map((d) => (
                  <tr key={d.key} className="border-t border-outline-variant/60">
                    <td className="px-2.5 py-1.5">{d.label}</td>
                    {data.columns.map((c) => {
                      const v = c.scores?.[d.key];
                      return <td key={c.id} className="px-2.5 py-1.5">{v === null || v === undefined ? 'n/a' : `${Math.round(Number(v) * (Number(v) <= 1 ? 100 : 1))}%`}</td>;
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {data.analysis.commonGround && <Markdown>{`**Common ground:** ${data.analysis.commonGround}`}</Markdown>}
          {data.analysis.differences && data.analysis.differences.length > 0 && (
            <div className="space-y-2">
              <p className="text-xs font-semibold text-on-surface">Key differences</p>
              {data.analysis.differences.map((d) => (
                <div key={d.aspect} className="rounded-lg border border-outline-variant p-2.5 text-[11px]">
                  <p className="font-semibold text-on-surface capitalize mb-1">{d.aspect}</p>
                  {data.columns.map((c) => (
                    <p key={c.id} className="text-on-surface-variant"><span className="font-medium text-on-surface">{c.title.slice(0, 40)}:</span> {d.notes?.[c.id] ?? 'not stated'}</p>
                  ))}
                </div>
              ))}
            </div>
          )}
          {data.analysis.strongest?.id && (
            <div className="flex items-start gap-2 rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-[11px] text-on-surface">
              <AlertTriangle size={12} className="hidden" />
              <span><strong>Most useful for your matter:</strong> {data.columns.find((c) => c.id === data.analysis.strongest?.id)?.title ?? '—'} — {data.analysis.strongest.reason}</span>
            </div>
          )}
        </div>
      )}
    </Panel>
  );
}
