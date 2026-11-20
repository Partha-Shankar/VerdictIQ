import { PageHeader } from '@/components/shared/PageHeader';
import { CaseSearch } from '@/components/cases/CaseSearch';

/** Find cases — every reported Supreme Court judgment since 1950 and the High Courts, in one search box. */
export function CaseSearchPage() {
  return (
    <div className="max-w-[1400px] mx-auto px-5 md:px-8 py-6 md:py-8 pb-28 md:pb-12">
      <PageHeader
        title="Find cases"
        description="Every reported Supreme Court judgment since 1950, and the High Courts — by words, parties, judges, numbers or citations."
      />
      <CaseSearch syncUrl />
      <p className="mt-10 border-t border-outline-variant pt-3 text-[11.5px] text-outline">
        Sources: Supreme Court Reports (eSCR) via AWS Open Data · Indian Kanoon · VerdictIQ case index. Results re-ranked with Cloudflare Workers AI.
        Always confirm a citation in the official report before filing.
      </p>
    </div>
  );
}

export default CaseSearchPage;
