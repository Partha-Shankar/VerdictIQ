import { useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import axios from 'axios';
import { motion } from 'framer-motion';
import { User as UserIcon, Lock, Loader2 } from 'lucide-react';
import { toast } from 'sonner';
import { useAuth } from '@/lib/auth/useAuth';
import { profileApi } from '@/lib/api/profile.api';
import { authApi } from '@/lib/api/auth.api';
import { changePasswordSchema, type ChangePasswordFormValues } from '@/lib/utils/schemas';
import { PRACTICE_AREA_LABELS } from '@/lib/utils/format';
import { describeApiError } from '@/lib/utils/apiError';
import { cn } from '@/lib/utils/cn';
import type { PracticeArea } from '@/types';

type SettingsTab = 'account' | 'security';

const TABS: { id: SettingsTab; label: string; icon: React.ElementType }[] = [
  { id: 'account', label: 'Account', icon: UserIcon },
  { id: 'security', label: 'Security', icon: Lock },
];

const PRACTICE_AREAS = Object.keys(PRACTICE_AREA_LABELS) as PracticeArea[];

const profileSchema = z.object({
  firstName: z.string().trim().min(1, 'First name is required').max(100),
  lastName: z.string().trim().min(1, 'Last name is required').max(100),
  organization: z.string().trim().max(200),
  practiceArea: z.enum(PRACTICE_AREAS as [PracticeArea, ...PracticeArea[]]),
});
type ProfileFormValues = z.infer<typeof profileSchema>;

/** The server's own message for 4xx validation errors, else the generic description. */
function serverMessage(err: unknown, fallback: string): string {
  if (axios.isAxiosError(err)) {
    const detail = (err.response?.data as { detail?: unknown } | undefined)?.detail;
    if (typeof detail === 'string') return detail;
  }
  return describeApiError(err, fallback);
}

const fieldClass =
  'w-full px-3.5 py-2.5 rounded-xl border border-outline-variant bg-surface text-sm text-on-surface outline-none focus:border-primary focus:ring-2 focus:ring-primary/15 disabled:opacity-60';

function Field({ label, error, children, htmlFor }: { label: string; error?: string; children: React.ReactNode; htmlFor: string }) {
  return (
    <div className="space-y-1.5">
      <label htmlFor={htmlFor} className="block text-xs font-medium text-on-surface-variant">{label}</label>
      {children}
      {error && <p className="text-xs text-danger">{error}</p>}
    </div>
  );
}

function DemoReadOnlyNote({ what }: { what: string }) {
  return (
    <div className="mx-5 mt-4 rounded-xl border border-primary/20 bg-primary/[0.05] px-3.5 py-2.5 text-xs text-on-surface-variant">
      You’re using the shared demo account, so its {what} can’t be changed. Create your own free account to personalise VerdictIQ.
    </div>
  );
}

function AccountPanel() {
  const { user, updateUser } = useAuth();
  const readOnly = !!user?.isDemo;
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isDirty, isSubmitting },
  } = useForm<ProfileFormValues>({
    resolver: zodResolver(profileSchema),
    defaultValues: {
      firstName: user?.firstName ?? '',
      lastName: user?.lastName ?? '',
      organization: user?.organization ?? '',
      practiceArea: user?.practiceArea ?? 'other',
    },
  });

  // Keep the form in sync if the user object changes (e.g. after save or a background refresh).
  useEffect(() => {
    if (user) {
      reset({
        firstName: user.firstName,
        lastName: user.lastName,
        organization: user.organization,
        practiceArea: user.practiceArea,
      });
    }
  }, [user, reset]);

  const onSubmit = async (values: ProfileFormValues) => {
    try {
      const updated = await profileApi.update(values);
      updateUser(updated);
      toast.success('Profile saved');
    } catch (err) {
      toast.error(serverMessage(err, 'Could not save your profile. Please retry.'));
    }
  };

  return (
    <form onSubmit={handleSubmit(onSubmit)} noValidate className="card-surface rounded-2xl overflow-hidden">
      <div className="p-5 border-b border-outline-variant">
        <h2 className="text-sm font-semibold text-on-surface">Account</h2>
        <p className="text-xs text-on-surface-variant mt-0.5">Your name and practice details appear on generated drafts and memos.</p>
      </div>
      {readOnly && <DemoReadOnlyNote what="profile" />}
      <fieldset disabled={readOnly} className="p-5 space-y-4 disabled:opacity-70">
        <Field label="Email address" htmlFor="email">
          <input id="email" value={user?.email ?? ''} disabled className={fieldClass} />
        </Field>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <Field label="First name" htmlFor="firstName" error={errors.firstName?.message}>
            <input id="firstName" autoComplete="given-name" {...register('firstName')} className={fieldClass} />
          </Field>
          <Field label="Last name" htmlFor="lastName" error={errors.lastName?.message}>
            <input id="lastName" autoComplete="family-name" {...register('lastName')} className={fieldClass} />
          </Field>
        </div>
        <Field label="Organization / chamber" htmlFor="organization" error={errors.organization?.message}>
          <input id="organization" autoComplete="organization" {...register('organization')} className={fieldClass} />
        </Field>
        <Field label="Practice area" htmlFor="practiceArea" error={errors.practiceArea?.message}>
          <select id="practiceArea" {...register('practiceArea')} className={fieldClass}>
            {PRACTICE_AREAS.map((a) => (
              <option key={a} value={a}>{PRACTICE_AREA_LABELS[a]}</option>
            ))}
          </select>
        </Field>
      </fieldset>
      <div className="px-5 py-4 border-t border-outline-variant flex items-center justify-end gap-3">
        <button
          type="button"
          onClick={() => reset()}
          disabled={readOnly || !isDirty || isSubmitting}
          className="px-4 py-2 rounded-xl text-sm font-medium text-on-surface-variant hover:bg-surface-container disabled:opacity-40"
        >
          Discard changes
        </button>
        <button
          type="submit"
          disabled={readOnly || !isDirty || isSubmitting}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-primary text-on-primary text-sm font-semibold hover:bg-primary-hover disabled:opacity-40"
        >
          {isSubmitting && <Loader2 size={14} className="animate-spin" />}
          Save changes
        </button>
      </div>
    </form>
  );
}

