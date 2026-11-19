import { motion } from 'framer-motion';
import { BrandMark } from '@/components/shared/BrandMark';
import { Logo } from '@/components/shared/Logo';
import { PORTAL_URL } from '@/lib/portal';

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
      <div>
        <div className="flex items-center justify-between border-b border-rule pb-3 kicker text-[12px] text-on-surface-variant">
          <span>Vol. III — the v3 edition</span>
          <span className="text-primary">{today}</span>
        </div>
        <div className="py-6 text-center border-b-[3px] border-double border-rule">
          <a href={PORTAL_URL} aria-label="VerdictIQ home"><Logo size="xl" /></a>
          <p className="kicker text-[12px] text-on-surface-variant mt-3">Measured · Explained · Verified</p>
        </div>
      </div>

      <div className="py-8">
        <p className="kicker text-[12.5px] text-primary flex items-center gap-3">{variant === 'login' ? 'Lead story' : 'Public notice'}<span className="h-px w-10 bg-primary" /></p>
        <h1 className="font-headline font-black text-[46px] xl:text-[54px] leading-[1.0] mt-3">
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
        <div className="grid grid-cols-3 border-y border-rule">
          {POINTS.map(([n, label], i) => (
            <motion.div
              key={label}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.4 + i * 0.08 }}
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
