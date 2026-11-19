import { motion } from 'framer-motion';

/** Vector paths of the VerdictIQ bookmark-V mark (traced from the brand PNG, symmetrised). viewBox 118 160 604 410. */
const V = 'M122 235L204 253L420 518L636 253L718 235L487 566L353 566Z';
const PAGES = [
  'M147 212L206 226L228 234L272 297L319 358L384 446L401 471L413 492L414 495L329 383L218 245L216 243L212 243L184 235L160 230L148 215Z',
  'M186 197L193 197L211 202L252 217L255 220L363 396L389 441L390 443L382 434L325 352L243 228L215 217L197 212L187 199Z',
  'M227 184L231 184L243 188L287 210L356 348L410 467L411 469L398 449L395 440L353 359L275 219L272 216L264 212L237 201L228 187Z',
];
const CHECK = 'M352 284L356 279L362 276L418 326L449 290L499 239L548 196L570 179L587 168L588 171L511 275L422 405L418 401L403 373L353 288Z';
const BLUE = '#0038A8';
const GOLD = '#D0A050';
const ORIGIN = { transformBox: 'view-box' as const, transformOrigin: '420px 518px' };

interface BrandMarkProps {
  className?: string;
  /** Pages fan open and the check is drawn — for loaders and the sign-in page. */
  animated?: boolean;
  /** Repeat the build animation (loaders). */
  loop?: boolean;
  title?: string;
}

export function BrandMark({ className, animated = false, loop = false, title }: BrandMarkProps) {
  const repeat = loop ? { repeat: Infinity, repeatType: 'reverse' as const, repeatDelay: 0.6 } : {};
  return (
    <svg viewBox="118 160 604 410" className={className} role={title ? 'img' : undefined} aria-label={title} aria-hidden={title ? undefined : true}>
      <g fill={BLUE}>
        {animated ? (
          <motion.path
            d={V}
            style={{ transformBox: 'view-box', transformOrigin: '420px 566px' }}
            initial={{ scaleY: 0.2, opacity: 0 }}
            animate={{ scaleY: 1, opacity: 1 }}
            transition={{ duration: 0.8, ease: [0.16, 1, 0.3, 1], ...repeat }}
          />
        ) : (
          <path d={V} />
        )}
        {[1, -1].map((side) => (
          <g key={side} transform={side === -1 ? 'translate(840 0) scale(-1 1)' : undefined}>
            {PAGES.map((d, i) =>
              animated ? (
                <motion.path
                  key={i}
                  d={d}
                  style={ORIGIN}
                  initial={{ rotate: -(i + 1) * 8, opacity: 0 }}
                  animate={{ rotate: 0, opacity: 1 }}
                  transition={{ duration: 1.1, delay: 0.15 + i * 0.09, ease: [0.16, 1, 0.3, 1], ...repeat }}
                />
              ) : (
                <path key={i} d={d} />
              ),
            )}
          </g>
        ))}
      </g>
      {animated ? (
        <motion.path
          d={CHECK}
          fill={GOLD}
          initial={{ clipPath: 'inset(0 100% 0 0)' }}
          animate={{ clipPath: 'inset(-5% -5% -5% -5%)' }}
          transition={{ duration: 0.8, delay: 0.7, ease: [0.65, 0, 0.35, 1], ...repeat }}
        />
      ) : (
        <path d={CHECK} fill={GOLD} />
      )}
    </svg>
  );
}

export default BrandMark;
