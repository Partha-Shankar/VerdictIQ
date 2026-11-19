import { Suspense, useContext, useEffect, useRef, useState, type ReactNode } from 'react';
import {
  UNSAFE_LocationContext,
  useLocation,
  useNavigationType,
  useOutlet,
} from 'react-router-dom';
import { AnimatePresence, motion, useIsPresent, type Variants } from 'framer-motion';

/* ────────────────────────────────────────────────────────────────────────────
 * Direction-aware page transitions — turning the page of a newspaper.
 *
 *  forward  (link / push, or browser Forward): the old page lifts at its right edge and swings over
 *                                               the spine; the next page settles in from the right
 *  back     (browser Back / navigate(-1))     : mirrored — the previous page turns back in from the left
 *  replace  (redirects, e.g. /legal-draft → /drafts): soft cross-fade with a hint of depth
 *
 * Direction comes from React Router's history index (history.state.idx), so it is correct for
 * the browser's own Back/Forward buttons, not just in-app links. Motion respects the OS
 * "reduce motion" setting via <MotionConfig reducedMotion="user"> in the app shell.
 * ──────────────────────────────────────────────────────────────────────────── */

export type NavDirection = 'forward' | 'back' | 'replace';

const historyIndex = (): number => {
  const state = window.history.state as { idx?: number } | null;
  return typeof state?.idx === 'number' ? state.idx : 0;
};

/** Direction of the navigation that produced the current location. */
export function useNavDirection(): NavDirection {
  const location = useLocation();
  const navType = useNavigationType();
  const lastKey = useRef(location.key);
  const lastIdx = useRef(historyIndex());
  const direction = useRef<NavDirection>('forward');

  // Computed during render (idempotent per location.key) so the very render that swaps pages
  // already knows which way to animate.
  if (lastKey.current !== location.key) {
    const idx = historyIndex();
    direction.current =
      navType === 'REPLACE' ? 'replace' : navType === 'POP' ? (idx < lastIdx.current ? 'back' : 'forward') : 'forward';
    lastIdx.current = idx;
    lastKey.current = location.key;
  }
  return direction.current;
}

const EASE_OUT = [0.16, 1, 0.3, 1] as const;
const EASE_IN = [0.4, 0, 1, 1] as const;

export const pageVariants: Variants = {
  initial: (dir: NavDirection) =>
    dir === 'replace'
      ? { opacity: 0, scale: 0.985, y: 6, filter: 'brightness(1)' }
      : {
          opacity: 0,
          x: dir === 'back' ? -26 : 26,
          rotateY: dir === 'back' ? -7 : 7,
          originX: dir === 'back' ? 0 : 1,
          filter: 'brightness(0.95)',
        },
  enter: {
    opacity: 1,
    x: 0,
    y: 0,
    scale: 1,
    rotateY: 0,
    filter: 'brightness(1)',
    transition: {
      x: { type: 'spring', stiffness: 380, damping: 38, mass: 0.7 },
      rotateY: { duration: 0.42, ease: EASE_OUT },
      scale: { duration: 0.32, ease: EASE_OUT },
      y: { duration: 0.32, ease: EASE_OUT },
      opacity: { duration: 0.24, ease: 'easeOut' },
      filter: { duration: 0.36, ease: 'easeOut' },
    },
    // Leave no filter/transform behind: they would make `position: fixed` children (modals,
    // the copilot) position relative to this wrapper instead of the viewport.
    transitionEnd: { filter: 'none' },
  },
  exit: (dir: NavDirection) =>
    dir === 'replace'
      ? { opacity: 0, scale: 1.01, transition: { duration: 0.12, ease: EASE_IN } }
      : {
          opacity: 0,
          x: dir === 'back' ? 30 : -30,
          rotateY: dir === 'back' ? 11 : -11,
          originX: dir === 'back' ? 1 : 0,
          filter: 'brightness(0.94)',
          transition: { duration: 0.17, ease: EASE_IN },
        },
};

/** Adds depth to the page turn only while the page is moving; at rest the page has no transform at all. */
const withPerspective = (_: unknown, generated: string) => (generated ? `perspective(1600px) ${generated}` : 'none');

