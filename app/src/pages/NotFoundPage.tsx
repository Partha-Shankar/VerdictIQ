import { Link, useNavigate } from 'react-router-dom';
import { Compass } from 'lucide-react';
import { useAuth } from '@/lib/auth/useAuth';

export function NotFoundPage() {
  const navigate = useNavigate();
  const { isAuthenticated } = useAuth();
  return (
    <div className="min-h-screen flex items-center justify-center bg-background px-6">
      <div className="max-w-md text-center space-y-4">
        <Compass size={36} className="mx-auto text-primary" />
        <h1 className="text-2xl font-bold text-on-surface">Page not found</h1>
        <p className="text-sm text-on-surface-variant">The link may be outdated or mistyped.</p>
        <div className="flex justify-center gap-2">
          <button onClick={() => navigate(-1)} className="px-4 py-2 rounded-lg border border-outline-variant text-sm font-semibold">
            Go back
          </button>
          <Link to={isAuthenticated ? '/dashboard' : '/login'} className="px-4 py-2 rounded-lg bg-primary text-white text-sm font-semibold">
            {isAuthenticated ? 'Dashboard' : 'Sign in'}
          </Link>
        </div>
      </div>
    </div>
  );
}

export default NotFoundPage;
