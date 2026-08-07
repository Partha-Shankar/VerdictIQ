import { QueryClient } from '@tanstack/react-query';

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 1000 * 60 * 5,        // 5 minutes
      gcTime: 1000 * 60 * 30,           // 30 minutes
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
