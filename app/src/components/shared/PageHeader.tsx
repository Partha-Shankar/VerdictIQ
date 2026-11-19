import type { ReactNode } from 'react';
import { motion } from 'framer-motion';
import { cn } from '@/lib/utils/cn';

interface PageHeaderProps {
  /** Kept for callers; not shown — no labels above page titles. */
  kicker?: string;
  title: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  className?: string;
}

/** Broadsheet page header: Playfair headline that inks in, an italic deck below it, actions on the right, one rule under. */
export function PageHeader({ title, description, actions, className }: PageHeaderProps) {
  return (
    <header className={cn('relative flex flex-col gap-4 md:flex-row md:items-end md:justify-between pb-4 mb-6', className)}>
      <div className="min-w-0">
        <h1 className="font-headline text-[30px] md:text-[38px] leading-[1.06] font-black text-on-surface">
          <span className="typeset-line">
            <span>{title}</span>
          </span>
        </h1>
        {description && (
          <motion.p
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 0.5, delay: 0.15 }}
            className="font-serif-body italic text-[17.5px] leading-snug text-on-surface-variant mt-2 max-w-2xl"
          >
            {description}
          </motion.p>
        )}
      </div>
      {actions && (
        <motion.div
          initial={{ opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4, delay: 0.1 }}
          className="flex flex-wrap items-center gap-2 shrink-0"
        >
          {actions}
        </motion.div>
      )}
      <span aria-hidden="true" className="rule-print absolute inset-x-0 bottom-0 border-b border-rule" />
    </header>
  );
}
