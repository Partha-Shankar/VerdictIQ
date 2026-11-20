import { useEffect, useMemo, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { AnimatePresence, motion } from 'framer-motion';
import {
  ArrowRight, ArrowUp, BadgeCheck, BookOpen, Check, Copy, Download, ExternalLink, Gavel, Plus, RotateCcw, Scale, Target, X,
} from 'lucide-react';
import { toast } from 'sonner';
import {
  chatApi,
  type AgentCitation,
  type AgentTraceStep,
  type ChatMessage,
  type StatuteJudgmentItem,
  type StatutoryProvisionItem,
} from '@/lib/api/chat.api';
import { researchApi } from '@/lib/api/research.api';
import { useSessionState } from '@/lib/hooks/useSessionState';
import { describeApiError } from '@/lib/utils/apiError';
import { cn } from '@/lib/utils/cn';
import { formatCaseTitle } from '@/lib/utils/format';
import { Markdown } from '@/components/shared/Markdown';
import { BrandMark } from '@/components/shared/BrandMark';
import { AgentEvidence, TOOL_LABELS } from '@/components/chat/AgentEvidence';
import { StatuteCard } from '@/components/chat/StatuteCard';
import { enter } from '@/lib/motion';

interface Turn extends ChatMessage {
  detectedCases?: string[];
  statutoryProvisions?: StatutoryProvisionItem[];
  reportedJudgments?: StatuteJudgmentItem[];
  suggestedFollowUps?: string[];
  modelUsed?: string;
  focusPrecedentTitle?: string;
  trace?: AgentTraceStep[];
  citations?: AgentCitation[];
  unverifiedCitations?: string[];
  /** The answer failed; `retry` holds the question to send again. */
  error?: boolean;
  retry?: string;
  at?: number;
}

const QUICK = [
  { label: 'Article 21, in practice', q: 'What is the scope of Article 21 of the Constitution, and which Supreme Court judgments define it?' },
  { label: 'Quashing an FIR', q: 'When will the High Court quash an FIR under Section 482 CrPC / Section 528 BNSS? Cite the leading Supreme Court cases.' },
  { label: 'IPC 420 → BNS 318', q: 'How does Section 420 IPC map to the BNS, and did anything change in the offence?' },
  { label: 'Bail in 498A matters', q: 'What does the Supreme Court say about arrest and anticipatory bail in Section 498A IPC cases?' },
];

/** Split an answer into blocks so a fresh answer can be revealed paragraph by paragraph. */
const blocksOf = (md: string) => md.split(/\n{2,}(?=\S)/).filter((b) => b.trim());

function AnswerBody({ content, fresh }: { content: string; fresh: boolean }) {
  const blocks = useMemo(() => blocksOf(content), [content]);
  if (!fresh) return <Markdown>{content}</Markdown>;
  return (
    <div>
      {blocks.map((b, i) => (
        <motion.div
          key={i}
          initial={{ opacity: 0, y: 8, filter: 'blur(3px)' }}
          animate={{ opacity: 1, y: 0, filter: 'blur(0px)' }}
          transition={{ delay: Math.min(i, 14) * 0.07, duration: 0.45, ease: [0.16, 1, 0.3, 1] }}
        >
          <Markdown>{b}</Markdown>
        </motion.div>
      ))}
    </div>
  );
}

/** Shown while the agent works: honest about what it is doing and how long it can take. */
function Thinking({ since }: { since: number }) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    const t = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(t);
  }, []);
  const secs = Math.max(0, Math.round((now - since) / 1000));
  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} className="flex gap-4">
      <div className="w-9 shrink-0 pt-1"><BrandMark className="h-6 w-auto overflow-visible" animated loop /></div>
      <div className="flex-1 border-t border-outline-variant pt-3">
        <div className="flex items-center gap-3">
          <span className="kicker text-[12px] text-primary">JurisConsult is researching</span>
          <span className="ink-dots"><i /><i /><i /></span>
          <span className="font-mono text-[11px] text-outline">{secs}s</span>
        </div>
        <p className="mt-1.5 font-serif-body italic text-[15px] text-on-surface-variant">
          It searches the case law, reads the judgments and checks the statute before answering
          {secs > 20 ? ' — free AI tiers can take up to a minute.' : '.'}
        </p>
        <div className="mt-3 space-y-2">
          {[92, 78, 64].map((w, i) => (
            <div key={i} className="h-3 skeleton-shimmer rounded-sm" style={{ width: `${w}%`, animationDelay: `${i * 160}ms` }} />
          ))}
        </div>
      </div>
    </motion.div>
  );
}

