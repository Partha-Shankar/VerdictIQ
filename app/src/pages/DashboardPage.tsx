import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { motion, type Variants } from 'framer-motion';
import { ArrowRight, ArrowRightLeft, BookOpen, Bookmark, CheckCircle2, CircleAlert, Loader2, ShieldCheck, Sparkles } from 'lucide-react';
import { dashboardApi } from '@/lib/api/dashboard.api';
import { queryKeys } from '@/lib/query/queryClient';
import { useAuth } from '@/lib/auth/useAuth';
import { formatCaseTitle, formatRelativeDate } from '@/lib/utils/format';
import { prefetchResearch, prefetchRoute } from '@/router/routeModules';
import { noteOfTheDay } from '@/lib/iconic';
import { cn } from '@/lib/utils/cn';
import type { ResearchSession } from '@/types';

const container: Variants = { hidden: {}, visible: { transition: { staggerChildren: 0.06 } } };
const item: Variants = { hidden: { opacity: 0, y: 12 }, visible: { opacity: 1, y: 0, transition: { duration: 0.5, ease: [0.16, 1, 0.3, 1] } } };

const SAMPLES = [
  'In-laws named in a 498A FIR after a matrimonial dispute; not yet arrested; anticipatory bail?',
  'Cheque for ₹4,50,000 returned for insufficient funds; notice served; drawer says it was a security cheque.',
];

const TOOLS = [
  { to: '/chat', icon: Sparkles, title: 'Ask JurisConsult', blurb: 'A question of law, answered with sources.' },
  { to: '/verify', icon: ShieldCheck, title: 'Verify a draft', blurb: 'Check every case, quote and section.' },
  { to: '/tools/bns-converter', icon: ArrowRightLeft, title: 'Convert a section', blurb: 'IPC → BNS, CrPC → BNSS, IEA → BSA.' },
  { to: '/statutes', icon: BookOpen, title: 'Find a statute', blurb: 'Full text of the old and new codes.' },
];

const CARD = 'rounded-2xl bg-surface-container-lowest ring-1 ring-black/[0.06] shadow-[0_1px_2px_rgba(40,28,8,0.04)]';

function StatusMark({ s }: { s: ResearchSession }) {
  if (s.status === 'complete') return <span className="inline-flex items-center gap-1 text-[11.5px] text-tertiary"><CheckCircle2 size={12} /> {s.judgmentCount} precedent{s.judgmentCount === 1 ? '' : 's'}</span>;
  if (s.status === 'error') return <span className="inline-flex items-center gap-1 text-[11.5px] text-danger"><CircleAlert size={12} /> Needs a retry</span>;
  return <span className="inline-flex items-center gap-1 text-[11.5px] text-primary"><Loader2 size={12} className="animate-spin" /> Researching</span>;
}

