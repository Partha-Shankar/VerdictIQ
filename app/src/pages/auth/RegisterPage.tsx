import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { motion } from 'framer-motion';
import { Eye, EyeOff, CheckCircle2 } from 'lucide-react';
import { toast } from 'sonner';
import { useAuth } from '@/lib/auth/useAuth';
import { registerSchema, type RegisterFormValues } from '@/lib/utils/schemas';
import { extractApiError } from '@/lib/api/client';
import { PRACTICE_AREA_LABELS } from '@/lib/utils/format';
import { cn } from '@/lib/utils/cn';
import { useReturnTo } from '@/components/auth/GuestOnly';
import { Logo } from '@/components/shared/Logo';
import { PORTAL_URL } from '@/lib/portal';
import { useSlowFlag } from '@/lib/hooks/useSlowFlag';
import { isServerWakingError, SERVER_WAKING_MESSAGE } from '@/lib/utils/apiError';

const highlights = [
  'Access all Supreme Court + High Court judgments',
  'AI-powered case analysis in seconds',
  'Zero-retention — facts never stored permanently',
  'Instant access to AI Kanoon legal workbench',
];

export function RegisterPage() {
  const { register: registerUser } = useAuth();
  const navigate = useNavigate();
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
    setError,
  } = useForm<RegisterFormValues>({
    resolver: zodResolver(registerSchema),
  });
  const slowSubmit = useSlowFlag(isSubmitting);

  const returnTo = useReturnTo();

  const onSubmit = async (values: RegisterFormValues) => {
    try {
      await registerUser({
        firstName: values.firstName,
        lastName: values.lastName,
        email: values.email,
        password: values.password,
        organization: values.organization,
        practiceArea: values.practiceArea,
      });
      toast.success('Account created! Welcome to LawAssist.ai.');
      navigate(returnTo, { replace: true });
    } catch (err) {
      const msg = isServerWakingError(err) ? SERVER_WAKING_MESSAGE : extractApiError(err);
      setError('root', { message: msg });
    }
  };

  const inputClass = (hasError: boolean) =>
    cn(
      'w-full h-11 px-4 text-sm rounded-xl border bg-surface-container-lowest',
      'text-on-surface placeholder:text-outline transition-all outline-none',
      'focus:ring-2 focus:ring-primary focus:border-primary',
      hasError
        ? 'border-danger ring-1 ring-danger'
        : 'border-outline-variant hover:border-outline'
    );

  return (
    <div className="min-h-screen bg-background grid lg:grid-cols-2">

      {/* ── Left Panel ─────────────────────────────────────── */}
      <motion.div
        initial={{ opacity: 0, x: -24 }}
        animate={{ opacity: 1, x: 0 }}
        transition={{ duration: 0.5, ease: [0.16, 1, 0.3, 1] }}
        className="hidden lg:flex flex-col justify-between p-12 bg-gradient-to-br from-secondary/5 via-background to-primary/5 border-r border-outline-variant"
      >
        <Logo size="md" />

        <div>
          <span className="inline-flex items-center gap-2 text-xs font-semibold text-secondary bg-secondary/10 px-3 py-1.5 rounded-md border border-secondary/20 mb-6">
            Platform Live & Operational
          </span>
          <h1
            className="text-4xl font-bold text-on-surface mb-4 leading-tight"
            style={{ fontFamily: 'var(--font-display)', letterSpacing: '-0.02em' }}
          >
            Start researching
            <br />
            <span className="text-secondary">smarter today.</span>
          </h1>
          <p className="text-on-surface-variant text-lg leading-relaxed mb-10">
            Create your VerdictIQ account and get immediate access to AI-powered legal research.
          </p>

          <ul className="space-y-3.5" role="list">
            {highlights.map((text) => (
              <li key={text} className="flex items-center gap-3">
                <CheckCircle2 size={16} className="text-success flex-shrink-0" />
                <span className="text-sm font-medium text-on-surface-variant">{text}</span>
              </li>
            ))}
          </ul>
        </div>

        <p className="text-xs text-outline">
          © 2026 VerdictIQ · Built exclusively for Indian Advocates
        </p>
      </motion.div>

      {/* ── Right Panel — Form ──────────────────────────────── */}
      <motion.div
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4, delay: 0.1, ease: [0.16, 1, 0.3, 1] }}
        className="flex items-center justify-center p-6 sm:p-10 overflow-y-auto"
      >
        <div className="w-full max-w-md py-8">

          <a href={PORTAL_URL} className="inline-flex items-center gap-1.5 text-xs font-medium text-on-surface-variant hover:text-primary mb-6">
            <span aria-hidden="true">←</span> VerdictIQ home
          </a>
          <div className="mb-8 lg:hidden">
            <Logo size="sm" />
          </div>

          <div className="mb-7">
            <h2
              className="text-2xl font-bold text-on-surface mb-1.5"
              style={{ fontFamily: 'var(--font-display)' }}
            >
              Create your account
            </h2>
            <p className="text-sm text-on-surface-variant">
              It takes less than 2 minutes to get started.
            </p>
          </div>

          <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">

            {errors.root && (
              <div className="p-3.5 rounded-xl bg-danger-bg border border-red-200 text-sm text-danger font-medium">
                {errors.root.message}
              </div>
            )}

            {/* Name row */}
            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-1.5">
                <label htmlFor="firstName" className="block text-sm font-medium text-on-surface">
                  First name <span className="text-danger">*</span>
                </label>
                <input
                  id="firstName"
                  type="text"
                  autoComplete="given-name"
                  placeholder="Jane"
                  {...register('firstName')}
                  className={inputClass(!!errors.firstName)}
                />
                {errors.firstName && <p className="text-xs text-danger">{errors.firstName.message}</p>}
              </div>
              <div className="space-y-1.5">
                <label htmlFor="lastName" className="block text-sm font-medium text-on-surface">
                  Last name <span className="text-danger">*</span>
                </label>
                <input
                  id="lastName"
                  type="text"
                  autoComplete="family-name"
                  placeholder="Doe"
                  {...register('lastName')}
                  className={inputClass(!!errors.lastName)}
                />
                {errors.lastName && <p className="text-xs text-danger">{errors.lastName.message}</p>}
              </div>
            </div>

            {/* Email */}
            <div className="space-y-1.5">
              <label htmlFor="reg-email" className="block text-sm font-medium text-on-surface">
                Professional email <span className="text-danger">*</span>
              </label>
              <input
                id="reg-email"
                type="email"
                autoComplete="email"
                placeholder="jane@yourfirm.com"
                {...register('email')}
                className={inputClass(!!errors.email)}
              />
              {errors.email && <p className="text-xs text-danger">{errors.email.message}</p>}
            </div>

            {/* Organization */}
            <div className="space-y-1.5">
              <label htmlFor="organization" className="block text-sm font-medium text-on-surface">
                Chambers / Organization <span className="text-danger">*</span>
              </label>
              <input
                id="organization"
                type="text"
                autoComplete="organization"
                placeholder="Sharma & Co. Advocates"
                {...register('organization')}
                className={inputClass(!!errors.organization)}
              />
              {errors.organization && <p className="text-xs text-danger">{errors.organization.message}</p>}
            </div>

            {/* Practice Area */}
            <div className="space-y-1.5">
              <label htmlFor="practiceArea" className="block text-sm font-medium text-on-surface">
                Primary practice area <span className="text-danger">*</span>
              </label>
              <select
                id="practiceArea"
                {...register('practiceArea')}
                className={cn(inputClass(!!errors.practiceArea), 'cursor-pointer')}
              >
                <option value="">Select practice area</option>
                {Object.entries(PRACTICE_AREA_LABELS).map(([value, label]) => (
                  <option key={value} value={value}>{label}</option>
                ))}
              </select>
              {errors.practiceArea && <p className="text-xs text-danger">{errors.practiceArea.message}</p>}
            </div>

            {/* Password */}
            <div className="space-y-1.5">
              <label htmlFor="reg-password" className="block text-sm font-medium text-on-surface">
                Password <span className="text-danger">*</span>
              </label>
              <div className="relative">
                <input
                  id="reg-password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="new-password"
                  placeholder="Min. 8 chars, 1 uppercase, 1 number"
                  {...register('password')}
                  className={cn(inputClass(!!errors.password), 'pr-11')}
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
              {errors.password && <p className="text-xs text-danger">{errors.password.message}</p>}
            </div>

            {/* Confirm Password */}
            <div className="space-y-1.5">
              <label htmlFor="confirmPassword" className="block text-sm font-medium text-on-surface">
                Confirm password <span className="text-danger">*</span>
              </label>
              <div className="relative">
                <input
                  id="confirmPassword"
                  type={showConfirm ? 'text' : 'password'}
                  autoComplete="new-password"
                  placeholder="Repeat your password"
                  {...register('confirmPassword')}
                  className={cn(inputClass(!!errors.confirmPassword), 'pr-11')}
                />
                <button
                  type="button"
                  onClick={() => setShowConfirm((p) => !p)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-outline hover:text-on-surface-variant transition-colors"
                  aria-label={showConfirm ? 'Hide' : 'Show'}
                >
                  {showConfirm ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
              {errors.confirmPassword && <p className="text-xs text-danger">{errors.confirmPassword.message}</p>}
            </div>

            {/* Terms */}
            <label className="flex items-start gap-3 cursor-pointer">
              <input
                type="checkbox"
                {...register('terms')}
                className="mt-0.5 w-4 h-4 rounded accent-primary flex-shrink-0"
              />
              <span className="text-xs text-on-surface-variant leading-relaxed">
                I agree to LawAssist.ai's{' '}
                <a href={`${PORTAL_URL}/terms`} className="text-primary hover:underline" target="_blank" rel="noreferrer">
                  Terms of Service
                </a>{' '}
                and{' '}
                <a href={`${PORTAL_URL}/privacy`} className="text-primary hover:underline" target="_blank" rel="noreferrer">
                  Privacy Policy
                </a>
                . My case data will never be used to train shared models.
              </span>
            </label>
            {errors.terms && <p className="text-xs text-danger -mt-2">{errors.terms.message}</p>}

            {/* Submit */}
            <button
              type="submit"
              disabled={isSubmitting}
              className={cn(
                'w-full h-11 rounded-xl text-sm font-semibold text-on-primary bg-primary mt-2',
                'hover:bg-primary-hover active:scale-[0.98] transition-all duration-150',
                'shadow-[0_2px_8px_rgba(0,80,203,0.25)] hover:shadow-[0_4px_16px_rgba(0,80,203,0.35)]',
                'disabled:opacity-60 disabled:cursor-not-allowed disabled:active:scale-100'
              )}
            >
              {isSubmitting ? 'Creating account...' : 'Create Account'}
            </button>
            {slowSubmit && (
              <p role="status" className="text-xs text-center text-on-surface-variant">
                The server is waking up after being idle (VerdictIQ runs on free hosting). This can take a few minutes — please keep this page open.
              </p>
            )}
          </form>

          <p className="mt-6 text-center text-sm text-on-surface-variant">
            Already have an account?{' '}
            <Link to={returnTo !== "/dashboard" ? `/login?from=${encodeURIComponent(returnTo)}` : "/login"} className="text-primary font-semibold hover:underline">
              Sign in
            </Link>
          </p>
        </div>
      </motion.div>
    </div>
  );
}
