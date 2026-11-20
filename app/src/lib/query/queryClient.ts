import { QueryClient, type Query } from '@tanstack/react-query';
import { createSyncStoragePersister } from '@tanstack/query-sync-storage-persister';
import { removeOldestQuery } from '@tanstack/react-query-persist-client';
import { isRememberedDevice } from '@/lib/auth/sessionSnapshot';

/** How long cached API data may be reused for an instant first paint (always refreshed in the background). */
export const CACHE_MAX_AGE_MS = 1000 * 60 * 60 * 24 * 3; // 3 days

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

// ── Persistent cache ───────────────────────────────────────── //
// Query results are saved so a reload, a new visit or coming back to a page renders from cache
// immediately while fresh data loads. Where they are kept follows the sign-in choice: on a device
// the user asked to be remembered on, localStorage (instant on the next visit too); otherwise
// sessionStorage, so a client's case data does not outlive the tab on a shared computer.
// Signing out clears both (key prefix "vq.").
export const QUERY_CACHE_KEY = 'vq.query-cache';

function webStorage(kind: 'local' | 'session'): Storage | undefined {
  try {
    return typeof window === 'undefined' ? undefined : kind === 'local' ? window.localStorage : window.sessionStorage;
  } catch {
    return undefined;
  }
}

/** Chooses the store on every call, so signing in with "Remember me" mid-session moves the cache
 *  over without losing it (reads fall back to the other store once). */
const cacheStorage = {
  getItem(key: string): string | null {
    const [primary, other] = isRememberedDevice() ? (['local', 'session'] as const) : (['session', 'local'] as const);
    try {
      return webStorage(primary)?.getItem(key) ?? (primary === 'local' ? webStorage(other)?.getItem(key) ?? null : null);
    } catch {
      return null;
    }
  },
  setItem(key: string, value: string): void {
    const remembered = isRememberedDevice();
    webStorage(remembered ? 'local' : 'session')?.setItem(key, value); // may throw "quota": the persister retries
    if (remembered) {
      try {
        webStorage('session')?.removeItem(key);
      } catch {
        /* ignore */
      }
    }
  },
  removeItem(key: string): void {
    for (const kind of ['local', 'session'] as const) {
      try {
        webStorage(kind)?.removeItem(key);
      } catch {
        /* ignore */
      }
    }
  },
};

export const queryPersister = createSyncStoragePersister({
  storage: typeof window === 'undefined' ? undefined : cacheStorage,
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
