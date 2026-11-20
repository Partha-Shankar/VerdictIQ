import { useEffect, useLayoutEffect, useRef } from 'react';
import { animate, useInView, useReducedMotion } from 'framer-motion';
import { EASE } from '@/lib/motion';

interface CountUpProps {
  value: number;
  /** Decimal places shown. */
  decimals?: number;
  duration?: number;
  className?: string;
  /** Formats the rounded number (e.g. Indian digit grouping). */
  format?: (n: number) => string;
}

const indian = (n: number, decimals: number) =>
  n.toLocaleString('en-IN', { minimumFractionDigits: decimals, maximumFractionDigits: decimals });

/**
 * A number that rolls up to its value the first time it is seen, and glides from the old value to
 * the new one when it changes. Writes straight to the DOM (no React re-render per frame).
 */
export function CountUp({ value, decimals = 0, duration = 0.9, className, format }: CountUpProps) {
  const ref = useRef<HTMLSpanElement>(null);
  /** The number currently on screen (null until the first roll-up). */
  const shown = useRef<number | null>(null);
  const inView = useInView(ref, { once: true, margin: '0px 0px -5% 0px' });
  const reduce = useReducedMotion();
  const fmt = (n: number) => (format ? format(n) : indian(n, decimals));

  // The text is owned here, not by React, so per-frame writes never fight a re-render.
  useLayoutEffect(() => {
    if (ref.current && shown.current === null) ref.current.textContent = fmt(reduce ? value : 0);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- first paint only
  }, []);

  useEffect(() => {
    const el = ref.current;
    if (!el || !inView || !Number.isFinite(value)) return;
    const from = shown.current ?? 0;
    if (reduce || from === value) {
      el.textContent = fmt(value);
      shown.current = value;
      return;
    }
    const controls = animate(from, value, {
      duration: shown.current === null ? duration : Math.min(duration, 0.6),
      ease: EASE.out,
      onUpdate: (v) => {
        const p = 10 ** decimals;
        shown.current = v;
        el.textContent = fmt(Math.round(v * p) / p);
      },
    });
    // A new value mid-roll continues from the number on screen.
    return () => controls.stop();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- fmt is derived from props already listed
  }, [value, inView, reduce, decimals, duration]);

  return (
    <span ref={ref} className={className} style={{ fontVariantNumeric: 'tabular-nums' }} aria-label={fmt(value)} />
  );
}
