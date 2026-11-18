import { useCallback, useState, useRef, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Sparkles,
  X,
  Send,
  Bot,
  Minimize2,
  Copy,
  Check,
  Scale,
  MessageSquare,
} from 'lucide-react';
import { toast } from 'sonner';
import { chatApi, type ChatMessage } from '@/lib/api/chat.api';
import { cn } from '@/lib/utils/cn';
import { describeApiError } from '@/lib/utils/apiError';
import { Markdown } from '@/components/shared/Markdown';
import { AgentEvidence } from '@/components/chat/AgentEvidence';
import type { AgentCitation } from '@/lib/api/chat.api';
import { useEscapeKey } from '@/lib/hooks/useEscapeKey';

type CopilotMessage = ChatMessage & { citations?: AgentCitation[]; unverifiedCitations?: string[] };

export function FloatingCopilot() {
  const [isOpen, setIsOpen] = useState(false);
  const closeCopilot = useCallback(() => setIsOpen(false), []);
  useEscapeKey(isOpen, closeCopilot);
  const [messages, setMessages] = useState<CopilotMessage[]>([
    {
      role: 'assistant',
      content:
        'Greetings, Counsel. I am **JurisConsult AI**.\n\n' +
        'How may I assist with your Indian legal research, statutory cross-referencing, or precedent analysis?',
    },
  ]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [copiedIdx, setCopiedIdx] = useState<number | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (isOpen) {
      messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }
  }, [messages, isOpen, isLoading]);

  const handleSend = async (quickPrompt?: string) => {
    const text = (quickPrompt || input).trim();
    if (!text || isLoading) return;

    setInput('');
    const userMsg: ChatMessage = { role: 'user', content: text };
    const newHistory = [...messages, userMsg];
    setMessages(newHistory);
    setIsLoading(true);

    try {
      const res = await chatApi.sendJurisConsultChat({
        message: text,
        history: newHistory,
      });

      setMessages((prev) => [
        ...prev,
        { role: 'assistant', content: res.answer, citations: res.citations, unverifiedCitations: res.unverifiedCitations },
      ]);
    } catch (err) {
      const reason = describeApiError(err);
      toast.error(reason);
      setMessages((prev) => [...prev, { role: 'assistant', content: `⚠️ ${reason}` }]);
    } finally {
      setIsLoading(false);
    }
  };

  const copyText = (text: string, idx: number) => {
    navigator.clipboard.writeText(text);
    setCopiedIdx(idx);
    toast.success('Copied to clipboard');
    setTimeout(() => setCopiedIdx(null), 2000);
  };

  return (
    <>
      {/* ── Trigger Pill ─────────────────────────────────────── */}
      <AnimatePresence>
        {!isOpen && (
          <motion.button
            initial={{ scale: 0.8, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            exit={{ scale: 0.8, opacity: 0 }}
            onClick={() => setIsOpen(true)}
            className="fixed bottom-6 right-6 z-40 flex items-center gap-2 px-4 py-2.5 rounded-full bg-gradient-to-r from-primary to-indigo-600 text-white font-semibold text-xs shadow-xl shadow-primary/25 hover:shadow-2xl hover:scale-105 active:scale-95 transition-all"
            aria-label="Open JurisConsult AI Copilot"
          >
            <Sparkles size={16} className="animate-spin-slow" />
            <span>Ask JurisConsult AI</span>
          </motion.button>
        )}
      </AnimatePresence>

      {/* ── Slide-over Drawer ───────────────────────────────── */}
      <AnimatePresence>
        {isOpen && (
          <motion.div
            initial={{ opacity: 0, y: 20, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 20, scale: 0.96 }}
            transition={{ duration: 0.2 }}
            className="fixed bottom-6 right-6 z-50 w-full sm:w-[420px] h-[580px] max-h-[85vh] rounded-2xl bg-surface border border-outline-variant shadow-2xl flex flex-col overflow-hidden"
          >
            {/* Header */}
            <div className="p-3.5 border-b border-outline-variant bg-surface-container/60 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <div className="w-7 h-7 rounded-lg bg-primary/10 text-primary flex items-center justify-center">
                  <Sparkles size={14} />
                </div>
                <div>
                  <h3 className="text-xs font-bold text-on-surface">JurisConsult AI Copilot</h3>
                  <p className="text-[10px] text-on-surface-variant">Indian Jurisprudential Assistant</p>
                </div>
              </div>

              <div className="flex items-center gap-1">
                <button
                  onClick={() => setIsOpen(false)}
                  className="p-1.5 rounded-lg text-on-surface-variant hover:text-on-surface hover:bg-surface-container transition-colors"
                >
                  <Minimize2 size={14} />
                </button>
                <button
                  onClick={() => setIsOpen(false)}
                  className="p-1.5 rounded-lg text-on-surface-variant hover:text-on-surface hover:bg-surface-container transition-colors"
                >
                  <X size={15} />
                </button>
              </div>
            </div>

            {/* Quick Starters Row */}
            <div className="px-3 py-2 bg-surface-container-low border-b border-outline-variant/60 flex gap-1.5 overflow-x-auto text-[11px] no-scrollbar">
              <button
                onClick={() => handleSend('What are the grounds for anticipatory bail under S. 438 CrPC / S. 482 BNSS?')}
                className="px-2.5 py-1 rounded-full bg-surface hover:bg-surface-container border border-outline-variant text-on-surface whitespace-nowrap font-medium transition-colors"
              >
                ⚖️ Bail Grounds
              </button>
              <button
                onClick={() => handleSend('Compare Section 420 IPC vs Section 318 BNS.')}
                className="px-2.5 py-1 rounded-full bg-surface hover:bg-surface-container border border-outline-variant text-on-surface whitespace-nowrap font-medium transition-colors"
              >
                📜 BNS 318 vs IPC 420
              </button>
              <button
                onClick={() => handleSend('Explain guidelines in Arnesh Kumar v. State of Bihar.')}
                className="px-2.5 py-1 rounded-full bg-surface hover:bg-surface-container border border-outline-variant text-on-surface whitespace-nowrap font-medium transition-colors"
              >
                🏛️ Arnesh Kumar Ratio
              </button>
            </div>

            {/* Messages Feed */}
            <div className="flex-1 overflow-y-auto p-4 space-y-3.5 bg-surface-container-lowest text-xs">
              {messages.map((m, idx) => (
                <div
                  key={idx}
                  className={cn(
                    'flex flex-col max-w-[90%]',
                    m.role === 'user' ? 'ml-auto items-end' : 'mr-auto items-start'
                  )}
                >
                  <div
                    className={cn(
                      'p-3 rounded-2xl leading-relaxed relative group',
                      m.role === 'user' && 'whitespace-pre-line',
                      m.role === 'user'
                        ? 'bg-primary text-white rounded-br-none'
                        : 'bg-surface border border-outline-variant text-on-surface rounded-bl-none shadow-sm'
                    )}
                  >
                    {m.role === 'assistant' ? <Markdown className="text-[12px]">{m.content}</Markdown> : m.content}
                    {m.role === 'assistant' && (
                      <AgentEvidence citations={m.citations} unverified={m.unverifiedCitations} compact />
                    )}
                    {m.role === 'assistant' && (
                      <button
                        onClick={() => copyText(m.content, idx)}
                        className="absolute top-2 right-2 p-1 rounded opacity-0 group-hover:opacity-100 bg-surface-container text-on-surface-variant hover:text-on-surface transition-opacity"
                        title="Copy text"
                      >
                        {copiedIdx === idx ? <Check size={11} className="text-success" /> : <Copy size={11} />}
                      </button>
                    )}
                  </div>
                </div>
              ))}

              {isLoading && (
                <div className="flex items-center gap-2 p-2.5 rounded-xl bg-surface border border-outline-variant w-fit text-[11px] text-on-surface-variant">
                  <Sparkles size={12} className="text-primary animate-spin" />
                  <span>Consulting legal authorities...</span>
                </div>
              )}
              <div ref={messagesEndRef} />
            </div>

            {/* Input Bar */}
            <div className="p-2.5 border-t border-outline-variant bg-surface">
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  handleSend();
                }}
                className="flex items-center gap-1.5"
              >
                <input
                  type="text"
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  placeholder="Ask Indian Law or drafting question..."
                  disabled={isLoading}
                  className="flex-1 px-3 py-2 rounded-xl border border-outline-variant bg-surface-container text-xs text-on-surface placeholder:text-on-surface-variant outline-none focus:border-primary"
                />
                <button
                  type="submit"
                  disabled={!input.trim() || isLoading}
                  className="p-2 rounded-xl bg-primary text-white hover:bg-primary-hover disabled:opacity-50 transition-colors"
                >
                  <Send size={13} />
                </button>
              </form>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </>
  );
}
