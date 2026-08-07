import { cn } from '@/lib/utils/cn';

interface LogoProps {
  size?: 'sm' | 'md' | 'lg';
  collapsed?: boolean;
  className?: string;
}

const sizes = {
  sm: { icon: 28, text: 'text-base' },
  md: { icon: 32, text: 'text-lg' },
  lg: { icon: 40, text: 'text-xl' },
};

export function Logo({ size = 'md', collapsed = false, className }: LogoProps) {
  const { icon, text } = sizes[size];

  return (
    <div className={cn('flex items-center gap-3 select-none', className)}>
      {/* Icon mark — matches Astro marketing site */}
      <div
        className="relative flex-shrink-0 flex items-center justify-center rounded-xl bg-primary/10"
        style={{ width: icon, height: icon }}
      >
        <svg
          width={Math.round(icon * 0.6)}
          height={Math.round(icon * 0.6)}
          viewBox="0 0 28 28"
          fill="none"
          aria-hidden="true"
        >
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
            strokeOpacity="0.4"
          />
        </svg>
      </div>

      {/* Wordmark — hidden when sidebar is collapsed */}
      {!collapsed && (
        <div className="flex flex-col leading-none">
          <span
            className={cn('font-bold text-on-surface tracking-tight', text)}
            style={{ fontFamily: 'var(--font-display)' }}
          >
            LawAssist
            <span className="text-primary">.ai</span>
          </span>
        </div>
      )}
    </div>
  );
}
