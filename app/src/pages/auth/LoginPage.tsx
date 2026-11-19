import { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { motion } from 'framer-motion';
import { Eye, EyeOff, Check } from 'lucide-react';
import { AuthPanel } from '@/components/auth/AuthPanel';
import { toast } from 'sonner';
import { useAuth } from '@/lib/auth/useAuth';
import { loginSchema, type LoginFormValues } from '@/lib/utils/schemas';
import { extractApiError } from '@/lib/api/client';
import { cn } from '@/lib/utils/cn';
import { Logo } from '@/components/shared/Logo';
import { useReturnTo } from '@/components/auth/GuestOnly';
import { PORTAL_URL } from '@/lib/portal';
import { useSlowFlag } from '@/lib/hooks/useSlowFlag';
import { isServerWakingError, SERVER_WAKING_MESSAGE } from '@/lib/utils/apiError';
import { DEMO_ACCOUNT } from '@/lib/demo';


export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = useReturnTo();
  const sessionExpired = new URLSearchParams(location.search).get('session') === 'expired';

  const [showPassword, setShowPassword] = useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
    setError,
    setValue,
    setFocus,
    clearErrors,
  } = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
  });
  const slowSubmit = useSlowFlag(isSubmitting);
  const [demoFilled, setDemoFilled] = useState(false);

  const fillDemoAccount = () => {
    clearErrors();
    setValue('email', DEMO_ACCOUNT.email, { shouldValidate: true, shouldDirty: true });
    setValue('password', DEMO_ACCOUNT.password, { shouldValidate: true, shouldDirty: true });
    setDemoFilled(true);
    setFocus('password');
  };

  const onSubmit = async (values: LoginFormValues) => {
    try {
      await login({
        email: values.email,
        password: values.password,
        rememberMe: values.rememberMe,
      });
      toast.success('Welcome back!');
      navigate(from, { replace: true });
    } catch (err) {
      const msg = isServerWakingError(err) ? SERVER_WAKING_MESSAGE : extractApiError(err);
      setError('root', { message: msg });
    }
  };

  return (
    <div className="min-h-screen grid lg:grid-cols-[minmax(0,1.05fr)_minmax(0,1fr)]">

      <AuthPanel variant="login" />

      {/* ── Right Panel — Form ──────────────────────────────── */}
      <motion.div
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4, delay: 0.1, ease: [0.16, 1, 0.3, 1] }}
        className="flex items-center justify-center p-6 sm:p-12"
      >
        <div className="w-full max-w-md">

          {/* Mobile logo */}
          <a href={PORTAL_URL} className="inline-flex items-center gap-1.5 text-xs font-medium text-on-surface-variant hover:text-primary mb-6">
            <span aria-hidden="true">←</span> VerdictIQ home
          </a>
          <div className="mb-8 lg:hidden">
            <Logo size="sm" />
          </div>

          <div className="mb-8">
            <p className="kicker text-[12.5px] text-primary mb-2">{'Welcome back'}</p>
            <h2 className="font-headline font-black text-[34px] leading-[1.05] text-on-surface mb-2">
              Sign in to VerdictIQ
            </h2>
            <p className="font-serif-body italic text-[17px] text-on-surface-variant">
              Enter your credentials to access your workspace.
            </p>
            {sessionExpired && (
              <p role="status" className="mt-3 text-xs rounded-lg border border-warning/40 bg-warning/10 text-warning px-3 py-2">
                Your session expired. Please sign in again — you'll return to where you were.
              </p>
            )}
          </div>

          <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-5">

            {/* Root error */}
            {errors.root && (
              <div className="p-3.5 rounded-md bg-danger-bg border border-danger/30 text-sm text-danger font-medium">
                {errors.root.message}
              </div>
            )}

            {/* Email */}
            <div className="space-y-1.5">
              <label htmlFor="email" className="block text-sm font-medium text-on-surface">
                Professional email
              </label>
              <input
                id="email"
                type="email"
                autoComplete="email"
                placeholder="jane@yourfirm.com"
                {...register('email')}
                className={cn(
                  'w-full h-11 px-4 text-sm rounded-md border bg-surface-container-lowest',
                  'text-on-surface placeholder:text-outline',
                  'transition-all outline-none',
                  'focus:ring-2 focus:ring-primary focus:border-primary',
                  errors.email
                    ? 'border-danger ring-1 ring-danger'
                    : 'border-outline-variant hover:border-outline'
                )}
              />
              {errors.email && (
                <p className="text-xs text-danger mt-1">{errors.email.message}</p>
              )}
            </div>

            {/* Password */}
            <div className="space-y-1.5">
              <div className="flex items-center justify-between">
                <label htmlFor="password" className="block text-sm font-medium text-on-surface">
                  Password
                </label>
                <span className="text-[11px] text-on-surface-variant" title="Password reset by email is not available yet">
                  Forgot password? Ask your project admin to reset it.
                </span>
              </div>
              <div className="relative">
                <input
                  id="password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  placeholder="••••••••"
                  {...register('password')}
                  className={cn(
                    'w-full h-11 px-4 pr-11 text-sm rounded-md border bg-surface-container-lowest',
                    'text-on-surface placeholder:text-outline',
                    'transition-all outline-none',
                    'focus:ring-2 focus:ring-primary focus:border-primary',
                    errors.password
                      ? 'border-danger ring-1 ring-danger'
                      : 'border-outline-variant hover:border-outline'
                  )}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((p) => !p)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-outline hover:text-on-surface-variant transition-colors"
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                >
                  {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
              {errors.password && (
                <p className="text-xs text-danger mt-1">{errors.password.message}</p>
              )}
            </div>

            {/* Remember me */}
            <label className="flex items-center gap-3 cursor-pointer">
              <input
                type="checkbox"
                {...register('rememberMe')}
                className="w-4 h-4 rounded accent-primary"
              />
              <span className="text-sm text-on-surface-variant">Remember me for 7 days</span>
            </label>

            {/* Submit */}
            <button
              type="submit"
              disabled={isSubmitting}
              className={cn(
                'w-full h-11 rounded-md text-sm font-semibold text-on-primary bg-primary',
                'hover:bg-primary-hover active:scale-[0.98]',
                'transition-all duration-150',
                'shadow-[0_8px_18px_-10px_rgba(0,56,168,0.8)]',
                'disabled:opacity-60 disabled:cursor-not-allowed disabled:active:scale-100'
              )}
            >
              {isSubmitting ? 'Signing in...' : 'Sign in'}
            </button>
            {slowSubmit && (
              <p role="status" className="text-xs text-center text-on-surface-variant">
                The server is waking up after being idle (VerdictIQ runs on free hosting). This can take a few minutes — please keep this page open.
              </p>
            )}
          </form>

          {DEMO_ACCOUNT.enabled && (
            <motion.div
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.15, duration: 0.35, ease: [0.16, 1, 0.3, 1] }}
              className="mt-6 rounded-lg border border-primary/20 bg-primary/[0.04] p-4"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="flex items-center gap-1.5 text-sm font-semibold text-on-surface">
                    Try the demo account
                  </p>
                  <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 text-xs">
                    <dt className="text-on-surface-variant">Email</dt>
                    <dd className="font-mono text-on-surface truncate select-all">{DEMO_ACCOUNT.email}</dd>
                    <dt className="text-on-surface-variant">Password</dt>
                    <dd className="font-mono text-on-surface select-all">{DEMO_ACCOUNT.password}</dd>
                  </dl>
                </div>
                <motion.button
                  type="button"
                  onClick={fillDemoAccount}
                  whileTap={{ scale: 0.96 }}
                  className={cn(
                    'shrink-0 inline-flex items-center gap-1.5 rounded-md px-3 py-2 text-xs font-semibold transition-colors',
                    demoFilled
                      ? 'bg-success/10 text-success border border-success/30'
                      : 'bg-surface border border-primary/30 text-primary hover:bg-primary/10'
                  )}
                >
                  {demoFilled ? <><Check size={13} /> Filled</> : 'Use demo account'}
                </motion.button>
              </div>
              <p className="mt-2.5 text-[11px] leading-relaxed text-on-surface-variant">
                Shared by every visitor: don’t enter real client information. {DEMO_ACCOUNT.dailyResearchLimit} research
                sessions a day; its password and profile can’t be changed.
              </p>
            </motion.div>
          )}

          <p className="mt-6 text-center text-sm text-on-surface-variant">
            New to VerdictIQ?{' '}
            <Link to={from !== "/dashboard" ? `/register?from=${encodeURIComponent(from)}` : "/register"} className="text-primary font-semibold hover:underline">
              Create an account
            </Link>
          </p>
        </div>
      </motion.div>
    </div>
  );
}
