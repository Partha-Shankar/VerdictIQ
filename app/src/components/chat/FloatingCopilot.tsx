import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AnimatePresence, motion } from 'framer-motion';
import { ArrowUp, Check, Copy, Maximize2, Minus } from 'lucide-react';
import { chatApi, type AgentCitation, type ChatMessage } from '@/lib/api/chat.api';
import { describeApiError } from '@/lib/utils/apiError';
import { Markdown } from '@/components/shared/Markdown';
import { BrandMark } from '@/components/shared/BrandMark';
import { AgentEvidence } from '@/components/chat/AgentEvidence';
import { useEscapeKey } from '@/lib/hooks/useEscapeKey';
import { cn } from '@/lib/utils/cn';

type CopilotMessage = ChatMessage & { citations?: AgentCitation[]; unverifiedCitations?: string[]; error?: boolean };

const STARTERS = ['What does Article 21 protect?', 'IPC 302 in the BNS?', 'When is an FIR quashed?'];

/** A quick-question panel available on every page; the full desk lives at /chat. */
export function FloatingCopilot() {
  const [isOpen, setIsOpen] = useState(false);
  const close = useCallback(() => setIsOpen(false), []);
  useEscapeKey(isOpen, close);
  const navigate = useNavigate();
  const [messages, setMessages] = useState<CopilotMessage[]>([]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [copiedIdx, setCopiedIdx] = useState<number | null>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    if (isOpen) {
      endRef.current?.scrollIntoView({ behavior: 'smooth' });
      inputRef.current?.focus();
    }
  }, [messages, isOpen, isLoading]);

  const send = async (quick?: string) => {
    const text = (quick ?? input).trim();
    if (!text || isLoading) return;
    setInput('');
    const history = [...messages.filter((m) => !m.error), { role: 'user' as const, content: text }];
    setMessages((prev) => [...prev, { role: 'user', content: text }]);
    setIsLoading(true);
    try {
      const res = await chatApi.sendJurisConsultChat({ message: text, history });
      setMessages((prev) => [...prev, { role: 'assistant', content: res.answer, citations: res.citations, unverifiedCitations: res.unverifiedCitations }]);
    } catch (err) {
      setMessages((prev) => [...prev, { role: 'assistant', content: describeApiError(err), error: true }]);
    } finally {
      setIsLoading(false);
    }
  };

  const copy = (text: string, idx: number) => {
    void navigator.clipboard.writeText(text);
    setCopiedIdx(idx);
    setTimeout(() => setCopiedIdx(null), 1600);
  };

  return (
    <>
      <AnimatePresence>
        {!isOpen && (
          <motion.button
            initial={{ y: 16, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            exit={{ y: 16, opacity: 0 }}
            whileHover={{ y: -2 }}
            whileTap={{ scale: 0.96 }}
            onClick={() => setIsOpen(true)}
            className="fixed bottom-20 md:bottom-6 right-5 z-40 flex items-center gap-2.5 rounded-full border border-rule/70 bg-surface-container-lowest pl-2.5 pr-4 py-2 text-[13px] font-semibold text-on-surface shadow-[0_16px_34px_-16px_rgba(40,28,8,0.6)]"
            aria-label="Open JurisConsult quick questions"
          >
            <span className="flex h-7 w-7 items-center justify-center rounded-full bg-primary/[0.08]"><BrandMark className="h-3.5 w-auto" /></span>
            Ask JurisConsult
          </motion.button>
        )}
      </AnimatePresence>

      <AnimatePresence>
        {isOpen && (
          <motion.div
            initial={{ opacity: 0, y: 24, scale: 0.97 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 24, scale: 0.97 }}
            transition={{ type: 'spring', stiffness: 420, damping: 36 }}
            style={{ transformOrigin: 'bottom right' }}
            className="fixed bottom-20 md:bottom-6 right-3 md:right-5 z-50 flex h-[600px] max-h-[82vh] w-[calc(100vw-24px)] sm:w-[420px] flex-col overflow-hidden rounded-xl border border-rule/60 bg-surface-container-lowest shadow-[0_40px_80px_-30px_rgba(40,28,8,0.6)]"
            role="dialog"
            aria-label="JurisConsult quick questions"
          >
            <div className="flex items-center justify-between gap-2 border-b border-outline-variant px-4 h-12 shrink-0">
              <div className="flex items-center gap-2">
                <BrandMark className="h-4 w-auto" />
                <span className="kicker text-[12px] text-on-surface">JurisConsult</span>
                <span className="text-[11.5px] text-outline font-serif-body italic">quick questions</span>
              </div>
              <div className="flex items-center">
                <button onClick={() => { setIsOpen(false); navigate('/chat'); }} className="w-8 h-8 rounded flex items-center justify-center text-outline hover:text-on-surface hover:bg-surface-container" title="Open the full desk" aria-label="Open the full desk">
                  <Maximize2 size={14} />
                </button>
                <button onClick={close} className="w-8 h-8 rounded flex items-center justify-center text-outline hover:text-on-surface hover:bg-surface-container" aria-label="Minimise">
                  <Minus size={16} />
                </button>
              </div>
            </div>

            <div className="flex-1 overflow-y-auto px-4 py-4 space-y-5">
              {messages.length === 0 && (
                <div className="pt-4">
                  <p className="font-headline font-black text-[24px] leading-tight">A quick question, <span className="italic text-primary">counsel?</span></p>
                  <p className="font-serif-body italic text-[15px] text-on-surface-variant mt-1.5">Answers cite only what JurisConsult retrieved. For longer research, open the full desk.</p>
                  <div className="mt-4 flex flex-col">
                    {STARTERS.map((s) => (
                      <button key={s} onClick={() => void send(s)} className="border-t border-outline-variant py-2 text-left text-[14px] font-serif-body hover:text-primary transition-colors">→ {s}</button>
                    ))}
                  </div>
                </div>
              )}
              {messages.map((m, idx) =>
                m.role === 'user' ? (
                  <motion.div key={idx} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} className="flex justify-end">
                    <p className="max-w-[88%] rounded-lg border border-primary/15 bg-primary/[0.05] px-3 py-2 font-serif-body text-[15px]">{m.content}</p>
                  </motion.div>
                ) : (
                  <motion.div key={idx} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} className={cn('group relative', m.error && 'rounded-md border border-danger/25 bg-danger-bg px-3 py-2')}>
                    {m.error ? (
                      <p className="text-[13.5px] text-danger">{m.content}</p>
                    ) : (
                      <>
                        <Markdown compact>{m.content}</Markdown>
                        <AgentEvidence citations={m.citations} unverified={m.unverifiedCitations} compact />
                        <button onClick={() => copy(m.content, idx)} className="absolute -top-1 right-0 w-7 h-7 rounded flex items-center justify-center text-outline opacity-0 group-hover:opacity-100 hover:bg-surface-container" aria-label="Copy">
                          {copiedIdx === idx ? <Check size={13} className="text-tertiary" /> : <Copy size={13} />}
                        </button>
                      </>
                    )}
                  </motion.div>
                ),
              )}
              {isLoading && (
                <div className="flex items-center gap-3 text-[13px] text-on-surface-variant">
                  <span className="ink-dots"><i /><i /><i /></span>
                  <span className="font-serif-body italic">Searching, reading, checking…</span>
                </div>
              )}
              <div ref={endRef} />
            </div>

            <div className="shrink-0 border-t border-outline-variant p-3">
              <div className="flex items-end gap-2 rounded-lg border border-outline bg-background px-3 py-2 focus-within:border-primary">
                <textarea
                  ref={inputRef}
                  rows={1}
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && !e.shiftKey) {
                      e.preventDefault();
                      void send();
                    }
                  }}
                  placeholder="Ask about a section, a case, a doctrine…"
                  className="max-h-28 flex-1 resize-none bg-transparent font-serif-body text-[15px] outline-none"
                  aria-label="Question"
                />
                <button onClick={() => void send()} disabled={!input.trim() || isLoading} className="press flex h-8 w-8 items-center justify-center rounded-md bg-primary text-white disabled:bg-surface-container-high disabled:text-outline" aria-label="Send">
                  <ArrowUp size={15} />
                </button>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </>
  );
}
