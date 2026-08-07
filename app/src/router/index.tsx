import { lazy, Suspense } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import { AuthGuard } from '@/components/auth/AuthGuard';
import { AppShell } from '@/components/layout/AppShell';
import { PageLoader } from '@/components/shared/PageLoader';

// ── Auth pages (eagerly loaded — small, critical path) ─────── //
import { LoginPage } from '@/pages/auth/LoginPage';
import { RegisterPage } from '@/pages/auth/RegisterPage';

// ── App pages (lazily loaded per route) ───────────────────── //
const DashboardPage     = lazy(() => import('@/pages/DashboardPage').then(m => ({ default: m.DashboardPage })));
const NewResearchPage   = lazy(() => import('@/pages/NewResearchPage').then(m => ({ default: m.NewResearchPage })));
const ResearchDetailPage = lazy(() => import('@/pages/ResearchDetailPage').then(m => ({ default: m.ResearchDetailPage })));
const HistoryPage       = lazy(() => import('@/pages/HistoryPage').then(m => ({ default: m.HistoryPage })));
const BookmarksPage     = lazy(() => import('@/pages/BookmarksPage').then(m => ({ default: m.BookmarksPage })));
const ProfilePage       = lazy(() => import('@/pages/ProfilePage').then(m => ({ default: m.ProfilePage })));
const SettingsPage      = lazy(() => import('@/pages/SettingsPage').then(m => ({ default: m.SettingsPage })));
const AnalyticsPage     = lazy(() => import('@/pages/AnalyticsPage'));
const HelpPage          = lazy(() => import('@/pages/HelpPage').then(m => ({ default: m.HelpPage })));

export function AppRouter() {
  return (
    <Suspense fallback={<PageLoader />}>
      <Routes>
        {/* ── Public auth routes ──────────────────────────────── */}
        <Route path="/auth/login"    element={<LoginPage />} />
        <Route path="/auth/register" element={<RegisterPage />} />

        {/* ── Protected routes ────────────────────────────────── */}
        <Route element={<AuthGuard />}>
          <Route element={<AppShell />}>
            <Route index element={<Navigate to="/dashboard" replace />} />
            <Route path="/dashboard"         element={<DashboardPage />} />
            <Route path="/analytics"         element={<AnalyticsPage />} />
            <Route path="/research/new"      element={<NewResearchPage />} />
            <Route path="/research/:id"      element={<ResearchDetailPage />} />
            <Route path="/history"           element={<HistoryPage />} />
            <Route path="/bookmarks"         element={<BookmarksPage />} />
            <Route path="/profile"           element={<ProfilePage />} />
            <Route path="/settings"          element={<SettingsPage />} />
            <Route path="/help"              element={<HelpPage />} />
          </Route>
        </Route>

        {/* ── Catch-all ───────────────────────────────────────── */}
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Routes>
    </Suspense>
  );
}
