import { Navigate, Outlet, useLocation, useSearchParams } from 'react-router-dom';
import { useAuth } from '@/lib/auth/useAuth';

/** Where to go after login/register: router state, then ?from=, then the dashboard (same-site paths only). */
export function useReturnTo(): string {
  const location = useLocation();
  const [params] = useSearchParams();
  const fromState = (location.state as { from?: { pathname: string; search?: string } } | null)?.from;
  const candidate = fromState ? `${fromState.pathname}${fromState.search ?? ''}` : params.get('from') ?? '';
  return candidate.startsWith('/') && !candidate.startsWith('//') && !/^\/(auth\/)?(login|signin|register|signup)/.test(candidate)
    ? candidate
    : '/dashboard';
}

/**
 * Wraps login/register. The form is shown at once — never behind a loader, even while a sleeping
 * server wakes up. A signed-in user (or one whose session is restored in the background) is sent
 * straight to where they were going.
 */
export function GuestOnly() {
  const { isAuthenticated } = useAuth();
  const returnTo = useReturnTo();
  if (isAuthenticated) return <Navigate to={returnTo} replace />;
  return <Outlet />;
}
