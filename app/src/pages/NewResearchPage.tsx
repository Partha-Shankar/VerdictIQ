import { useState, useCallback, useEffect } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Upload, FileText, X, AlertCircle,
  Sparkles, Scale, Tag, BookOpen, Search, Bookmark
} from 'lucide-react';
import { toast } from 'sonner';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { researchApi } from '@/lib/api/research.api';
import { bookmarksApi } from '@/lib/api/bookmarks.api';
import { useSSEResearch } from '@/hooks/useSSEResearch';
import { queryKeys } from '@/lib/query/queryClient';
import { caseFactsSchema, type CaseFactsFormValues, validatePdfFile } from '@/lib/utils/schemas';
import { formatFileSize, getSimilarityColor, formatSimilarityScore, formatDate } from '@/lib/utils/format';
import { cn } from '@/lib/utils/cn';
import type { AIAnalysis, Judgment } from '@/types';
import { RESEARCH_STATUS_MESSAGES } from '@/types';

// ── AI Progress Overlay ─────────────────────────────────────── //
const PROGRESS_STEPS = [
  { key: 'understanding', label: 'Understanding your case' },
  { key: 'extracting',    label: 'Extracting legal issues' },
  { key: 'querying',      label: 'Generating search query' },
  { key: 'searching',     label: 'Searching case index & Indian Kanoon' },
  { key: 'retrieving',    label: 'Retrieving judgments' },
  { key: 'ranking',       label: 'Ranking precedents' },
  { key: 'summarizing',   label: 'Generating AI summaries' },
];

