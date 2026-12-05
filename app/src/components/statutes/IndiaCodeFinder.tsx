import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { ExternalLink, Library, Loader2, Search } from 'lucide-react';
import { sourcesApi } from '@/lib/api/sources.api';
import { describeApiError } from '@/lib/utils/apiError';

/** Find any Central Act and open its official text on India Code. */
export function IndiaCodeFinder() {
  const [q, setQ] = useState('');
  const [submitted, setSubmitted] = useState('');
  const acts = useQuery({
    queryKey: ['sources', 'acts', submitted],
    queryFn: () => sourcesApi.searchActs(submitted),
    enabled: submitted.trim().length >= 2,
    staleTime: Infinity,
  });

  return (
    <section>
      <div className="flex items-baseline justify-between gap-3 border-b-2 border-ink pb-2">
        <h2 className="font-headline font-extrabold text-[22px]">Any Central Act</h2>
        <span className="kicker text-[10.5px] text-outline">India Code · official</span>
      </div>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          setSubmitted(q.trim());
        }}
        className="mt-3 flex gap-2"
      >
        <label className="relative flex-1">
          <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-outline" />
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Motor Vehicles, Specific Relief, Arbitration…"
            aria-label="Find a Central Act"
            className="h-10 w-full rounded-sm border border-outline-variant bg-surface-container-lowest pl-9 pr-2 font-serif-body text-[15px] outline-none focus:border-primary"
          />
        </label>
        <button className="letterpress h-10 px-4 rounded-sm bg-primary text-white text-[13px] font-semibold hover:bg-primary-hover">Find</button>
      </form>
      {acts.isFetching && <p className="mt-3 flex items-center gap-1.5 text-[13px] text-on-surface-variant"><Loader2 size={13} className="animate-spin" /> Searching India Code…</p>}
      {acts.isError && <p className="mt-3 text-[13px] text-danger">{describeApiError(acts.error)}</p>}
      {acts.data && (
        <ul className="mt-2 divide-y divide-outline-variant">
          {acts.data.acts.length === 0 ? (
            <li className="py-3 font-serif-body italic text-[14.5px] text-on-surface-variant">No Central Act matched “{submitted}”.</li>
          ) : (
            acts.data.acts.slice(0, 12).map((a) => (
              <li key={a.id} className="flex items-center justify-between gap-3 py-2.5">
                <span className="min-w-0">
                  <span className="block font-serif-body font-semibold text-[15px] leading-snug">{a.title}</span>
                  <span className="text-[12px] text-outline">
                    {a.status === 'in_force' ? 'In force' : a.status === 'repealed' ? 'Repealed' : a.status || 'Status not stated'}
                    {a.sections ? ` · ${a.sections} sections` : ''}
                  </span>
                </span>
                <span className="flex shrink-0 items-center gap-3">
                  <Link to={`/cases?q=${encodeURIComponent(a.title.replace(/^The\s+/i, ''))}`} className="inline-flex items-center gap-1 text-[12.5px] text-on-surface-variant hover:text-primary" title="Judgments that mention this Act">
                    <Library size={13} /> Judgments
                  </Link>
                  {a.url && (
                    <a href={a.url} target="_blank" rel="noreferrer noopener" className="inline-flex items-center gap-1 text-[12.5px] font-semibold text-primary hover:underline">
                      India Code <ExternalLink size={12} />
                    </a>
                  )}
                </span>
              </li>
            ))
          )}
        </ul>
      )}
      {!submitted && (
        <p className="mt-3 font-serif-body italic text-[14px] text-on-surface-variant">
          {`1,576 Central Acts. Where India Code holds the Act, one click opens its official text.`}
        </p>
      )}
    </section>
  );
}
