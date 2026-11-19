import { cn } from '@/lib/utils/cn';
import { BrandMark } from './BrandMark';

interface LogoProps {
  size?: 'sm' | 'md' | 'lg' | 'xl';
  collapsed?: boolean;
  animated?: boolean;
  className?: string;
}

const sizes = { sm: 'text-[19px]', md: 'text-[22px]', lg: 'text-[28px]', xl: 'text-[40px]' };

/** VerdictIQ lock-up: the bookmark-V mark + the Outfit wordmark (matches the brand logo). */
export function Logo({ size = 'md', collapsed = false, animated = false, className }: LogoProps) {
  return (
    <span className={cn('inline-flex items-center gap-[0.42em] leading-none select-none', sizes[size], className)}>
      <BrandMark className="h-[1.25em] w-auto shrink-0 overflow-visible" animated={animated} />
      {!collapsed && (
        <span className="whitespace-nowrap text-primary" style={{ fontFamily: 'var(--font-brand)', fontWeight: 500, letterSpacing: '-0.01em' }}>
          Verdict<b style={{ fontWeight: 800, letterSpacing: 0 }}>IQ</b>
        </span>
      )}
    </span>
  );
}
