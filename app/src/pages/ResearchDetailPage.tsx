import { useState } from 'react';
import { useParams, useNavigate, useSearchParams } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { motion, AnimatePresence } from 'framer-motion';
import {
  ArrowLeft, FileText, Clock, Scale, Tag,
  BookOpen, ChevronDown, ExternalLink, Copy, Bookmark,
  AlertCircle, Zap, CheckCircle2, LayoutGrid, MessageSquare, Sparkles, FileDown
} from 'lucide-react';
import { toast } from 'sonner';
import { researchApi } from '@/lib/api/research.api';
import { bookmarksApi } from '@/lib/api/bookmarks.api';
import { API_BASE_URL } from '@/lib/api/client';
import { queryKeys } from '@/lib/query/queryClient';
import { CourtMemoModal } from '@/components/research/CourtMemoModal';
import { SimilarityHeatmap } from '@/components/research/SimilarityHeatmap';
import { SessionRAGChat } from '@/components/research/SessionRAGChat';
import {
  formatDate, formatRelativeDate, formatSimilarityScore,
  getSimilarityColor
} from '@/lib/utils/format';
import { cn } from '@/lib/utils/cn';
import { RESEARCH_STATUS_PROGRESS, RESEARCH_STATUS_MESSAGES } from '@/types';
import type { Judgment, AIAnalysis, ResearchStatus } from '@/types';
import { CitationNetworkPanel, AdversePrecedentsPanel, ComparePanel } from '@/components/research/InsightsPanels';
import { GitBranch, ShieldAlert, Columns3 } from 'lucide-react';

// ── Skeleton ───────────────────────────────────────────────── //
function DetailSkeleton() {
  return (
    <div className="max-w-5xl mx-auto p-6 md:p-8 space-y-6">
      <div className="skeleton-shimmer h-5 w-32 rounded mb-8" />
      <div className="skeleton-shimmer h-8 w-2/3 rounded mb-2" />
      <div className="skeleton-shimmer h-4 w-1/3 rounded mb-6" />
      <div className="grid lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <div key={i} className="card-surface p-5 rounded-xl space-y-3">
              <div className="skeleton-shimmer h-4 w-3/4 rounded" />
              <div className="skeleton-shimmer h-3 w-1/2 rounded" />
              <div className="skeleton-shimmer h-16 w-full rounded" />
            </div>
          ))}
        </div>
        <div className="space-y-4">
          <div className="card-surface p-5 rounded-xl h-48 skeleton-shimmer" />
          <div className="card-surface p-5 rounded-xl h-64 skeleton-shimmer" />
        </div>
      </div>
    </div>
  );
}

// ── AI Analysis Panel ──────────────────────────────────────── //
function AnalysisPanel({ analysis }: { analysis: AIAnalysis }) {
  return (
    <div className="card-surface rounded-xl overflow-hidden">
      <div className="p-4 border-b border-outline-variant flex items-center gap-2">
        <Zap size={14} className="text-primary" />
        <h3 className="text-sm font-semibold text-on-surface">AI Case Understanding</h3>
      </div>
      <div className="p-4 space-y-4">
        <div>
          <p className="text-xs font-semibold text-on-surface-variant uppercase tracking-wide mb-1.5 flex items-center gap-1.5">
            <Scale size={11} /> Case Type
          </p>
          <span className="inline-flex px-2.5 py-1 rounded-full text-xs font-semibold bg-primary/10 text-primary">
            {analysis.caseType}
          </span>
        </div>
        <div>
          <p className="text-xs font-semibold text-on-surface-variant uppercase tracking-wide mb-2 flex items-center gap-1.5">
            <AlertCircle size={11} /> Legal Issues
          </p>
          <ul className="space-y-1.5">
            {analysis.legalIssues.map((issue, i) => (
              <li key={i} className="flex items-start gap-2 text-xs text-on-surface">
                <span className="w-4 h-4 rounded-full bg-surface-container-high flex items-center justify-center flex-shrink-0 text-[10px] font-bold text-on-surface-variant mt-0.5">
                  {i + 1}
                </span>
                {issue}
              </li>
            ))}
          </ul>
        </div>
        <div>
          <p className="text-xs font-semibold text-on-surface-variant uppercase tracking-wide mb-2 flex items-center gap-1.5">
            <BookOpen size={11} /> Relevant Acts
          </p>
          <div className="flex flex-wrap gap-1.5">
            {analysis.relevantActs.map((act) => (
              <span key={act} className="text-xs px-2 py-0.5 rounded-full bg-secondary/10 text-secondary font-medium">
                {act}
              </span>
            ))}
          </div>
        </div>
        <div>
          <p className="text-xs font-semibold text-on-surface-variant uppercase tracking-wide mb-2 flex items-center gap-1.5">
            <Tag size={11} /> Keywords
          </p>
          <div className="flex flex-wrap gap-1.5">
            {analysis.keywords.map((kw) => (
              <span key={kw} className="text-xs px-2 py-0.5 rounded-full border border-outline-variant text-on-surface-variant">
                {kw}
              </span>
            ))}
          </div>
        </div>
        <div>
          <p className="text-xs font-semibold text-on-surface-variant uppercase tracking-wide mb-2">
            Optimized Query
          </p>
          <div className="p-2.5 rounded-lg bg-surface-container text-xs font-mono text-on-surface leading-relaxed">
            {analysis.optimizedQuery}
          </div>
        </div>
      </div>
    </div>
  );
}

