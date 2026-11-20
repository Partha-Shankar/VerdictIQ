import { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { ChevronDown, Mail, BookOpen, Keyboard } from 'lucide-react';
import { cn } from '@/lib/utils/cn';
import { enter } from '@/lib/motion';

const faqItems = [
  {
    q: 'How do I start a new research session?',
    a: 'Click "New Research" in the sidebar or top navigation. Paste your case facts in plain language (minimum 50 characters) or upload a PDF document. Click "Analyze with AI" to start.',
  },
  {
    q: 'What courts are covered in Phase 1?',
    a: 'Phase 1 covers all judgments from the Supreme Court of India and all State High Courts indexed by the Indian Kanoon API.',
  },
  {
    q: 'What does the similarity score mean?',
    a: `The score (0–100%) is measured, not guessed: it combines factual similarity (your facts vs the judgment's FACTS passage, 25%), statutory overlap (how many of your sections it deals with, 25%), ratio similarity (your issues vs its RATIO passage, 20%), procedural stage (15%) and relief sought (15%). Open the 5D Heatmap to see each dimension and the shared provisions. "n/a" means a dimension could not be measured.`,
  },
  {
    q: 'Are my case facts stored permanently?',
    a: 'No. LawAssist.ai operates a zero-retention architecture. Case facts are processed transiently and never stored permanently or used to train AI models.',
  },
  {
    q: 'What file types can I upload?',
    a: 'Phase 1 supports text-based PDFs (petitions, written statements, court orders, legal notices) up to 10 MB. Scanned PDFs requiring OCR will be supported in a future phase.',
  },
  {
    q: 'How do I save a judgment?',
    a: 'Click the "Save" or bookmark icon on any judgment card. Saved judgments appear in your Bookmarks section.',
  },
  {
    q: 'What are AI Credits?',
    a: 'Each research session consumes AI credits. Free plan: 5/month. Pro: 150/month. Max: 800/month. Credits reset monthly.',
  },
];

const shortcuts = [
  { keys: ['N'],       label: 'New Research' },
  { keys: ['⌘', 'K'], label: 'Quick navigation' },
  { keys: ['⌘', 'B'], label: 'Toggle sidebar' },
  { keys: ['Esc'],     label: 'Close panel / dialog' },
];

function FaqItem({ q, a }: { q: string; a: string }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="border-b border-outline-variant last:border-0">
      <button
        onClick={() => setOpen((p) => !p)}
        className="w-full flex items-center justify-between py-4 px-1 text-left group"
        aria-expanded={open}
      >
        <span className="text-sm font-medium text-on-surface group-hover:text-primary transition-colors pr-4">
          {q}
        </span>
        <ChevronDown
          size={16}
          className={cn('text-outline flex-shrink-0 transition-transform duration-200', open && 'rotate-180')}
        />
      </button>
      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.25 }}
            className="overflow-hidden"
          >
            <p className="text-sm text-on-surface-variant leading-relaxed pb-4 px-1">{a}</p>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

export function HelpPage() {
  return (
    <div className="max-w-2xl mx-auto px-5 md:px-10 py-8 md:py-10 pb-28 md:pb-12">
      <motion.header initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="mb-8 pb-5 border-b border-rule/80">
        <h1 className="font-headline font-black text-[28px] md:text-[34px] leading-[1.08] text-on-surface">Help</h1>
      </motion.header>

      {/* FAQ */}
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={enter(0.05)}
        className="card-surface rounded-2xl p-6 mb-6"
      >
        <h2 className="text-sm font-semibold text-on-surface mb-4 flex items-center gap-2">
          <BookOpen size={15} className="text-on-surface-variant" />
          Frequently Asked Questions
        </h2>
        {faqItems.map((item) => (
          <FaqItem key={item.q} q={item.q} a={item.a} />
        ))}
      </motion.div>

      {/* Keyboard shortcuts */}
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={enter(0.1)}
        className="card-surface rounded-2xl p-6 mb-6"
      >
        <h2 className="text-sm font-semibold text-on-surface mb-4 flex items-center gap-2">
          <Keyboard size={15} className="text-on-surface-variant" />
          Keyboard Shortcuts
        </h2>
        <div className="space-y-3">
          {shortcuts.map(({ keys, label }) => (
            <div key={label} className="flex items-center justify-between">
              <span className="text-sm text-on-surface-variant">{label}</span>
              <div className="flex items-center gap-1">
                {keys.map((k) => (
                  <kbd
                    key={k}
                    className="px-2 py-0.5 text-xs font-mono font-semibold text-on-surface bg-surface-container border border-outline-variant rounded-md"
                  >
                    {k}
                  </kbd>
                ))}
              </div>
            </div>
          ))}
        </div>
      </motion.div>

      {/* Contact */}
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={enter(0.15)}
        className="card-surface rounded-2xl p-6 flex items-center gap-4"
      >
        <div className="w-10 h-10 rounded-xl bg-primary/10 flex items-center justify-center flex-shrink-0">
          <Mail size={17} className="text-primary" />
        </div>
        <div>
          <h3 className="text-sm font-semibold text-on-surface mb-0.5">Need more help?</h3>
          <p className="text-xs text-on-surface-variant">
            Email us at{' '}
            <a href="mailto:support@lawassist.ai" className="text-primary hover:underline font-medium">
              support@lawassist.ai
            </a>
            . Founders respond within 24 hours.
          </p>
        </div>
      </motion.div>
    </div>
  );
}
