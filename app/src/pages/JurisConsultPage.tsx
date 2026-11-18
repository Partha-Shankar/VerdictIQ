import { useState, useRef, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useSessionState } from '@/lib/hooks/useSessionState';
import { useQuery } from '@tanstack/react-query';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Sparkles,
  Send,
  Scale,
  Copy,
  Check,
  Trash2,
  Download,
  BookOpen,
  ShieldAlert,
  BookOpenCheck,
  Briefcase,
  ArrowRight,
  Bot,
  User as UserIcon,
  ExternalLink,
  HelpCircle,
  FileText,
  X,
  Target,
} from 'lucide-react';
import { toast } from 'sonner';
import {
  chatApi,
  type ChatMessage,
  type StatutoryProvisionItem,
  type StatuteJudgmentItem,
  type AgentTraceStep,
  type AgentCitation,
} from '@/lib/api/chat.api';
import { researchApi } from '@/lib/api/research.api';
import { cn } from '@/lib/utils/cn';
import { describeApiError } from '@/lib/utils/apiError';
import { Markdown } from '@/components/shared/Markdown';
import { AgentEvidence } from '@/components/chat/AgentEvidence';

interface ExtendedChatMessage extends ChatMessage {
  detectedCases?: string[];
  statutoryProvisions?: StatutoryProvisionItem[];
  reportedJudgments?: StatuteJudgmentItem[];
  suggestedFollowUps?: string[];
  modelUsed?: string;
  focusPrecedentTitle?: string;
  trace?: AgentTraceStep[];
  citations?: AgentCitation[];
  unverifiedCitations?: string[];
}