// ── Judgment Detail Card ───────────────────────────────────── //
function JudgmentDetailCard({
  judgment,
  sessionId,
  rank,
}: {
  judgment: Judgment;
  sessionId: string;
  rank: number;
}) {
  const [expanded, setExpanded] = useState(false);
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const bookmarkMutation = useMutation({
    mutationFn: () =>
      bookmarksApi.add({ sessionId, judgmentId: judgment.id }),
    onSuccess: () => {
      toast.success('Judgment bookmarked');
      void queryClient.invalidateQueries({ queryKey: queryKeys.bookmarks.all });
    },
    onError: () => toast.error('Failed to bookmark'),
  });

  const handleCopyClick = async () => {
    try {
      await navigator.clipboard.writeText(judgment.citation);
      toast.success('Citation copied');
    } catch {
      toast.error('Could not copy');
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: rank * 0.05, duration: 0.3, ease: 'easeOut' }}
      className="card-surface rounded-xl overflow-hidden"
    >
      {/* Header row */}
      <div className="p-5 pb-4">
        <div className="flex items-start gap-4 mb-3">
          {/* Rank number */}
          <div className="w-7 h-7 rounded-lg bg-surface-container flex items-center justify-center text-xs font-bold text-on-surface-variant flex-shrink-0 mt-0.5">
            {rank}
          </div>
          <div className="flex-1 min-w-0">
            <h3 className="text-sm font-semibold text-on-surface leading-snug mb-1.5">
              {judgment.title}
            </h3>
            <div className="flex items-center gap-2 flex-wrap text-xs">
              <span className="px-2 py-0.5 rounded-full bg-surface-container text-on-surface-variant font-medium">
                {judgment.court}
              </span>
              <span className="text-outline flex items-center gap-1">
                <Clock size={10} />
                {formatDate(judgment.decisionDate)}
              </span>
              <span
                className={cn(
                  'px-2 py-0.5 rounded-md text-[10px] font-semibold border',
                  judgment.source === 'case_index'
                    ? 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 border-emerald-500/30'
                    : 'bg-surface-container text-on-surface-variant border-outline-variant'
                )}
                title={judgment.source === 'case_index' ? "From VerdictIQ's Supreme Court index (facts/ratio passages, measured similarity)" : 'From a live Indian Kanoon search'}
              >
                {judgment.source === 'case_index' ? 'VerdictIQ SC index' : 'Indian Kanoon'}
              </span>
            </div>
          </div>
          {/* Similarity badge */}
          <div className={cn(
            'flex-shrink-0 px-2.5 py-1.5 rounded-xl text-center',
            getSimilarityColor(judgment.similarityScore)
          )}>
            <p className="text-xl font-bold leading-none" style={{ fontFamily: 'var(--font-display)' }}>
              {formatSimilarityScore(judgment.similarityScore)}
            </p>
            <p className="text-[9px] font-semibold uppercase tracking-wide opacity-70 mt-0.5">match</p>
          </div>
        </div>

        {/* Citation */}
        <div className="flex items-center gap-2 bg-surface-container px-3 py-2 rounded-lg ml-11">
          <FileText size={12} className="text-outline flex-shrink-0" />
          <span className="text-xs font-mono text-on-surface-variant truncate flex-1">
            {judgment.citation || 'Reporter citation not available'}
          </span>
          <button
            onClick={handleCopyClick}
            className="text-outline hover:text-on-surface-variant transition-colors flex-shrink-0"
            aria-label="Copy citation"
          >
            <Copy size={12} />
          </button>
        </div>
      </div>

      {/* AI Summary */}
      <div className="px-5 pb-4 ml-11">
        <p className="text-xs font-semibold text-on-surface-variant uppercase tracking-wide mb-2">
          AI Summary
        </p>
        <p className={cn('text-sm text-on-surface leading-relaxed', !expanded && 'line-clamp-4')}>
          {judgment.aiSummary}
        </p>
        <button
          onClick={() => setExpanded((p) => !p)}
          className="flex items-center gap-1 text-xs text-primary font-medium hover:underline mt-2"
        >
          {expanded ? 'Show less' : 'Show summary & key passages'}
          <ChevronDown size={12} className={cn('transition-transform', expanded && 'rotate-180')} />
        </button>
      </div>

      {/* Key passages (facts / ratio in the judgment's own words) */}
      {expanded && judgment.importantParagraphs.length > 0 && (
        <div className="px-5 pb-4 ml-11 space-y-2">
          <p className="text-xs font-semibold text-on-surface-variant uppercase tracking-wide">Key passages</p>
          {judgment.importantParagraphs.map((para) => (
            <div key={para.id} className="rounded-lg border border-outline-variant/70 bg-surface-container-lowest p-3">
              {para.relevanceNote && (
                <p className="text-[10px] font-bold uppercase tracking-wide text-primary mb-1">{para.relevanceNote}</p>
              )}
              <p className="text-xs text-on-surface leading-relaxed whitespace-pre-line">{para.text}</p>
            </div>
          ))}
        </div>
      )}

      {/* Why it matches */}
      {judgment.whyItMatches && (
        <div className="px-5 pb-4 ml-11">
          <p className="text-xs font-semibold text-on-surface-variant uppercase tracking-wide mb-2">
            Why it matches your case
          </p>
          <p className="text-xs text-on-surface-variant leading-relaxed">{judgment.whyItMatches}</p>
        </div>
      )}

      {/* Legal issues */}
      {judgment.legalIssues.length > 0 && (
        <div className="px-5 pb-4 ml-11">
          <p className="text-xs font-semibold text-on-surface-variant uppercase tracking-wide mb-2">
            Legal Issues Addressed
          </p>
          <div className="flex flex-wrap gap-1.5">
            {judgment.legalIssues.map((issue) => (
              <span key={issue} className="text-xs px-2.5 py-1 rounded-full bg-surface-container text-on-surface-variant">
                {issue}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Action bar */}
      <div className="flex items-center gap-2 px-5 py-3.5 border-t border-surface-container-high bg-surface-container-lowest/50">
        <button
          onClick={() => bookmarkMutation.mutate()}
          disabled={judgment.bookmarked || bookmarkMutation.isPending}
          className={cn(
            'flex items-center gap-1.5 text-xs font-medium px-3 h-7 rounded-lg transition-colors',
            judgment.bookmarked
              ? 'text-primary bg-primary/10 cursor-default'
              : 'text-on-surface-variant hover:bg-surface-container hover:text-primary'
          )}
        >
          <Bookmark size={12} className={judgment.bookmarked ? 'fill-primary text-primary' : ''} />
          {judgment.bookmarked ? 'Saved' : 'Save'}
        </button>

        <button
          onClick={() => {
            navigate(`/jurisconsult?sessionId=${sessionId}&precedentId=${judgment.id}`);
          }}
          className="flex items-center gap-1.5 text-xs font-semibold px-3 h-7 rounded-lg text-primary bg-primary/10 hover:bg-primary/20 transition-all border border-primary/20 hover:scale-[1.02]"
          title="Analyze this precedent in JurisConsult AI Copilot"
        >
          <Sparkles size={12} className="text-primary" />
          <span>Ask in Chatbot</span>
        </button>

        <a
          href={judgment.indianKanoonUrl}
          target="_blank"
          rel="noreferrer noopener"
          className="ml-auto flex items-center gap-1.5 text-xs font-semibold px-4 h-7 rounded-lg text-primary bg-primary/8 hover:bg-primary/15 transition-colors"
        >
          <ExternalLink size={11} />
          {judgment.source === 'case_index' ? 'Find on Indian Kanoon' : 'Open on Indian Kanoon'}
        </a>
      </div>
    </motion.div>
  );
}

// ── Progress bar (for in-progress sessions opened directly) ── //
function StatusBanner({ status }: { status: ResearchStatus }) {
  const progress = RESEARCH_STATUS_PROGRESS[status];
  if (status === 'complete' || status === 'error' || status === 'idle') return null;

  return (
    <div className="mb-6 p-4 rounded-xl bg-primary/5 border border-primary/20">
      <div className="flex items-center gap-3 mb-3">
        <motion.div
          animate={{ rotate: 360 }}
          transition={{ duration: 2, repeat: Infinity, ease: 'linear' }}
          className="w-4 h-4 rounded-full border-2 border-primary border-t-transparent"
        />
        <p className="text-sm font-medium text-on-surface">
          {RESEARCH_STATUS_MESSAGES[status]}
        </p>
        <span className="ml-auto text-xs font-semibold text-primary">{progress}%</span>
      </div>
      <div className="w-full h-1.5 rounded-full bg-primary/10 overflow-hidden">
        <motion.div
          className="h-full rounded-full bg-primary"
          animate={{ width: `${progress}%` }}
          transition={{ duration: 0.5 }}
        />
      </div>
    </div>
  );
}

// ── Main Page ──────────────────────────────────────────────── //
export function ResearchDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();

  // Active tab lives in the URL (?tab=…) so Back/Forward move between tabs and tab links can be shared.
  type ResearchTab = 'judgments' | 'heatmap' | 'ragChat' | 'network' | 'adverse' | 'compare';
  const TABS: ResearchTab[] = ['judgments', 'heatmap', 'ragChat', 'network', 'adverse', 'compare'];
  const [tabParams, setTabParams] = useSearchParams();
  const tabParam = tabParams.get('tab') as ResearchTab | null;
  const activeTab: ResearchTab = tabParam && TABS.includes(tabParam) ? tabParam : 'judgments';
  const setActiveTab = (tab: ResearchTab) => {
    const next = new URLSearchParams(tabParams);
    if (tab === 'judgments') next.delete('tab');
    else next.set('tab', tab);
    setTabParams(next);
  };
  const [isMemoOpen, setIsMemoOpen] = useState(false);

  const { data: session, isLoading, error } = useQuery({
    queryKey: queryKeys.research.detail(id!),
    queryFn: () => researchApi.getSession(id!),
    enabled: !!id,
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      if (status && !['complete', 'error'].includes(status)) return 3000;
      return false;
    },
  });

  if (isLoading) return <DetailSkeleton />;

  if (error || !session) {
    return (
      <div className="max-w-2xl mx-auto p-8 text-center">
        <AlertCircle size={32} className="text-danger mx-auto mb-4" />
        <h2 className="text-lg font-semibold text-on-surface mb-2">Session not found</h2>
        <p className="text-sm text-on-surface-variant mb-6">
          This research session may have been deleted or you don't have access.
        </p>
        <button
          onClick={() => navigate('/history')}
          className="inline-flex items-center gap-2 px-5 h-9 rounded-xl bg-primary text-white text-sm font-semibold"
        >
          <ArrowLeft size={14} /> Back to History
        </button>
      </div>
    );
  }

  const { judgments = [], aiAnalysis, status } = session;

  return (
    <div className="max-w-5xl mx-auto p-6 md:p-8 pb-24 md:pb-8">
      {/* Back + header */}
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.3 }}
        className="mb-6"
      >
        <button
          onClick={() => navigate('/history')}
          className="flex items-center gap-1.5 text-xs font-medium text-on-surface-variant hover:text-on-surface transition-colors mb-4"
        >
          <ArrowLeft size={13} /> Research History
        </button>

        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1
              className="text-xl font-bold text-on-surface mb-1 leading-tight"
              style={{ fontFamily: 'var(--font-display)' }}
            >
              {session.title}
            </h1>
            <div className="flex items-center gap-3 text-xs text-on-surface-variant">
              <span className="flex items-center gap-1">
                <Clock size={11} />
                {formatRelativeDate(session.createdAt)}
              </span>
              {status === 'complete' && (
                <span className="flex items-center gap-1 text-success font-medium">
                  <CheckCircle2 size={11} />
                  {judgments.length} judgments found
                </span>
              )}
            </div>
          </div>

          {/* Actions: Legal Draft & Court Written Submissions */}
          <div className="flex items-center gap-2 flex-wrap">
            <button
              onClick={() => navigate(`/drafts?sessionId=${session.id}`)}
              className="flex items-center gap-2 px-3.5 py-2 rounded-xl bg-surface-container border border-outline-variant text-on-surface text-xs md:text-sm font-semibold hover:bg-surface-container-high active:scale-95 transition-all shadow-xs flex-shrink-0"
            >
              <FileDown size={15} className="text-emerald-500" />
              <span>Generate Legal Draft</span>
            </button>
            <button
              onClick={() => setIsMemoOpen(true)}
              className="flex items-center gap-2 px-4 py-2 rounded-xl bg-gradient-to-r from-primary to-indigo-600 text-white text-xs md:text-sm font-semibold hover:shadow-lg hover:shadow-primary/25 active:scale-95 transition-all shadow-sm flex-shrink-0"
            >
              <FileText size={15} />
              <span>Court Written Submissions</span>
            </button>
          </div>
        </div>
      </motion.div>

      {/* Progress banner for in-flight sessions */}
      <AnimatePresence>
        {status !== 'complete' && status !== 'error' && status !== 'idle' && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
          >
            <StatusBanner status={status} />
          </motion.div>
        )}
      </AnimatePresence>

      {/* Error state */}
      {status === 'error' && (
        <div className="mb-6 p-4 rounded-xl bg-danger-bg border border-red-200 flex items-center gap-3">
          <AlertCircle size={16} className="text-danger flex-shrink-0" />
          <p className="text-sm text-danger">
            {session.errorMessage ?? 'An error occurred during this research session.'}
          </p>
        </div>
      )}

      {/* ── View Mode Navigation Tabs ───────────────────────── */}
      <div className="flex flex-wrap items-center gap-1.5 p-1 rounded-2xl bg-surface-container border border-outline-variant text-xs mb-6 w-fit shadow-sm">
        <button
          onClick={() => setActiveTab('judgments')}
          className={cn(
            'flex items-center gap-2 px-4 py-2 rounded-xl font-medium transition-all',
            activeTab === 'judgments'
              ? 'bg-surface text-primary font-bold shadow-sm'
              : 'text-on-surface-variant hover:text-on-surface'
          )}
        >
          <Scale size={14} />
          <span>Controlling Precedents ({judgments.length})</span>
        </button>
        <button
          onClick={() => setActiveTab('heatmap')}
          className={cn(
            'flex items-center gap-2 px-4 py-2 rounded-xl font-medium transition-all',
            activeTab === 'heatmap'
              ? 'bg-surface text-primary font-bold shadow-sm'
              : 'text-on-surface-variant hover:text-on-surface'
          )}
        >
          <LayoutGrid size={14} />
          <span>5D Similarity Heatmap</span>
        </button>
        <button
          onClick={() => setActiveTab('ragChat')}
          className={cn(
            'flex items-center gap-2 px-4 py-2 rounded-xl font-medium transition-all',
            activeTab === 'ragChat'
              ? 'bg-surface text-primary font-bold shadow-sm'
              : 'text-on-surface-variant hover:text-on-surface'
          )}
        >
          <MessageSquare size={14} />
          <span>Precedent RAG Chat</span>
        </button>
        <button
          onClick={() => setActiveTab('network')}
          className={cn(
            'flex items-center gap-2 px-4 py-2 rounded-xl font-medium transition-all',
            activeTab === 'network'
              ? 'bg-surface text-primary font-bold shadow-sm'
              : 'text-on-surface-variant hover:text-on-surface'
          )}
        >
          <GitBranch size={14} />
          <span>Citation Network</span>
        </button>
        <button
          onClick={() => setActiveTab('adverse')}
          className={cn(
            'flex items-center gap-2 px-4 py-2 rounded-xl font-medium transition-all',
            activeTab === 'adverse'
              ? 'bg-surface text-primary font-bold shadow-sm'
              : 'text-on-surface-variant hover:text-on-surface'
          )}
        >
          <ShieldAlert size={14} />
          <span>Adverse Precedents</span>
        </button>
        <button
          onClick={() => setActiveTab('compare')}
          className={cn(
            'flex items-center gap-2 px-4 py-2 rounded-xl font-medium transition-all',
            activeTab === 'compare'
              ? 'bg-surface text-primary font-bold shadow-sm'
              : 'text-on-surface-variant hover:text-on-surface'
          )}
        >
          <Columns3 size={14} />
          <span>Compare</span>
        </button>
      </div>

      {/* ── Tab 1: Classic Judgments & AI Insights ──────────── */}
      {activeTab === 'judgments' && (
        <div className="grid lg:grid-cols-3 gap-6">
          {/* Judgments */}
          <div className="lg:col-span-2 space-y-4">
            {judgments.length === 0 && status === 'complete' ? (
              <div className="card-surface rounded-xl p-10 text-center">
                <Scale size={24} className="text-outline mx-auto mb-3" />
                <p className="text-sm font-semibold text-on-surface mb-1">No matching judgments found</p>
                <p className="text-xs text-on-surface-variant">
                  Try rephrasing your case facts with more legal detail.
                </p>
              </div>
            ) : (
              judgments.map((j, i) => (
                <JudgmentDetailCard
                  key={j.id}
                  judgment={j}
                  sessionId={session.id}
                  rank={i + 1}
                />
              ))
            )}
          </div>

          {/* Right sidebar */}
          <div className="space-y-4">
            {/* Case facts preview */}
            {session.caseFacts && (
              <div className="card-surface rounded-xl p-4">
                <p className="text-xs font-semibold text-on-surface-variant uppercase tracking-wide mb-2">
                  Case Facts
                </p>
                <p className="text-xs text-on-surface leading-relaxed line-clamp-6">
                  {session.caseFacts}
                </p>
              </div>
            )}

            {/* PDF document */}
            {session.uploadedDocument && (
              <div className="card-surface rounded-xl p-4 flex items-center justify-between gap-3">
                <div className="flex items-center gap-3 min-w-0">
                  <div className="w-9 h-9 rounded-lg bg-primary/10 flex items-center justify-center flex-shrink-0">
                    <FileText size={16} className="text-primary" />
                  </div>
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-on-surface truncate">
                      {session.uploadedDocument.fileName}
                    </p>
                    <p className="text-xs text-on-surface-variant">
                      PDF document • {(session.uploadedDocument.fileSize / 1024).toFixed(0)} KB
                    </p>
                  </div>
                </div>
                <a
                  href={`${API_BASE_URL}/research/${session.id}/document/download`}
                  target="_blank"
                  rel="noreferrer"
                  className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-primary/10 hover:bg-primary/20 text-xs font-semibold text-primary transition-colors flex-shrink-0"
                >
                  <ExternalLink size={13} />
                  Open PDF
                </a>
              </div>
            )}

            {/* AI Analysis */}
            {aiAnalysis && <AnalysisPanel analysis={aiAnalysis} />}
          </div>
        </div>
      )}

      {/* ── Tab 2: Multidimensional Similarity Heatmap ──────── */}
      {activeTab === 'heatmap' && (
        <SimilarityHeatmap sessionId={session.id} />
      )}

      {/* ── Tab 3: Grounded Precedent RAG Chat ────────────────── */}
      {activeTab === 'ragChat' && (
        <SessionRAGChat sessionId={session.id} sessionTitle={session.title} />
      )}

      {activeTab === 'network' && <CitationNetworkPanel sessionId={session.id} judgments={judgments} />}
      {activeTab === 'adverse' && <AdversePrecedentsPanel sessionId={session.id} />}
      {activeTab === 'compare' && <ComparePanel sessionId={session.id} judgments={judgments} />}

      {/* ── Court-Ready Written Submissions Modal ───────────── */}
      <CourtMemoModal
        sessionId={session.id}
        sessionTitle={session.title}
        isOpen={isMemoOpen}
        onClose={() => setIsMemoOpen(false)}
      />
    </div>
  );
}
