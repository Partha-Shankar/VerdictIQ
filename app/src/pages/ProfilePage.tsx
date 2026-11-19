import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { motion } from 'framer-motion';
import { User, Building2, Scale } from 'lucide-react';
import { toast } from 'sonner';
import { profileApi } from '@/lib/api/profile.api';
import { queryKeys } from '@/lib/query/queryClient';
import { updateProfileSchema, type UpdateProfileFormValues } from '@/lib/utils/schemas';
import { PRACTICE_AREA_LABELS, PLAN_LABELS, PLAN_COLORS } from '@/lib/utils/format';
import { cn } from '@/lib/utils/cn';

function ProfileSkeleton() {
  return (
    <div className="space-y-6">
      <div className="card-surface p-6 rounded-2xl space-y-4">
        <div className="flex items-center gap-4">
          <div className="skeleton-shimmer w-16 h-16 rounded-2xl" />
          <div className="space-y-2">
            <div className="skeleton-shimmer h-4 w-40 rounded" />
            <div className="skeleton-shimmer h-3 w-32 rounded" />
          </div>
        </div>
      </div>
      <div className="card-surface p-6 rounded-2xl space-y-3">
        {Array.from({ length: 4 }).map((_, i) => (
          <div key={i} className="space-y-1.5">
            <div className="skeleton-shimmer h-3 w-24 rounded" />
            <div className="skeleton-shimmer h-10 w-full rounded-xl" />
          </div>
        ))}
      </div>
    </div>
  );
}

export function ProfilePage() {
  const queryClient = useQueryClient();

  const { data: user, isLoading } = useQuery({
    queryKey: queryKeys.auth.me,
    queryFn: profileApi.get,
  });

  const { data: credits } = useQuery({
    queryKey: queryKeys.profile.credits,
    queryFn: profileApi.getCredits,
  });

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting, isDirty },
  } = useForm<UpdateProfileFormValues>({
    resolver: zodResolver(updateProfileSchema),
    values: user
      ? {
          firstName: user.firstName,
          lastName: user.lastName,
          organization: user.organization,
          practiceArea: user.practiceArea,
        }
      : undefined,
  });

  const updateMutation = useMutation({
    mutationFn: profileApi.update,
    onSuccess: (updated) => {
      void queryClient.setQueryData(queryKeys.auth.me, updated);
      toast.success('Profile updated successfully');
    },
    onError: () => toast.error('Failed to update profile'),
  });

  const onSubmit = async (values: UpdateProfileFormValues) => {
    await updateMutation.mutateAsync(values);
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

  if (isLoading) return <div className="p-8"><ProfileSkeleton /></div>;

  return (
    <div className="max-w-2xl mx-auto px-5 md:px-10 py-8 md:py-10 pb-28 md:pb-12">
      <motion.header initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="mb-8 pb-5 border-b border-rule/80">
        <h1 className="font-headline font-black text-[28px] md:text-[34px] leading-[1.08] text-on-surface">Profile</h1>
      </motion.header>

      {/* Identity card */}
      {user && (
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.05 }}
          className="card-surface p-6 rounded-2xl mb-6"
        >
          <div className="flex items-center gap-4">
            <div className="w-16 h-16 rounded-2xl bg-primary/10 flex items-center justify-center text-xl font-bold text-primary" style={{ fontFamily: 'var(--font-display)' }}>
              {user.firstName.charAt(0)}{user.lastName.charAt(0)}
            </div>
            <div>
              <h2 className="text-lg font-bold text-on-surface" style={{ fontFamily: 'var(--font-display)' }}>
                {user.fullName}
              </h2>
              <p className="text-sm text-on-surface-variant">{user.email}</p>
              <span className={cn('text-xs font-semibold px-2.5 py-0.5 rounded-full mt-1 inline-block', PLAN_COLORS[user.plan])}>
                {PLAN_LABELS[user.plan]} Plan
              </span>
            </div>
          </div>

          {/* Usage */}
          {credits && (
            <div className="mt-5 pt-5 border-t border-outline-variant grid grid-cols-3 gap-4">
              {[
                { label: 'Sessions used', value: String(credits.used) },
                { label: 'Sessions left', value: String(Math.max(0, credits.total - credits.used)) },
                { label: 'Access', value: PLAN_LABELS[credits.plan] ?? credits.plan },
              ].map(({ label, value }) => (
                <div key={label} className="text-center">
                  <p className="text-lg font-bold text-on-surface" style={{ fontFamily: 'var(--font-display)' }}>{value}</p>
                  <p className="text-xs text-on-surface-variant">{label}</p>
                </div>
              ))}
            </div>
          )}
        </motion.div>
      )}

      {/* Edit form */}
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.1 }}
        className="card-surface p-6 rounded-2xl"
      >
        <h3 className="text-sm font-semibold text-on-surface mb-5 flex items-center gap-2">
          <User size={15} className="text-on-surface-variant" />
          Professional Details
        </h3>
        <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div className="space-y-1.5">
              <label className="block text-sm font-medium text-on-surface">First name</label>
              <input {...register('firstName')} className={inputClass(!!errors.firstName)} />
              {errors.firstName && <p className="text-xs text-danger">{errors.firstName.message}</p>}
            </div>
            <div className="space-y-1.5">
              <label className="block text-sm font-medium text-on-surface">Last name</label>
              <input {...register('lastName')} className={inputClass(!!errors.lastName)} />
              {errors.lastName && <p className="text-xs text-danger">{errors.lastName.message}</p>}
            </div>
          </div>

          <div className="space-y-1.5">
            <label className="block text-sm font-medium text-on-surface flex items-center gap-2">
              <Building2 size={13} className="text-on-surface-variant" />
              Chambers / Organization
            </label>
            <input {...register('organization')} className={inputClass(!!errors.organization)} />
            {errors.organization && <p className="text-xs text-danger">{errors.organization.message}</p>}
          </div>

          <div className="space-y-1.5">
            <label className="block text-sm font-medium text-on-surface flex items-center gap-2">
              <Scale size={13} className="text-on-surface-variant" />
              Practice Area
            </label>
            <select {...register('practiceArea')} className={cn(inputClass(!!errors.practiceArea), 'cursor-pointer')}>
              {Object.entries(PRACTICE_AREA_LABELS).map(([v, l]) => (
                <option key={v} value={v}>{l}</option>
              ))}
            </select>
          </div>

          <div className="flex justify-end pt-2">
            <button
              type="submit"
              disabled={!isDirty || isSubmitting}
              className="h-10 px-6 rounded-xl text-sm font-semibold bg-primary text-white hover:bg-primary-hover transition-all disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {isSubmitting ? 'Saving...' : 'Save Changes'}
            </button>
          </div>
        </form>
      </motion.div>
    </div>
  );
}
