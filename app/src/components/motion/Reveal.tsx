import { motion, type HTMLMotionProps } from 'framer-motion';
import { reveal, stagger } from '@/lib/motion';

/* Scroll reveals. Content below the fold rises into place as it scrolls into view (once);
 * content already on screen plays the same entrance on arrival. Respects "reduce motion"
 * through the app-wide <MotionConfig reducedMotion="user">. */

const TAGS = {
  div: motion.div,
  section: motion.section,
  article: motion.article,
  header: motion.header,
  aside: motion.aside,
  ul: motion.ul,
  ol: motion.ol,
  li: motion.li,
} as const;
type Tag = keyof typeof TAGS;

type Props = Omit<HTMLMotionProps<'div'>, 'ref'> & {
  as?: Tag;
  /** Seconds before this element starts (on top of any parent stagger). */
  delay?: number;
  /** Fraction of the element that must be visible before it reveals. */
  amount?: number;
};

const VIEWPORT_MARGIN = '0px 0px -6% 0px';

/** One element that reveals when it scrolls into view. */
export function Reveal({ as = 'div', delay = 0, amount = 0.12, children, ...rest }: Props) {
  const M = TAGS[as] as typeof motion.div;
  return (
    <M
      variants={reveal}
      initial="hidden"
      whileInView="shown"
      viewport={{ once: true, amount, margin: VIEWPORT_MARGIN }}
      transition={delay ? { delay } : undefined}
      {...rest}
    >
      {children}
    </M>
  );
}

/** A group whose <StaggerItem> children reveal one after another once the group is in view. */
export function Stagger({ as = 'div', gap = 0.045, delay = 0, amount = 0.05, children, ...rest }: Props & { gap?: number }) {
  const M = TAGS[as] as typeof motion.div;
  return (
    <M variants={stagger(gap, delay)} initial="hidden" whileInView="shown" viewport={{ once: true, amount, margin: VIEWPORT_MARGIN }} {...rest}>
      {children}
    </M>
  );
}

/** A child of <Stagger>. */
export function StaggerItem({ as = 'div', children, ...rest }: Omit<Props, 'delay' | 'amount'>) {
  const M = TAGS[as] as typeof motion.div;
  return (
    <M variants={reveal} {...rest}>
      {children}
    </M>
  );
}
