import { Link, useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { useAuth } from '@/lib/auth/useAuth';
import { BrandMark } from '@/components/shared/BrandMark';

export function NotFoundPage() {
  const navigate = useNavigate();
  const { isAuthenticated } = useAuth();
  return (
    <div className="min-h-screen flex items-center justify-center px-6">
      <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="max-w-lg text-center">
        <BrandMark className="h-10 w-auto mx-auto opacity-80" />
        <p className="kicker text-[12.5px] text-gold-ink mt-6">Erratum · 404</p>
        <h1 className="font-headline font-black text-[40px] leading-tight mt-2">This page has been <em className="text-primary">withdrawn.</em></h1>
        <p className="font-serif-body italic text-[17px] text-on-surface-variant mt-2">The link may be old or mistyped.</p>
        <div className="flex justify-center gap-2 mt-6">
          <button onClick={() => navigate(-1)} className="press h-10 px-4 rounded-md border border-rule/60 text-[13px] font-semibold hover:bg-surface-container">Go back</button>
          <Link to={isAuthenticated ? '/dashboard' : '/login'} className="press h-10 px-4 inline-flex items-center rounded-md bg-primary text-white text-[13px] font-semibold hover:bg-primary-hover">
            {isAuthenticated ? 'Dashboard' : 'Sign in'}
          </Link>
        </div>
      </motion.div>
    </div>
  );
}

export default NotFoundPage;
