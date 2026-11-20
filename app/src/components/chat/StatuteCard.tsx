import { useState } from 'react';
import { motion } from 'framer-motion';
import { ExternalLink } from 'lucide-react';
import type { StatutoryProvisionItem } from '@/lib/api/chat.api';
import { cn } from '@/lib/utils/cn';
import { enter } from '@/lib/motion';

/** A provision quoted from VerdictIQ's statute database, with its old ↔ new code correspondence. */
export function StatuteCard({ prov, index = 0 }: { prov: StatutoryProvisionItem; index?: number }) {
  const [expanded, setExpanded] = useState(false);
  const maps = (prov.mappings ?? []).filter((m) => m.to_act && m.to_act !== prov.act_id);
  const long = (prov.text ?? '').length > 420;
  const label = prov.provision_type === 'article' ? 'Article' : prov.provision_type === 'section' ? 'Section' : prov.provision_type;

  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={enter(0.15 + index * 0.06)}
      className="paper-card border-t-[3px] border-t-rule/90 px-4 py-3.5"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="kicker text-[12px] text-primary">Statute text · {prov.act_title}</p>
          <h4 className="font-headline font-extrabold text-[17px] leading-snug mt-1">
            {label} {prov.number}
            {prov.heading && <span className="font-serif-body font-normal italic text-on-surface-variant"> — {prov.heading}</span>}
          </h4>
        </div>
        {prov.url && (
          <a href={prov.url} target="_blank" rel="noreferrer noopener" className="text-outline hover:text-primary shrink-0" aria-label="Official source">
            <ExternalLink size={14} />
          </a>
        )}
      </div>
      <blockquote className={cn('relative mt-2.5 font-serif-body text-[15px] leading-relaxed text-on-surface/90 border-l-2 border-gold pl-3', !expanded && long && 'max-h-28 overflow-hidden')}>
        {prov.text}
        {!expanded && long && <span className="absolute inset-x-0 bottom-0 h-10 bg-gradient-to-t from-surface-container-lowest to-transparent" />}
      </blockquote>
      <div className="mt-2 flex flex-wrap items-center gap-2">
        {long && (
          <button onClick={() => setExpanded(!expanded)} className="text-[12.5px] font-medium text-primary hover:underline">
            {expanded ? 'Show less' : 'Read the full provision'}
          </button>
        )}
        {maps.map((m, i) => (
          <span key={i} className="inline-flex items-center gap-1 rounded-sm border border-outline-variant px-2 py-0.5 text-[11.5px] text-on-surface-variant">
            ↔ {String(m.to_act).toUpperCase()} {m.to_number}
            {!m.verified && <span className="text-warning">· unverified</span>}
          </span>
        ))}
      </div>
    </motion.div>
  );
}