function SecurityPanel() {
  const { user, logout } = useAuth();
  const readOnly = !!user?.isDemo;
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<ChangePasswordFormValues>({ resolver: zodResolver(changePasswordSchema) });

  const onSubmit = async (values: ChangePasswordFormValues) => {
    try {
      await authApi.changePassword({ currentPassword: values.currentPassword, newPassword: values.newPassword });
      reset({ currentPassword: '', newPassword: '', confirmPassword: '' });
      toast.success('Password changed');
    } catch (err) {
      toast.error(serverMessage(err, 'Could not change your password. Please retry.'));
    }
  };

  return (
    <div className="space-y-4">
      <form onSubmit={handleSubmit(onSubmit)} noValidate className="card-surface rounded-2xl overflow-hidden">
        <div className="p-5 border-b border-outline-variant">
          <h2 className="text-sm font-semibold text-on-surface">Change password</h2>
          <p className="text-xs text-on-surface-variant mt-0.5">At least 8 characters, with an uppercase letter and a number.</p>
        </div>
        {readOnly && <DemoReadOnlyNote what="password" />}
        <fieldset disabled={readOnly} className="p-5 space-y-4 disabled:opacity-70">
          <Field label="Current password" htmlFor="currentPassword" error={errors.currentPassword?.message}>
            <input id="currentPassword" type="password" autoComplete="current-password" {...register('currentPassword')} className={fieldClass} />
          </Field>
          <Field label="New password" htmlFor="newPassword" error={errors.newPassword?.message}>
            <input id="newPassword" type="password" autoComplete="new-password" {...register('newPassword')} className={fieldClass} />
          </Field>
          <Field label="Confirm new password" htmlFor="confirmPassword" error={errors.confirmPassword?.message}>
            <input id="confirmPassword" type="password" autoComplete="new-password" {...register('confirmPassword')} className={fieldClass} />
          </Field>
        </fieldset>
        <div className="px-5 py-4 border-t border-outline-variant flex justify-end">
          <button
            type="submit"
            disabled={readOnly || isSubmitting}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-primary text-on-primary text-sm font-semibold hover:bg-primary-hover disabled:opacity-40"
          >
            {isSubmitting && <Loader2 size={14} className="animate-spin" />}
            Update password
          </button>
        </div>
      </form>

      <div className="card-surface rounded-2xl p-5 space-y-3">
        <h2 className="text-sm font-semibold text-on-surface">Sessions</h2>
        <p className="text-xs text-on-surface-variant leading-relaxed">
          You stay signed in through a secure cookie this page cannot read. With “Remember me”, a sign-in lasts up to
          7 days on this browser; without it, it ends when the browser closes. Changing your password does not sign out
          other browsers — their sessions end when they expire.
        </p>
        <button onClick={logout} className="text-sm font-medium text-danger hover:underline">
          Sign out of this browser
        </button>
      </div>
    </div>
  );
}

export function SettingsPage() {
  // The tab lives in the URL (?tab=security) so Back/Forward and links work.
  const [params, setParams] = useSearchParams();
  const raw = params.get('tab');
  const activeTab: SettingsTab = raw === 'security' ? 'security' : 'account';
  const selectTab = (tab: SettingsTab) => {
    const next = new URLSearchParams(params);
    if (tab === 'account') next.delete('tab');
    else next.set('tab', tab);
    setParams(next);
  };

  return (
    <div className="max-w-3xl mx-auto px-5 md:px-10 py-8 md:py-10 pb-28 md:pb-12">
      <motion.header initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="mb-8 pb-5 border-b border-rule/80">
        <h1 className="font-headline font-black text-[28px] md:text-[34px] leading-[1.08] text-on-surface">Settings</h1>
      </motion.header>

      <div className="flex flex-col sm:flex-row gap-6">
        <nav className="sm:w-44 flex sm:flex-col gap-1 flex-shrink-0" aria-label="Settings sections">
          {TABS.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              onClick={() => selectTab(id)}
              aria-current={activeTab === id ? 'page' : undefined}
              className={cn(
                'flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-sm font-medium transition-colors text-left',
                activeTab === id
                  ? 'bg-primary/10 text-primary'
                  : 'text-on-surface-variant hover:bg-surface-container hover:text-on-surface'
              )}
            >
              <Icon size={15} />
              {label}
            </button>
          ))}
        </nav>

        <motion.div
          key={activeTab}
          initial={{ opacity: 0, x: 8 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.2 }}
          className="flex-1 min-w-0"
        >
          {activeTab === 'account' ? <AccountPanel /> : <SecurityPanel />}
        </motion.div>
      </div>
    </div>
  );
}
