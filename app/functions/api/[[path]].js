/**
 * Cloudflare Pages Function: same-origin proxy for /api/* → the FastAPI backend on Render.
 *
 * Why: the refresh-token cookie must be first-party. If the app (pages.dev) called the
 * Render URL directly, the cookie would be third-party and modern browsers may block it,
 * logging users out on every refresh. Through this proxy the browser only ever talks to
 * the app's own origin — the same arrangement as local development via the Vite proxy.
 *
 * Configure in Cloudflare Pages → Settings → Environment variables:
 *   BACKEND_URL = https://verdictiq-backend-s5xo.onrender.com
 * and keep VITE_API_BASE_URL unset (defaults to "/api").
 */
export async function onRequest({ request, env }) {
  const backend = (env.BACKEND_URL || '').replace(/\/$/, '');
  if (!backend) {
    return new Response(JSON.stringify({ message: 'BACKEND_URL is not configured for this deployment' }), {
      status: 500,
      headers: { 'content-type': 'application/json' },
    });
  }
  const url = new URL(request.url);
  const target = backend + url.pathname + url.search;

  const headers = new Headers(request.headers);
  headers.delete('host');
  headers.set('x-forwarded-host', url.host);
  headers.set('x-forwarded-proto', 'https');
  // The backend rate-limits per client IP; without this every user would share the proxy's IP.
  const clientIp = request.headers.get('cf-connecting-ip');
  if (clientIp) headers.set('x-forwarded-for', clientIp);

  const init = {
    method: request.method,
    headers,
    body: ['GET', 'HEAD'].includes(request.method) ? undefined : request.body,
    redirect: 'manual',
  };
  // Streams (SSE progress, PDF downloads) pass straight through.
  return fetch(target, init);
}
