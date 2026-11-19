/**
 * Public demo account, offered on the sign-in page. These credentials are intentionally public;
 * the backend (app/services/demo_account.py) creates the account and keeps its password and profile
 * read-only. Set VITE_DEMO_ACCOUNT=off to hide the option for a deployment.
 */
export const DEMO_ACCOUNT = {
  enabled: (import.meta.env.VITE_DEMO_ACCOUNT ?? 'on') !== 'off',
  email: 'demo@verdictiq.app',
  password: 'VerdictIQ-Demo-2026',
  dailyResearchLimit: 30,
} as const;