function AIProgressOverlay({
  message,
  progress,
  status,
}: {
  message: string;
  progress: number;
  status: string;
}) {
  const currentStepIndex = PROGRESS_STEPS.findIndex((s) => s.key === status);

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="absolute inset-0 z-20 flex items-center justify-center bg-surface-container-lowest/95 backdrop-blur-sm rounded-2xl"
    >
      <div className="w-full max-w-sm px-8 py-10 text-center">
        {/* Animated icon container */}
        <div className="relative w-16 h-16 mx-auto mb-6">
          <motion.div
            className="absolute inset-0 rounded-2xl bg-primary/20"
            animate={{ scale: [1, 1.2, 1] }}
            transition={{ duration: 2, repeat: Infinity }}
          />
          <div className="absolute inset-2 rounded-xl bg-primary/10 flex items-center justify-center">
            <Sparkles size={20} className="text-primary" />
          </div>
        </div>

        {/* Current message */}
        <AnimatePresence mode="wait">
          <motion.p
            key={message}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6 }}
            transition={{ duration: 0.25 }}
            className="text-sm font-semibold text-on-surface mb-5"
          >
            {message}
          </motion.p>
        </AnimatePresence>

        {/* Progress bar */}
        <div className="w-full h-1.5 rounded-sm bg-surface-container overflow-hidden mb-6">
          <motion.div
            className="h-full rounded-sm bg-primary"
            animate={{ width: `${progress}%` }}
            transition={{ duration: 0.5, ease: 'easeOut' }}
          />
        </div>

        {/* Step indicators */}
        <div className="space-y-1.5">
          {PROGRESS_STEPS.map((step, i) => {
            const isDone = i < currentStepIndex;
            const isCurrent = i === currentStepIndex;
            return (
              <div
                key={step.key}
                className={cn(
                  'flex items-center gap-2.5 text-xs transition-opacity duration-300',
                  isCurrent ? 'opacity-100' : isDone ? 'opacity-60' : 'opacity-25'
                )}
              >
                <div className={cn(
                  'w-4 h-4 rounded-full flex items-center justify-center flex-shrink-0',
                  isDone ? 'bg-success/20' : isCurrent ? 'bg-primary/20' : 'bg-surface-container'
                )}>
                  {isDone ? (
                    <svg width="8" height="8" viewBox="0 0 8 8" fill="none">
                      <path d="M1 4L3 6L7 2" stroke="var(--color-success)" strokeWidth="1.5" strokeLinecap="round" />
                    </svg>
                  ) : (
                    <div className={cn(
                      'w-1.5 h-1.5 rounded-full',
                      isCurrent ? 'bg-primary' : 'bg-outline-variant'
                    )} />
                  )}
                </div>
                <span className={cn(
                  'font-medium',
                  isCurrent ? 'text-on-surface' : 'text-on-surface-variant'
                )}>
                  {step.label}
                </span>
                {isCurrent && (
                  <motion.span
                    animate={{ opacity: [1, 0.3, 1] }}
                    transition={{ duration: 1.2, repeat: Infinity }}
                    className="text-primary"
                  >
                    •••
                  </motion.span>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </motion.div>
  );
}

// ── File Drop Zone ─────────────────────────────────────────── //
function FileDropZone({
  file,
  onFile,
  onClear,
  disabled,
}: {
  file: File | null;
  onFile: (f: File) => void;
  onClear: () => void;
  disabled?: boolean;
}) {
  const [isDragging, setIsDragging] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleFile = useCallback((f: File) => {
    const err = validatePdfFile(f);
    if (err) { setError(err); return; }
    setError(null);
    onFile(f);
  }, [onFile]);

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    const f = e.dataTransfer.files[0];
    if (f) handleFile(f);
  }, [handleFile]);

  if (file) {
    return (
      <div className="flex items-center gap-3 p-3 rounded-xl border border-outline-variant bg-surface-container-low">
        <div className="w-9 h-9 rounded-lg bg-primary/10 flex items-center justify-center flex-shrink-0">
          <FileText size={16} className="text-primary" />
        </div>
        <div className="flex-1 min-w-0">
          <p className="text-sm font-medium text-on-surface truncate">{file.name}</p>
          <p className="text-xs text-on-surface-variant">{formatFileSize(file.size)}</p>
        </div>
        {!disabled && (
          <button onClick={onClear} className="text-outline hover:text-danger transition-colors p-1" aria-label="Remove file">
            <X size={15} />
          </button>
        )}
      </div>
    );
  }

  return (
    <div>
      <label
        htmlFor="pdf-upload"
        onDragOver={(e) => { e.preventDefault(); setIsDragging(true); }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={handleDrop}
        className={cn(
          'flex flex-col items-center justify-center gap-3 p-5 rounded-xl border-2 border-dashed',
          'cursor-pointer transition-all duration-200',
          disabled ? 'opacity-40 cursor-not-allowed' : 'hover:border-primary hover:bg-primary/4',
          isDragging ? 'border-primary bg-primary/8 scale-[1.01]' : 'border-outline-variant'
        )}
      >
        <div className="w-10 h-10 rounded-xl bg-surface-container flex items-center justify-center">
          <Upload size={18} className={isDragging ? 'text-primary' : 'text-on-surface-variant'} />
        </div>
        <div className="text-center">
          <p className="text-sm font-medium text-on-surface">
            {isDragging ? 'Drop your PDF here' : 'Upload PDF'}
          </p>
          <p className="text-xs text-on-surface-variant mt-0.5">
            Drag & drop or click · PDF only · Max 10 MB
          </p>
        </div>
        <input
          id="pdf-upload"
          type="file"
          accept="application/pdf"
          className="hidden"
          disabled={disabled}
          onChange={(e) => { const f = e.target.files?.[0]; if (f) handleFile(f); }}
        />
      </label>
      {error && (
        <div className="flex items-center gap-2 mt-2 text-xs text-danger">
          <AlertCircle size={12} />
          {error}
        </div>
      )}
    </div>
  );
}

// ── AI Insights Panel ──────────────────────────────────────── //
function AIInsightsPanel({ analysis }: { analysis: AIAnalysis | null }) {
  if (!analysis) {
    return (
      <div className="h-full flex flex-col items-center justify-center text-center p-6">
        <div className="w-12 h-12 rounded-2xl bg-surface-container flex items-center justify-center mb-4">
          <Sparkles size={18} className="text-on-surface-variant" />
        </div>
        <h3 className="text-sm font-semibold text-on-surface mb-1.5">AI Case Understanding</h3>
        <p className="text-xs text-on-surface-variant leading-relaxed max-w-[200px]">
          Submit your case facts and the AI will extract legal issues, acts, sections, and keywords.
        </p>
      </div>
    );
  }

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      className="p-4 space-y-5 overflow-y-auto h-full"
    >
      {/* Case Type */}
      <div>
        <p className="text-xs font-semibold uppercase tracking-wider text-on-surface-variant mb-1.5 flex items-center gap-1.5">
          <Scale size={11} /> Case Type
        </p>
        <span className="inline-flex px-2.5 py-1 rounded-md text-xs font-semibold bg-primary/10 text-primary border border-primary/20">
          {analysis.caseType}
        </span>
      </div>

      {/* Legal Issues */}
      <div>
        <p className="text-xs font-semibold uppercase tracking-wider text-on-surface-variant mb-2 flex items-center gap-1.5">
          <AlertCircle size={11} /> Legal Issues
        </p>
        <ul className="space-y-1.5">
          {analysis.legalIssues.map((issue, i) => (
            <li key={i} className="flex items-start gap-2 text-xs text-on-surface">
              <span className="w-4 h-4 rounded-md bg-surface-container-high flex items-center justify-center flex-shrink-0 text-[10px] font-bold text-on-surface-variant mt-0.5">
                {i + 1}
              </span>
              {issue}
            </li>
          ))}
        </ul>
      </div>

      {/* Acts */}
      <div>
        <p className="text-xs font-semibold uppercase tracking-wider text-on-surface-variant mb-2 flex items-center gap-1.5">
          <BookOpen size={11} /> Relevant Acts
        </p>
        <div className="flex flex-wrap gap-1.5">
          {analysis.relevantActs.map((act) => (
            <span key={act} className="text-xs px-2 py-0.5 rounded-md bg-secondary/10 text-secondary font-medium border border-secondary/20">
              {act}
            </span>
          ))}
        </div>
      </div>

      {/* Sections */}
      <div>
        <p className="text-xs font-semibold uppercase tracking-wider text-on-surface-variant mb-2 flex items-center gap-1.5">
          <FileText size={11} /> Sections
        </p>
        <div className="flex flex-wrap gap-1.5">
          {analysis.relevantSections.map((sec) => (
            <span key={sec} className="text-xs px-2 py-0.5 rounded-md bg-surface-container-high text-on-surface-variant font-medium border border-surface-container-highest">
              {sec}
            </span>
          ))}
        </div>
      </div>

      {/* Keywords */}
      <div>
        <p className="text-xs font-semibold uppercase tracking-wider text-on-surface-variant mb-2 flex items-center gap-1.5">
          <Tag size={11} /> Keywords
        </p>
        <div className="flex flex-wrap gap-1.5">
          {analysis.keywords.map((kw) => (
            <span key={kw} className="text-xs px-2 py-0.5 rounded-md border border-outline-variant text-on-surface-variant">
              {kw}
            </span>
          ))}
        </div>
      </div>

      {/* Search Query */}
      <div>
        <p className="text-xs font-semibold uppercase tracking-wider text-on-surface-variant mb-2 flex items-center gap-1.5">
          <Search size={11} /> Optimized Search Query
        </p>
        <div className="p-2.5 rounded-lg bg-surface-container text-xs font-mono text-on-surface leading-relaxed">
          {analysis.optimizedQuery}
        </div>
      </div>
    </motion.div>
  );
}



function JudgmentCard({ judgment, sessionId }: { judgment: Judgment; sessionId: string }) {
  const [expanded, setExpanded] = useState(false);
  const [bookmarking, setBookmarking] = useState(false);
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  const handleBookmark = async () => {
    setBookmarking(true);
    try {
      if (judgment.bookmarked) {
        // Removing needs the bookmark record, which lives on the Bookmarks page — offer it, don't force it.
        toast('Already in your bookmarks', {
          action: { label: 'Open bookmarks', onClick: () => navigate('/bookmarks') },
        });
      } else {
        await bookmarksApi.add({ sessionId, judgmentId: judgment.id });
        toast.success('Judgment bookmarked');
        void queryClient.invalidateQueries({ queryKey: ['bookmarks'] });
      }
    } catch {
      toast.error('Failed to bookmark');
    } finally {
      setBookmarking(false);
    }
  };

  const handleCopyCitation = async () => {
    try {
      await navigator.clipboard.writeText(judgment.citation);
      toast.success('Citation copied to clipboard');
    } catch {
      toast.error('Could not copy citation');
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3, ease: [0.16, 1, 0.3, 1] }}
      className="card-surface card-surface-hover rounded-xl overflow-hidden"
    >
      {/* Header */}
      <div className="p-4 pb-3">
        <div className="flex items-start gap-3 mb-2.5">
          <div className="flex-1 min-w-0">
            <h3 className="text-sm font-semibold text-on-surface leading-snug line-clamp-2 mb-1">
              {judgment.title}
            </h3>
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-xs px-2.5 py-0.5 rounded-md bg-surface-container text-on-surface-variant font-medium border border-surface-container-high">
                {judgment.court}
              </span>
              <span className="text-xs text-outline">{formatDate(judgment.decisionDate)}</span>
            </div>
          </div>
          {/* Similarity ring */}
          <div className={cn(
            'flex-shrink-0 text-center px-2.5 py-1 rounded-lg',
            getSimilarityColor(judgment.similarityScore)
          )}>
            <p className="text-lg font-bold leading-none" style={{ fontFamily: 'var(--font-display)' }}>
              {formatSimilarityScore(judgment.similarityScore)}
            </p>
            <p className="text-[9px] uppercase tracking-wide font-semibold mt-0.5 opacity-70">match</p>
          </div>
        </div>

        {/* Citation */}
        <p className="text-xs text-on-surface-variant font-mono bg-surface-container px-2 py-1 rounded-lg truncate">
          {judgment.citation}
        </p>
      </div>

      {/* AI Summary */}
      <div className="px-4 pb-3">
        <p className="text-xs font-semibold text-on-surface-variant uppercase tracking-wide mb-1.5">
          AI Summary
        </p>
        <p className={cn(
          'text-xs text-on-surface leading-relaxed',
          !expanded && 'line-clamp-3'
        )}>
          {judgment.aiSummary}
        </p>
        {judgment.aiSummary.length > 200 && (
          <button
            onClick={() => setExpanded((p) => !p)}
            className="text-xs text-primary font-medium hover:underline mt-1"
          >
            {expanded ? 'Show less' : 'Show more'}
          </button>
        )}
      </div>

      {/* Why it matches */}
      {judgment.whyItMatches && (
        <div className="px-4 pb-3">
          <p className="text-xs font-semibold text-on-surface-variant uppercase tracking-wide mb-1.5">
            Why it matches
          </p>
          <p className="text-xs text-on-surface-variant leading-relaxed line-clamp-2">
            {judgment.whyItMatches}
          </p>
        </div>
      )}

      {/* Actions */}
      <div className="px-4 pb-4 flex items-center gap-2 border-t border-surface-container pt-3">
        <button
          onClick={handleBookmark}
          disabled={bookmarking}
          className={cn(
            'flex items-center gap-1.5 text-xs font-medium px-3 h-7 rounded-lg transition-colors',
            judgment.bookmarked
              ? 'text-primary bg-primary/10 hover:bg-primary/20'
              : 'text-on-surface-variant hover:bg-surface-container'
          )}
        >
          <Bookmark size={12} className={judgment.bookmarked ? 'fill-primary' : ''} />
          {judgment.bookmarked ? 'Saved' : 'Save'}
        </button>

        <button
          onClick={handleCopyCitation}
          className="flex items-center gap-1.5 text-xs font-medium px-3 h-7 rounded-lg text-on-surface-variant hover:bg-surface-container transition-colors"
        >
          <FileText size={12} />
          Copy citation
        </button>

        <a
          href={judgment.indianKanoonUrl}
          target="_blank"
          rel="noreferrer noopener"
          className="ml-auto flex items-center gap-1.5 text-xs font-semibold px-3 h-7 rounded-lg text-primary bg-primary/8 hover:bg-primary/15 transition-colors"
        >
          Open judgment ↗
        </a>
      </div>
    </motion.div>
  );
}

// ── NEW RESEARCH PAGE ──────────────────────────────────────── //

const FACTS_DRAFT_KEY = 'vq.research.factsDraft';
function readFactsDraft(): string {
  try {
    return sessionStorage.getItem(FACTS_DRAFT_KEY) ?? '';
  } catch {
    return '';
  }
}
function writeFactsDraft(value: string): void {
  try {
    if (value) sessionStorage.setItem(FACTS_DRAFT_KEY, value);
    else sessionStorage.removeItem(FACTS_DRAFT_KEY);
  } catch {
    /* storage unavailable */
  }
}

export function NewResearchPage() {
  const navigate = useNavigate();
  // The running/finished session lives in the URL (?session=…), so leaving the page and coming
  // back with the browser's Back button restores the progress or results instead of a blank form.
  const [searchParams, setSearchParams] = useSearchParams();
  const sessionId = searchParams.get('session');
  const setSessionId = useCallback(
    (id: string | null) => {
      const next = new URLSearchParams(searchParams);
      if (id) next.set('session', id);
      else next.delete('session');
      setSearchParams(next, { replace: true });
    },
    [searchParams, setSearchParams],
  );
  const [pdfFile, setPdfFile] = useState<File | null>(null);
  const [inputMode, setInputMode] = useState<'text' | 'pdf'>('text');

  // SSE progress tracking
  const { status, message, progress, isComplete, error: sseError, reset } = useSSEResearch(sessionId);

  // Fetch complete session when SSE signals completion
  const { data: session } = useQuery({
    queryKey: queryKeys.research.detail(sessionId ?? ''),
    queryFn: () => researchApi.getSession(sessionId!),
    enabled: isComplete && !!sessionId,
  });

  const {
    register,
    handleSubmit,
    watch,
    reset: resetForm,
    formState: { errors },
  } = useForm<CaseFactsFormValues>({
    resolver: zodResolver(caseFactsSchema),
    defaultValues: { caseFacts: readFactsDraft() },
  });

  const caseFacts = watch('caseFacts') ?? '';
  // Keep the typed facts for this browser tab so navigating away doesn't lose them.
  useEffect(() => {
    writeFactsDraft(caseFacts);
  }, [caseFacts]);
  const isProcessing = !!sessionId && !isComplete && !sseError;

  const onSubmitText = async (values: CaseFactsFormValues) => {
    try {
      reset();
      const { sessionId: id } = await researchApi.createFromText({ caseFacts: values.caseFacts });
      setSessionId(id);
    } catch {
      toast.error('Failed to start research. Please try again.');
    }
  };

  const onSubmitPdf = async () => {
    if (!pdfFile) return;
    try {
      reset();
      const { sessionId: id } = await researchApi.createFromUpload(pdfFile);
      setSessionId(id);
    } catch {
      toast.error('Failed to upload PDF. Please try again.');
    }
  };

  const handleClear = () => {
    resetForm({ caseFacts: '' });
    writeFactsDraft('');
    setPdfFile(null);
    setSessionId(null);
    reset();
  };

  // Navigate to full detail page when results arrive
  const handleViewFullResults = () => {
    if (sessionId) navigate(`/research/${sessionId}`);
  };

  const judgments = session?.judgments ?? [];
  const analysis = session?.aiAnalysis ?? null;

  return (
    <div className="flex h-[calc(100vh-56px)] overflow-hidden">

      {/* ── LEFT: Case Input Panel ────────────────────────── */}
      <div className="w-80 flex-shrink-0 border-r border-outline-variant bg-surface-container-lowest flex flex-col">
        <div className="p-4 border-b border-outline-variant">
          <h2 className="text-sm font-semibold text-on-surface" style={{ fontFamily: 'var(--font-display)' }}>
            Case Input
          </h2>
          <p className="text-xs text-on-surface-variant mt-0.5">
            Paste facts or upload a PDF
          </p>
        </div>

        {/* Mode toggle */}
        <div className="p-4 pb-2">
          <div className="flex rounded-xl bg-surface-container p-1 gap-1">
            {(['text', 'pdf'] as const).map((mode) => (
              <button
                key={mode}
                onClick={() => setInputMode(mode)}
                disabled={isProcessing}
                className={cn(
                  'flex-1 h-8 text-xs font-semibold rounded-lg transition-all',
                  inputMode === mode
                    ? 'bg-surface-container-lowest text-on-surface shadow-sm'
                    : 'text-on-surface-variant hover:text-on-surface'
                )}
              >
                {mode === 'text' ? 'Paste Facts' : 'Upload PDF'}
              </button>
            ))}
          </div>
        </div>

        {/* Input area */}
        <div className="flex-1 overflow-y-auto p-4 pt-2">
          <AnimatePresence mode="wait">
            {inputMode === 'text' ? (
              <motion.div
                key="text"
                initial={{ opacity: 0, x: -8 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: 8 }}
                transition={{ duration: 0.2 }}
                className="space-y-3"
              >
                <div className="relative">
                  <textarea
                    {...register('caseFacts')}
                    disabled={isProcessing}
                    placeholder="Describe your case facts in plain language. The AI will extract legal issues, identify relevant acts and sections, and search for matching precedents.

Example:
My client, a homebuyer, paid ₹45 lakhs to a developer in 2019 for a flat under RERA. The developer has delayed possession by over 3 years beyond the agreed date and is refusing to pay interest or refund..."
                    className={cn(
                      'w-full resize-none rounded-xl border bg-surface-container-lowest',
                      'text-sm text-on-surface placeholder:text-outline leading-relaxed',
                      'p-3 outline-none transition-all',
                      'focus:ring-2 focus:ring-primary focus:border-primary',
                      errors.caseFacts
                        ? 'border-danger'
                        : 'border-outline-variant hover:border-outline',
                      isProcessing && 'opacity-50 cursor-not-allowed'
                    )}
                    rows={16}
                  />
                  <div className="flex items-center justify-between mt-1.5">
                    <span className={cn(
                      'text-xs',
                      caseFacts.length < 50 ? 'text-outline' : 'text-on-surface-variant'
                    )}>
                      {caseFacts.length} / 10,000 characters
                    </span>
                    {caseFacts.length < 50 && caseFacts.length > 0 && (
                      <span className="text-xs text-warning">Min. 50 chars</span>
                    )}
                  </div>
                  {errors.caseFacts && (
                    <p className="text-xs text-danger mt-1">{errors.caseFacts.message}</p>
                  )}
                </div>
              </motion.div>
            ) : (
              <motion.div
                key="pdf"
                initial={{ opacity: 0, x: 8 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: -8 }}
                transition={{ duration: 0.2 }}
              >
                <FileDropZone
                  file={pdfFile}
                  onFile={setPdfFile}
                  onClear={() => setPdfFile(null)}
                  disabled={isProcessing}
                />
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {/* Action buttons */}
        <div className="p-4 pt-2 border-t border-outline-variant space-y-2">
          {sseError && (
            <div className="flex items-start gap-2 p-3 rounded-xl bg-danger-bg text-xs text-danger">
              <AlertCircle size={13} className="flex-shrink-0 mt-0.5" />
              <span>{sseError}</span>
            </div>
          )}

          {isComplete && judgments.length > 0 && (
            <button
              onClick={handleViewFullResults}
              className="w-full h-9 rounded-xl text-xs font-semibold bg-surface-container
                text-on-surface hover:bg-surface-container-high transition-colors"
            >
              View full research session →
            </button>
          )}

          <button
            onClick={
              inputMode === 'text'
                ? handleSubmit(onSubmitText)
                : onSubmitPdf
            }
            disabled={
              isProcessing ||
              (inputMode === 'text' && caseFacts.length < 50) ||
              (inputMode === 'pdf' && !pdfFile)
            }
            className={cn(
              'w-full h-10 rounded-xl text-sm font-semibold',
              'bg-primary text-on-primary',
              'hover:bg-primary-hover active:scale-[0.98]',
              'transition-all duration-150',
              'shadow-[0_2px_8px_rgba(0,80,203,0.25)]',
              'disabled:opacity-50 disabled:cursor-not-allowed disabled:active:scale-100',
              'flex items-center justify-center gap-2'
            )}
          >
            <Sparkles size={15} />
            {isProcessing ? 'Analyzing...' : 'Analyze with AI'}
          </button>

          {(caseFacts.length > 0 || pdfFile) && !isProcessing && (
            <button
              onClick={handleClear}
              className="w-full h-9 rounded-xl text-xs font-medium text-on-surface-variant hover:bg-surface-container transition-colors"
            >
              Clear
            </button>
          )}
        </div>
      </div>

      {/* ── CENTER: Results Pane ──────────────────────────── */}
      <div className="flex-1 flex flex-col min-w-0 relative overflow-hidden">
        <div className="p-4 border-b border-outline-variant flex items-center justify-between flex-shrink-0">
          <div>
            <h2 className="text-sm font-semibold text-on-surface" style={{ fontFamily: 'var(--font-display)' }}>
              Research Results
            </h2>
            {isComplete && judgments.length > 0 && (
              <p className="text-xs text-on-surface-variant mt-0.5">
                {judgments.length} precedents found · ranked by AI similarity
              </p>
            )}
          </div>
          {isComplete && judgments.length > 0 && (
            <span className="text-xs px-2.5 py-1 rounded-full bg-success-bg text-success font-semibold">
              ✓ Complete
            </span>
          )}
        </div>

        {/* Progress overlay */}
        <div className="relative flex-1 overflow-y-auto">
          <AnimatePresence>
            {isProcessing && (
              <AIProgressOverlay
                status={status}
                message={message || RESEARCH_STATUS_MESSAGES[status]}
                progress={progress}
              />
            )}
          </AnimatePresence>

          {/* Results */}
          {!isProcessing && judgments.length === 0 && !sseError && (
            <div className="h-full flex flex-col items-center justify-center text-center p-8">
              <div className="w-16 h-16 rounded-2xl bg-surface-container flex items-center justify-center mb-5">
                <Scale size={24} className="text-on-surface-variant" />
              </div>
              <h3 className="text-base font-semibold text-on-surface mb-2">
                No results yet
              </h3>
              <p className="text-sm text-on-surface-variant max-w-xs leading-relaxed">
                Paste your case facts on the left and click "Analyze with AI" to find relevant precedents.
              </p>
            </div>
          )}

          {judgments.length > 0 && (
            <div className="p-4 space-y-3">
              {judgments.map((j) => (
                <JudgmentCard key={j.id} judgment={j} sessionId={sessionId!} />
              ))}
            </div>
          )}
        </div>
      </div>

      {/* ── RIGHT: AI Insights Panel ──────────────────────── */}
      <div className="w-72 flex-shrink-0 border-l border-outline-variant bg-surface-container-lowest flex flex-col xl:flex">
        <div className="p-4 border-b border-outline-variant">
          <h2 className="text-sm font-semibold text-on-surface" style={{ fontFamily: 'var(--font-display)' }}>
            AI Case Understanding
          </h2>
          <p className="text-xs text-on-surface-variant mt-0.5">
            Extracted by Groq LLM
          </p>
        </div>
        <div className="flex-1 overflow-hidden">
          <AIInsightsPanel analysis={analysis} />
        </div>
      </div>
    </div>
  );
}