export function JurisConsultPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const selectedSessionId = searchParams.get('sessionId') || '';
  const selectedPrecedentId = searchParams.get('precedentId') || '';
  const setFocus = (sessionId: string, precedentId: string) => {
    const next = new URLSearchParams(searchParams);
    if (sessionId) next.set('sessionId', sessionId); else next.delete('sessionId');
    if (precedentId) next.set('precedentId', precedentId); else next.delete('precedentId');
    setSearchParams(next, { replace: true });
  };

  const [messages, setMessages] = useSessionState<Turn[]>('vq.consult.messages', []);
  const [input, setInput] = useState('');
  const [pendingSince, setPendingSince] = useState<number | null>(null);
  const [copiedIdx, setCopiedIdx] = useState<number | null>(null);
  const [freshIdx, setFreshIdx] = useState<number | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const turnRefs = useRef<Record<number, HTMLDivElement | null>>({});
  const autoAsked = useRef(false);
  const isLoading = pendingSince !== null;

  const { data: startersData } = useQuery({ queryKey: ['chatStarters'], queryFn: chatApi.getStarters, staleTime: Infinity });
  const { data: sessionsData } = useQuery({ queryKey: ['userSessionsForChat'], queryFn: () => researchApi.listSessions(1, 25), staleTime: 1000 * 60 * 5 });
  const { data: matter } = useQuery({
    queryKey: ['activeSessionDetailForChat', selectedSessionId],
    queryFn: () => researchApi.getSession(selectedSessionId),
    enabled: !!selectedSessionId,
  });
  const precedents = matter?.judgments ?? [];
  const focused = precedents.find((j) => String(j.id) === String(selectedPrecedentId));

  // Authorities and statutes gathered across the conversation (the sources rail).
  const sources = useMemo(() => {
    const cites = new Map<string, AgentCitation>();
    const statutes = new Map<string, StatutoryProvisionItem>();
    messages.forEach((m) => {
      m.citations?.forEach((c) => cites.set(c.title, c));
      m.statutoryProvisions?.forEach((p) => statutes.set(`${p.act_id}:${p.number}`, p));
    });
    const lastTrace = [...messages].reverse().find((m) => m.trace?.length)?.trace ?? [];
    return { cites: [...cites.values()], statutes: [...statutes.values()], lastTrace };
  }, [messages]);

  const scrollToTurn = (idx: number) => {
    requestAnimationFrame(() => {
      const el = turnRefs.current[idx];
      const box = scrollRef.current;
      if (el && box) box.scrollTo({ top: Math.max(0, el.offsetTop - 16), behavior: 'smooth' });
    });
  };

  const autosize = () => {
    const ta = textareaRef.current;
    if (!ta) return;
    ta.style.height = 'auto';
    ta.style.height = `${Math.min(ta.scrollHeight, 220)}px`;
  };
  useEffect(autosize, [input]);

  const send = async (custom?: string, base: Turn[] = messages) => {
    const text = (custom ?? input).trim();
    if (!text || isLoading) return;
    if (custom === undefined) setInput('');
    const userTurn: Turn = { role: 'user', content: text, focusPrecedentTitle: focused?.title, at: Date.now() };
    const history = [...base.filter((m) => !m.error), userTurn];
    const userIdx = base.length;
    setMessages([...base, userTurn]);
    setPendingSince(Date.now());
    scrollToTurn(userIdx);
    try {
      const res = await chatApi.sendJurisConsultChat({
        message: text,
        history: history.map((m) => ({ role: m.role, content: m.content })),
        sessionId: selectedSessionId || undefined,
        focusPrecedent: focused
          ? { id: focused.id, title: focused.title, citation: focused.citation, court: focused.court, ratioDecidendi: focused.aiSummary, whyItMatches: focused.whyItMatches }
          : undefined,
      });
      setFreshIdx(userIdx + 1);
      setMessages((prev) => {
        return [
          ...prev,
          {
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
            at: Date.now(),
          },
        ];
      });
    } catch (err) {
      const reason = describeApiError(err);
      setMessages((prev) => [...prev, { role: 'assistant', content: reason, error: true, retry: text, at: Date.now() }]);
    } finally {
      setPendingSince(null);
      requestAnimationFrame(() => textareaRef.current?.focus());
    }
  };

  // Arriving from the portal or the command palette: /chat?q=… asks straight away.
  useEffect(() => {
    const q = searchParams.get('q');
    if (!q || autoAsked.current) return;
    autoAsked.current = true;
    const next = new URLSearchParams(searchParams);
    next.delete('q');
    setSearchParams(next, { replace: true });
    void send(q);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    textareaRef.current?.focus();
  }, []);

  const retry = (idx: number) => {
    const m = messages[idx];
    if (!m?.retry) return;
    // Drop the failed question + error, then ask again on top of the remaining conversation.
    void send(m.retry, messages.slice(0, Math.max(0, idx - 1)));
  };

  const copy = (content: string, idx: number) => {
    void navigator.clipboard.writeText(content);
    setCopiedIdx(idx);
    toast.success('Answer copied');
    setTimeout(() => setCopiedIdx(null), 1800);
  };

  const exportChat = () => {
    if (!messages.length) return;
    const text = messages.filter((m) => !m.error).map((m) => `### ${m.role === 'user' ? 'Question' : 'JurisConsult'}\n\n${m.content}\n`).join('\n---\n\n');
    const url = URL.createObjectURL(new Blob([text], { type: 'text/markdown;charset=utf-8;' }));
    const a = document.createElement('a');
    a.href = url;
    a.download = `JurisConsult_${new Date().toISOString().slice(0, 10)}.md`;
    a.click();
    URL.revokeObjectURL(url);
    toast.success('Conversation saved as Markdown');
  };

  const newConversation = () => {
    setMessages([]);
    setFreshIdx(null);
    textareaRef.current?.focus();
  };

  const placeholder = focused
    ? `Ask about ${focused.title}…`
    : selectedSessionId
      ? 'Ask about this matter and its precedents…'
      : 'Ask a question of Indian law — a section, a doctrine, a leading case…';

  return (
    <div className="flex h-[calc(100dvh-60px-64px)] md:h-[calc(100dvh-92px)]">
      {/* ── Conversation column ─────────────────────────────── */}
      <section className="flex-1 min-w-0 flex flex-col">
        {/* Matter bar */}
        <div className="shrink-0 border-b border-outline-variant bg-background/80 backdrop-blur px-4 md:px-8 py-2.5 flex flex-wrap items-center gap-2">
          <label className="flex items-center gap-2 text-[13px] min-w-0">
            <span className="kicker text-[12px] text-outline">Answering from</span>
            <select
              value={selectedSessionId}
              onChange={(e) => setFocus(e.target.value, '')}
              className="max-w-[260px] truncate rounded-md border border-outline-variant bg-surface-container-lowest px-2.5 py-1.5 text-[13px] text-on-surface outline-none focus:border-primary"
            >
              <option value="">All of Indian law</option>
              {sessionsData?.data?.map((s) => <option key={s.id} value={s.id}>Matter: {s.title}</option>)}
            </select>
          </label>
          <div className="ml-auto flex items-center gap-1">
            {messages.length > 0 && (
              <>
                <button onClick={exportChat} className="press inline-flex items-center gap-1.5 h-8 px-2.5 rounded-md text-[12.5px] text-on-surface-variant hover:bg-surface-container hover:text-on-surface" title="Save as Markdown">
                  <Download size={14} /><span className="hidden sm:inline">Save</span>
                </button>
                <button onClick={newConversation} className="press inline-flex items-center gap-1.5 h-8 px-2.5 rounded-md text-[12.5px] text-on-surface-variant hover:bg-surface-container hover:text-on-surface" title="New conversation">
                  <Plus size={14} /><span className="hidden sm:inline">New</span>
                </button>
              </>
            )}
          </div>
          {selectedSessionId && precedents.length > 0 && (
            <div className="w-full flex items-center gap-1.5 overflow-x-auto pb-0.5 [scrollbar-width:none]">
              <span className="kicker text-[12px] text-outline shrink-0 flex items-center gap-1"><Target size={11} /> Focus</span>
              <button
                onClick={() => setFocus(selectedSessionId, '')}
                className={cn('shrink-0 rounded-full border px-3 py-1 text-[12px] transition-colors', !focused ? 'border-primary bg-primary text-white' : 'border-outline-variant text-on-surface-variant hover:border-outline')}
              >
                All {precedents.length}
              </button>
              {precedents.map((j) => (
                <button
                  key={j.id}
                  onClick={() => setFocus(selectedSessionId, String(j.id))}
                  title={j.title}
                  className={cn('shrink-0 max-w-[220px] truncate rounded-full border px-3 py-1 text-[12px] font-serif-body italic transition-colors', String(j.id) === selectedPrecedentId ? 'border-primary bg-primary text-white' : 'border-outline-variant text-on-surface-variant hover:border-outline hover:text-on-surface')}
                >
                  {formatCaseTitle(j.title)}
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Thread */}
        <div ref={scrollRef} className="relative flex-1 overflow-y-auto">
          <div className="max-w-[800px] mx-auto px-4 md:px-8 py-8">
            {messages.length === 0 && !isLoading ? (
              <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="pt-4 md:pt-10">
                <BrandMark className="h-10 w-auto overflow-visible" animated />
                <h2 className="font-headline font-black text-[34px] md:text-[44px] leading-[1.04] mt-6">
                  <span className="typeset-line"><span>Ask the question.</span></span>
                  <span className="typeset-line"><span className="italic text-primary" style={{ animationDelay: '0.1s' }}>Get the authority.</span></span>
                </h2>
                <p className="font-serif-body italic text-[18px] text-on-surface-variant mt-3 max-w-xl">
                  {focused
                    ? `Ask anything about ${focused.title}, or how it applies to your matter.`
                    : selectedSessionId
                      ? `Answers will draw on “${matter?.title ?? 'your matter'}” and its precedents.`
                      : 'Every case it cites is one it actually retrieved.'}
                </p>

                <div className="mt-7 flex flex-wrap gap-2">
                  {(focused
                    ? [
                        { label: 'Apply it to my client', q: `How do I apply the holding in ${focused.title} to support my client?` },
                        { label: 'Extract the ratio', q: `What is the ratio decidendi of ${focused.title}?` },
                        { label: 'How would the other side distinguish it?', q: `How might opposing counsel distinguish ${focused.title}?` },
                      ]
                    : QUICK
                  ).map((c, i) => (
                    <motion.button
                      key={c.label}
                      initial={{ opacity: 0, y: 6 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={enter(0.25 + i * 0.05)}
                      onClick={() => void send(c.q)}
                      className="press rounded-full border border-outline-variant bg-surface-container-lowest px-3.5 py-1.5 text-[13px] text-on-surface hover:border-primary hover:text-primary transition-colors"
                    >
                      {c.label}
                    </motion.button>
                  ))}
                </div>

                {!focused && startersData?.categories?.length ? (
                  <div className="mt-10 grid sm:grid-cols-2 gap-x-8 border-t-[3px] border-double border-rule pt-2">
                    {startersData.categories.map((cat, ci) => (
                      <motion.div key={cat.id} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={enter(0.35 + ci * 0.06)} className="py-4 border-b border-outline-variant">
                        <p className="kicker text-[12px] text-gold-ink mb-2">{cat.label}</p>
                        <ul className="space-y-1">
                          {cat.prompts.slice(0, 3).map((p) => (
                            <li key={p}>
                              <button onClick={() => void send(p)} className="group w-full text-left flex items-start gap-2 py-1 text-[14.5px] font-serif-body text-on-surface hover:text-primary transition-colors">
                                <ArrowRight size={14} className="mt-1 shrink-0 text-outline group-hover:text-primary group-hover:translate-x-0.5 transition-transform" />
                                <span className="line-clamp-2">{p}</span>
                              </button>
                            </li>
                          ))}
                        </ul>
                      </motion.div>
                    ))}
                  </div>
                ) : null}
              </motion.div>
            ) : (
              <div className="space-y-9">
                {messages.map((m, idx) => (
                  <div key={idx} ref={(el) => { turnRefs.current[idx] = el; }}>
                    {m.role === 'user' ? (
                      <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="flex justify-end">
                        <div className="max-w-[85%] rounded-lg border border-primary/15 bg-primary/[0.05] px-4 py-3">
                          <p className="kicker text-[11.5px] text-primary/80 mb-1 flex items-center gap-1.5">
                            You asked{m.focusPrecedentTitle && <span className="normal-case tracking-normal font-serif-body italic text-[12px]">· on {m.focusPrecedentTitle}</span>}
                          </p>
                          <p className="font-serif-body text-[16.5px] leading-relaxed whitespace-pre-line text-on-surface">{m.content}</p>
                        </div>
                      </motion.div>
                    ) : m.error ? (
                      <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="flex gap-4">
                        <div className="w-9 shrink-0 pt-1"><BrandMark className="h-6 w-auto opacity-50" /></div>
                        <div className="flex-1 rounded-md border border-danger/25 bg-danger-bg px-4 py-3">
                          <p className="kicker text-[12px] text-danger">No answer this time</p>
                          <p className="mt-1 text-[14px] text-on-surface">{m.content}</p>
                          <button onClick={() => retry(idx)} className="press mt-2.5 inline-flex items-center gap-1.5 rounded-md border border-danger/30 bg-surface-container-lowest px-3 py-1.5 text-[12.5px] font-medium text-danger hover:bg-white">
                            <RotateCcw size={13} /> Try again
                          </button>
                        </div>
                      </motion.div>
                    ) : (
                      <motion.article initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="group flex gap-4">
                        <div className="w-9 shrink-0 pt-1"><BrandMark className="h-6 w-auto" /></div>
                        <div className="flex-1 min-w-0 border-t border-outline-variant pt-3">
                          <div className="flex items-center justify-between gap-2 mb-1">
                            <span className="kicker text-[12px] text-primary">JurisConsult</span>
                            <div className="flex items-center gap-1 opacity-60 group-hover:opacity-100 transition-opacity">
                              {m.modelUsed && <span className="font-mono text-[10.5px] text-outline mr-1 hidden sm:inline">{m.modelUsed}</span>}
                              <button onClick={() => copy(m.content, idx)} className="w-7 h-7 rounded flex items-center justify-center text-outline hover:text-on-surface hover:bg-surface-container" aria-label="Copy answer">
                                {copiedIdx === idx ? <Check size={14} className="text-tertiary" /> : <Copy size={14} />}
                              </button>
                            </div>
                          </div>
                          <AnswerBody content={m.content} fresh={idx === freshIdx} />
                          <AgentEvidence trace={m.trace} citations={m.citations} unverified={m.unverifiedCitations} onAskAbout={(t) => void send(`What did the Court hold in ${t}, and how does it bear on this question?`)} />
                          {m.statutoryProvisions && m.statutoryProvisions.length > 0 && (
                            <div className="mt-4 space-y-2.5">
                              {m.statutoryProvisions.map((p, pi) => <StatuteCard key={`${p.act_id}-${p.number}-${pi}`} prov={p} index={pi} />)}
                            </div>
                          )}
                          {m.suggestedFollowUps && m.suggestedFollowUps.length > 0 && idx === messages.length - 1 && !isLoading && (
                            <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={enter(0.5)} className="mt-5">
                              <p className="kicker text-[12px] text-outline mb-1.5">Ask next</p>
                              <div className="flex flex-col">
                                {m.suggestedFollowUps.map((q) => (
                                  <button key={q} onClick={() => void send(q)} className="group flex items-center gap-2 border-t border-outline-variant py-2 text-left text-[14.5px] font-serif-body text-on-surface hover:text-primary transition-colors">
                                    <ArrowRight size={14} className="shrink-0 text-gold group-hover:translate-x-1 transition-transform" />
                                    {q}
                                  </button>
                                ))}
                              </div>
                            </motion.div>
                          )}
                        </div>
                      </motion.article>
                    )}
                  </div>
                ))}
                <AnimatePresence>{pendingSince !== null && <Thinking since={pendingSince} />}</AnimatePresence>
                <div className="h-6" />
              </div>
            )}
          </div>
        </div>

        {/* Composer */}
        <div className="shrink-0 border-t border-outline-variant bg-background/90 backdrop-blur px-4 md:px-8 py-3">
          <div className="max-w-[800px] mx-auto">
            <AnimatePresence>
              {focused && (
                <motion.div initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: 'auto' }} exit={{ opacity: 0, height: 0 }} className="overflow-hidden">
                  <div className="mb-2 flex items-center gap-2 text-[12.5px] text-on-surface-variant">
                    <Scale size={13} className="text-primary" />
                    <span className="truncate">Focused on <span className="font-serif-body italic text-on-surface">{focused.title}</span></span>
                    <button onClick={() => setFocus(selectedSessionId, '')} className="ml-auto text-outline hover:text-danger" aria-label="Clear focus"><X size={14} /></button>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
            <div className="relative rounded-lg border border-outline bg-surface-container-lowest shadow-[0_10px_30px_-22px_rgba(40,28,8,0.6)] transition-colors focus-within:border-primary focus-within:shadow-[0_0_0_3px_rgba(0,56,168,0.12)]">
              <textarea
                ref={textareaRef}
                rows={1}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    void send();
                  }
                }}
                placeholder={placeholder}
                aria-label="Ask JurisConsult"
                className="block w-full resize-none bg-transparent px-4 pt-3.5 pb-12 font-serif-body text-[16.5px] leading-relaxed text-on-surface outline-none"
              />
              <div className="absolute inset-x-3 bottom-2.5 flex items-center justify-between gap-2">
                <span className="font-serif-body italic text-[13px] text-outline hidden sm:block">Enter to send · Shift + Enter for a new line</span>
                <motion.button
                  whileTap={{ scale: 0.92 }}
                  onClick={() => void send()}
                  disabled={!input.trim() || isLoading}
                  className="ml-auto flex h-9 w-9 items-center justify-center rounded-md bg-primary text-white transition-colors hover:bg-primary-hover disabled:bg-surface-container-high disabled:text-outline"
                  aria-label="Send"
                >
                  <ArrowUp size={17} />
                </motion.button>
              </div>
            </div>
            <p className="mt-2 text-center text-[11.5px] text-outline">
              Cites only authorities it retrieved; anything unverified is flagged. Confirm citations in the official reports before filing.
            </p>
          </div>
        </div>
      </section>

      {/* ── Sources rail ─────────────────────────────────────── */}
      <aside className="hidden xl:flex w-[320px] shrink-0 flex-col border-l border-outline-variant bg-sidebar/60">
        <div className="h-[49px] shrink-0 flex items-center px-5 border-b border-outline-variant">
          <span className="kicker text-[12px] text-on-surface">Sources in this conversation</span>
        </div>
        <div className="flex-1 overflow-y-auto px-5 py-4 space-y-6">
          <div>
            <p className="kicker text-[12px] text-tertiary flex items-center gap-1.5"><BadgeCheck size={12} /> Verified authorities · {sources.cites.length}</p>
            {sources.cites.length === 0 ? (
              <p className="mt-2 font-serif-body italic text-[14px] text-outline">Cases JurisConsult retrieves and cites will gather here, with links to the full text.</p>
            ) : (
              <ul className="mt-2">
                <AnimatePresence initial={false}>
                  {sources.cites.map((c) => (
                    <motion.li key={c.title} layout initial={{ opacity: 0, x: 8 }} animate={{ opacity: 1, x: 0 }} className="border-t border-outline-variant py-2.5">
                      <div className="flex items-start justify-between gap-2">
                        <p className="font-serif-body italic font-semibold text-[14.5px] leading-snug text-on-surface">{formatCaseTitle(c.title)}</p>
                        <span className="stamp stamp--green mt-0.5 shrink-0" title="Retrieved by VerdictIQ's own tools">Verified</span>
                      </div>
                      <p className="text-[11.5px] text-outline mt-0.5">{[c.court, c.date].filter(Boolean).join(' · ')}</p>
                      <div className="mt-1.5 flex items-center gap-3">
                        <button onClick={() => void send(`What did the Court hold in ${c.title}?`)} className="text-[12px] font-medium text-primary hover:underline">Ask about it</button>
                        {c.url && <a href={c.url} target="_blank" rel="noreferrer noopener" className="inline-flex items-center gap-1 text-[12px] text-on-surface-variant hover:text-primary">Full text <ExternalLink size={11} /></a>}
                      </div>
                    </motion.li>
                  ))}
                </AnimatePresence>
              </ul>
            )}
          </div>

          {sources.statutes.length > 0 && (
            <div>
              <p className="kicker text-[12px] text-primary flex items-center gap-1.5"><BookOpen size={12} /> Statutes quoted · {sources.statutes.length}</p>
              <ul className="mt-2">
                {sources.statutes.map((p) => (
                  <li key={`${p.act_id}:${p.number}`} className="border-t border-outline-variant py-2">
                    <p className="text-[13px] text-on-surface"><span className="font-semibold">{p.act_title}</span> · {p.number}</p>
                    <p className="text-[12px] text-outline line-clamp-1">{p.heading}</p>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {sources.lastTrace.length > 0 && (
            <div>
              <p className="kicker text-[12px] text-outline flex items-center gap-1.5"><Gavel size={12} /> Last answer, step by step</p>
              <ol className="mt-2 ml-1 border-l border-outline-variant">
                {sources.lastTrace.map((s, i) => (
                  <li key={i} className="relative pl-4 py-1 text-[12.5px] text-on-surface-variant">
                    <span className="absolute -left-[4px] top-[11px] h-[7px] w-[7px] rounded-full bg-gold" />
                    {TOOL_LABELS[s.tool] ?? s.tool}
                  </li>
                ))}
              </ol>
            </div>
          )}
        </div>
      </aside>
    </div>
  );
}
