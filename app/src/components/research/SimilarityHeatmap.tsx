import { useState, useMemo } from 'react';
import { useQuery } from '@tanstack/react-query';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Scale,
  Layers,
  BookOpen,
  GitCommit,
  ShieldCheck,
  ChevronDown,
  ChevronUp,
  ArrowUpDown,
  Sparkles,
  Info,
  LayoutGrid,
  BarChart3,
  ExternalLink,
} from 'lucide-react';
import { chatApi, type SimilarityMatrixResponse, type SimilarityMatrixRow } from '@/lib/api/chat.api';
import { cn } from '@/lib/utils/cn';

interface SimilarityHeatmapProps {
  sessionId: string;
}

type SortField = 'compositeScore' | 'factual' | 'statutory' | 'procedural' | 'relief' | 'ratio';

export function SimilarityHeatmap({ sessionId }: SimilarityHeatmapProps) {
  const [viewMode, setViewMode] = useState<'matrix' | 'bars'>('matrix');
  const [sortField, setSortField] = useState<SortField>('compositeScore');
  const [sortAsc, setSortAsc] = useState<boolean>(false);
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ['similarityMatrix', sessionId],
    queryFn: () => chatApi.getSimilarityMatrix(sessionId),
    enabled: !!sessionId,
    staleTime: 1000 * 60 * 10,
  });

  const sortedMatrix = useMemo(() => {
    if (!data?.matrix) return [];
    return [...data.matrix].sort((a, b) => {
      let valA: number;
      let valB: number;
      if (sortField === 'compositeScore') {
        valA = a.compositeScore;
        valB = b.compositeScore;
      } else {
        valA = a.scores[sortField] ?? -1; // unmeasured sorts last
        valB = b.scores[sortField] ?? -1;
      }
      return sortAsc ? valA - valB : valB - valA;
    });
  }, [data?.matrix, sortField, sortAsc]);

  const handleSort = (field: SortField) => {
    if (sortField === field) {
      setSortAsc(!sortAsc);
    } else {
      setSortField(field);
      setSortAsc(false);
    }
  };

  // Bands tuned for measured scores (lexical overlap rarely exceeds ~70 even for close matches).
  const getHeatBg = (score: number | null) => {
    if (score === null) return 'bg-transparent text-on-surface-variant border-dashed border-outline-variant';
    if (score >= 75) return 'bg-emerald-500/20 text-emerald-700 dark:text-emerald-400 border-emerald-500/30';
    if (score >= 55) return 'bg-teal-500/15 text-teal-700 dark:text-teal-400 border-teal-500/30';
    if (score >= 40) return 'bg-sky-500/15 text-sky-700 dark:text-sky-400 border-sky-500/30';
    if (score >= 25) return 'bg-amber-500/15 text-amber-700 dark:text-amber-400 border-amber-500/30';
    return 'bg-slate-500/10 text-slate-700 dark:text-slate-400 border-slate-500/20';
  };
  const fmtScore = (score: number | null) => (score === null ? 'n/a' : `${score}%`);

  if (isLoading) {
    return (
      <div className="card-surface rounded-2xl p-10 text-center flex flex-col items-center justify-center gap-3">
        <Sparkles size={24} className="text-primary animate-pulse" />
        <p className="text-sm font-semibold text-on-surface">Computing 5-dimensional jurisprudential similarity matrix...</p>
        <p className="text-xs text-on-surface-variant">
          Evaluating Factual, Statutory, Procedural, Relief, and Ratio Decidendi alignment.
        </p>
      </div>
    );
  }

  if (!data || data.matrix.length === 0) {
    return (
      <div className="card-surface rounded-2xl p-8 text-center text-on-surface-variant text-sm">
        No similarity data available for this research session.
      </div>
    );
  }

  return (
    <div className="card-surface rounded-2xl overflow-hidden border border-outline-variant shadow-sm space-y-0">
      {/* ── Header & View Toggle ──────────────────────────────── */}
      <div className="p-4 md:p-5 border-b border-outline-variant flex flex-wrap items-center justify-between gap-3 bg-surface-container/40">
        <div>
          <div className="flex items-center gap-2">
            <h3 className="text-sm font-bold text-on-surface flex items-center gap-2">
              <LayoutGrid size={16} className="text-primary" />
              Multidimensional Case Law Similarity Heatmap
            </h3>
            <span className="px-2 py-0.5 text-[10px] font-bold rounded-full bg-primary/10 text-primary uppercase">
              Explainable AI (XAI)
            </span>
          </div>
          <p className="text-xs text-on-surface-variant mt-0.5">
            Dissects overall similarity into 5 core jurisprudential dimensions. Click headers to sort or rows to inspect legal distinctions.
          </p>
          {data?.methodNote && (
            <p className="text-[11px] text-on-surface-variant/90 mt-1 max-w-3xl">
              <span className="font-semibold">How scores are measured:</span> {data.methodNote}
            </p>
          )}
        </div>

        {/* View Switcher */}
        <div className="flex items-center p-0.5 rounded-xl bg-surface-container border border-outline-variant text-xs">
          <button
            onClick={() => setViewMode('matrix')}
            className={cn(
              'flex items-center gap-1.5 px-3 py-1.5 rounded-lg font-medium transition-all',
              viewMode === 'matrix' ? 'bg-surface text-primary shadow-sm font-semibold' : 'text-on-surface-variant hover:text-on-surface'
            )}
          >
            <LayoutGrid size={13} /> Heatmap Grid
          </button>
          <button
            onClick={() => setViewMode('bars')}
            className={cn(
              'flex items-center gap-1.5 px-3 py-1.5 rounded-lg font-medium transition-all',
              viewMode === 'bars' ? 'bg-surface text-primary shadow-sm font-semibold' : 'text-on-surface-variant hover:text-on-surface'
            )}
          >
            <BarChart3 size={13} /> Dimension Bars
          </button>
        </div>
      </div>

      {/* ── Dimension Legend Banner ──────────────────────────── */}
      <div className="px-4 py-2.5 bg-surface-container-low border-b border-outline-variant/60 flex flex-wrap items-center gap-4 text-[11px] text-on-surface-variant">
        <span className="font-semibold text-on-surface flex items-center gap-1">
          <Info size={12} /> Dimensions:
        </span>
        <span className="flex items-center gap-1">
          <Layers size={11} className="text-indigo-500" /> Facts (25%)
        </span>
        <span className="flex items-center gap-1">
          <BookOpen size={11} className="text-teal-500" /> Statutory (25%)
        </span>
        <span className="flex items-center gap-1">
          <GitCommit size={11} className="text-amber-500" /> Procedural (15%)
        </span>
        <span className="flex items-center gap-1">
          <ShieldCheck size={11} className="text-emerald-500" /> Relief (15%)
        </span>
        <span className="flex items-center gap-1">
          <Scale size={11} className="text-rose-500" /> Ratio (20%)
        </span>
      </div>

      {/* ── View 1: Heatmap Grid ──────────────────────────────── */}
      {viewMode === 'matrix' ? (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="bg-surface-container/70 border-b border-outline-variant text-on-surface-variant font-semibold">
                <th className="p-3 pl-5 w-1/3">Retrieved Precedent</th>
                <th
                  onClick={() => handleSort('compositeScore')}
                  className="p-3 text-center cursor-pointer hover:bg-surface-container transition-colors select-none"
                >
                  <span className="inline-flex items-center gap-1 text-primary font-bold">
                    Composite <ArrowUpDown size={11} />
                  </span>
                </th>
                <th
                  onClick={() => handleSort('factual')}
                  className="p-3 text-center cursor-pointer hover:bg-surface-container transition-colors select-none"
                >
                  <span className="inline-flex items-center gap-1">
                    Factual (25%) <ArrowUpDown size={11} />
                  </span>
                </th>
                <th
                  onClick={() => handleSort('statutory')}
                  className="p-3 text-center cursor-pointer hover:bg-surface-container transition-colors select-none"
                >
                  <span className="inline-flex items-center gap-1">
                    Statute (25%) <ArrowUpDown size={11} />
                  </span>
                </th>
                <th
                  onClick={() => handleSort('procedural')}
                  className="p-3 text-center cursor-pointer hover:bg-surface-container transition-colors select-none"
                >
                  <span className="inline-flex items-center gap-1">
                    Posture (15%) <ArrowUpDown size={11} />
                  </span>
                </th>
                <th
                  onClick={() => handleSort('relief')}
                  className="p-3 text-center cursor-pointer hover:bg-surface-container transition-colors select-none"
                >
                  <span className="inline-flex items-center gap-1">
                    Relief (15%) <ArrowUpDown size={11} />
                  </span>
                </th>
                <th
                  onClick={() => handleSort('ratio')}
                  className="p-3 text-center cursor-pointer hover:bg-surface-container transition-colors select-none"
                >
                  <span className="inline-flex items-center gap-1">
                    Ratio (20%) <ArrowUpDown size={11} />
                  </span>
                </th>
                <th className="p-3 pr-5 text-right w-10">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-outline-variant">
              {sortedMatrix.map((row) => {
                const isExpanded = expandedId === row.judgmentId;
                return (
                  <>
                    <tr
                      key={row.judgmentId}
                      onClick={() => setExpandedId(isExpanded ? null : row.judgmentId)}
                      className={cn(
                        'hover:bg-surface-container-high/40 cursor-pointer transition-colors',
                        isExpanded && 'bg-surface-container-low'
                      )}
                    >
                      <td className="p-3 pl-5">
                        <p className="font-semibold text-on-surface line-clamp-1">{row.title}</p>
                        <p className="text-[11px] text-on-surface-variant">
                          {row.court} • {row.citation}
                        </p>
                      </td>

                      {/* Composite */}
                      <td className="p-3 text-center">
                        <span className="inline-flex items-center justify-center px-2.5 py-1 rounded-lg font-bold text-xs bg-primary/10 text-primary border border-primary/20">
                          {row.compositeScore}%
                        </span>
                      </td>

                      {/* Factual */}
                      <td className="p-3 text-center">
                        <span className={cn('inline-flex items-center justify-center px-2 py-0.5 rounded-md font-semibold text-[11px] border', getHeatBg(row.scores.factual))}>
                          {fmtScore(row.scores.factual)}
                        </span>
                      </td>

                      {/* Statutory */}
                      <td className="p-3 text-center">
                        <span className={cn('inline-flex items-center justify-center px-2 py-0.5 rounded-md font-semibold text-[11px] border', getHeatBg(row.scores.statutory))}>
                          {fmtScore(row.scores.statutory)}
                        </span>
                      </td>

                      {/* Procedural */}
                      <td className="p-3 text-center">
                        <span className={cn('inline-flex items-center justify-center px-2 py-0.5 rounded-md font-semibold text-[11px] border', getHeatBg(row.scores.procedural))}>
                          {fmtScore(row.scores.procedural)}
                        </span>
                      </td>

                      {/* Relief */}
                      <td className="p-3 text-center">
                        <span className={cn('inline-flex items-center justify-center px-2 py-0.5 rounded-md font-semibold text-[11px] border', getHeatBg(row.scores.relief))}>
                          {fmtScore(row.scores.relief)}
                        </span>
                      </td>

                      {/* Ratio */}
                      <td className="p-3 text-center">
                        <span className={cn('inline-flex items-center justify-center px-2 py-0.5 rounded-md font-semibold text-[11px] border', getHeatBg(row.scores.ratio))}>
                          {fmtScore(row.scores.ratio)}
                        </span>
                      </td>

                      {/* Expand Arrow */}
                      <td className="p-3 pr-5 text-right text-on-surface-variant">
                        {isExpanded ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
                      </td>
                    </tr>

                    {/* Expandable Explanation Drawer */}
                    {isExpanded && (
                      <tr className="bg-surface-container-lowest">
                        <td colSpan={8} className="p-4 pl-5 pr-5 border-t border-outline-variant/60">
                          <motion.div
                            initial={{ opacity: 0, height: 0 }}
                            animate={{ opacity: 1, height: 'auto' }}
                            exit={{ opacity: 0, height: 0 }}
                            className="space-y-3"
                          >
                            <div className="flex items-start justify-between gap-4">
                              <div>
                                <h4 className="font-bold text-xs uppercase tracking-wider text-primary">
                                  Explainable Jurisprudential Distinction
                                </h4>
                                <p className="text-xs text-on-surface mt-1 leading-relaxed">
                                  {row.keyDistinction}
                                </p>
                                {row.evidence && (
                                  <p className="text-[11px] text-on-surface-variant mt-1.5">
                                    {row.evidence.sharedProvisions?.length > 0 && (
                                      <>Shared provisions: <span className="font-mono">{row.evidence.sharedProvisions.join(', ')}</span> · </>
                                    )}
                                    Method: {row.evidence.method === 'embedding-v1' ? 'semantic (facts ↔ FACTS, issues ↔ RATIO)' : 'lexical overlap'}
                                  </p>
                                )}
                              </div>
                              <span className="px-2.5 py-1 rounded-full text-[10px] font-bold bg-secondary/10 text-secondary whitespace-nowrap">
                                Controlling Ratio Score: {fmtScore(row.scores.ratio)}
                              </span>
                            </div>

                            {/* Mini bar gauges */}
                            <div className="grid grid-cols-2 md:grid-cols-5 gap-3 pt-2">
                              {Object.entries(row.scores).map(([dim, score]) => (
                                <div key={dim} className="p-2.5 rounded-lg bg-surface border border-outline-variant space-y-1">
                                  <div className="flex justify-between text-[10px] font-semibold text-on-surface-variant uppercase">
                                    <span>{dim}</span>
                                    <span className="text-on-surface">{score}%</span>
                                  </div>
                                  <div className="w-full h-1.5 rounded-full bg-surface-container overflow-hidden">
                                    <div
                                      className="h-full rounded-full bg-primary"
                                      style={{ width: `${score}%` }}
                                    />
                                  </div>
                                </div>
                              ))}
                            </div>
                          </motion.div>
                        </td>
                      </tr>
                    )}
                  </>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : (
        /* ── View 2: Detailed Bar Comparison ─────────────────── */
        <div className="p-4 md:p-6 space-y-6">
          {sortedMatrix.map((row) => (
            <div key={row.judgmentId} className="p-4 rounded-xl bg-surface-container-low border border-outline-variant space-y-3">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h4 className="text-sm font-bold text-on-surface">{row.title}</h4>
                  <p className="text-xs text-on-surface-variant">{row.court} • {row.citation}</p>
                </div>
                <div className="text-right">
                  <span className="text-base font-bold text-primary">{row.compositeScore}%</span>
                  <p className="text-[10px] text-on-surface-variant uppercase font-semibold">Weighted Match</p>
                </div>
              </div>

              {/* Progress bars */}
              <div className="space-y-2 pt-1 text-xs">
                {[
                  { label: 'Factual Overlap (25%)', score: row.scores.factual, color: 'bg-indigo-500' },
                  { label: 'Statutory Alignment (25%)', score: row.scores.statutory, color: 'bg-teal-500' },
                  { label: 'Procedural Posture (15%)', score: row.scores.procedural, color: 'bg-amber-500' },
                  { label: 'Relief Congruence (15%)', score: row.scores.relief, color: 'bg-emerald-500' },
                  { label: 'Binding Ratio Applicability (20%)', score: row.scores.ratio, color: 'bg-rose-500' },
                ].map((item) => (
                  <div key={item.label} className="space-y-0.5">
                    <div className="flex justify-between text-[11px] text-on-surface-variant">
                      <span>{item.label}</span>
                      <span className="font-semibold text-on-surface">{fmtScore(item.score)}</span>
                    </div>
                    <div className="w-full h-1.5 rounded-full bg-surface-container overflow-hidden">
                      <div
                        className={cn('h-full rounded-full', item.color)}
                        style={{ width: `${item.score ?? 0}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>

              <p className="text-xs text-on-surface-variant pt-1 border-t border-outline-variant/60">
                <span className="font-semibold text-on-surface">Distinction:</span> {row.keyDistinction}
              </p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
