import { useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { motion, type Variants } from 'framer-motion';
import {
  Plus, ArrowRight, Clock, Bookmark, Zap,
  TrendingUp, FileText, Star, Activity
} from 'lucide-react';
import { dashboardApi } from '@/lib/api/dashboard.api';
import { queryKeys } from '@/lib/query/queryClient';
import { useAuth } from '@/lib/auth/useAuth';
import { formatRelativeDate, formatSimilarityScore, PLAN_LABELS, PLAN_COLORS } from '@/lib/utils/format';
import { cn } from '@/lib/utils/cn';
import type { ResearchSession } from '@/types';
import { prefetchResearch } from '@/router/routeModules';

// ── Skeleton components ───────────────────────────────────── //
function StatCardSkeleton() {
  return (
    <div className="card-surface p-5 rounded-xl">
      <div className="skeleton-shimmer h-3 w-24 rounded mb-3" />
      <div className="skeleton-shimmer h-7 w-16 rounded mb-1" />
      <div className="skeleton-shimmer h-2.5 w-32 rounded" />
    </div>
  );
}

function SessionCardSkeleton() {
  return (
    <div className="card-surface p-4 rounded-xl space-y-3">
      <div className="skeleton-shimmer h-3 w-3/4 rounded" />
      <div className="skeleton-shimmer h-2.5 w-1/2 rounded" />
      <div className="flex gap-2">
        <div className="skeleton-shimmer h-5 w-16 rounded-full" />
        <div className="skeleton-shimmer h-5 w-20 rounded-full" />
      </div>
    </div>
  );
}

// ── Stat card ─────────────────────────────────────────────── //
interface StatCardProps {
  label: string;
  value: string | number;
  sub?: string;
  icon: React.ElementType;
  color: string;
}

function StatCard({ label, value, sub, icon: Icon, color }: StatCardProps) {
  return (
    <motion.div
      whileHover={{ y: -2 }}
      transition={{ duration: 0.15 }}
      className="card-surface card-surface-hover p-5 rounded-xl"
    >
      <div className="flex items-start justify-between mb-3">
        <span className="text-xs font-medium text-on-surface-variant uppercase tracking-wide">{label}</span>
        <div className={cn('w-8 h-8 rounded-lg flex items-center justify-center', color)}>
          <Icon size={15} />
        </div>
      </div>
      <p className="text-2xl font-bold text-on-surface" style={{ fontFamily: 'var(--font-display)' }}>
        {value}
      </p>
      {sub && <p className="text-xs text-on-surface-variant mt-0.5">{sub}</p>}
    </motion.div>
  );
}

// ── Session card ──────────────────────────────────────────── //
function RecentSessionCard({ session, onClick }: { session: ResearchSession; onClick: () => void }) {
  return (
    <motion.button
      whileHover={{ y: -1 }}
      transition={{ duration: 0.15 }}
      onClick={onClick}
      onMouseEnter={() => prefetchResearch(session.id)}
      onFocus={() => prefetchResearch(session.id)}
      className="card-surface card-surface-hover p-4 rounded-xl text-left w-full group"
    >
      <div className="flex items-start justify-between gap-2 mb-2">
        <h3 className="text-sm font-semibold text-on-surface line-clamp-1 leading-snug">
          {session.title}
        </h3>
        <ArrowRight
          size={14}
          className="text-outline flex-shrink-0 mt-0.5 group-hover:text-primary group-hover:translate-x-0.5 transition-all"
        />
      </div>

      <p className="text-xs text-on-surface-variant mb-3 line-clamp-2">
        {session.caseFacts?.slice(0, 120) ?? 'PDF document upload'}
      </p>

      <div className="flex items-center gap-2 flex-wrap">
        <span className={cn(
          'text-xs px-2.5 py-1 rounded-md font-medium border border-current/10',
          session.status === 'complete'
            ? 'text-success bg-success-bg'
            : session.status === 'error'
            ? 'text-danger bg-danger-bg'
            : 'text-primary bg-primary/10'
        )}>
          {session.status === 'complete' ? `${session.judgmentCount} judgments` : session.status}
        </span>
        <span className="text-xs text-outline flex items-center gap-1">
          <Clock size={10} />
          {formatRelativeDate(session.createdAt)}
        </span>
      </div>
    </motion.button>
  );
}

// ── Main Dashboard ─────────────────────────────────────────── //


const containerVariants: Variants = {
  hidden: {},
  visible: { transition: { staggerChildren: 0.06 } },
};
const itemVariants: Variants = {
  hidden: { opacity: 0, y: 12 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.35, ease: 'easeOut' } },
};

