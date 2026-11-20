import { motion } from 'framer-motion';
import { BrandMark } from '@/components/shared/BrandMark';
import { Logo } from '@/components/shared/Logo';
import { PORTAL_URL } from '@/lib/portal';
import { enter } from '@/lib/motion';

const POINTS: [string, string][] = [
  ['10,190', 'Supreme Court judgments, searched by meaning'],
  ['5', 'measured dimensions behind every similarity score'],
  ['9', 'statutes in full text, old codes beside new'],
];

/** Left-hand "front page" shown beside the sign-in and registration forms (desktop). */
export function AuthPanel({ variant }: { variant: 'login' | 'register' }) {
  const today = new Date().toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' });
  return (
    <motion.aside
      initial={{ opacity: 0, x: -20 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ duration: 0.6, ease: [0.16, 1, 0.3, 1] }}
      className="relative hidden lg:flex flex-col justify-between overflow-hidden border-r border-rule/70 bg-surface-container-low px-12 py-10"
    >
      {/* Centred masthead, as on the front page: dateline, nameplate, motto, one double rule */}
      <div className="text-center">
        <p className="font-serif-body italic text-[14.5px] text-outline">{today}</p>
        <a href={PORTAL_URL} aria-label="VerdictIQ home" className="ink-in mt-3 inline-block"><Logo size="xl" /></a>
        <p className="mt-4 mb-5 flex items-center justify-center gap-3 font-condensed text-[11px] font-medium uppercase tracking-[0.28em] text-on-surface-variant">
          Measured <i className="block h-[5px] w-[5px] rotate-45 bg-gold" /> Explained <i className="block h-[5px] w-[5px] rotate-45 bg-gold" /> Verified
        </p>
        <div className="rule-print border-t-[3px] border-double border-rule" />
      </div>

      <div className="py-8">
        <h1 className="font-headline font-black text-[46px] xl:text-[54px] leading-[1.0]">
          {variant === 'login' ? (
            <>
              <span className="typeset-line"><span>Describe the facts.</span></span>
              <span className="typeset-line"><span style={{ animationDelay: '0.1s' }}>Find the <em className="text-primary">precedent.</em></span></span>
              <span className="typeset-line"><span style={{ animationDelay: '0.2s' }}>Check every citation.</span></span>
            </>
          ) : (
            <>
              <span className="typeset-line"><span>Free to use.</span></span>
              <span className="typeset-line"><span style={{ animationDelay: '0.1s' }}><em className="text-primary">Honest</em> by design.</span></span>
            </>
          )}
        </h1>
        <p className="font-serif-body italic text-[19px] leading-relaxed text-on-surface-variant mt-4 max-w-md">
          {variant === 'login'
            ? 'Legal research for Indian law that shows its evidence — and says so when it cannot verify something.'
            : 'Every feature, free — with 100 research matters on your own account.'}
        </p>
      </div>

      <div>
        <div className="grid grid-cols-3 border-t border-rule">
          {POINTS.map(([n, label], i) => (
            <motion.div
              key={label}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={enter(0.4 + i * 0.08)}
              className={i > 0 ? 'border-l border-outline-variant pl-4 py-4' : 'py-4 pr-4'}
            >
              <p className="font-headline font-black text-[30px] leading-none">{n}</p>
              <p className="text-[12px] leading-snug text-on-surface-variant mt-1.5">{label}</p>
            </motion.div>
          ))}
        </div>
        <div className="flex items-center justify-between mt-5 text-[12px] text-outline">
          <span>A research aid · not legal advice</span>
          <BrandMark className="h-4 w-auto opacity-70" />
        </div>
      </div>
    </motion.aside>
  );
}
