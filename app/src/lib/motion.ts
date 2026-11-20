import type { Transition, Variants } from 'framer-motion';

/* ────────────────────────────────────────────────────────────────────────────
 * One motion language for the whole app.
 *
 * Springs are defined the way SwiftUI defines them — by `response` (how long one swing takes, in
 * seconds) and `dampingFraction` (1 = settles with no overshoot, < 1 = a touch of bounce) — and
 * converted to framer-motion's stiffness/damping. Springs are interruptible: a new target mid-flight
 * continues from the current velocity instead of jumping, which is most of what makes motion feel
 * "Apple-smooth".
 * ──────────────────────────────────────────────────────────────────────────── */

export function appleSpring(response: number, dampingFraction = 1, mass = 1): Transition {
  return {
    type: 'spring',
    stiffness: ((2 * Math.PI) / response) ** 2 * mass,
    damping: (4 * Math.PI * dampingFraction * mass) / response,
    mass,
  };
}

export const spring = {
  /** Indicators, toggles, presses. */
  snappy: appleSpring(0.32, 0.9),
  /** Content and panels — settles without overshoot (SwiftUI `.smooth`). */
  smooth: appleSpring(0.5, 1),
  /** Large surfaces: pages, sheets. */
  gentle: appleSpring(0.62, 0.95),
  /** The odd playful moment (a stamp landing). */
  bouncy: appleSpring(0.5, 0.72),
} as const;

/** Cubic-bézier curves for tweens (opacity, blur, colour). */
export const EASE = {
  /** Apple's sheet / navigation curve. */
  apple: [0.32, 0.72, 0, 1],
  out: [0.16, 1, 0.3, 1],
  in: [0.4, 0, 1, 1],
  inOut: [0.65, 0, 0.35, 1],
} as const;

/** Content rising into place: a short lift, a soft focus pull, no overshoot. */
export const reveal: Variants = {
  hidden: { opacity: 0, y: 14, filter: 'blur(4px)' },
  shown: {
    opacity: 1,
    y: 0,
    filter: 'blur(0px)',
    transition: { y: spring.smooth, opacity: { duration: 0.45, ease: EASE.out }, filter: { duration: 0.45, ease: EASE.out } },
    // Nothing is left behind at rest: a lingering filter/transform would make fixed children
    // (modals) position against this element and costs a compositing layer.
    transitionEnd: { filter: 'none' },
  },
};

/** Parent that releases its children one after another. */
export const stagger = (gap = 0.045, delay = 0): Variants => ({
  hidden: {},
  shown: { transition: { staggerChildren: gap, delayChildren: delay } },
});

/** Entrance timing with a delay (for staggers written by hand): the smooth spring for movement,
 *  a gentle tween for opacity and blur — all starting together after `delay` seconds. */
export const enter = (delay = 0): Transition => ({
  ...spring.smooth,
  delay,
  opacity: { duration: 0.35, ease: EASE.out, delay },
  filter: { duration: 0.35, ease: EASE.out, delay },
});
