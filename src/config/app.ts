/**
 * Where the VerdictIQ web app lives. The portal (this Astro site) is marketing only;
 * sign-in, registration and sessions belong to the app, so every "Sign in" / "Get started"
 * link points straight at the app's auth pages — one auth flow, one session.
 *
 * Override per deployment with PUBLIC_APP_URL (Cloudflare Pages env var).
 */
const configured = (import.meta.env.PUBLIC_APP_URL as string | undefined)?.replace(/\/$/, '');

export const APP_URL: string =
  configured || (import.meta.env.DEV ? 'http://localhost:5173' : 'https://verdictiq-app.pages.dev');

export const APP_LOGIN_URL = `${APP_URL}/login`;
export const APP_REGISTER_URL = `${APP_URL}/register`;
export const APP_DASHBOARD_URL = `${APP_URL}/dashboard`;
