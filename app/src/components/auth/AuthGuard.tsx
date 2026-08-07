import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '@/lib/auth/useAuth';
import { PageLoader } from '@/components/shared/PageLoader';

/**
 * Wraps protected routes. While auth bootstraps, shows a loader.
 * Unauthenticated users are redirected to /auth/login.
 * The `from` param is preserved so we can redirect back after login.
 */
export function AuthGuard() {
  const { isAuthenticated, isLoading } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return <PageLoader />;
  }

  if (!isAuthenticated) {
    return <Navigate to="/auth/login" state={{ from: location }} replace />;
  }

  return <Outlet />;
}
