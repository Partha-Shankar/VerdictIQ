import { useNavigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { motion } from 'framer-motion';
import { Bookmark, Trash2, ExternalLink, Search, FileText } from 'lucide-react';
import { toast } from 'sonner';
import { bookmarksApi } from '@/lib/api/bookmarks.api';
import { queryKeys } from '@/lib/query/queryClient';
import { formatDate, formatSimilarityScore, getSimilarityColor } from '@/lib/utils/format';
import { cn } from '@/lib/utils/cn';
import { enter } from '@/lib/motion';

function BookmarkSkeleton() {
  return (
    <div className="card-surface p-4 rounded-xl space-y-3">
      <div className="skeleton-shimmer h-3.5 w-3/4 rounded" />
      <div className="skeleton-shimmer h-2.5 w-1/2 rounded" />
      <div className="flex gap-2">
        <div className="skeleton-shimmer h-5 w-14 rounded-full" />
        <div className="skeleton-shimmer h-5 w-14 rounded-full" />
      </div>
    </div>
  );
}

export function BookmarksPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const { data: rawBookmarks, isLoading } = useQuery({
    queryKey: queryKeys.bookmarks.list(),
    queryFn: bookmarksApi.list,
  });

  const bookmarks = Array.isArray(rawBookmarks)
    ? rawBookmarks
    : (rawBookmarks && Array.isArray((rawBookmarks as any).items)
      ? (rawBookmarks as any).items
      : []);

  const removeMutation = useMutation({
    mutationFn: bookmarksApi.remove,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.bookmarks.list() });
      toast.success('Bookmark removed');
    },
    onError: () => toast.error('Failed to remove bookmark'),
  });

  return (
    <div className="max-w-3xl mx-auto px-5 md:px-10 py-8 md:py-10 pb-28 md:pb-12">
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.3 }}
        className="flex items-center justify-between mb-8"
      >
        <div>
          <h1 className="font-headline font-black text-[28px] md:text-[34px] leading-[1.08] text-on-surface">
            Bookmarks
          </h1>
          <p className="text-[13px] text-outline mt-1">
            {bookmarks.length} saved judgment{bookmarks.length !== 1 ? 's' : ''}
          </p>
        </div>
      </motion.div>

      {/* Search */}
      <div className="relative mb-6">
        <Search size={15} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-outline" />
        <input
          type="search"
          placeholder="Search bookmarks..."
          className="w-full h-10 pl-9 pr-4 text-sm rounded-xl border border-outline-variant bg-surface-container-lowest text-on-surface placeholder:text-outline outline-none focus:ring-2 focus:ring-primary focus:border-primary transition-all"
        />
      </div>

      {isLoading ? (
        <div className="grid sm:grid-cols-2 gap-3">
          {Array.from({ length: 6 }).map((_, i) => <BookmarkSkeleton key={i} />)}
        </div>
      ) : bookmarks.length === 0 ? (
        <div className="card-surface rounded-2xl p-12 text-center">
          <Bookmark size={28} className="text-outline mx-auto mb-4" />
          <h3 className="text-base font-semibold text-on-surface mb-2">No bookmarks yet</h3>
          <p className="text-sm text-on-surface-variant mb-6">
            Save judgments during research sessions to find them here.
          </p>
          <button
            onClick={() => navigate('/research/new')}
            className="inline-flex items-center gap-2 px-5 h-9 rounded-xl bg-primary text-white text-sm font-semibold hover:bg-primary-hover transition-all"
          >
            Start Research
          </button>
        </div>
      ) : (
        <div className="grid sm:grid-cols-2 gap-3">
          {bookmarks.map((bookmark: any, i: number) => {
            const j = bookmark.judgment || bookmark;
            const title = j.title || 'Saved Judgment';
            const court = j.court || 'Supreme Court of India';
            const similarityScore = j.similarityScore ?? 80;
            const citation = j.citation || `Kanoon Doc ${bookmark.judgmentId || ''}`;
            const decisionDate = j.decisionDate || '';
            const url = j.indianKanoonUrl || `https://indiankanoon.org/doc/${bookmark.judgmentId}/`;

            return (
              <motion.div
                key={bookmark.id}
                initial={{ opacity: 0, y: 12, filter: 'blur(3px)' }}
                whileInView={{ opacity: 1, y: 0, filter: 'blur(0px)', transitionEnd: { filter: 'none' } }}
                viewport={{ once: true, margin: '0px 0px -6% 0px' }}
                transition={enter(Math.min(i, 6) * 0.045)}
                className="card-surface card-surface-hover rounded-xl p-4 space-y-3 group"
              >
                {/* Title + score */}
                <div className="flex items-start gap-2">
                  <div className="flex-1 min-w-0">
                    <h3 className="text-sm font-semibold text-on-surface line-clamp-2 leading-snug">
                      {title}
                    </h3>
                    <p className="text-xs text-on-surface-variant mt-0.5">{court}</p>
                  </div>
                  <span className={cn(
                    'text-xs font-bold px-2 py-0.5 rounded-lg flex-shrink-0',
                    getSimilarityColor(similarityScore)
                  )}>
                    {formatSimilarityScore(similarityScore)}
                  </span>
                </div>

                {/* Citation */}
                <p className="text-xs font-mono text-on-surface-variant bg-surface-container px-2 py-1 rounded-lg truncate">
                  {citation}
                </p>

                {/* Meta */}
                <div className="flex items-center gap-2 text-xs text-outline">
                  <FileText size={11} />
                  {formatDate(decisionDate)}
                </div>

                {/* Note */}
                {bookmark.note && (
                  <p className="text-xs text-on-surface-variant italic border-l-2 border-primary/30 pl-2">
                    {bookmark.note}
                  </p>
                )}

                {/* Actions */}
                <div className="flex items-center gap-2 pt-1 border-t border-surface-container">
                  <a
                    href={url}
                    target="_blank"
                    rel="noreferrer"
                    className="flex items-center gap-1.5 text-xs font-medium text-primary hover:underline"
                  >
                    <ExternalLink size={11} />
                    Open
                  </a>
                  <button
                    onClick={() => removeMutation.mutate(bookmark.id)}
                    disabled={removeMutation.isPending}
                    className="ml-auto flex items-center gap-1.5 text-xs text-on-surface-variant hover:text-danger transition-colors p-1 rounded-lg hover:bg-danger-bg"
                    aria-label="Remove bookmark"
                  >
                    <Trash2 size={13} />
                  </button>
                </div>
              </motion.div>
            );
          })}
        </div>
      )}
    </div>
  );
}
