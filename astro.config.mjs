// @ts-check
import { defineConfig } from 'astro/config';
import tailwindcss from '@tailwindcss/vite';

// https://astro.build/config
export default defineConfig({
  site: process.env.PUBLIC_SITE_URL || 'https://verdictiq-portal.pages.dev',
  devToolbar: {
    enabled: false,
  },
  // Fetch internal pages ahead of the click so navigation is instant. 'viewport' prefetches a
  // link once it has been on screen for ~300 ms, which also covers touch devices (they have no
  // hover). Astro skips prefetching on Save-Data / 2G connections and only prefetches
  // same-origin links, so the "Sign in" / "Get started" links (the web app's origin) are left alone.
  prefetch: {
    prefetchAll: true,
    defaultStrategy: 'viewport',
  },
  vite: {
    plugins: [tailwindcss()],
  },
});

