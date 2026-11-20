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
import { Reveal, Stagger, StaggerItem } from '@/components/motion/Reveal';
import { CountUp } from '@/components/motion/CountUp';

const container: Variants = { hidden: {}, visible: { transition: { staggerChildren: 0.06 } } };
const item: Variants = { hidden: { opacity: 0, y: 12 }, visible: { opacity: 1, y: 0, transition: { duration: 0.5, ease: [0.16, 1, 0.3, 1] } } };

const SAMPLES = [
  ['Anticipatory bail · 498A', 'In-laws named in a 498A FIR after a matrimonial dispute; not yet arrested; anticipatory bail?'],
  ['Cheque bounce · s.138', 'Cheque for ₹4,50,000 returned for insufficient funds; notice served; drawer says it was a security cheque.'],
];

const TOOLS = [
  { to: '/chat', icon: Sparkles, title: 'Ask JurisConsult', blurb: 'A question of law, answered with sources.' },
  { to: '/verify', icon: ShieldCheck, title: 'Verify a draft', blurb: 'Check every case, quote and section.' },
  { to: '/tools/bns-converter', icon: ArrowRightLeft, title: 'Convert a section', blurb: 'IPC → BNS, CrPC → BNSS, IEA → BSA.' },
  { to: '/statutes', icon: BookOpen, title: 'Find a statute', blurb: 'Full text of the old and new codes.' },
];

/** A newspaper column head: Playfair title, optional link, heavy rule underneath. */
function ColumnHead({ title, to, link }: { title: string; to?: string; link?: string }) {
  return (
    <div className="flex items-baseline justify-between gap-3 border-b-2 border-ink pb-2">
      <h2 className="font-headline font-extrabold text-[22px] leading-tight">{title}</h2>
      {to && link && (
        <Link to={to} className="group inline-flex items-center gap-1.5 font-condensed text-[12px] font-semibold uppercase tracking-[0.1em] text-primary">
          {link} <ArrowRight size={13} className="transition-transform group-hover:translate-x-1" />
        </Link>
      )}
    </div>
  );
}

