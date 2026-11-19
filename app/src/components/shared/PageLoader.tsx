import { motion } from 'framer-motion';
import { useSlowFlag } from '@/lib/hooks/useSlowFlag';
import { BrandMark } from './BrandMark';

export function PageLoader() {
  // Only a cold start of the free-tier API keeps this screen up for long — say so instead of spinning silently.
  const slow = useSlowFlag(true, 6000);
  return (
    <div className="fixed inset-0 flex items-center justify-center bg-background z-[200]">
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.35, ease: [0.16, 1, 0.3, 1] }}
        className="flex flex-col items-center gap-5"
      >
        <BrandMark className="h-14 w-auto overflow-visible" animated loop />
        <div className="w-44 h-px bg-outline-variant overflow-hidden">
          <motion.div
            className="h-full w-1/2 bg-primary"
            initial={{ x: '-100%' }}
            animate={{ x: '220%' }}
            transition={{ duration: 1.4, repeat: Infinity, ease: 'easeInOut' }}
          />
        </div>
        <p className="kicker text-on-surface-variant">VerdictIQ</p>
        {slow && (
          <motion.p
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            role="status"
            className="max-w-xs text-center text-[15px] font-serif-body italic text-on-surface-variant"
          >
            Waking up the server — VerdictIQ runs on free hosting that sleeps when idle. This can take a few minutes.
          </motion.p>
        )}
      </motion.div>
    </div>
  );
}
