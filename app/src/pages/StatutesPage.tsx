import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { BookOpen, Loader2, Search } from 'lucide-react';
import { toolsApi } from '@/lib/api/tools.api';
import type { StatutoryProvisionItem } from '@/lib/api/chat.api';
import { describeApiError } from '@/lib/utils/apiError';
import { cn } from '@/lib/utils/cn';

export function StatutesPage() {
  const [q, setQ] = useState('');
  const [submitted, setSubmitted] = useState('');
  const [selected, setSelected] = useState<StatutoryProvisionItem | null>(null);
  const { data, isFetching, error } = useQuery({
    queryKey: ['statuteSearch', submitted],
    queryFn: () => toolsApi.searchStatutes(submitted),
    enabled: submitted.trim().length >= 2,
  });

  return (
    <div className="max-w-6xl mx-auto space-y-6">
      <div>
        <h1 className="text-xl font-bold text-on-surface flex items-center gap-2"><BookOpen size={20} className="text-primary" /> Statute Explorer</h1>
        <p className="text-sm text-on-surface-variant mt-1">
          Search the Constitution, IPC/BNS, CrPC/BNSS, Evidence Act/BSA, CPC and NI Act — with old ↔ new code correspondence.
        </p>
      </div>
      <form onSubmit={(e) => { e.preventDefault(); setSubmitted(q); setSelected(null); }} className="flex gap-2">
        <div className="relative flex-1">
          <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-outline" />
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder='e.g. "anticipatory bail", "cheating", "personal liberty", "dowry death"'
            className="w-full rounded-xl border border-outline-variant bg-surface pl-9 pr-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary/40" />
        </div>
        <button className="px-4 rounded-xl bg-primary text-white text-sm font-semibold">Search</button>
      </form>
      {error && <p className="text-xs text-red-600">{describeApiError(error)}</p>}
      <div className="grid md:grid-cols-5 gap-4">
        <div className="md:col-span-2 space-y-1.5 max-h-[70vh] overflow-y-auto">
          {isFetching && <p className="text-xs text-on-surface-variant flex items-center gap-1.5"><Loader2 size={13} className="animate-spin" /> Searching…</p>}
          {data && data.results.length === 0 && <p className="text-xs text-on-surface-variant">No provisions matched “{submitted}”.</p>}
          {data?.results.map((p) => (
            <button key={p.act_id + p.number} onClick={() => setSelected(p)}
              className={cn('w-full text-left rounded-lg border px-3 py-2', selected?.act_id === p.act_id && selected?.number === p.number ? 'border-primary bg-primary/5' : 'border-outline-variant hover:bg-surface-container')}>
              <p className="text-[11px] text-on-surface-variant">{p.act_title}</p>
              <p className="text-xs font-semibold text-on-surface">{p.provision_type === 'article' ? 'Article' : 'Section'} {p.number} — {p.heading}</p>
            </button>
          ))}
        </div>
        <div className="md:col-span-3">
          {selected ? (
            <div className="card-surface rounded-2xl p-5 space-y-3">
              <p className="text-xs text-on-surface-variant">{selected.act_title}{selected.in_force === false && <span className="ml-2 text-amber-600 font-semibold">(repealed code — see correspondence)</span>}</p>
              <h2 className="text-base font-bold text-on-surface">{selected.provision_type === 'article' ? 'Article' : 'Section'} {selected.number}: {selected.heading}</h2>
              <p className="text-sm text-on-surface whitespace-pre-line font-serif leading-relaxed">{selected.text}</p>
              {selected.mappings && selected.mappings.length > 0 && (
                <div className="border-t border-outline-variant pt-3">
                  <p className="text-xs font-semibold text-on-surface mb-1">Corresponds to</p>
                  {selected.mappings.map((m) => (
                    <p key={`${m.to_act}${m.to_number}`} className="text-xs text-on-surface-variant">
                      {String(m.to_act).toUpperCase()} {m.to_number} {m.verified ? '✓ verified' : '(unverified)'}{m.note ? ` — ${m.note}` : ''}
                    </p>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <div className="card-surface rounded-2xl p-10 text-center text-xs text-on-surface-variant">Select a provision to read its text.</div>
          )}
        </div>
      </div>
    </div>
  );
}

export default StatutesPage;