export function DashboardPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [facts, setFacts] = useState('');
  const { data, isLoading } = useQuery({ queryKey: queryKeys.dashboard.all, queryFn: dashboardApi.get });
  const note = noteOfTheDay();

  const h = new Date().getHours();
  const greeting = h < 12 ? 'Good morning' : h < 17 ? 'Good afternoon' : 'Good evening';
  const stats = data?.stats;
  const left = stats ? Math.max(0, stats.creditsTotal - stats.creditsUsed) : null;

  const startResearch = (e?: React.FormEvent) => {
    e?.preventDefault();
    const text = facts.trim();
    navigate(text ? `/research/new?facts=${encodeURIComponent(text)}` : '/research/new');
  };

  return (
    <motion.div variants={container} initial="hidden" animate="visible" className="max-w-6xl mx-auto px-5 md:px-10 py-8 md:py-10 pb-28 md:pb-12">
      <motion.header variants={item}>
        <h1 className="font-headline font-black text-[32px] md:text-[42px] leading-[1.05]">
          <span className="typeset-line"><span>{greeting}, {user?.firstName || 'counsel'}.</span></span>
        </h1>
      </motion.header>

      {/* Research box + archive note */}
      <div className="grid lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)] gap-5 mt-7">
        <motion.form
          variants={item}
          onSubmit={startResearch}
          className={cn(CARD, 'overflow-hidden transition-shadow focus-within:ring-2 focus-within:ring-primary/70 focus-within:shadow-[0_0_0_4px_rgba(0,56,168,0.08)]')}
        >
          <textarea
            value={facts}
            onChange={(e) => setFacts(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) startResearch(); }}
            rows={4}
            placeholder="Describe the matter as you would to a senior — who, what happened, which sections, what relief you need…"
            className="block w-full resize-none bg-transparent px-5 pt-5 pb-2 font-serif-body text-[18px] leading-relaxed outline-none"
            aria-label="Case facts"
          />
          <div className="flex flex-wrap gap-1.5 px-5 pb-4">
            {SAMPLES.map((s) => (
              <button key={s} type="button" onClick={() => setFacts(s)} className="press rounded-full bg-surface-container px-3 py-1 text-[12.5px] text-on-surface-variant hover:bg-primary/10 hover:text-primary transition-colors truncate max-w-full">
                {s.slice(0, 46)}…
              </button>
            ))}
          </div>
          <div className="flex items-center justify-between gap-3 bg-surface-container-low/70 px-5 py-3">
            <span className="text-[12.5px] text-outline">Ctrl + Enter to start</span>
            <button type="submit" className="press inline-flex items-center gap-2 rounded-lg bg-primary px-4 h-10 text-[13.5px] font-semibold text-white shadow-[0_8px_18px_-10px_rgba(0,56,168,0.8)] hover:bg-primary-hover">
              Find precedents <ArrowRight size={15} />
            </button>
          </div>
        </motion.form>

        <motion.aside variants={item} className={cn(CARD, 'px-6 py-5')}>
          <p className="font-headline font-black text-[34px] leading-none text-gold-ink">{note.year}</p>
          <h2 className="font-serif-body italic font-bold text-[19px] leading-snug mt-2">{note.name}</h2>
          <p className="text-[12px] text-outline mt-1">{note.citation}</p>
          <p className="font-serif-body text-[15.5px] leading-relaxed text-on-surface-variant mt-3">{note.held}</p>
          <Link to={`/chat?q=${encodeURIComponent(`What did the Supreme Court hold in ${note.name}, and how is it applied today?`)}`} className="mt-4 inline-flex items-center gap-1.5 text-[13px] font-semibold text-primary hover:gap-2.5 transition-all">
            Ask JurisConsult about it <ArrowRight size={14} />
          </Link>
        </motion.aside>
      </div>

      {/* Tools */}
      <motion.section variants={item} className="mt-10">
        <h2 className="font-headline font-extrabold text-[20px] mb-3">Tools</h2>
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          {TOOLS.map(({ to, icon: Icon, title, blurb }) => (
            <Link
              key={to}
              to={to}
              onMouseEnter={() => prefetchRoute(to)}
              className={cn(CARD, 'press group flex flex-col p-4 md:p-5 hover:-translate-y-1 hover:ring-primary/30 hover:shadow-[0_18px_36px_-22px_rgba(0,56,168,0.55)] transition-all duration-300')}
            >
              <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-primary/[0.08] text-primary group-hover:bg-primary group-hover:text-white transition-colors">
                <Icon size={19} strokeWidth={1.8} />
              </span>
              <p className="font-headline font-extrabold text-[17px] mt-3 leading-snug">{title}</p>
              <p className="text-[13.5px] leading-snug text-on-surface-variant mt-1 flex-1">{blurb}</p>
              <span className="mt-3 inline-flex items-center gap-1 text-[12.5px] font-semibold text-primary">
                Open <ArrowRight size={13} className="group-hover:translate-x-1 transition-transform" />
              </span>
            </Link>
          ))}
        </div>
      </motion.section>

      {/* Numbers */}
      <motion.section variants={item} className={cn(CARD, 'mt-5 grid grid-cols-2 md:grid-cols-4 gap-y-5 px-6 py-5')}>
        {[
          ['Matters researched', stats?.totalSessions],
          ['Precedents found', stats?.totalJudgmentsRetrieved],
          ['Bookmarks', stats?.totalBookmarks],
          ['Sessions left', left],
        ].map(([label, value]) => (
          <div key={String(label)}>
            {isLoading ? <div className="h-9 w-16 skeleton-shimmer" /> : <p className="font-headline font-black text-[32px] leading-none">{value ?? '—'}</p>}
            <p className="text-[13px] text-outline mt-1.5">{label}</p>
          </div>
        ))}
      </motion.section>

      {/* Recent matters + bookmarks */}
      <div className="grid lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)] gap-5 mt-10">
        <motion.section variants={item} className={cn(CARD, 'p-3 md:p-4')}>
          <div className="flex items-baseline justify-between px-2 pt-1 pb-2">
            <h2 className="font-headline font-extrabold text-[20px]">Recent matters</h2>
            <Link to="/history" className="text-[13px] font-semibold text-primary hover:underline">All matters →</Link>
          </div>
          {isLoading ? (
            <div className="space-y-2 p-2">{[0, 1, 2].map((i) => <div key={i} className="h-14 skeleton-shimmer rounded-lg" />)}</div>
          ) : data?.recentSessions?.length ? (
            <ul>
              {data.recentSessions.slice(0, 6).map((s, i) => (
                <motion.li key={s.id} initial={{ opacity: 0, x: -6 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.2 + i * 0.05 }}>
                  <Link
                    to={`/research/${s.id}`}
                    onMouseEnter={() => prefetchResearch(s.id)}
                    className="group flex items-center gap-3 rounded-xl px-3 py-3 hover:bg-surface-container-low transition-colors"
                  >
                    <span className="min-w-0 flex-1">
                      <span className="block truncate font-serif-body font-semibold text-[16px] text-on-surface group-hover:text-primary transition-colors">{s.title || 'Untitled matter'}</span>
                      <span className="flex items-center gap-3 mt-0.5"><StatusMark s={s} /><span className="text-[11.5px] text-outline">{formatRelativeDate(s.createdAt)}</span></span>
                    </span>
                    <ArrowRight size={16} className="text-outline-variant group-hover:text-primary group-hover:translate-x-1 transition-all" />
                  </Link>
                </motion.li>
              ))}
            </ul>
          ) : (
            <p className="px-3 py-8 text-center font-serif-body italic text-[16px] text-on-surface-variant">No matters yet. Describe your facts above to start the first one.</p>
          )}
        </motion.section>

        <motion.section variants={item} className={cn(CARD, 'p-3 md:p-4')}>
          <div className="flex items-baseline justify-between px-2 pt-1 pb-2">
            <h2 className="font-headline font-extrabold text-[20px]">Bookmarked</h2>
            <Link to="/bookmarks" className="text-[13px] font-semibold text-primary hover:underline">All →</Link>
          </div>
          {data?.pinnedJudgments?.length ? (
            <ul>
              {data.pinnedJudgments.slice(0, 5).map((j) => (
                <li key={j.id}>
                  <a href={j.indianKanoonUrl} target="_blank" rel="noreferrer noopener" className="group block rounded-xl px-3 py-2.5 hover:bg-surface-container-low transition-colors">
                    <span className="block font-serif-body italic font-semibold text-[15px] leading-snug group-hover:text-primary transition-colors">{formatCaseTitle(j.title)}</span>
                    <span className="text-[11.5px] text-outline">{[j.court, j.decisionDate?.slice(0, 4)].filter(Boolean).join(' · ')}</span>
                  </a>
                </li>
              ))}
            </ul>
          ) : (
            <div className="px-3 py-8 text-center">
              <Bookmark size={20} className="mx-auto text-outline-variant" />
              <p className="font-serif-body italic text-[15px] text-on-surface-variant mt-2">Judgments you bookmark from a matter appear here.</p>
            </div>
          )}
        </motion.section>
      </div>
    </motion.div>
  );
}
