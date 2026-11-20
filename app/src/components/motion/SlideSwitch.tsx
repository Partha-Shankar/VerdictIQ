import { useRef, type ReactNode } from 'react';
import { AnimatePresence, motion, type Variants } from 'framer-motion';
import { EASE, spring } from '@/lib/motion';

/* Switches between panels (tabs, steps) like a segmented control: the new panel slides in from the
 * side you moved towards while the old one drifts out the other way, both at once. */

const variants: Variants = {
  enter: (d: number) => ({ opacity: 0, x: d * 28, filter: 'blur(3px)' }),
  center: {
    opacity: 1,
    x: 0,
    filter: 'blur(0px)',
    transition: { x: spring.smooth, opacity: { duration: 0.32, ease: EASE.out }, filter: { duration: 0.32, ease: EASE.out } },
    transitionEnd: { filter: 'none' },
  },
  exit: (d: number) => ({ opacity: 0, x: d * -18, filter: 'blur(2px)', transition: { duration: 0.18, ease: EASE.in } }),
};

interface SlideSwitchProps {
  /** Key of the panel on show. */
  activeKey: string;
  /** All keys in visual order, so the slide direction matches the tab you clicked. */
  order: readonly string[];
  children: ReactNode;
  className?: string;
}

export function SlideSwitch({ activeKey, order, children, className }: SlideSwitchProps) {
  const last = useRef(activeKey);
  const dir = useRef(0);
  // Decided during render, once per change, so the very render that swaps panels knows the way.
  if (last.current !== activeKey) {
    dir.current = Math.sign(order.indexOf(activeKey) - order.indexOf(last.current)) || 1;
    last.current = activeKey;
  }
  return (
    <div className="relative">
      <AnimatePresence mode="popLayout" initial={false} custom={dir.current}>
        <motion.div key={activeKey} custom={dir.current} variants={variants} initial="enter" animate="center" exit="exit" className={className}>
          {children}
        </motion.div>
      </AnimatePresence>
    </div>
  );
}