export function DashboardPage() {
  const { user } = useAuth();
  const navigate = useNavigate();

  const { data, isLoading } = useQuery({
    queryKey: queryKeys.dashboard.all,
    queryFn: dashboardApi.get,
  });

  const greeting = () => {
    const h = new Date().getHours();
    if (h < 12) return 'Good morning';
    if (h < 17) return 'Good afternoon';
    return 'Good evening';
  };

  return (
    <motion.div
      variants={containerVariants}
      initial="hidden"
      animate="visible"
      className="p-6 md:p-8 max-w-7xl mx-auto space-y-8 pb-24 md:pb-8"
    >
      {/* ── Header ─────────────────────────────────────────── */}
      <motion.div variants={itemVariants} className="flex items-start justify-between gap-4">
        <div>
          <h1
            className="text-2xl font-bold text-on-surface mb-1"
            style={{ fontFamily: 'var(--font-display)' }}
          >
            {greeting()}, {user?.firstName ?? 'Advocate'}.
          </h1>
          <p className="text-sm text-on-surface-variant">
            Your AI legal research workspace
          </p>
        </div>
        <button
          onClick={() => navigate('/research/new')}
          className="flex items-center gap-2 h-10 px-5 rounded-xl
            bg-primary text-white text-sm font-semibold
            hover:bg-primary-hover active:scale-[0.97]
            transition-all shadow-[0_2px_8px_rgba(0,80,203,0.25)]
            hover:shadow-[0_4px_16px_rgba(0,80,203,0.35)] flex-shrink-0"
        >
          <Plus size={15} />
          <span className="hidden sm:inline">New Research</span>
        </button>
      </motion.div>

      {/* ── Stats Grid ─────────────────────────────────────── */}
      <motion.div variants={itemVariants}>
        <h2 className="text-xs font-semibold uppercase tracking-widest text-on-surface-variant mb-4">
          Usage Overview
        </h2>
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          {isLoading ? (
            Array.from({ length: 4 }).map((_, i) => <StatCardSkeleton key={i} />)
          ) : (
            (() => {
              const stats = data?.stats ?? {
                totalSessions: (data as any)?.totalResearches ?? 0,
                totalJudgmentsRetrieved: 0,
                totalBookmarks: (data as any)?.savedPrecedents ?? 0,
                creditsUsed: (data as any)?.monthlyUsage ?? 0,
                creditsTotal: (data as any)?.monthlyLimit ?? 100,
              };

              const cTotal = typeof stats.creditsTotal === 'number' && !isNaN(stats.creditsTotal) ? stats.creditsTotal : 100;
              const cUsed = typeof stats.creditsUsed === 'number' && !isNaN(stats.creditsUsed) ? stats.creditsUsed : 0;
              const cRemaining = Math.max(0, cTotal - cUsed);

              return (
                <>
                  <StatCard
                    label="Total Searches"
                    value={stats.totalSessions ?? 0}
                    sub="All time"
                    icon={TrendingUp}
                    color="text-primary bg-primary/10"
                  />
                  <StatCard
                    label="Judgments Retrieved"
                    value={stats.totalJudgmentsRetrieved ?? 0}
                    sub="Across all sessions"
                    icon={FileText}
                    color="text-secondary bg-secondary/10"
                  />
                  <StatCard
                    label="Bookmarks"
                    value={stats.totalBookmarks ?? 0}
                    sub="Saved judgments"
                    icon={Bookmark}
                    color="text-tertiary bg-tertiary/10"
                  />
                  <StatCard
                    label="AI Credits"
                    value={String(cRemaining)}
                    sub={`of ${cTotal} remaining`}
                    icon={Zap}
                    color="text-warning bg-warning-bg"
                  />
                </>
              );
            })()
          )}
        </div>
      </motion.div>

      {/* ── Main Grid: Recent + Pinned ──────────────────────── */}
      <div className="grid lg:grid-cols-3 gap-6">

        {/* Recent Research (2/3 width) */}
        <motion.div variants={itemVariants} className="lg:col-span-2 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-xs font-semibold uppercase tracking-widest text-on-surface-variant">
              Recent Research
            </h2>
            <button
              onClick={() => navigate('/history')}
              className="text-xs font-medium text-primary hover:underline flex items-center gap-1"
            >
              View all <ArrowRight size={11} />
            </button>
          </div>

          {isLoading ? (
            <div className="grid sm:grid-cols-2 gap-3">
              {Array.from({ length: 4 }).map((_, i) => <SessionCardSkeleton key={i} />)}
            </div>
          ) : data?.recentSessions?.length ? (
            <div className="grid sm:grid-cols-2 gap-3">
              {data.recentSessions.slice(0, 6).map((session) => (
                <RecentSessionCard
                  key={session.id}
                  session={session}
                  onClick={() => navigate(`/research/${session.id}`)}
                />
              ))}
            </div>
          ) : (
            <div className="card-surface rounded-xl p-10 text-center">
              <div className="w-12 h-12 rounded-2xl bg-primary/10 flex items-center justify-center mx-auto mb-4">
                <FileText size={20} className="text-primary" />
              </div>
              <h3 className="text-sm font-semibold text-on-surface mb-1">No research yet</h3>
              <p className="text-xs text-on-surface-variant mb-5">
                Start your first AI-powered legal research session.
              </p>
              <button
                onClick={() => navigate('/research/new')}
                className="inline-flex items-center gap-2 px-5 h-9 rounded-xl
                  bg-primary text-white text-xs font-semibold
                  hover:bg-primary-hover transition-all"
              >
                <Plus size={13} /> Start First Research
              </button>
            </div>
          )}
        </motion.div>

        {/* Pinned Judgments + Plan */}
        <motion.div variants={itemVariants} className="space-y-4">

          {/* Plan badge */}
          {user && (
            <div className="card-surface p-4 rounded-xl">
              <div className="flex items-center gap-2 mb-3">
                <Star size={13} className="text-warning" />
                <span className="text-xs font-semibold text-on-surface-variant uppercase tracking-wide">
                  Subscription
                </span>
              </div>
              <span className={cn('text-xs font-semibold px-3 py-1 rounded-lg border border-current/15', PLAN_COLORS[user.plan])}>
                {PLAN_LABELS[user.plan]}
              </span>
              <p className="text-xs text-on-surface-variant mt-2">
                Manage in{' '}
                <button onClick={() => navigate('/settings')} className="text-primary hover:underline">
                  Settings
                </button>
              </p>
            </div>
          )}

          {/* Pinned Judgments */}
          <div>
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-xs font-semibold uppercase tracking-widest text-on-surface-variant">
                Pinned Judgments
              </h2>
              <button
                onClick={() => navigate('/bookmarks')}
                className="text-xs font-medium text-primary hover:underline flex items-center gap-1"
              >
                All <ArrowRight size={11} />
              </button>
            </div>

            {isLoading ? (
              <div className="space-y-2">
                {Array.from({ length: 3 }).map((_, i) => (
                  <div key={i} className="card-surface p-3 rounded-xl space-y-2">
                    <div className="skeleton-shimmer h-3 w-full rounded" />
                    <div className="skeleton-shimmer h-2.5 w-2/3 rounded" />
                  </div>
                ))}
              </div>
            ) : data?.pinnedJudgments?.length ? (
              <div className="space-y-2">
                {data.pinnedJudgments.slice(0, 5).map((j) => (
                  <div key={j.id} className="card-surface p-3 rounded-xl">
                    <p className="text-xs font-semibold text-on-surface line-clamp-2 mb-1 leading-snug">
                      {j.title}
                    </p>
                    <div className="flex items-center gap-2">
                      <span className="text-xs text-outline">{j.court}</span>
                      <span className="text-xs font-semibold text-primary">
                        {formatSimilarityScore(j.similarityScore)}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="card-surface rounded-xl p-6 text-center">
                <Bookmark size={18} className="text-outline mx-auto mb-2" />
                <p className="text-xs text-on-surface-variant">
                  Bookmark judgments to pin them here.
                </p>
              </div>
            )}
          </div>

          {/* Recent Activity */}
          {Boolean(data?.recentActivity?.length) && (
            <div>
              <h2 className="text-xs font-semibold uppercase tracking-widest text-on-surface-variant mb-3">
                Recent Activity
              </h2>
              <div className="space-y-2">
                {data?.recentActivity?.slice(0, 4).map((item) => (
                  <div key={item.id} className="flex items-start gap-3">
                    <div className="w-6 h-6 rounded-lg bg-surface-container flex items-center justify-center flex-shrink-0 mt-0.5">
                      <Activity size={11} className="text-on-surface-variant" />
                    </div>
                    <div>
                      <p className="text-xs text-on-surface leading-snug">{item.description}</p>
                      <p className="text-xs text-outline mt-0.5">{formatRelativeDate(item.createdAt)}</p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </motion.div>
      </div>
    </motion.div>
  );
}
