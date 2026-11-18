import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { cn } from '@/lib/utils/cn';

/** Renders assistant answers (headings, tables, bold case names, quotes) with legal-reading styles. */
export function Markdown({ children, className }: { children: string; className?: string }) {
  return (
    <div className={cn('text-[13px] leading-relaxed text-on-surface space-y-2 break-words', className)}>
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          h1: ({ children }) => <h3 className="text-sm font-bold mt-3 mb-1">{children}</h3>,
          h2: ({ children }) => <h3 className="text-sm font-bold mt-3 mb-1">{children}</h3>,
          h3: ({ children }) => <h4 className="text-[13px] font-bold mt-2.5 mb-1">{children}</h4>,
          h4: ({ children }) => <h5 className="text-[13px] font-semibold mt-2 mb-0.5">{children}</h5>,
          p: ({ children }) => <p className="my-1.5">{children}</p>,
          ul: ({ children }) => <ul className="list-disc pl-5 my-1.5 space-y-0.5">{children}</ul>,
          ol: ({ children }) => <ol className="list-decimal pl-5 my-1.5 space-y-0.5">{children}</ol>,
          strong: ({ children }) => <strong className="font-semibold text-on-surface">{children}</strong>,
          blockquote: ({ children }) => (
            <blockquote className="border-l-2 border-amber-500/60 bg-amber-500/5 pl-3 py-1 my-2 text-on-surface-variant italic">
              {children}
            </blockquote>
          ),
          code: ({ children }) => <code className="px-1 py-0.5 rounded bg-surface-container text-[12px]">{children}</code>,
          a: ({ href, children }) => (
            <a href={href} target="_blank" rel="noreferrer noopener" className="text-primary underline underline-offset-2">
              {children}
            </a>
          ),
          table: ({ children }) => (
            <div className="overflow-x-auto my-2 rounded-lg border border-outline-variant">
              <table className="w-full text-[12px] border-collapse">{children}</table>
            </div>
          ),
          th: ({ children }) => <th className="text-left font-semibold bg-surface-container px-2.5 py-1.5 border-b border-outline-variant">{children}</th>,
          td: ({ children }) => <td className="align-top px-2.5 py-1.5 border-b border-outline-variant/60">{children}</td>,
          hr: () => <hr className="my-3 border-outline-variant" />,
        }}
      >
        {children}
      </ReactMarkdown>
    </div>
  );
}

export default Markdown;
