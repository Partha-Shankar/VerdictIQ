import { QueryClient, type Query } from '@tanstack/react-query';
import { createSyncStoragePersister } from '@tanstack/query-sync-storage-persister';
import { removeOldestQuery } from '@tanstack/react-query-persist-client';

/** How long cached API data may be reused (also how long it is kept for this tab). */
export const CACHE_MAX_AGE_MS = 1000 * 60 * 60 * 12; // 12 hours

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      // Stale-while-revalidate: cached data renders instantly, then refreshes in the background
      // once it is older than staleTime.
      staleTime: 1000 * 60 * 5,        // 5 minutes
      gcTime: CACHE_MAX_AGE_MS,
      retry: 2,
      retryDelay: (attemptIndex) => Math.min(1000 * 2 ** attemptIndex, 10000),
      refetchOnWindowFocus: false,
    },
    mutations: {
      retry: 0,
    },
  },
});

// ── Query key factory (typed, consistent) ──────────────────── //
export const queryKeys = {
  auth: {
    me: ['auth', 'me'] as const,
  },
  dashboard: {
    all: ['dashboard'] as const,
  },
  research: {
    all: ['research'] as const,
    lists: () => [...queryKeys.research.all, 'list'] as const,
    list: (page: number) => [...queryKeys.research.lists(), { page }] as const,
    details: () => [...queryKeys.research.all, 'detail'] as const,
    detail: (id: string) => [...queryKeys.research.details(), id] as const,
  },
  history: {
    all: ['history'] as const,
    grouped: ['history', 'grouped'] as const,
  },
  bookmarks: {
    all: ['bookmarks'] as const,
    list: () => [...queryKeys.bookmarks.all, 'list'] as const,
  },
  profile: {
    all: ['profile'] as const,
    credits: ['profile', 'credits'] as const,
  },
} as const;

// ── Persistent cache (this browser tab only) ──────────────── //
// Query results are saved to sessionStorage so a reload, or coming back to a page, renders from
// cache immediately. sessionStorage (not localStorage) keeps a client's case data from outliving
// the tab on a shared computer; logout clears it too (key prefix "vq.").
export const QUERY_CACHE_KEY = 'vq.query-cache';

function safeSessionStorage(): Storage | undefined {
  try {
    return typeof window !== 'undefined' ? window.sessionStorage : undefined;
  } catch {
    return undefined;
  }
}

export const queryPersister = createSyncStoragePersister({
  storage: safeSessionStorage(),
  key: QUERY_CACHE_KEY,
  throttleTime: 1000,
  retry: removeOldestQuery, // storage full → drop the oldest queries instead of failing
});

const TERMINAL = new Set(['complete', 'completed', 'error']);

/** Persist only finished, successful data — never a research session that is still running
 *  (a restored "processing" snapshot would be misleading), and never AI-busy errors. */
export function shouldPersistQuery(query: Query): boolean {
  if (query.state.status !== 'success') return false;
  const [root, kind] = query.queryKey as unknown[];
  if (root === 'research' && kind === 'detail') {
    const status = (query.state.data as { status?: string } | undefined)?.status;
    return !!status && TERMINAL.has(status);
  }
  return true;
}

/** Cache version: bump when an API response shape changes so old snapshots are discarded. */
export const CACHE_BUSTER = 'v3.1';
