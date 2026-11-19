import type { ReactNode } from 'react';
import { motion } from 'framer-motion';
import { cn } from '@/lib/utils/cn';

interface PageHeaderProps {
  kicker?: string;
  title: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  className?: string;
}

/** Broadsheet page header: small-caps kicker, Playfair headline, one-line standfirst, actions on the right. */
export function PageHeader({ kicker, title, description, actions, className }: PageHeaderProps) {
  return (
    <header className={cn('flex flex-col gap-4 md:flex-row md:items-end md:justify-between pb-4 mb-6 border-b border-rule/80', className)}>
      <div className="min-w-0">
        {kicker && <p className="kicker text-[12px] text-outline mb-1.5">{kicker}</p>}
        <h1 className="font-headline text-[28px] md:text-[34px] leading-[1.08] font-black text-on-surface">
          <span className="typeset-line">
            <span>{title}</span>
          </span>
        </h1>
        {description && (
          <motion.p
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 0.5, delay: 0.15 }}
            className="font-serif-body italic text-[17px] leading-snug text-on-surface-variant mt-2 max-w-2xl"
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
    </header>
  );
}
