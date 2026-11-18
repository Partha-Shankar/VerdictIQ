/** The public portal (Astro marketing site): home, terms, privacy, security notes. Override with VITE_PORTAL_URL. */
export const PORTAL_URL: string = (
  (import.meta.env.VITE_PORTAL_URL as string | undefined) ??
  (import.meta.env.DEV ? 'http://localhost:4321' : 'https://verdictiq-portal.pages.dev')
).replace(/\/$/, '');
