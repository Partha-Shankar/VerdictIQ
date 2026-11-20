import { lazy, type ComponentType } from 'react';
import { queryClient, queryKeys } from '@/lib/query/queryClient';
import { dashboardApi } from '@/lib/api/dashboard.api';
import { researchApi } from '@/lib/api/research.api';
import { bookmarksApi } from '@/lib/api/bookmarks.api';

/**
 * Every page is code-split, but nothing should feel lazy: page chunks are prefetched when the
 * browser is idle after sign-in, and again (no-op if already loaded) when a link is hovered or
 * focused. Data for the main lists is prefetched on hover too, so pages render from cache.
 */
type Loader = () => Promise<{ default: ComponentType }>;

const pick = <K extends string>(p: Promise<Record<K, ComponentType>>, key: K) =>
  p.then((m) => ({ default: m[key] }));

export const loaders = {
  dashboard: () => pick(import('@/pages/DashboardPage'), 'DashboardPage'),
  newResearch: () => pick(import('@/pages/NewResearchPage'), 'NewResearchPage'),
  researchDetail: () => pick(import('@/pages/ResearchDetailPage'), 'ResearchDetailPage'),
  history: () => pick(import('@/pages/HistoryPage'), 'HistoryPage'),
  bookmarks: () => pick(import('@/pages/BookmarksPage'), 'BookmarksPage'),
  profile: () => pick(import('@/pages/ProfilePage'), 'ProfilePage'),
  settings: () => pick(import('@/pages/SettingsPage'), 'SettingsPage'),
  analytics: () => import('@/pages/AnalyticsPage'),
  help: () => pick(import('@/pages/HelpPage'), 'HelpPage'),
  chat: () => pick(import('@/pages/JurisConsultPage'), 'JurisConsultPage'),
  drafts: () => pick(import('@/pages/LegalDraftPage'), 'LegalDraftPage'),
  verify: () => import('@/pages/VerifyPage'),
  bnsConverter: () => import('@/pages/BnsConverterPage'),
  statutes: () => import('@/pages/StatutesPage'),
  caseSearch: () => pick(import('@/pages/CaseSearchPage'), 'CaseSearchPage'),
  notFound: () => import('@/pages/NotFoundPage'),
} satisfies Record<string, Loader>;

export const Pages = {
  Dashboard: lazy(loaders.dashboard),
  NewResearch: lazy(loaders.newResearch),
  ResearchDetail: lazy(loaders.researchDetail),
  History: lazy(loaders.history),
  Bookmarks: lazy(loaders.bookmarks),
  Profile: lazy(loaders.profile),
  Settings: lazy(loaders.settings),
  Analytics: lazy(loaders.analytics),
  Help: lazy(loaders.help),
  Chat: lazy(loaders.chat),
  Drafts: lazy(loaders.drafts),
  Verify: lazy(loaders.verify),
  BnsConverter: lazy(loaders.bnsConverter),
  Statutes: lazy(loaders.statutes),
  CaseSearch: lazy(loaders.caseSearch),
  NotFound: lazy(loaders.notFound),
};

const ROUTE_LOADERS: Array<[RegExp, Loader]> = [
  [/^\/dashboard/, loaders.dashboard],
  [/^\/research\/new/, loaders.newResearch],
  [/^\/research\/[^/]+/, loaders.researchDetail],
  [/^\/history/, loaders.history],
  [/^\/bookmarks/, loaders.bookmarks],
  [/^\/profile/, loaders.profile],
  [/^\/settings/, loaders.settings],
  [/^\/analytics/, loaders.analytics],
  [/^\/help/, loaders.help],
  [/^\/chat/, loaders.chat],
  [/^\/drafts?/, loaders.drafts],
  [/^\/verify/, loaders.verify],
  [/^\/(tools\/bns-converter|bns)/, loaders.bnsConverter],
  [/^\/statutes/, loaders.statutes],
  [/^\/cases/, loaders.caseSearch],
];

const LIST_STALE_MS = 60_000;

/** Warm the page chunk (and its main list data) for a link the user is about to open. */
export function prefetchRoute(path: string): void {
  const hit = ROUTE_LOADERS.find(([re]) => re.test(path));
  hit?.[1]().catch(() => undefined);
  try {
    if (/^\/dashboard/.test(path)) {
      void queryClient.prefetchQuery({ queryKey: queryKeys.dashboard.all, queryFn: dashboardApi.get, staleTime: LIST_STALE_MS });
    } else if (/^\/history/.test(path)) {
      void queryClient.prefetchQuery({ queryKey: queryKeys.history.all, queryFn: () => researchApi.listSessions(1, 100), staleTime: LIST_STALE_MS });
    } else if (/^\/bookmarks/.test(path)) {
      void queryClient.prefetchQuery({ queryKey: queryKeys.bookmarks.list(), queryFn: bookmarksApi.list, staleTime: LIST_STALE_MS });
    }
  } catch {
    /* prefetch is best-effort */
  }
}

/** Warm a research session's page and data (used on hover in lists). */
export function prefetchResearch(id: string): void {
  loaders.researchDetail().catch(() => undefined);
  void queryClient.prefetchQuery({
    queryKey: queryKeys.research.detail(id),
    queryFn: () => researchApi.getSession(id),
    staleTime: 30_000,
  });
}

let allPrefetched = false;
/** After the first screen is up, quietly download every page chunk so later navigation is instant. */
export function prefetchAllRoutes(): void {
  if (allPrefetched) return;
  allPrefetched = true;
  const conn = (navigator as Navigator & { connection?: { saveData?: boolean; effectiveType?: string } }).connection;
  if (conn?.saveData || conn?.effectiveType === '2g') return; // respect data-saver / very slow links
  const run = () => {
    Object.values(loaders).forEach((load, i) => {
      setTimeout(() => load().catch(() => undefined), i * 80);
    });
  };
  const idle = (window as Window & { requestIdleCallback?: (cb: () => void, o?: { timeout: number }) => number }).requestIdleCallback;
  if (idle) idle(run, { timeout: 4000 });
  else setTimeout(run, 1500);
}
