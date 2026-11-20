import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '@/lib/auth/useAuth';
import { useSlowFlag } from '@/lib/hooks/useSlowFlag';
import { PageLoader } from '@/components/shared/PageLoader';

/** How long to wait for a quick session check before showing sign-in instead of a loader. */
const QUICK_CHECK_MS = 1200;

/**
 * Wraps protected routes.
 * - Signed in (or a cached session exists): the page renders at once.
 * - No cached session: a brief check (≤ 1.2 s, enough for an awake server); if the server is still
 *   waking, go straight to sign-in rather than holding a loader — sign-in forwards back here
 *   automatically if a valid session turns up (see GuestOnly).
 * The `from` location is preserved so we can return after login.
 */
export function AuthGuard() {
  const { isAuthenticated, isLoading } = useAuth();
  const location = useLocation();
  const waitedLongEnough = useSlowFlag(isLoading, QUICK_CHECK_MS);

  if (isAuthenticated) return <Outlet />;
  if (isLoading && !waitedLongEnough) return <PageLoader />;
  return <Navigate to="/login" state={{ from: location }} replace />;
}
