import { motion } from 'framer-motion';
import { useSlowFlag } from '@/lib/hooks/useSlowFlag';

export function PageLoader() {
  // Only a cold start of the free-tier API keeps this screen up for long — say so instead of spinning silently.
  const slow = useSlowFlag(true, 6000);
  return (
    <div className="fixed inset-0 flex items-center justify-center bg-background z-[200]">
      <motion.div
        initial={{ opacity: 0, scale: 0.9 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: 0.3, ease: [0.16, 1, 0.3, 1] }}
        className="flex flex-col items-center gap-5"
      >
        {/* Animated logo mark */}
        <div className="relative w-12 h-12">
          <motion.div
            className="absolute inset-0 rounded-2xl bg-primary/10"
            animate={{ scale: [1, 1.15, 1] }}
            transition={{ duration: 2, repeat: Infinity, ease: 'easeInOut' }}
          />
          <div className="absolute inset-0 flex items-center justify-center">
            <svg width="28" height="28" viewBox="0 0 28 28" fill="none" aria-hidden="true">
              <path
                d="M14 3L3 8.5V19.5L14 25L25 19.5V8.5L14 3Z"
                stroke="var(--color-primary)"
                strokeWidth="2"
                strokeLinejoin="round"
                fill="none"
              />
              <path
                d="M14 3V25M3 8.5L25 19.5M25 8.5L3 19.5"
                stroke="var(--color-primary)"
                strokeWidth="1.2"
                strokeOpacity="0.35"
              />
            </svg>
          </div>
        </div>

        {/* Loading bar */}
        <div className="w-40 h-1 rounded-sm bg-surface-container overflow-hidden">
          <motion.div
            className="h-full rounded-sm bg-primary"
            initial={{ x: '-100%' }}
            animate={{ x: '200%' }}
            transition={{ duration: 1.4, repeat: Infinity, ease: 'easeInOut' }}
          />
        </div>

        <p
          className="text-xs font-medium tracking-widest uppercase"
          style={{ color: 'var(--color-on-surface-variant)', fontFamily: 'var(--font-caption)' }}
        >
          VerdictIQ
        </p>
        {slow && (
          <p role="status" className="max-w-xs text-center text-xs text-on-surface-variant">
            Waking up the server — VerdictIQ runs on free hosting that sleeps when idle. This can take up to a minute.
          </p>
        )}
      </motion.div>
    </div>
  );
}