export function JurisConsultPage() {
  // The research case / precedent in focus live in the URL (shareable, survives Back/Forward and reload);
  // changing them replaces the history entry so the Back button still leaves the page.
  const [searchParams, setSearchParams] = useSearchParams();
  const selectedSessionId = searchParams.get('sessionId') || '';
  const selectedPrecedentId = searchParams.get('precedentId') || '';
  const setFocus = (sessionId: string, precedentId: string) => {
    const next = new URLSearchParams(searchParams);
    if (sessionId) next.set('sessionId', sessionId);
    else next.delete('sessionId');
    if (precedentId) next.set('precedentId', precedentId);
    else next.delete('precedentId');
    setSearchParams(next, { replace: true });
  };
  const setSelectedPrecedentId = (id: string) => setFocus(selectedSessionId, id);

  // The conversation is kept for this browser tab, so visiting a judgment and coming back keeps it.
  const [messages, setMessages] = useSessionState<ExtendedChatMessage[]>('vq.consult.messages', []);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [copiedIdx, setCopiedIdx] = useState<number | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Load chat starters
  const { data: startersData } = useQuery({
    queryKey: ['chatStarters'],
    queryFn: chatApi.getStarters,
    staleTime: Infinity,
  });

  // Load user's research sessions for optional binding
  const { data: sessionsData } = useQuery({
    queryKey: ['userSessionsForChat'],
    queryFn: () => researchApi.listSessions(1, 25),
    staleTime: 1000 * 60 * 5,
  });

  // Load detailed session data if a session is selected (for similar cases)
  const { data: activeSessionDetail } = useQuery({
    queryKey: ['activeSessionDetailForChat', selectedSessionId],
    queryFn: () => researchApi.getSession(selectedSessionId),
    enabled: !!selectedSessionId,
  });

  // Find currently focused precedent if any
  const similarJudgments = activeSessionDetail?.judgments || [];
  const selectedPrecedent = similarJudgments.find(
    (j) => j.id === selectedPrecedentId || String(j.id) === String(selectedPrecedentId)
  );

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, isLoading]);

  const handleSend = async (customPrompt?: string) => {
    const text = (customPrompt || input).trim();
    if (!text || isLoading) return;

    setInput('');
    const userMsg: ExtendedChatMessage = {
      role: 'user',
      content: text,
      focusPrecedentTitle: selectedPrecedent?.title,
    };
    const newHistory = [...messages, userMsg];
    setMessages(newHistory);
    setIsLoading(true);

    try {
      const historyPayload = newHistory
        .filter((m) => m.role === 'user' || m.role === 'assistant')
        .map((m) => ({ role: m.role, content: m.content }));

      const focusPrecedentPayload = selectedPrecedent
        ? {
            id: selectedPrecedent.id,
            title: selectedPrecedent.title,
            citation: selectedPrecedent.citation,
            court: selectedPrecedent.court,
            ratioDecidendi: selectedPrecedent.aiSummary,
            whyItMatches: selectedPrecedent.whyItMatches,
          }
        : undefined;

      const res = await chatApi.sendJurisConsultChat({
        message: text,
        history: historyPayload,
        sessionId: selectedSessionId || undefined,
        focusPrecedent: focusPrecedentPayload,
      });

      const assistantMsg: ExtendedChatMessage = {
        role: 'assistant',
        content: res.answer,
        detectedCases: res.detectedCases,
        statutoryProvisions: res.statutoryProvisions,
        reportedJudgments: res.reportedJudgments,
        suggestedFollowUps: res.suggestedFollowUps,
        modelUsed: res.modelUsed,
        trace: res.trace,
        citations: res.citations,
        unverifiedCitations: res.unverifiedCitations,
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

  const handleCopy = (content: string, idx: number) => {
    navigator.clipboard.writeText(content);
    setCopiedIdx(idx);
    toast.success('Legal analysis copied to clipboard');
    setTimeout(() => setCopiedIdx(null), 2000);
  };

  const handleExportChat = () => {
    if (messages.length === 0) return;
    const text = messages
      .map((m) => `### ${m.role.toUpperCase()}\n${m.content}\n`)
      .join('\n---\n\n');
    const blob = new Blob([text], { type: 'text/markdown;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.setAttribute('download', `JurisConsult_Chat_${new Date().toISOString().slice(0, 10)}.md`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    toast.success('Chat history exported as Markdown (.md)');
  };

  const handleClearChat = () => {
    setMessages([]);
    toast.info('Chat history cleared');
  };

  const getCategoryIcon = (iconName: string) => {
    switch (iconName) {
      case 'ShieldAlert':
        return <ShieldAlert size={16} className="text-amber-500" />;
      case 'BookOpenCheck':
        return <BookOpenCheck size={16} className="text-teal-500" />;
      case 'Scale':
        return <Scale size={16} className="text-primary" />;
      case 'Briefcase':
        return <Briefcase size={16} className="text-indigo-500" />;
      default:
        return <BookOpen size={16} className="text-primary" />;
    }
  };

  return (
    <div className="flex flex-col h-[calc(100vh-4rem)] max-w-6xl mx-auto p-4 md:p-6 pb-20 md:pb-6">
      {/* ── Top Bar ─────────────────────────────────────────── */}
      <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-outline-variant">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-2xl bg-gradient-to-tr from-primary to-indigo-600 flex items-center justify-center text-white shadow-md shadow-primary/20">
            <Sparkles size={20} />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-lg font-bold text-on-surface leading-tight" style={{ fontFamily: 'var(--font-display)' }}>
                JurisConsult AI
              </h1>
              <span className="px-2 py-0.5 text-[10px] font-bold rounded-full bg-primary/10 text-primary border border-primary/20 tracking-wide uppercase">
                Legal Intelligence Copilot
              </span>
            </div>
            <p className="text-xs text-on-surface-variant">
              Indian Jurisprudence • Statute Database • BNS/BNSS Transition • Supreme Court Precedents
            </p>
          </div>
        </div>

        {/* Action Controls & Session Binder */}
        <div className="flex items-center gap-2 text-xs flex-wrap">
          <div className="flex items-center gap-1.5">
            <span className="font-semibold text-on-surface-variant hidden sm:inline">Research Case:</span>
            <select
              value={selectedSessionId}
              onChange={(e) => setFocus(e.target.value, '')}
              className="px-3 py-1.5 rounded-xl border border-outline-variant bg-surface-container text-xs font-medium text-on-surface outline-none focus:border-primary max-w-[200px] truncate"
            >
              <option value="">Global Indian Law Mode</option>
              {sessionsData?.data?.map((s) => (
                <option key={s.id} value={s.id}>
                  Case: {s.title}
                </option>
              ))}
            </select>
          </div>

          {messages.length > 0 && (
            <>
              <button
                onClick={handleExportChat}
                className="p-2 rounded-xl border border-outline-variant bg-surface hover:bg-surface-container text-on-surface-variant hover:text-on-surface transition-colors"
                title="Export Chat (.md)"
              >
                <Download size={14} />
              </button>
              <button
                onClick={handleClearChat}
                className="p-2 rounded-xl border border-outline-variant bg-surface hover:bg-danger-bg text-on-surface-variant hover:text-danger transition-colors"
                title="Clear Chat"
              >
                <Trash2 size={14} />
              </button>
            </>
          )}
        </div>
      </div>

      {/* ── Similar Case / Precedent Focus Selector (If Session Active) ── */}
      {selectedSessionId && similarJudgments.length > 0 && (
        <div className="mt-3 p-3 rounded-2xl bg-surface-container/50 border border-outline-variant flex flex-col md:flex-row md:items-center justify-between gap-3 text-xs">
          <div className="flex items-center gap-2 flex-wrap min-w-0">
            <span className="font-bold text-on-surface flex items-center gap-1.5 flex-shrink-0">
              <Target size={14} className="text-primary" /> Focus Similar Precedent:
            </span>
            <select
              value={selectedPrecedentId}
              onChange={(e) => setSelectedPrecedentId(e.target.value)}
              className="px-3 py-1.5 rounded-xl border border-outline-variant bg-surface text-xs font-medium text-on-surface outline-none focus:border-primary max-w-sm truncate"
            >
              <option value="">All Session Precedents ({similarJudgments.length} cases)</option>
              {similarJudgments.map((j) => (
                <option key={j.id} value={j.id}>
                  {j.title} ({j.court})
                </option>
              ))}
            </select>
          </div>

          {selectedPrecedent && (
            <button
              onClick={() => setSelectedPrecedentId('')}
              className="inline-flex items-center gap-1 text-[11px] text-on-surface-variant hover:text-danger self-start md:self-auto"
            >
              <X size={12} /> Clear Case Focus
            </button>
          )}
        </div>
      )}

      {/* ── Focused Precedent Info Banner ── */}
      {selectedPrecedent && (
        <motion.div
          initial={{ opacity: 0, y: -4 }}
          animate={{ opacity: 1, y: 0 }}
          className="mt-2 p-3 rounded-xl bg-gradient-to-r from-primary/10 to-indigo-50 border border-primary/20 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2"
        >
          <div className="min-w-0">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-xs font-bold text-primary flex items-center gap-1">
                <Scale size={13} /> {selectedPrecedent.title}
              </span>
              <span className="text-[10px] px-2 py-0.5 rounded-full bg-primary/15 text-primary font-mono font-medium">
                {selectedPrecedent.citation || selectedPrecedent.court}
              </span>
            </div>
            <p className="text-[11px] text-on-surface-variant line-clamp-1 mt-0.5">
              {selectedPrecedent.aiSummary}
            </p>
          </div>

          {/* Quick Precedent Question Chips */}
          <div className="flex items-center gap-1.5 flex-wrap flex-shrink-0">
            <button
              onClick={() => handleSend(`How do I apply the holding in ${selectedPrecedent.title} to support my client?`)}
              className="px-2 py-1 rounded-lg bg-surface border border-outline-variant hover:border-primary text-[10px] font-medium text-on-surface hover:text-primary transition-colors"
            >
              Apply to Client
            </button>
            <button
              onClick={() => handleSend(`What is the exact ratio decidendi and binding principle of ${selectedPrecedent.title}?`)}
              className="px-2 py-1 rounded-lg bg-surface border border-outline-variant hover:border-primary text-[10px] font-medium text-on-surface hover:text-primary transition-colors"
            >
              Extract Ratio
            </button>
            <button
              onClick={() => handleSend(`How might opposing counsel or the prosecutor distinguish ${selectedPrecedent.title}?`)}
              className="px-2 py-1 rounded-lg bg-surface border border-outline-variant hover:border-primary text-[10px] font-medium text-on-surface hover:text-primary transition-colors"
            >
              Counter-Arguments
            </button>
          </div>
        </motion.div>
      )}

      {/* ── Main Chat Area ──────────────────────────────────── */}
      <div className="flex-1 overflow-y-auto py-5 space-y-6">
        {/* Empty State with Curated Starters */}
        {messages.length === 0 ? (
          <div className="max-w-4xl mx-auto space-y-8 py-4">
            <div className="text-center space-y-2">
              <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-primary/10 text-primary text-xs font-semibold mb-2">
                <Sparkles size={13} /> Tool-using agent • verified citations
              </div>
              <h2 className="text-2xl font-bold text-on-surface tracking-tight" style={{ fontFamily: 'var(--font-display)' }}>
                How can JurisConsult assist your legal strategy today?
              </h2>
              <p className="text-sm text-on-surface-variant max-w-xl mx-auto">
                Ask any question on the Constitution (e.g. Article 21), inspect machine-readable statutes, analyze retrieved similar cases, or formulate court submissions.
              </p>
            </div>

            {/* Quick Constitutional & Statutory Chips */}
            <div className="flex flex-wrap items-center justify-center gap-2">
              <button
                onClick={() => handleSend('What is the scope and interpretation of Article 21 of the Constitution of India?')}
                className="px-3.5 py-1.5 rounded-full border border-primary/30 bg-primary/5 hover:bg-primary/15 text-xs font-semibold text-primary transition-all flex items-center gap-1.5 shadow-sm"
              >
                <BookOpen size={12} /> Article 21 (Constitution of India)
              </button>
              <button
                onClick={() => handleSend('How does Section 482 CrPC / Section 528 BNSS empower the High Court to quash an FIR?')}
                className="px-3.5 py-1.5 rounded-full border border-outline-variant bg-surface hover:bg-surface-container text-xs font-medium text-on-surface transition-all flex items-center gap-1.5"
              >
                <Scale size={12} /> Section 482 CrPC / 528 BNSS
              </button>
              <button
                onClick={() => handleSend('What are the key differences between Section 420 IPC and Section 318 BNS?')}
                className="px-3.5 py-1.5 rounded-full border border-outline-variant bg-surface hover:bg-surface-container text-xs font-medium text-on-surface transition-all flex items-center gap-1.5"
              >
                <BookOpenCheck size={12} /> IPC to BNS Transition
              </button>
              <button
                onClick={() => handleSend('What are the triple test conditions for regular bail under Supreme Court rulings?')}
                className="px-3.5 py-1.5 rounded-full border border-outline-variant bg-surface hover:bg-surface-container text-xs font-medium text-on-surface transition-all flex items-center gap-1.5"
              >
                <ShieldAlert size={12} /> Regular Bail & Triple Test
              </button>
            </div>

            {/* Starter Categories Grid */}
            <div className="grid md:grid-cols-2 gap-4 pt-2">
              {startersData?.categories?.map((cat) => (
                <div
                  key={cat.id}
                  className="card-surface p-4 rounded-2xl border border-outline-variant space-y-3 hover:border-primary/40 transition-colors"
                >
                  <div className="flex items-center gap-2 font-bold text-xs text-on-surface uppercase tracking-wide">
                    {getCategoryIcon(cat.icon)}
                    {cat.label}
                  </div>
                  <div className="space-y-2">
                    {cat.prompts.map((p, i) => (
                      <button
                        key={i}
                        onClick={() => handleSend(p)}
                        className="w-full text-left p-2.5 rounded-xl bg-surface-container/60 hover:bg-primary/10 hover:text-primary border border-transparent hover:border-primary/20 text-xs text-on-surface transition-all flex items-center justify-between group"
                      >
                        <span className="line-clamp-2 leading-relaxed">{p}</span>
                        <ArrowRight size={13} className="text-on-surface-variant group-hover:text-primary opacity-0 group-hover:opacity-100 transition-opacity flex-shrink-0 ml-2" />
                      </button>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>
        ) : (
          /* Message List */
          <div className="space-y-6 max-w-4xl mx-auto">
            {messages.map((m, idx) => (
              <motion.div
                key={idx}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                className={cn(
                  'flex gap-3 text-sm leading-relaxed',
                  m.role === 'user' ? 'justify-end' : 'justify-start'
                )}
              >
                {m.role === 'assistant' && (
                  <div className="w-8 h-8 rounded-xl bg-primary/10 text-primary flex items-center justify-center flex-shrink-0 mt-0.5">
                    <Bot size={16} />
                  </div>
                )}

                <div className={cn('flex flex-col max-w-[88%]', m.role === 'user' ? 'items-end' : 'items-start')}>
                  {m.focusPrecedentTitle && m.role === 'user' && (
                    <span className="text-[10px] text-on-surface-variant font-medium mb-1 flex items-center gap-1">
                      <Target size={10} className="text-primary" /> Case: {m.focusPrecedentTitle}
                    </span>
                  )}

                  <div
                    className={cn(
                      'p-4 md:p-5 rounded-2xl text-xs md:text-sm shadow-sm relative group w-full',
                      m.role === 'user'
                        ? 'bg-primary text-white rounded-br-none'
                        : 'bg-surface border border-outline-variant text-on-surface rounded-bl-none'
                    )}
                  >
                    {m.role === 'assistant' ? (
                      <Markdown>{m.content}</Markdown>
                    ) : (
                      <div className="whitespace-pre-line leading-relaxed">{m.content}</div>
                    )}

                    {/* Copy button */}
                    {m.role === 'assistant' && (
                      <button
                        onClick={() => handleCopy(m.content, idx)}
                        className="absolute top-2.5 right-2.5 p-1.5 rounded-lg opacity-0 group-hover:opacity-100 bg-surface-container text-on-surface-variant hover:text-on-surface transition-opacity"
                        title="Copy analysis"
                      >
                        {copiedIdx === idx ? <Check size={12} className="text-success" /> : <Copy size={12} />}
                      </button>
                    )}
                  </div>

                  {m.role === 'assistant' && (
                    <AgentEvidence trace={m.trace} citations={m.citations} unverified={m.unverifiedCitations} />
                  )}

                  {/* ── Statute card (VerdictIQ statute database) ───────── */}
                  {m.statutoryProvisions && m.statutoryProvisions.length > 0 && (
                    <div className="mt-3 w-full space-y-2.5">
                      {m.statutoryProvisions.map((prov, pIdx) => (
                        <div
                          key={pIdx}
                          className="p-4 rounded-2xl border border-primary/25 bg-gradient-to-br from-primary/5 via-surface to-indigo-50/20 shadow-xs space-y-2.5"
                        >
                          <div className="flex items-center justify-between gap-2 flex-wrap">
                            <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-primary/15 text-primary tracking-wide uppercase">
                              <BookOpen size={10} /> Statute text • {prov.act_title}
                            </span>
                            {prov.url && (
                              <a
                                href={prov.url}
                                target="_blank"
                                rel="noreferrer noopener"
                                className="inline-flex items-center gap-1 text-[11px] font-semibold text-primary hover:underline"
                              >
                                <span>Official source</span>
                                <ExternalLink size={11} />
                              </a>
                            )}
                          </div>

                          <div>
                            <h4 className="text-xs font-bold text-on-surface flex items-center gap-1.5">
                              {prov.provision_type.toUpperCase()} {prov.number}: {prov.heading}
                            </h4>
                            <div className="mt-1.5 p-3 rounded-xl bg-surface/90 border border-outline-variant/70 text-xs text-on-surface/95 italic font-serif leading-relaxed max-h-48 overflow-y-auto">
                              "{prov.text}"
                            </div>
                            {prov.mappings && prov.mappings.filter((mp) => mp.to_act && mp.to_act !== prov.act_id).length > 0 && (
                              <p className="mt-1.5 text-[11px] text-on-surface-variant">
                                <span className="font-semibold text-on-surface">Corresponds to:</span>{' '}
                                {prov.mappings
                                  .filter((mp) => mp.to_act && mp.to_act !== prov.act_id)
                                  .map((mp) => `${String(mp.to_act).toUpperCase()} ${mp.to_number}${mp.verified ? '' : ' (unverified)'}`)
                                  .join(', ')}
                              </p>
                            )}
                          </div>

                          {/* Reported judgments attached to the provision (if any) */}
                          {prov.judgments && prov.judgments.length > 0 && (
                            <div className="pt-2 border-t border-primary/15">
                              <p className="text-[10px] font-bold text-on-surface-variant uppercase tracking-wider mb-1.5 flex items-center gap-1">
                                <Scale size={11} /> Judgments interpreting this provision:
                              </p>
                              <div className="space-y-1.5">
                                {prov.judgments.slice(0, 3).map((j, jIdx) => (
                                  <div
                                    key={jIdx}
                                    className="p-2.5 rounded-xl bg-surface border border-outline-variant text-[11px] space-y-1"
                                  >
                                    <div className="flex items-center justify-between gap-2 flex-wrap">
                                      <span className="font-bold text-primary">{j.title}</span>
                                      <div className="flex items-center gap-2 text-[10px] text-outline">
                                        <span>{j.court}</span>
                                        {j.cnr && <span className="font-mono bg-surface-container px-1 rounded">CNR: {j.cnr}</span>}
                                      </div>
                                    </div>
                                    {j.ratio_decidendi && (
                                      <p className="text-[11px] text-on-surface-variant leading-relaxed line-clamp-3">
                                        <span className="font-semibold text-on-surface">Ratio:</span> {j.ratio_decidendi}
                                      </p>
                                    )}
                                    {j.applied_to_this_section && (
                                      <p className="text-[10px] text-outline font-medium">
                                        <span className="text-primary font-semibold">Application:</span> {j.applied_to_this_section}
                                      </p>
                                    )}
                                  </div>
                                ))}
                              </div>
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  )}

                  {/* Detected Case Law Badges */}
                  {!m.citations && m.detectedCases && m.detectedCases.length > 0 && (
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      <span className="text-[10px] font-bold text-on-surface-variant flex items-center gap-1 mr-1">
                        <Scale size={10} /> Cited Authorities:
                      </span>
                      {m.detectedCases.map((c, i) => (
                        <button
                          key={i}
                          onClick={() => handleSend(`Provide a detailed analysis of the ratio decidendi in ${c}`)}
                          className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] bg-secondary/10 hover:bg-secondary/20 text-secondary font-medium border border-secondary/20 transition-colors"
                          title="Click to ask about this case"
                        >
                          <BookOpen size={10} />
                          {c}
                        </button>
                      ))}
                    </div>
                  )}

                  {/* Suggested Follow-Ups */}
                  {m.suggestedFollowUps && m.suggestedFollowUps.length > 0 && idx === messages.length - 1 && !isLoading && (
                    <div className="mt-3 space-y-1.5">
                      <p className="text-[11px] font-semibold text-on-surface-variant">
                        Probing Follow-ups:
                      </p>
                      <div className="flex flex-wrap gap-1.5">
                        {m.suggestedFollowUps.map((q, i) => (
                          <button
                            key={i}
                            onClick={() => handleSend(q)}
                            className="px-3 py-1.5 rounded-xl border border-outline-variant bg-surface hover:bg-surface-container text-xs text-on-surface transition-colors font-medium text-left shadow-2xs"
                          >
                            {q}
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                </div>

                {m.role === 'user' && (
                  <div className="w-8 h-8 rounded-xl bg-surface-container-high text-on-surface flex items-center justify-center flex-shrink-0 mt-0.5">
                    <UserIcon size={16} />
                  </div>
                )}
              </motion.div>
            ))}

            {isLoading && (
              <div className="flex items-center gap-3 p-4 rounded-2xl bg-surface border border-outline-variant w-fit text-xs text-on-surface-variant shadow-sm">
                <Sparkles size={16} className="text-primary animate-spin" />
                <span>Searching the case index, reading judgments and checking statutes...</span>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>
        )}
      </div>

      {/* ── Input Box ────────────────────────────────────────── */}
      <div className="pt-2">
        <div className="relative rounded-2xl border border-outline-variant bg-surface focus-within:border-primary focus-within:ring-2 focus-within:ring-primary/20 transition-all shadow-sm">
          <textarea
            ref={textareaRef}
            rows={2}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                handleSend();
              }
            }}
            placeholder={
              selectedPrecedent
                ? `Ask anything about ${selectedPrecedent.title} or how to apply it...`
                : selectedSessionId
                ? 'Ask a question grounded in the active research session & its similar cases...'
                : 'Ask JurisConsult about Indian Law, Article 21, statutes, cases, or bail grounds...'
            }
            className="w-full p-3.5 pr-24 rounded-2xl bg-transparent text-xs md:text-sm text-on-surface placeholder:text-on-surface-variant outline-none resize-none leading-relaxed"
          />

          <div className="absolute right-3 bottom-3 flex items-center gap-2">
            <button
              onClick={() => handleSend()}
              disabled={!input.trim() || isLoading}
              className="px-4 py-2 rounded-xl bg-primary text-white text-xs font-semibold hover:bg-primary-hover disabled:opacity-50 transition-all flex items-center gap-1.5 shadow-sm"
            >
              <Send size={13} />
              <span>Send</span>
            </button>
          </div>
        </div>

        <p className="text-[11px] text-center text-on-surface-variant mt-2">
          VerdictIQ JurisConsult • answers cite only authorities it retrieved; anything unverified is flagged • always confirm citations in official law reports before filing.
        </p>
      </div>
    </div>
  );
}
