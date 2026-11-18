import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { motion, AnimatePresence } from 'framer-motion';
import {
  FileText,
  Copy,
  Download,
  Printer,
  X,
  Scale,
  Calendar,
  HelpCircle,
  ShieldCheck,
  Sparkles,
  Check,
  RefreshCw,
} from 'lucide-react';
import { toast } from 'sonner';
import { chatApi, type CourtMemoResponse } from '@/lib/api/chat.api';
import { cn } from '@/lib/utils/cn';
import { describeApiError } from '@/lib/utils/apiError';
import { useEscapeKey } from '@/lib/hooks/useEscapeKey';

interface CourtMemoModalProps {
  sessionId: string;
  sessionTitle: string;
  isOpen: boolean;
  onClose: () => void;
}

export function CourtMemoModal({
  sessionId,
  sessionTitle,
  isOpen,
  onClose,
}: CourtMemoModalProps) {
  const [courtType, setCourtType] = useState<string>('Supreme Court of India');
  const [partySide, setPartySide] = useState<string>('Petitioner');
  const [copied, setCopied] = useState<boolean>(false);

  const {
    data: memo,
    isLoading,
    isFetching,
    refetch,
    error,
  } = useQuery({
    queryKey: ['courtMemo', sessionId, courtType, partySide],
    queryFn: () => chatApi.getCourtMemo(sessionId, { courtType, partySide }),
    enabled: isOpen && !!sessionId,
    staleTime: 1000 * 60 * 15, // 15 min cache
    retry: false,
  });

  const handleCopy = () => {
    if (!memo?.fullDraftMarkdown) return;
    navigator.clipboard.writeText(memo.fullDraftMarkdown);
    setCopied(true);
    toast.success('Written submissions copied to clipboard');
    setTimeout(() => setCopied(false), 2000);
  };

  const handleDownload = () => {
    if (!memo?.fullDraftMarkdown) return;
    const blob = new Blob([memo.fullDraftMarkdown], { type: 'text/markdown;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.setAttribute('download', `${sessionTitle.slice(0, 30).replace(/\s+/g, '_')}_Court_Memo.md`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    toast.success('Downloaded Court Memo draft (.md)');
  };

  const handlePrint = () => {
    window.print();
  };

  useEscapeKey(isOpen, onClose);

  if (!isOpen) return null;

  return (
    <AnimatePresence>
      <div className="fixed inset-0 z-50 flex items-center justify-center p-3 md:p-6 bg-black/60 backdrop-blur-sm">
        <motion.div
          initial={{ opacity: 0, scale: 0.96, y: 10 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          exit={{ opacity: 0, scale: 0.96, y: 10 }}
          transition={{ duration: 0.2 }}
          className="bg-surface border border-outline-variant rounded-2xl w-full max-w-4xl max-h-[92vh] flex flex-col shadow-2xl overflow-hidden"
        >
          {/* ── Modal Header ────────────────────────────────────── */}
          <div className="p-4 md:p-5 border-b border-outline-variant flex items-center justify-between bg-surface-container/60">
            <div className="flex items-center gap-2.5">
              <div className="w-9 h-9 rounded-xl bg-primary/10 flex items-center justify-center text-primary">
                <FileText size={18} />
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <h2 className="text-base font-bold text-on-surface">Court-Ready Written Submissions</h2>
                  <span className="px-2 py-0.5 text-[10px] font-bold rounded-full bg-primary/15 text-primary tracking-wide uppercase">
                    Formal Indian Draft
                  </span>
                </div>
                <p className="text-xs text-on-surface-variant truncate max-w-md">
                  {sessionTitle}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-1.5">
              <button
                onClick={() => refetch()}
                disabled={isFetching}
                className="p-2 rounded-lg text-on-surface-variant hover:text-on-surface hover:bg-surface-container transition-colors"
                title="Regenerate Draft"
              >
                <RefreshCw size={15} className={cn(isFetching && 'animate-spin text-primary')} />
              </button>
              <button
                onClick={onClose}
                className="p-2 rounded-lg text-on-surface-variant hover:text-on-surface hover:bg-surface-container transition-colors"
              >
                <X size={18} />
              </button>
            </div>
          </div>

          {/* ── Toolbar: Controls & Export ──────────────────────── */}
          <div className="px-4 md:px-6 py-3 border-b border-outline-variant bg-surface flex flex-wrap items-center justify-between gap-3 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-semibold text-on-surface-variant">Forum:</span>
              <select
                value={courtType}
                onChange={(e) => setCourtType(e.target.value)}
                className="px-2.5 py-1.5 rounded-lg border border-outline-variant bg-surface-container text-xs font-medium text-on-surface outline-none focus:border-primary"
              >
                <option value="Supreme Court of India">Supreme Court of India</option>
                <option value="High Court of Judicature">High Court of Judicature</option>
                <option value="Court of Sessions / Special Judge">District & Sessions Court</option>
                <option value="National Company Law Tribunal">NCLT / Commercial Division</option>
              </select>

              <span className="font-semibold text-on-surface-variant ml-2">Side:</span>
              <select
                value={partySide}
                onChange={(e) => setPartySide(e.target.value)}
                className="px-2.5 py-1.5 rounded-lg border border-outline-variant bg-surface-container text-xs font-medium text-on-surface outline-none focus:border-primary"
              >
                <option value="Petitioner">Petitioner / Applicant</option>
                <option value="Appellant">Appellant</option>
                <option value="Respondent">Respondent / State</option>
              </select>
            </div>

            <div className="flex items-center gap-2">
              <button
                onClick={handleCopy}
                disabled={isLoading || !memo}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-outline-variant hover:bg-surface-container text-on-surface font-semibold transition-colors"
              >
                {copied ? <Check size={13} className="text-success" /> : <Copy size={13} />}
                {copied ? 'Copied' : 'Copy Submissions'}
              </button>
              <button
                onClick={handleDownload}
                disabled={isLoading || !memo}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-outline-variant hover:bg-surface-container text-on-surface font-semibold transition-colors"
              >
                <Download size={13} />
                Download (.md)
              </button>
              <button
                onClick={handlePrint}
                disabled={isLoading || !memo}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-primary text-white font-semibold hover:bg-primary-hover transition-colors shadow-sm"
              >
                <Printer size={13} />
                Print / Save PDF
              </button>
            </div>
          </div>

          {/* ── Document Body ──────────────────────────────────── */}
          <div className="flex-1 overflow-y-auto p-4 md:p-8 bg-surface-container-lowest font-serif print:p-0">
            {isLoading || isFetching ? (
              <div className="py-20 flex flex-col items-center justify-center gap-3">
                <Sparkles size={28} className="text-primary animate-pulse" />
                <p className="text-sm font-semibold text-on-surface font-sans">
                  Drafting formal Written Submissions citing controlling precedents...
                </p>
                <p className="text-xs text-on-surface-variant font-sans">
                  Structuring Synopsis, Questions of Law, and Precedent Grounds
                </p>
              </div>
            ) : memo ? (
              <div className="max-w-3xl mx-auto space-y-6 text-on-surface leading-relaxed text-sm bg-surface p-6 md:p-10 rounded-xl shadow-sm border border-outline-variant/60 print:border-none print:shadow-none print:p-0">
                {memo.warnings && memo.warnings.length > 0 && (
                  <div className="font-sans text-xs rounded-lg border border-amber-500/40 bg-amber-500/10 text-amber-800 dark:text-amber-300 p-3 space-y-1 print:hidden">
                    <p className="font-semibold">Check before filing:</p>
                    {memo.warnings.map((w) => (<p key={w}>• {w}</p>))}
                  </div>
                )}
                {/* Court Heading */}
                <div className="text-center space-y-1.5 border-b-2 border-on-surface/20 pb-4">
                  <h3 className="text-base font-bold uppercase tracking-wider">
                    {memo.courtHeader}
                  </h3>
                  <p className="text-xs font-semibold tracking-widest text-on-surface-variant">
                    EXTRAORDINARY JURISDICTION
                  </p>
                  <p className="text-xs font-bold text-primary mt-2">
                    {memo.causeTitle}
                  </p>
                  <h4 className="text-sm font-bold uppercase tracking-wide underline mt-3">
                    {memo.documentTitle}
                  </h4>
                </div>

                {/* 1. Synopsis */}
                <div className="space-y-2">
                  <h5 className="font-bold text-xs uppercase tracking-wider text-on-surface-variant flex items-center gap-1.5 font-sans">
                    <Scale size={13} className="text-primary" /> 1. Synopsis & Nature of Relief
                  </h5>
                  <p className="text-justify leading-relaxed whitespace-pre-line text-sm">
                    {memo.synopsis}
                  </p>
                </div>

                {/* 2. List of Dates */}
                <div className="space-y-2 pt-2">
                  <h5 className="font-bold text-xs uppercase tracking-wider text-on-surface-variant flex items-center gap-1.5 font-sans">
                    <Calendar size={13} className="text-primary" /> 2. Chronological List of Dates and Events
                  </h5>
                  <div className="border border-outline-variant rounded-lg overflow-hidden font-sans">
                    <table className="w-full text-left text-xs border-collapse">
                      <thead>
                        <tr className="bg-surface-container border-b border-outline-variant">
                          <th className="p-2.5 font-bold w-1/4">Date / Milestone</th>
                          <th className="p-2.5 font-bold">Factual Event / Legal Development</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-outline-variant">
                        {memo.listOfDates.map((item, idx) => (
                          <tr key={idx} className="hover:bg-surface-container/50">
                            <td className="p-2.5 font-semibold text-primary align-top">{item.date}</td>
                            <td className="p-2.5 text-on-surface align-top">{item.event}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>

                {/* 3. Questions of Law */}
                <div className="space-y-2 pt-2">
                  <h5 className="font-bold text-xs uppercase tracking-wider text-on-surface-variant flex items-center gap-1.5 font-sans">
                    <HelpCircle size={13} className="text-primary" /> 3. Substantial Questions of Law
                  </h5>
                  <ol className="list-decimal list-inside space-y-1.5 text-sm pl-1 font-sans">
                    {memo.questionsOfLaw.map((q, idx) => (
                      <li key={idx} className="font-medium text-on-surface leading-snug">
                        {q}
                      </li>
                    ))}
                  </ol>
                </div>

                {/* 4. Submissions on Merits */}
                <div className="space-y-4 pt-2">
                  <h5 className="font-bold text-xs uppercase tracking-wider text-on-surface-variant flex items-center gap-1.5 font-sans">
                    <ShieldCheck size={13} className="text-primary" /> 4. Grounds & Legal Submissions
                  </h5>
                  {memo.submissions.map((sub, idx) => (
                    <div key={idx} className="space-y-2 pl-2 border-l-2 border-primary/40">
                      <h6 className="font-bold text-xs uppercase tracking-wide text-primary font-sans">
                        {sub.groundHeading}
                      </h6>
                      <p className="text-justify text-sm leading-relaxed">
                        {sub.argument}
                      </p>
                      {sub.citedPrecedent && (
                        <div className="p-3 rounded-lg bg-surface-container/70 border border-outline-variant font-sans text-xs space-y-1 my-2">
                          <p className="font-bold text-on-surface flex items-center gap-1">
                            <Scale size={12} className="text-primary" />
                            Precedent Relied: <span className="italic">{sub.citedPrecedent.title}</span> [{sub.citedPrecedent.citation}]
                          </p>
                          <p className="text-on-surface italic pl-3 border-l-2 border-primary/30">
                            "{sub.citedPrecedent.ratioQuote}"
                          </p>
                          <p className="text-on-surface-variant text-[11px] pt-1">
                            <span className="font-semibold text-on-surface">Application:</span> {sub.citedPrecedent.applicationToCase}
                          </p>
                        </div>
                      )}
                    </div>
                  ))}
                </div>

                {/* 5. Precedents Distinguished (if any) */}
                {memo.precedentsDistinguished && memo.precedentsDistinguished.length > 0 && (
                  <div className="space-y-2 pt-2">
                    <h5 className="font-bold text-xs uppercase tracking-wider text-on-surface-variant font-sans">
                      5. Distinguishing Adverse Arguments & Contentions
                    </h5>
                    <div className="space-y-2 font-sans text-xs">
                      {memo.precedentsDistinguished.map((item, idx) => (
                        <div key={idx} className="p-2.5 rounded-lg bg-danger-bg/40 border border-red-200/60 space-y-1">
                          <p className="font-semibold text-red-900">
                            Anticipated Objection: {item.adverseArgument}
                          </p>
                          <p className="text-on-surface">
                            <span className="font-semibold text-success">Distinction / Reply:</span> {item.distinguishingFactor}
                          </p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* 6. Prayer */}
                <div className="space-y-2 pt-4 border-t border-on-surface/20">
                  <h5 className="font-bold text-xs uppercase tracking-wider text-on-surface font-sans">
                    6. Prayer
                  </h5>
                  <p className="text-justify italic text-sm leading-relaxed">
                    {memo.prayer}
                  </p>
                  <div className="pt-6 flex justify-between items-end font-sans text-xs text-on-surface-variant">
                    <div>
                      <p>Advocate for the {partySide}</p>
                      <p>Enrolment No: D/XXXX/202X</p>
                    </div>
                    <div className="text-right">
                      <p>Filed on: {new Date().toLocaleDateString('en-IN', { day: 'numeric', month: 'long', year: 'numeric' })}</p>
                      <p>Place: New Delhi / State Capital</p>
                    </div>
                  </div>
                </div>
              </div>
            ) : error ? (
              <div className="py-16 max-w-md mx-auto text-center space-y-3 font-sans">
                <p className="text-sm font-semibold text-on-surface">No submissions were generated.</p>
                <p className="text-xs text-on-surface-variant">{describeApiError(error)}</p>
                <button onClick={() => refetch()} className="px-3 py-1.5 rounded-lg border border-outline-variant text-xs font-semibold hover:bg-surface-container">
                  Retry
                </button>
              </div>
            ) : null}
          </div>
        </motion.div>
      </div>
    </AnimatePresence>
  );
}
