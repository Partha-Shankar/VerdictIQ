import { useState, useRef, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Send,
  MessageSquare,
  Sparkles,
  Scale,
  Copy,
  Check,
  HelpCircle,
  CornerDownRight,
  BookOpen,
} from 'lucide-react';
import { toast } from 'sonner';
import { chatApi, type ChatMessage, type StatutoryProvisionItem } from '@/lib/api/chat.api';
import { cn } from '@/lib/utils/cn';
import { describeApiError } from '@/lib/utils/apiError';
import { Markdown } from '@/components/shared/Markdown';

interface SessionRAGChatProps {
  sessionId: string;
  sessionTitle: string;
}

interface RAGMessage extends ChatMessage {
  citations?: Array<{
    judgmentId: string;
    title: string;
    citation: string;
    court: string;
  }>;
  statutoryProvisions?: StatutoryProvisionItem[];
  suggestedFollowUps?: string[];
}

export function SessionRAGChat({ sessionId, sessionTitle }: SessionRAGChatProps) {
  const [messages, setMessages] = useState<RAGMessage[]>([
    {
      role: 'assistant',
      content:
        `Welcome, Counsel. I am your Grounded Precedent Copilot for **${sessionTitle}**.\n\n` +
        `Every answer I provide is strictly anchored in the controlling judgments retrieved for this case. ` +
        `You can interrogate specific paragraphs, test legal theories, or explore counter-arguments.`,
      suggestedFollowUps: [
        'Does any retrieved judgment address non-custodial anticipatory bail?',
        'What statutory preconditions are mandatory before arrest?',
        'How can we argue parity with co-accused based on these rulings?',
      ],
    },
  ]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [copiedIdx, setCopiedIdx] = useState<number | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, isLoading]);

  const handleSend = async (messageToSend?: string) => {
    const text = (messageToSend || input).trim();
    if (!text || isLoading) return;

    setInput('');
    const userMsg: RAGMessage = { role: 'user', content: text };
    const newHistory = [...messages, userMsg];
    setMessages(newHistory);
    setIsLoading(true);

    try {
      const historyPayload = newHistory
        .filter((m) => m.role === 'user' || m.role === 'assistant')
        .map((m) => ({ role: m.role, content: m.content }));

      const res = await chatApi.chatWithSessionPrecedents(sessionId, {
        message: text,
        history: historyPayload,
      });

      const assistantMsg: RAGMessage = {
        role: 'assistant',
        content: res.answer,
        citations: res.citations,
        statutoryProvisions: res.statutoryProvisions,
        suggestedFollowUps: res.suggestedFollowUps,
      };

      setMessages((prev) => [...prev, assistantMsg]);
    } catch (err) {
      const reason = describeApiError(err);
      toast.error(reason);
      setMessages((prev) => [...prev, { role: 'assistant', content: `⚠️ ${reason}` }]);
    } finally {
      setIsLoading(false);
    }
  };

  const copyText = (content: string, idx: number) => {
    navigator.clipboard.writeText(content);
    setCopiedIdx(idx);
    toast.success('Response copied to clipboard');
    setTimeout(() => setCopiedIdx(null), 2000);
  };

  return (
    <div className="card-surface rounded-2xl overflow-hidden border border-outline-variant flex flex-col h-[650px] shadow-sm">
      {/* ── Header ──────────────────────────────────────────── */}
      <div className="p-4 border-b border-outline-variant bg-surface-container/40 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-xl bg-primary/10 flex items-center justify-center text-primary">
            <MessageSquare size={16} />
          </div>
          <div>
            <h3 className="text-sm font-bold text-on-surface flex items-center gap-1.5">
              Grounded Precedent RAG Chat
              <span className="px-2 py-0.2 rounded-full text-[10px] font-bold bg-success-bg text-success uppercase">
                Zero Hallucination
              </span>
            </h3>
            <p className="text-[11px] text-on-surface-variant">
              Conversing strictly within the retrieved judicial authorities of this session
            </p>
          </div>
        </div>
      </div>

      {/* ── Message Thread ──────────────────────────────────── */}
      <div className="flex-1 overflow-y-auto p-4 md:p-6 space-y-4 bg-surface-container-lowest">
        {messages.map((m, idx) => (
          <motion.div
            key={idx}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            className={cn('flex flex-col max-w-[88%]', m.role === 'user' ? 'ml-auto items-end' : 'mr-auto items-start')}
          >
            <div
              className={cn(
                'p-4 rounded-2xl text-xs md:text-sm leading-relaxed shadow-sm relative group',
                m.role === 'user' && 'whitespace-pre-line',
                m.role === 'user'
                  ? 'bg-primary text-white rounded-br-none'
                  : 'bg-surface border border-outline-variant text-on-surface rounded-bl-none'
              )}
            >
              {m.role === 'assistant' ? <Markdown>{m.content}</Markdown> : m.content}

              {/* Copy button on assistant messages */}
              {m.role === 'assistant' && (
                <button
                  onClick={() => copyText(m.content, idx)}
                  className="absolute top-2 right-2 p-1.5 rounded-lg opacity-0 group-hover:opacity-100 bg-surface-container text-on-surface-variant hover:text-on-surface transition-opacity"
                  title="Copy response"
                >
                  {copiedIdx === idx ? <Check size={12} className="text-success" /> : <Copy size={12} />}
                </button>
              )}
            </div>

            {/* Statutes cited in the question (VerdictIQ statute database) */}
            {m.statutoryProvisions && m.statutoryProvisions.length > 0 && (
              <div className="mt-2 flex flex-wrap gap-1.5">
                <span className="text-[10px] font-bold text-on-surface-variant flex items-center gap-1 mr-1">
                  <BookOpen size={10} className="text-primary" /> Statute:
                </span>
                {m.statutoryProvisions.map((sp, i) => (
                  <a
                    key={i}
                    href={sp.url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] bg-secondary/10 text-secondary font-medium border border-secondary/20 hover:bg-secondary/20 transition-colors"
                  >
                    <span>{sp.act_title}: {sp.provision_type.toUpperCase()} {sp.number}</span>
                  </a>
                ))}
              </div>
            )}

            {/* Citations Pill Bar */}
            {m.citations && m.citations.length > 0 && (
              <div className="mt-2 flex flex-wrap gap-1.5">
                <span className="text-[10px] font-bold text-on-surface-variant flex items-center gap-1 mr-1">
                  <Scale size={10} /> Grounded Citations:
                </span>
                {m.citations.map((c, i) => (
                  <span
                    key={i}
                    className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] bg-primary/10 text-primary font-medium border border-primary/20"
                  >
                    <BookOpen size={10} />
                    {c.title} [{c.citation}]
                  </span>
                ))}
              </div>
            )}

            {/* Smart Follow-Up Prompts */}
            {m.suggestedFollowUps && m.suggestedFollowUps.length > 0 && idx === messages.length - 1 && !isLoading && (
              <div className="mt-3 space-y-1.5">
                <p className="text-[11px] font-semibold text-on-surface-variant flex items-center gap-1">
                  <CornerDownRight size={11} /> Suggested Probing Inquiries:
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {m.suggestedFollowUps.map((q, i) => (
                    <button
                      key={i}
                      onClick={() => handleSend(q)}
                      className="px-2.5 py-1 rounded-lg border border-outline-variant bg-surface hover:bg-surface-container text-[11px] text-on-surface transition-colors font-medium text-left"
                    >
                      {q}
                    </button>
                  ))}
                </div>
              </div>
            )}
          </motion.div>
        ))}

        {isLoading && (
          <div className="flex items-center gap-2 text-xs text-on-surface-variant p-3 bg-surface rounded-xl border border-outline-variant w-fit">
            <Sparkles size={14} className="text-primary animate-spin" />
            Synthesizing grounded analysis from retrieved case authorities...
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* ── Input Box ────────────────────────────────────────── */}
      <div className="p-3 border-t border-outline-variant bg-surface">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleSend();
          }}
          className="flex items-center gap-2"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask anything grounded in this case's precedents..."
            disabled={isLoading}
            className="flex-1 px-4 py-2.5 rounded-xl border border-outline-variant bg-surface-container text-xs md:text-sm text-on-surface placeholder:text-on-surface-variant outline-none focus:border-primary transition-colors"
          />
          <button
            type="submit"
            disabled={!input.trim() || isLoading}
            className="px-4 py-2.5 rounded-xl bg-primary text-white text-xs md:text-sm font-semibold hover:bg-primary-hover disabled:opacity-50 transition-colors flex items-center gap-1.5 shadow-sm"
          >
            <Send size={14} />
            Ask Precedent
          </button>
        </form>
      </div>
    </div>
  );
}
