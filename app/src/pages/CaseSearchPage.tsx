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
    </div>
  );
}

export default CaseSearchPage;