/**
 * The page being shown. While it is leaving, it keeps rendering the route and location it was
 * opened with — otherwise, for the length of the exit animation, it would re-render with the
 * *next* page's URL (wrong params, reset tabs, loading flashes).
 */
function PresentAwareOutlet() {
  const outlet = useOutlet();
  const locationCtx = useContext(UNSAFE_LocationContext);
  const isPresent = useIsPresent();
  const frozen = useRef({ outlet, locationCtx });
  if (isPresent) frozen.current = { outlet, locationCtx };
  return (
    <UNSAFE_LocationContext.Provider value={frozen.current.locationCtx}>
      {frozen.current.outlet}
    </UNSAFE_LocationContext.Provider>
  );
}

interface AnimatedOutletProps {
  /** Called after the old page has left and before the new one animates in (e.g. reset scroll). */
  onSwap?: (direction: NavDirection) => void;
  /** Shown inside the page area while a page chunk is still downloading. */
  fallback?: ReactNode;
  className?: string;
}

/** Outlet with direction-aware enter/exit animations. Pages animate only when the path changes,
 *  not when just the query string does (tabs, filters). */
export function AnimatedOutlet({ onSwap, fallback = null, className }: AnimatedOutletProps) {
  const location = useLocation();
  const direction = useNavDirection();
  return (
    <AnimatePresence mode="wait" custom={direction} initial={false} onExitComplete={() => onSwap?.(direction)}>
      <motion.div
        key={location.pathname}
        custom={direction}
        variants={pageVariants}
        initial="initial"
        animate="enter"
        exit="exit"
        transformTemplate={withPerspective}
        className={className}
      >
        <Suspense fallback={fallback}>
          <PresentAwareOutlet />
        </Suspense>
      </motion.div>
    </AnimatePresence>
  );
}

/* ── Route progress bar ─────────────────────────────────────────────────────
 * A thin gradient bar that sweeps across the top on every page change and on lazy-load waits.
 * It sits outside the animated area so it never jumps with the page. */
export function RouteProgressBar() {
  const location = useLocation();
  const [run, setRun] = useState(0);
  const first = useRef(true);

  useEffect(() => {
    if (first.current) {
      first.current = false;
      return;
    }
    setRun((n) => n + 1);
  }, [location.pathname]);

  return (
    <div className="pointer-events-none fixed inset-x-0 top-0 z-[300] h-[2px]" aria-hidden="true">
      <AnimatePresence>
        {run > 0 && (
          <motion.div
            key={run}
            className="h-full origin-left rounded-r-full"
            style={{
              background: 'linear-gradient(90deg, var(--color-primary), var(--color-gold))',
            }}
            initial={{ scaleX: 0, opacity: 1 }}
            animate={{ scaleX: 1, opacity: [1, 1, 0], transition: { scaleX: { duration: 0.45, ease: EASE_OUT }, opacity: { duration: 0.7, times: [0, 0.7, 1] } } }}
            exit={{ opacity: 0 }}
          />
        )}
      </AnimatePresence>
    </div>
  );
}

/* ── Section transitions (sign-in ↔ app) ─────────────────────────────────── */
export const sectionVariants: Variants = {
  initial: { opacity: 0, scale: 0.98, filter: 'blur(8px)' },
  enter: {
    opacity: 1,
    scale: 1,
    filter: 'blur(0px)',
    transition: { duration: 0.42, ease: EASE_OUT },
    transitionEnd: { filter: 'none' },
  },
  exit: { opacity: 0, scale: 1.015, filter: 'blur(8px)', transition: { duration: 0.22, ease: EASE_IN } },
};

export function SectionTransition({ sectionKey, children }: { sectionKey: string; children: ReactNode }) {
  return (
    <AnimatePresence mode="wait" initial={false}>
      <motion.div key={sectionKey} variants={sectionVariants} initial="initial" animate="enter" exit="exit" className="min-h-screen">
        {children}
      </motion.div>
    </AnimatePresence>
  );
}
