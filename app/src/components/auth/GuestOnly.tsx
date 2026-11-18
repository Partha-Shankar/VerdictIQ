import { Navigate, Outlet, useLocation, useSearchParams } from 'react-router-dom';
import { useAuth } from '@/lib/auth/useAuth';
import { PageLoader } from '@/components/shared/PageLoader';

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

/** Wraps login/register: a signed-in user is sent straight to where they were going. */
export function GuestOnly() {
  const { isAuthenticated, isLoading } = useAuth();
  const returnTo = useReturnTo();
  if (isLoading) return <PageLoader />;
  if (isAuthenticated) return <Navigate to={returnTo} replace />;
  return <Outlet />;
}
