import { useEffect, useMemo, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { AnimatePresence, motion } from 'framer-motion';
import { ArrowRight, ArrowUp, Check, Copy, RotateCcw, Scale } from 'lucide-react';
import { chatApi, type ChatMessage, type GroundedRAGChatResponse, type StatutoryProvisionItem } from '@/lib/api/chat.api';
import { describeApiError } from '@/lib/utils/apiError';
import { formatCaseTitle } from '@/lib/utils/format';
import { useSessionState } from '@/lib/hooks/useSessionState';
import { Markdown } from '@/components/shared/Markdown';
import { BrandMark } from '@/components/shared/BrandMark';
import { StatuteCard } from '@/components/chat/StatuteCard';
import type { ResearchSession } from '@/types';
import { enter } from '@/lib/motion';

interface Turn extends ChatMessage {
  citations?: GroundedRAGChatResponse['citations'];
  statutoryProvisions?: StatutoryProvisionItem[];
  suggestedFollowUps?: string[];
  error?: boolean;
  retry?: string;
}

/** Questions answered only from the precedents retrieved for this matter. */
export function SessionRAGChat({ session }: { session: ResearchSession }) {
  const [, setParams] = useSearchParams();
  const [turns, setTurns] = useSessionState<Turn[]>(`vq.matter.chat.${session.id}`, []);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState<number | null>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const taRef = useRef<HTMLTextAreaElement>(null);
  const judgments = session.judgments ?? [];
  const top = judgments[0];

  const suggestions = useMemo(() => {
    const out: string[] = [];
    if (judgments.length > 1) out.push('Which of these precedents is closest to my facts, and why?');
    const issue = session.aiAnalysis?.legalIssues?.[0];
    if (issue) out.push(issue.endsWith('?') ? issue : `${issue}?`);
    if (top) {
      const t = formatCaseTitle(top.title);
      out.push(`What did ${t} decide, and how does it apply here?`);
      out.push(`How could the other side distinguish ${t}?`);
    }
    return out.slice(0, 4);
  }, [judgments.length, session.aiAnalysis, top]);

  useEffect(() => {
    if (turns.length) endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [turns.length, busy]);

  useEffect(() => {
    const ta = taRef.current;
    if (!ta) return;
    ta.style.height = 'auto';
    ta.style.height = `${Math.min(ta.scrollHeight, 180)}px`;
  }, [input]);

  const send = async (custom?: string, base: Turn[] = turns) => {
    const text = (custom ?? input).trim();
    if (!text || busy) return;
    if (custom === undefined) setInput('');
    const history = [...base.filter((t) => !t.error), { role: 'user' as const, content: text }];
    setTurns([...base, { role: 'user', content: text }]);
    setBusy(true);
    try {
      const res = await chatApi.chatWithSessionPrecedents(session.id, { message: text, history: history.map(({ role, content }) => ({ role, content })) });
      setTurns((prev) => [...prev, { role: 'assistant', content: res.answer, citations: res.citations, statutoryProvisions: res.statutoryProvisions, suggestedFollowUps: res.suggestedFollowUps }]);
    } catch (err) {
      setTurns((prev) => [...prev, { role: 'assistant', content: describeApiError(err), error: true, retry: text }]);
    } finally {
      setBusy(false);
      requestAnimationFrame(() => taRef.current?.focus());
    }
  };

  const openInReader = (judgmentId: string) => setParams({ p: judgmentId });

  // Hide suggested follow-ups that only re-word a question already asked.
  const words = (q: string) => new Set(q.toLowerCase().replace(/[^a-z0-9 ]/g, ' ').split(/\s+/).filter((w) => w.length > 2));
  const asked = turns.filter((t) => t.role === 'user').map((t) => words(t.content));
  const isRepeat = (q: string) => {
    const w = words(q);
    return asked.some((a) => {
      const shared = [...w].filter((x) => a.has(x)).length;
      return shared / Math.max(1, Math.min(w.size, a.size)) >= 0.7;
    });
  };

  return (
    <div className="max-w-[820px] mx-auto">
      {turns.length === 0 && !busy ? (
        <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="py-6">
          <h2 className="font-headline font-black text-[28px] leading-tight">Ask about this matter.</h2>
          <p className="text-[14px] text-on-surface-variant mt-1">Answers use only the {judgments.length} precedent{judgments.length === 1 ? '' : 's'} found for it, and say so when they don’t cover a point.</p>
          <div className="mt-5 grid sm:grid-cols-2 gap-2">
            {suggestions.map((q, i) => (
              <motion.button
                key={q}
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                transition={enter(0.1 + i * 0.05)}
                onClick={() => void send(q)}
                className="press group flex items-start gap-3 rounded-lg border border-outline-variant bg-surface-container-lowest px-4 py-3 text-left shadow-[0_1px_0_rgba(36,34,30,0.04)] hover:border-primary hover:shadow-[0_10px_24px_-18px_rgba(0,56,168,0.6)] transition-all"
              >
                <span className="font-serif-body text-[15px] leading-snug text-on-surface group-hover:text-primary flex-1">{q}</span>
                <ArrowRight size={16} className="mt-0.5 shrink-0 text-outline group-hover:text-primary group-hover:translate-x-0.5 transition-transform" />
              </motion.button>
            ))}
          </div>
        </motion.div>
      ) : (
        <div className="space-y-8 py-4">
          {turns.map((t, idx) =>
            t.role === 'user' ? (
              <motion.div key={idx} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="flex justify-end">
                <p className="max-w-[85%] rounded-lg border border-primary/15 bg-primary/[0.05] px-4 py-3 font-serif-body text-[16px] leading-relaxed">{t.content}</p>
              </motion.div>
            ) : t.error ? (
              <motion.div key={idx} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="rounded-md border border-danger/25 bg-danger-bg px-4 py-3">
                <p className="text-[14px] text-on-surface">{t.content}</p>
                <button
                  onClick={() => void send(t.retry, turns.slice(0, Math.max(0, idx - 1)))}
                  className="press mt-2 inline-flex items-center gap-1.5 rounded-md border border-danger/30 bg-surface-container-lowest px-3 py-1.5 text-[12.5px] font-medium text-danger"
                >
                  <RotateCcw size={13} /> Try again
                </button>
              </motion.div>
            ) : (
              <motion.article key={idx} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="group flex gap-4">
                <div className="w-8 shrink-0 pt-1"><BrandMark className="h-5 w-auto" /></div>
                <div className="flex-1 min-w-0 border-t border-outline-variant pt-3">
                  <div className="flex justify-end -mt-1 mb-1">
                    <button
                      onClick={() => { void navigator.clipboard.writeText(t.content); setCopied(idx); setTimeout(() => setCopied(null), 1500); }}
                      className="w-7 h-7 rounded flex items-center justify-center text-outline opacity-60 group-hover:opacity-100 hover:bg-surface-container"
                      aria-label="Copy answer"
                    >
                      {copied === idx ? <Check size={14} className="text-tertiary" /> : <Copy size={14} />}
                    </button>
                  </div>
                  <Markdown>{t.content}</Markdown>
                  {t.citations && t.citations.length > 0 && (
                    <div className="mt-4">
                      <p className="text-[12px] font-semibold text-on-surface-variant mb-1.5">Precedents used — open in the reader</p>
                      <div className="flex flex-wrap gap-2">
                        {t.citations.map((c) => (
                          <button
                            key={c.judgmentId}
                            onClick={() => openInReader(c.judgmentId)}
                            className="press inline-flex items-center gap-1.5 rounded-md border border-outline-variant bg-surface-container-lowest px-3 py-1.5 text-[13px] hover:border-primary hover:text-primary transition-colors"
                          >
                            <Scale size={13} className="text-primary" />
                            <span className="font-serif-body italic font-semibold">{formatCaseTitle(c.title)}</span>
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                  {t.statutoryProvisions && t.statutoryProvisions.length > 0 && (
                    <div className="mt-4 space-y-2.5">{t.statutoryProvisions.map((p, i) => <StatuteCard key={`${p.act_id}${p.number}${i}`} prov={p} index={i} />)}</div>
                  )}
                  {idx === turns.length - 1 && !busy && t.suggestedFollowUps && t.suggestedFollowUps.some((q) => !isRepeat(q)) && (
                    <div className="mt-5 flex flex-wrap gap-2">
                      {t.suggestedFollowUps.filter((q) => !isRepeat(q)).slice(0, 3).map((q) => (
                        <button key={q} onClick={() => void send(q)} className="press inline-flex items-center gap-1.5 rounded-full border border-outline-variant bg-surface-container-lowest px-3.5 py-1.5 text-[13px] hover:border-primary hover:text-primary transition-colors">
                          {q} <ArrowRight size={13} />
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              </motion.article>
            ),
          )}
          <AnimatePresence>
            {busy && (
              <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="flex items-center gap-3 pl-12 text-[14px] text-on-surface-variant">
                <span className="ink-dots"><i /><i /><i /></span> Reading the precedents…
              </motion.div>
            )}
          </AnimatePresence>
          <div ref={endRef} />
        </div>
      )}

      <div className="sticky bottom-0 bg-gradient-to-t from-background via-background to-transparent pt-4 pb-2">
        <div className="relative rounded-lg border border-outline bg-surface-container-lowest shadow-[0_10px_30px_-22px_rgba(40,28,8,0.6)] focus-within:border-primary focus-within:shadow-[0_0_0_3px_rgba(0,56,168,0.12)] transition-colors">
          <textarea
            ref={taRef}
            rows={1}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); void send(); } }}
            placeholder="Ask about this matter…"
            aria-label="Ask about this matter"
            className="block w-full resize-none bg-transparent pl-4 pr-14 py-3.5 font-serif-body text-[16px] leading-relaxed outline-none"
          />
          <button
            onClick={() => void send()}
            disabled={!input.trim() || busy}
            className="press absolute right-2.5 bottom-2.5 flex h-9 w-9 items-center justify-center rounded-md bg-primary text-white hover:bg-primary-hover disabled:bg-surface-container-high disabled:text-outline"
            aria-label="Send"
          >
            <ArrowUp size={17} />
          </button>
        </div>
      </div>
    </div>
  );
}
