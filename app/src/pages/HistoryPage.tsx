import { useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { motion } from 'framer-motion';
import { History, Clock, FileText, ChevronRight, Search } from 'lucide-react';
import { researchApi } from '@/lib/api/research.api';
import { queryKeys } from '@/lib/query/queryClient';
import { formatRelativeDate, formatDateGroup } from '@/lib/utils/format';
import { cn } from '@/lib/utils/cn';
import type { ResearchSession } from '@/types';
import type { HistoryGroup } from '@/types';
import { prefetchResearch } from '@/router/routeModules';

function HistorySkeleton() {
  return (
    <div className="space-y-6">
      {Array.from({ length: 3 }).map((_, g) => (
        <div key={g}>
          <div className="skeleton-shimmer h-3 w-20 rounded mb-3" />
          <div className="space-y-2">
            {Array.from({ length: 3 }).map((_, i) => (
              <div key={i} className="card-surface p-4 rounded-xl flex items-center gap-4">
                <div className="skeleton-shimmer h-8 w-8 rounded-lg flex-shrink-0" />
                <div className="flex-1 space-y-2">
                  <div className="skeleton-shimmer h-3 w-3/4 rounded" />
                  <div className="skeleton-shimmer h-2.5 w-1/3 rounded" />
                </div>
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

function SessionRow({ session, onClick }: { session: ResearchSession; onClick: () => void }) {
  return (
    <motion.button
      whileHover={{ x: 2 }}
      transition={{ duration: 0.1 }}
      onClick={onClick}
      onMouseEnter={() => prefetchResearch(session.id)}
      onFocus={() => prefetchResearch(session.id)}
      className="w-full card-surface card-surface-hover p-4 rounded-xl flex items-center gap-4 text-left group"
    >
      <div className="w-9 h-9 rounded-xl bg-primary/10 flex items-center justify-center flex-shrink-0">
        <FileText size={16} className="text-primary" />
      </div>
      <div className="flex-1 min-w-0">
        <h3 className="text-sm font-semibold text-on-surface truncate">{session.title}</h3>
        <div className="flex items-center gap-3 mt-0.5">
          <span className="text-xs text-on-surface-variant flex items-center gap-1">
            <Clock size={10} />
            {formatRelativeDate(session.createdAt)}
          </span>
          {session.status === 'complete' && (
            <span className="text-xs text-success font-medium">{session.judgmentCount} judgments</span>
          )}
        </div>
      </div>
      <ChevronRight size={15} className="text-outline group-hover:text-primary transition-colors flex-shrink-0" />
    </motion.button>
  );
}

export function HistoryPage() {
  const navigate = useNavigate();

  const { data: raw, isLoading } = useQuery({
    queryKey: queryKeys.history.all,
    queryFn: () => researchApi.listSessions(1, 100),
  });

  // Group sessions by date
  const groups: HistoryGroup[] = [];
  const sessionList = raw?.data || (raw as any)?.items || [];
  if (sessionList.length > 0) {
    const map = new Map<string, ResearchSession[]>();
    sessionList.forEach((s: ResearchSession) => {
      const label = formatDateGroup(s.createdAt);
      if (!map.has(label)) map.set(label, []);
      map.get(label)!.push(s);
    });
    const order = ['Today', 'Yesterday', 'This Week', 'Earlier'] as const;
    order.forEach((label) => {
      const sessions = map.get(label);
      if (sessions) groups.push({ label, sessions });
    });
  }

  return (
    <div className="max-w-3xl mx-auto px-5 md:px-10 py-8 md:py-10 pb-28 md:pb-12">
      {/* Header */}
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.3 }}
        className="flex items-center justify-between mb-8"
      >
        <div>
          <h1 className="font-headline font-black text-[28px] md:text-[34px] leading-[1.08] text-on-surface">
            Matters
          </h1>
          <p className="text-[13px] text-outline mt-1">
            {raw ? `${raw.total} research matter${raw.total === 1 ? '' : 's'}, newest first` : 'Every research matter you have filed'}
          </p>
        </div>
        <button
          onClick={() => navigate('/research/new')}
          className="flex items-center gap-2 h-9 px-4 rounded-xl bg-primary text-white text-sm font-semibold hover:bg-primary-hover transition-all"
        >
          + New research
        </button>
      </motion.div>

      {/* Search (UI only — future) */}
      <div className="relative mb-6">
        <Search size={15} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-outline" />
        <input
          type="search"
          placeholder="Search history..."
          className="w-full h-10 pl-9 pr-4 text-sm rounded-xl border border-outline-variant bg-surface-container-lowest text-on-surface placeholder:text-outline outline-none focus:ring-2 focus:ring-primary focus:border-primary transition-all"
        />
      </div>

      {/* Content */}
      {isLoading ? (
        <HistorySkeleton />
      ) : groups.length === 0 ? (
        <div className="card-surface rounded-2xl p-12 text-center">
          <History size={28} className="text-outline mx-auto mb-4" />
          <h3 className="text-base font-semibold text-on-surface mb-2">No research history yet</h3>
          <p className="text-sm text-on-surface-variant mb-6">
            Your completed research sessions will appear here.
          </p>
          <button
            onClick={() => navigate('/research/new')}
            className="inline-flex items-center gap-2 px-5 h-9 rounded-xl bg-primary text-white text-sm font-semibold hover:bg-primary-hover transition-all"
          >
            Start First Research
          </button>
        </div>
      ) : (
        <div className="space-y-7">
          {groups.map(({ label, sessions }) => (
            <motion.div
              key={label}
              initial={{ opacity: 0, y: 12, filter: 'blur(3px)' }}
              whileInView={{ opacity: 1, y: 0, filter: 'blur(0px)', transitionEnd: { filter: 'none' } }}
              viewport={{ once: true, margin: '0px 0px -6% 0px' }}
            >
              <p className={cn(
                'text-xs font-semibold uppercase tracking-widest mb-3',
                'text-on-surface-variant'
              )}>
                {label}
              </p>
              <div className="space-y-2">
                {sessions.map((session) => (
                  <SessionRow
                    key={session.id}
                    session={session}
                    onClick={() => navigate(`/research/${session.id}`)}
                  />
                ))}
              </div>
            </motion.div>
          ))}
        </div>
      )}
    </div>
  );
}