function StatusMark({ s }: { s: ResearchSession }) {
  if (s.status === 'complete') return <span className="inline-flex items-center gap-1 text-[12px] text-tertiary"><CheckCircle2 size={12} /> {s.judgmentCount} precedent{s.judgmentCount === 1 ? '' : 's'}</span>;
  if (s.status === 'error') return <span className="inline-flex items-center gap-1 text-[12px] text-danger"><CircleAlert size={12} /> Needs a retry</span>;
  return <span className="inline-flex items-center gap-1 text-[12px] text-primary"><Loader2 size={12} className="animate-spin" /> Researching</span>;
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
      {/* Lead: greeting headline, dateline below it */}
      <motion.header variants={item}>
        <h1 className="font-headline font-black text-[34px] md:text-[46px] leading-[1.02]">
          <span className="typeset-line"><span>{greeting}, {user?.firstName || 'counsel'}.</span></span>
        </h1>
        <p className="mt-2 font-serif-body italic text-[16px] text-on-surface-variant">
          Your research desk
          {stats && <> · {stats.totalSessions} matter{stats.totalSessions === 1 ? '' : 's'} on file</>}
        </p>
      </motion.header>

      {/* Research form | note of the day, divided by a column rule */}
      <div className="grid grid-cols-1 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)] gap-8 lg:gap-0 mt-7 [&>*]:min-w-0">
        <motion.form
          variants={item}
          onSubmit={startResearch}
          className="lg:mr-8 self-start rounded-sm border-[1.5px] border-ink bg-surface-container-lowest transition-shadow focus-within:shadow-[4px_4px_0_var(--color-primary)]"
        >
          <textarea
            value={facts}
            onChange={(e) => setFacts(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) startResearch(); }}
            rows={4}
            placeholder="Describe the matter as you would to a senior — who, what happened, which sections, what relief you need…"
            className="ruled-paper block w-full resize-none bg-transparent px-5 pt-4 pb-1 font-serif-body text-[18px] outline-none placeholder:italic"
            aria-label="Case facts"
          />
          <div className="flex flex-wrap gap-1.5 px-5 pt-2 pb-4">
            {SAMPLES.map(([label, text]) => (
              <button
                key={label}
                type="button"
                onClick={() => setFacts(text)}
                className="rounded-sm border border-dashed border-outline-variant px-2.5 py-1.5 font-condensed text-[11.5px] font-semibold uppercase tracking-[0.08em] text-on-surface-variant transition-colors hover:border-solid hover:border-primary hover:bg-primary/[0.06] hover:text-primary"
              >
                {label}
              </button>
            ))}
          </div>
          <div className="flex items-center justify-between gap-3 border-t border-dashed border-outline-variant px-5 py-3">
            <span className="font-serif-body italic text-[14px] text-outline">Ctrl + Enter to start</span>
            <button type="submit" className="letterpress inline-flex items-center gap-2 rounded-sm bg-primary px-4 h-10 font-condensed text-[12.5px] font-semibold uppercase tracking-[0.12em] text-white hover:bg-primary-hover">
              Find precedents <ArrowRight size={15} />
            </button>
          </div>
        </motion.form>

        <motion.aside variants={item} className="lg:border-l lg:border-outline-variant lg:pl-8">
          <div className="clipping relative px-6 pt-6 pb-5">
            <svg className="absolute -top-4 right-7 h-12 w-5" viewBox="0 0 22 54" fill="none" stroke="#8D8677" strokeWidth="2" strokeLinecap="round" aria-hidden="true"><path d="M7 14V44a5 5 0 0 0 10 0V8a7 7 0 0 0-14 0v34" /></svg>
            <p className="font-headline font-black text-[38px] leading-none text-gold-ink">{note.year}</p>
            <h2 className="font-headline italic font-bold text-[20px] leading-snug mt-2">{note.name}</h2>
            <p className="kicker text-[11px] text-outline mt-1.5">{note.citation}</p>
            <p className="font-serif-body text-[15.5px] leading-relaxed text-on-surface-variant mt-3 border-t border-outline-variant pt-3">
              <span className="kicker text-[11px] text-primary mr-2">Held</span>{note.held}
            </p>
            <Link to={`/chat?q=${encodeURIComponent(`What did the Supreme Court hold in ${note.name}, and how is it applied today?`)}`} className="group mt-4 inline-flex items-center gap-1.5 font-condensed text-[12px] font-semibold uppercase tracking-[0.1em] text-primary">
              Ask JurisConsult about it <ArrowRight size={14} className="transition-transform group-hover:translate-x-1" />
            </Link>
          </div>
        </motion.aside>
      </div>

      {/* Tools: index cards that lift like letterpress */}
      <Reveal as="section" className="mt-12">
        <ColumnHead title="Tools" />
        <Stagger className="grid grid-cols-2 lg:grid-cols-4 gap-3 mt-4" gap={0.06}>
          {TOOLS.map(({ to, icon: Icon, title, blurb }) => (
            <StaggerItem key={to} className="flex">
            <Link
              to={to}
              onMouseEnter={() => prefetchRoute(to)}
              className="letterpress group flex flex-1 flex-col rounded-sm border border-rule/70 bg-surface-container-lowest p-4 md:p-5 hover:border-ink"
            >
              <Icon size={22} strokeWidth={1.5} className="text-on-surface transition-colors group-hover:text-primary" />
              <p className="font-headline font-extrabold text-[18px] mt-3 leading-snug">{title}</p>
              <p className="font-serif-body text-[14.5px] leading-snug text-on-surface-variant mt-1 flex-1">{blurb}</p>
              <span className="mt-3 inline-flex items-center gap-1 font-condensed text-[12px] font-semibold uppercase tracking-[0.1em] text-primary">
                Open <ArrowRight size={13} className="transition-transform group-hover:translate-x-1" />
              </span>
            </Link>
            </StaggerItem>
          ))}
        </Stagger>
      </Reveal>

      {/* Numbers, divided by column rules */}
      <Reveal as="section" className="mt-6 grid grid-cols-2 md:grid-cols-4 gap-y-5 bg-surface-container-low py-5 md:divide-x md:divide-outline-variant">
        {[
          ['Matters researched', stats?.totalSessions],
          ['Precedents found', stats?.totalJudgmentsRetrieved],
          ['Bookmarks', stats?.totalBookmarks],
          ['Sessions left', left],
        ].map(([label, value]) => (
          <div key={String(label)} className="px-6">
            {isLoading ? <div className="h-9 w-16 skeleton-shimmer" /> : <p className="font-headline font-black text-[34px] leading-none">{typeof value === 'number' ? <CountUp value={value} /> : '—'}</p>}
            <p className="kicker text-[10.5px] text-outline mt-2">{label}</p>
          </div>
        ))}
      </Reveal>

      {/* Recent matters | bookmarks, divided by a column rule */}
      <div className="grid grid-cols-1 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)] gap-10 lg:gap-0 mt-12 [&>*]:min-w-0">
        <Reveal as="section" className="lg:pr-8">
          <ColumnHead title="Recent matters" to="/history" link="All matters" />
          {isLoading ? (
            <div className="space-y-2 pt-3">{[0, 1, 2].map((i) => <div key={i} className="h-14 skeleton-shimmer" />)}</div>
          ) : data?.recentSessions?.length ? (
            <Stagger as="ol" gap={0.05} delay={0.1}>
              {data.recentSessions.slice(0, 6).map((s, i) => (
                <StaggerItem as="li" key={s.id} className="border-b border-outline-variant last:border-b-0">
                  <Link
                    to={`/research/${s.id}`}
                    onMouseEnter={() => prefetchResearch(s.id)}
                    className="row-nudge group flex items-center gap-4 py-3.5"
                  >
                    <span className="w-8 shrink-0 font-headline font-black text-[24px] leading-none text-gold-ink/60 transition-colors group-hover:text-gold-ink">{String(i + 1).padStart(2, '0')}</span>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate font-serif-body font-semibold text-[16.5px] text-on-surface transition-colors group-hover:text-primary">{s.title || 'Untitled matter'}</span>
                      <span className="flex items-center gap-3 mt-0.5"><StatusMark s={s} /><span className="text-[12px] text-outline">{formatRelativeDate(s.createdAt)}</span></span>
                    </span>
                    <ArrowRight size={16} className="text-outline-variant transition-all group-hover:translate-x-1 group-hover:text-primary" />
                  </Link>
                </StaggerItem>
              ))}
            </Stagger>
          ) : (
            <p className="py-8 text-center font-serif-body italic text-[16px] text-on-surface-variant">No matters yet. Describe your facts above to start the first one.</p>
          )}
        </Reveal>

        <Reveal as="section" delay={0.08} className="lg:border-l lg:border-outline-variant lg:pl-8">
          <ColumnHead title="Bookmarked" to="/bookmarks" link="All" />
          {data?.pinnedJudgments?.length ? (
            <Stagger as="ul" gap={0.05} delay={0.15}>
              {data.pinnedJudgments.slice(0, 5).map((j) => (
                <StaggerItem as="li" key={j.id} className="border-b border-outline-variant last:border-b-0">
                  <a href={j.indianKanoonUrl} target="_blank" rel="noreferrer noopener" className="row-nudge group block py-3">
                    <span className="block font-headline italic font-bold text-[16px] leading-snug transition-colors group-hover:text-primary">{formatCaseTitle(j.title)}</span>
                    <span className="kicker text-[10.5px] text-outline">{[j.court, j.decisionDate?.slice(0, 4)].filter(Boolean).join(' · ')}</span>
                  </a>
                </StaggerItem>
              ))}
            </Stagger>
          ) : (
            <div className={cn('py-8 text-center')}>
              <Bookmark size={20} className="mx-auto text-outline-variant" />
              <p className="font-serif-body italic text-[15px] text-on-surface-variant mt-2">Judgments you bookmark from a matter appear here.</p>
            </div>
          )}
        </Reveal>
      </div>
    </motion.div>
  );
}
