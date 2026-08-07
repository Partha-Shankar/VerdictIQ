import { useState } from 'react';
import { motion } from 'framer-motion';
import { User, Lock, Bell, CreditCard, ChevronRight } from 'lucide-react';
import { useAuth } from '@/lib/auth/useAuth';
import { cn } from '@/lib/utils/cn';

type SettingsTab = 'account' | 'security' | 'notifications' | 'billing';

const tabs: { id: SettingsTab; label: string; icon: React.ElementType }[] = [
  { id: 'account',       label: 'Account',       icon: User },
  { id: 'security',      label: 'Security',      icon: Lock },
  { id: 'notifications', label: 'Notifications', icon: Bell },
  { id: 'billing',       label: 'Billing',       icon: CreditCard },
];

export function SettingsPage() {
  const { user, logout } = useAuth();
  const [activeTab, setActiveTab] = useState<SettingsTab>('account');

  return (
    <div className="max-w-3xl mx-auto p-6 md:p-8 pb-24 md:pb-8">
      <motion.h1
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        className="text-2xl font-bold text-on-surface mb-8"
        style={{ fontFamily: 'var(--font-display)' }}
      >
        Settings
      </motion.h1>

      <div className="flex gap-6">
        {/* Tab list (sidebar) */}
        <nav className="w-44 flex-shrink-0 space-y-1" aria-label="Settings navigation">
          {tabs.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              onClick={() => setActiveTab(id)}
              className={cn(
                'w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-sm font-medium transition-colors text-left',
                activeTab === id
                  ? 'bg-primary/10 text-primary font-semibold'
                  : 'text-on-surface-variant hover:bg-surface-container'
              )}
            >
              <Icon size={16} />
              {label}
            </button>
          ))}
        </nav>

        {/* Tab content */}
        <div className="flex-1 min-w-0">
          {activeTab === 'account' && (
            <motion.div
              key="account"
              initial={{ opacity: 0, x: 8 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ duration: 0.2 }}
              className="card-surface rounded-2xl overflow-hidden"
            >
              <div className="p-5 border-b border-outline-variant">
                <h2 className="text-sm font-semibold text-on-surface">Account Settings</h2>
              </div>
              <div className="divide-y divide-outline-variant">
                {[
                  { label: 'Email address', value: user?.email ?? '' },
                  { label: 'Full name', value: user?.fullName ?? '' },
                  { label: 'Organization', value: user?.organization ?? '' },
                ].map(({ label, value }) => (
                  <div key={label} className="px-5 py-4 flex items-center justify-between">
                    <div>
                      <p className="text-xs text-on-surface-variant mb-0.5">{label}</p>
                      <p className="text-sm font-medium text-on-surface">{value}</p>
                    </div>
                    <ChevronRight size={15} className="text-outline" />
                  </div>
                ))}
              </div>
              <div className="p-5 border-t border-outline-variant">
                <button
                  onClick={logout}
                  className="text-sm font-medium text-danger hover:underline"
                >
                  Sign out of all devices
                </button>
              </div>
            </motion.div>
          )}

          {activeTab === 'security' && (
            <motion.div
              key="security"
              initial={{ opacity: 0, x: 8 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ duration: 0.2 }}
              className="card-surface rounded-2xl overflow-hidden"
            >
              <div className="p-5 border-b border-outline-variant">
                <h2 className="text-sm font-semibold text-on-surface">Security</h2>
              </div>
              <div className="p-5 space-y-4">
                <button className="w-full flex items-center justify-between py-3 px-4 rounded-xl border border-outline-variant hover:bg-surface-container transition-colors">
                  <span className="text-sm font-medium text-on-surface">Change Password</span>
                  <ChevronRight size={15} className="text-outline" />
                </button>
                <div className="p-4 rounded-xl bg-surface-container text-xs text-on-surface-variant">
                  <p className="font-semibold text-on-surface mb-1">Active Sessions</p>
                  <p>You are currently signed in on this device. Session tokens expire in 7 days.</p>
                </div>
              </div>
            </motion.div>
          )}

          {activeTab === 'notifications' && (
            <motion.div
              key="notifications"
              initial={{ opacity: 0, x: 8 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ duration: 0.2 }}
              className="card-surface rounded-2xl overflow-hidden"
            >
              <div className="p-5 border-b border-outline-variant">
                <h2 className="text-sm font-semibold text-on-surface">Notifications</h2>
              </div>
              <div className="divide-y divide-outline-variant">
                {[
                  { label: 'Research completed', sub: 'When your AI research session finishes', enabled: true },
                  { label: 'Credit low alert', sub: 'When fewer than 10 credits remain', enabled: true },
                  { label: 'Platform updates', sub: 'New features and announcements', enabled: false },
                ].map(({ label, sub, enabled }) => (
                  <div key={label} className="px-5 py-4 flex items-center justify-between">
                    <div>
                      <p className="text-sm font-medium text-on-surface">{label}</p>
                      <p className="text-xs text-on-surface-variant mt-0.5">{sub}</p>
                    </div>
                    <div className={cn(
                      'w-10 h-6 rounded-full transition-colors relative cursor-pointer',
                      enabled ? 'bg-primary' : 'bg-surface-container-high'
                    )}>
                      <div className={cn(
                        'absolute top-1 w-4 h-4 rounded-full bg-white shadow transition-all',
                        enabled ? 'left-5' : 'left-1'
                      )} />
                    </div>
                  </div>
                ))}
              </div>
            </motion.div>
          )}

          {activeTab === 'billing' && (
            <motion.div
              key="billing"
              initial={{ opacity: 0, x: 8 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ duration: 0.2 }}
              className="card-surface rounded-2xl p-8 text-center"
            >
              <CreditCard size={28} className="text-outline mx-auto mb-4" />
              <h3 className="text-base font-semibold text-on-surface mb-2">Billing</h3>
              <p className="text-sm text-on-surface-variant mb-6 max-w-sm mx-auto">
                Subscription management and invoice history will be available here when billing is enabled.
              </p>
              <span className="inline-flex items-center gap-2 text-xs font-semibold text-warning bg-warning-bg px-3 py-1.5 rounded-full">
                Coming soon — Phase 2
              </span>
            </motion.div>
          )}
        </div>
      </div>
    </div>
  );
}
