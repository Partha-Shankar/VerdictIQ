import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { cn } from '@/lib/utils/cn';

/**
 * Renders assistant answers with legal-reading typography: serif body, Playfair headings,
 * gold list markers and blockquotes, paper tables. `compact` is for narrow panels (copilot).
 */
export function Markdown({ children, className, compact = false }: { children: string; className?: string; compact?: boolean }) {
  return (
    <div
      className={cn(
        'font-serif-body text-on-surface break-words [&>*:first-child]:mt-0',
        compact ? 'text-[14.5px] leading-[1.6]' : 'text-[16.5px] leading-[1.72]',
        className,
      )}
    >
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          h1: ({ children }) => <h3 className="font-headline font-extrabold text-[1.2em] leading-tight mt-5 mb-2">{children}</h3>,
          h2: ({ children }) => <h3 className="font-headline font-extrabold text-[1.15em] leading-tight mt-5 mb-2">{children}</h3>,
          h3: ({ children }) => <h4 className="font-headline font-bold text-[1.06em] leading-snug mt-4 mb-1.5">{children}</h4>,
          h4: ({ children }) => <h5 className="kicker text-[12.5px] text-primary mt-4 mb-1">{children}</h5>,
          p: ({ children }) => <p className="my-2.5">{children}</p>,
          ul: ({ children }) => <ul className="list-disc pl-5 my-2.5 space-y-1 marker:text-gold">{children}</ul>,
          ol: ({ children, start }) => <ol start={start} className="list-decimal pl-5 my-2.5 space-y-1 marker:text-gold-ink marker:font-semibold">{children}</ol>,
          li: ({ children }) => <li className="pl-1">{children}</li>,
          strong: ({ children }) => <strong className="font-semibold text-on-surface">{children}</strong>,
          em: ({ children }) => <em className="italic">{children}</em>,
          blockquote: ({ children }) => (
            <blockquote className="my-3 border-l-[3px] border-gold bg-gold-tint/50 pl-4 pr-3 py-1.5 italic text-on-surface-variant">{children}</blockquote>
          ),
          code: ({ children }) => <code className="font-mono text-[0.84em] px-1 py-0.5 rounded-sm bg-surface-container">{children}</code>,
          a: ({ href, children }) => (
            <a href={href} target="_blank" rel="noreferrer noopener" className="text-primary underline decoration-primary/30 underline-offset-[3px] hover:decoration-primary">
              {children}
            </a>
          ),
          table: ({ children }) => (
            <div className="my-3 overflow-x-auto border-t-2 border-rule">
              <table className="w-full border-collapse font-body text-[13.5px]">{children}</table>
            </div>
          ),
          th: ({ children }) => <th className="kicker text-[12px] text-on-surface-variant text-left px-3 py-2 border-b border-rule">{children}</th>,
          td: ({ children }) => <td className="align-top px-3 py-2 border-b border-outline-variant">{children}</td>,
          hr: () => <hr className="my-4 border-0 border-t border-outline-variant" />,
        }}
      >
        {children}
      </ReactMarkdown>
    </div>
  );
}

export default Markdown;
