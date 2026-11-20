import { Link, useNavigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { motion } from 'framer-motion';
import { Activity, ArrowRight, HelpCircle, LogOut, Settings } from 'lucide-react';
import { toast } from 'sonner';
import { profileApi } from '@/lib/api/profile.api';
import { queryKeys } from '@/lib/query/queryClient';
import { updateProfileSchema, type UpdateProfileFormValues } from '@/lib/utils/schemas';
import { PRACTICE_AREA_LABELS, PLAN_LABELS } from '@/lib/utils/format';
import { describeApiError } from '@/lib/utils/apiError';
import { useAuth } from '@/lib/auth/useAuth';
import { prefetchRoute } from '@/router/routeModules';
import { Reveal, Stagger, StaggerItem } from '@/components/motion/Reveal';
import { CountUp } from '@/components/motion/CountUp';
import { spring } from '@/lib/motion';
import { cn } from '@/lib/utils/cn';

const DESK = [
  { to: '/settings', icon: Settings, title: 'Settings', blurb: 'Password, sessions and preferences.' },
  { to: '/analytics', icon: Activity, title: 'Telemetry', blurb: 'API calls, latency and usage.' },
  { to: '/help', icon: HelpCircle, title: 'Help', blurb: 'Questions answered and keyboard shortcuts.' },
];

/** Newspaper column head: title with a heavy rule beneath. */
function ColumnHead({ title }: { title: string }) {
  return <h2 className="border-b-2 border-ink pb-2 font-headline font-extrabold text-[22px] leading-tight">{title}</h2>;
}

function ProfileSkeleton() {
  return (
    <div className="max-w-3xl mx-auto px-5 md:px-10 py-8 md:py-10 space-y-6" aria-busy="true">
      <div className="h-10 w-48 skeleton-shimmer" />
      <div className="h-24 skeleton-shimmer" />
      <div className="h-40 skeleton-shimmer" />
    </div>
  );
}

export function ProfilePage() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const { logout } = useAuth();

  const { data: user, isLoading } = useQuery({ queryKey: queryKeys.auth.me, queryFn: profileApi.get });
  const { data: credits } = useQuery({ queryKey: queryKeys.profile.credits, queryFn: profileApi.getCredits, staleTime: 1000 * 60 * 5 });

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting, isDirty },
  } = useForm<UpdateProfileFormValues>({
    resolver: zodResolver(updateProfileSchema),
    values: user
      ? { firstName: user.firstName, lastName: user.lastName, organization: user.organization, practiceArea: user.practiceArea }
      : undefined,
  });

  const updateMutation = useMutation({
    mutationFn: profileApi.update,
    onSuccess: (updated) => {
      void queryClient.setQueryData(queryKeys.auth.me, updated);
      toast.success('Profile saved');
    },
    onError: (e) => toast.error(describeApiError(e)),
  });

  const onSubmit = async (values: UpdateProfileFormValues) => {
    await updateMutation.mutateAsync(values);
  };

  const signOut = async () => {
    await logout();
    navigate('/login');
  };

  const field = (hasError: boolean) =>
    cn(
      'w-full h-11 px-3.5 rounded-sm border bg-surface-container-lowest font-serif-body text-[16px] text-on-surface outline-none transition-colors',
      'focus:border-primary focus:shadow-[0_0_0_3px_rgba(0,56,168,0.12)]',
      hasError ? 'border-danger' : 'border-outline-variant hover:border-outline',
    );

  if (isLoading) return <ProfileSkeleton />;

  const left = credits ? Math.max(0, credits.total - credits.used) : null;
  const pct = credits && left !== null && credits.total > 0 ? Math.min(100, (left / credits.total) * 100) : 0;
  const resets = credits?.resetsAt
    ? new Date(credits.resetsAt).toLocaleString('en-IN', { hour: 'numeric', minute: '2-digit', day: 'numeric', month: 'short' })
    : null;

  return (
    <div className="max-w-3xl mx-auto px-5 md:px-10 py-8 md:py-10 pb-28 md:pb-12">
      {/* Identity: name as the headline, the rest as its dateline */}
      {user && (
        <Reveal as="header" className="flex items-center gap-5 border-b-[3px] border-double border-rule pb-6">
          <span className="flex h-16 w-16 shrink-0 items-center justify-center rounded-full bg-primary text-white font-headline font-black text-[24px]">
            {user.firstName.charAt(0)}
            {user.lastName.charAt(0)}
          </span>
          <span className="min-w-0">
            <h1 className="ink-in truncate font-headline font-black text-[30px] md:text-[38px] leading-[1.05]">{user.fullName}</h1>
            <p className="mt-1 truncate font-serif-body italic text-[15.5px] text-on-surface-variant">
              {[user.email, PLAN_LABELS[user.plan]].filter(Boolean).join(' · ')}
            </p>
          </span>
        </Reveal>
      )}

      {/* Research allowance */}
      {credits && left !== null && (
        <Reveal as="section" delay={0.06} className="mt-9">
          <ColumnHead title="Research allowance" />
          <div className="mt-4 flex flex-wrap items-end justify-between gap-3">
            <p className="flex items-baseline gap-2">
              <span className="font-headline font-black text-[52px] leading-none">
                <CountUp value={left} />
              </span>
              <span className="font-serif-body italic text-[17px] text-on-surface-variant">of {credits.total} left</span>
            </p>
            {resets && <p className="text-[13px] text-outline">Resets {resets}</p>}
          </div>
          <div className="mt-3 h-[4px] overflow-hidden bg-surface-container-high">
            <motion.div
              className="h-full origin-left bg-primary"
              style={{ width: `${pct}%` }}
              initial={{ scaleX: 0 }}
              animate={{ scaleX: 1 }}
              transition={{ ...spring.gentle, delay: 0.25 }}
            />
          </div>
        </Reveal>
      )}

      {/* Professional details */}
      <Reveal as="section" delay={0.1} className="mt-10">
        <ColumnHead title="Professional details" />
        <form onSubmit={handleSubmit(onSubmit)} noValidate className="mt-5 space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <label className="block">
              <span className="kicker text-[11px] text-outline">First name</span>
              <input {...register('firstName')} className={cn(field(!!errors.firstName), 'mt-1.5')} />
              {errors.firstName && <span className="mt-1 block text-[12px] text-danger">{errors.firstName.message}</span>}
            </label>
            <label className="block">
              <span className="kicker text-[11px] text-outline">Last name</span>
              <input {...register('lastName')} className={cn(field(!!errors.lastName), 'mt-1.5')} />
              {errors.lastName && <span className="mt-1 block text-[12px] text-danger">{errors.lastName.message}</span>}
            </label>
          </div>
          <label className="block">
            <span className="kicker text-[11px] text-outline">Chambers / organisation</span>
            <input {...register('organization')} className={cn(field(!!errors.organization), 'mt-1.5')} />
            {errors.organization && <span className="mt-1 block text-[12px] text-danger">{errors.organization.message}</span>}
          </label>
          <label className="block">
            <span className="kicker text-[11px] text-outline">Practice area</span>
            <select {...register('practiceArea')} className={cn(field(!!errors.practiceArea), 'mt-1.5 cursor-pointer')}>
              {Object.entries(PRACTICE_AREA_LABELS).map(([v, l]) => (
                <option key={v} value={v}>
                  {l}
                </option>
              ))}
            </select>
          </label>
          <div className="flex justify-end pt-1">
            <button
              type="submit"
              disabled={!isDirty || isSubmitting}
              className="letterpress h-10 px-5 rounded-sm bg-primary font-condensed text-[12.5px] font-semibold uppercase tracking-[0.12em] text-white hover:bg-primary-hover disabled:opacity-45 disabled:pointer-events-none"
            >
              {isSubmitting ? 'Saving…' : 'Save'}
            </button>
          </div>
        </form>
      </Reveal>

      {/* The rest of the desk: what used to sit at the foot of the sidebar */}
      <Reveal as="section" delay={0.14} className="mt-10">
        <ColumnHead title="Your desk" />
        <Stagger as="ul" gap={0.05}>
          {DESK.map(({ to, icon: Icon, title, blurb }) => (
            <StaggerItem as="li" key={to} className="border-b border-outline-variant">
              <Link to={to} onMouseEnter={() => prefetchRoute(to)} className="row-nudge group flex items-center gap-4 py-4">
                <Icon size={19} strokeWidth={1.6} className="shrink-0 text-outline transition-colors group-hover:text-primary" />
                <span className="min-w-0 flex-1">
                  <span className="block font-serif-body font-semibold text-[16.5px] transition-colors group-hover:text-primary">{title}</span>
                  <span className="block text-[13px] text-on-surface-variant">{blurb}</span>
                </span>
                <ArrowRight size={16} className="text-outline-variant transition-all group-hover:translate-x-1 group-hover:text-primary" />
              </Link>
            </StaggerItem>
          ))}
          <StaggerItem as="li">
            <button onClick={() => void signOut()} className="row-nudge group flex w-full items-center gap-4 py-4 text-left">
              <LogOut size={19} strokeWidth={1.6} className="shrink-0 text-outline transition-colors group-hover:text-danger" />
              <span className="font-serif-body font-semibold text-[16.5px] transition-colors group-hover:text-danger">Sign out</span>
            </button>
          </StaggerItem>
        </Stagger>
      </Reveal>
    </div>
  );
}

export default ProfilePage;
