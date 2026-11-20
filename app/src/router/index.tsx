import { Suspense } from 'react';
import { Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { AuthGuard } from '@/components/auth/AuthGuard';
import { AppShell } from '@/components/layout/AppShell';
import { PageLoader } from '@/components/shared/PageLoader';
import { SectionTransition } from '@/components/motion/PageTransition';

// ── Auth pages (eagerly loaded — small, critical path) ─────── //
import { LoginPage } from '@/pages/auth/LoginPage';
import { RegisterPage } from '@/pages/auth/RegisterPage';
import { GuestOnly } from '@/components/auth/GuestOnly';

// ── App pages (code-split, prefetched in the background — see routeModules) ── //
import { Pages } from './routeModules';

const AUTH_PATHS = /^\/(login|register|signin|signup|auth\/)/;

export function AppRouter() {
  const location = useLocation();
  // Moving between the sign-in area and the app (sign in, sign up, session expiry) gets its own
  // full-screen transition; page-to-page motion inside the app is handled by AppShell.
  const section = AUTH_PATHS.test(location.pathname) ? 'auth' : 'app';

  return (
    <SectionTransition sectionKey={section}>
      <Suspense fallback={<PageLoader />}>
        <Routes location={location}>
          {/* ── Public auth routes ──────────────────────────────── */}
          <Route element={<GuestOnly />}>
            <Route path="/login"         element={<LoginPage />} />
            <Route path="/register"      element={<RegisterPage />} />
            <Route path="/auth/login"    element={<Navigate to="/login" replace />} />
            <Route path="/signin"        element={<Navigate to="/login" replace />} />
            <Route path="/auth/register" element={<Navigate to="/register" replace />} />
            <Route path="/signup"        element={<Navigate to="/register" replace />} />
          </Route>

          {/* ── Protected routes ────────────────────────────────── */}
          <Route element={<AuthGuard />}>
            <Route element={<AppShell />}>
              <Route index element={<Navigate to="/dashboard" replace />} />
              <Route path="/dashboard"           element={<Pages.Dashboard />} />
              <Route path="/chat"                element={<Pages.Chat />} />
              <Route path="/drafts"              element={<Pages.Drafts />} />
              <Route path="/draft"               element={<Navigate to="/drafts" replace />} />
              <Route path="/legal-drafts"        element={<Navigate to="/drafts" replace />} />
              <Route path="/legal-draft"         element={<Navigate to="/drafts" replace />} />
              <Route path="/analytics"           element={<Pages.Analytics />} />
              <Route path="/verify"              element={<Pages.Verify />} />
              <Route path="/tools/bns-converter" element={<Pages.BnsConverter />} />
              <Route path="/bns"                 element={<Navigate to="/tools/bns-converter" replace />} />
              <Route path="/statutes"            element={<Pages.Statutes />} />
              <Route path="/cases"               element={<Pages.CaseSearch />} />
              <Route path="/research/new"        element={<Pages.NewResearch />} />
              <Route path="/research/:id"        element={<Pages.ResearchDetail />} />
              <Route path="/history"             element={<Pages.History />} />
              <Route path="/bookmarks"           element={<Pages.Bookmarks />} />
              <Route path="/profile"             element={<Pages.Profile />} />
              <Route path="/settings"            element={<Pages.Settings />} />
              <Route path="/help"                element={<Pages.Help />} />
            </Route>
          </Route>

          {/* ── Catch-all ───────────────────────────────────────── */}
          <Route path="*" element={<Pages.NotFound />} />
        </Routes>
      </Suspense>
    </SectionTransition>
  );
}
