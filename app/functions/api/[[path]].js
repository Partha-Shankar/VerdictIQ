/**
 * Cloudflare Pages Function: same-origin proxy for /api/* → the FastAPI backend on Render.
 *
 * Why: the refresh-token cookie must be first-party. If the app (pages.dev) called the
 * Render URL directly, the cookie would be third-party and modern browsers may block it,
 * logging users out on every refresh. Through this proxy the browser only ever talks to
 * the app's own origin — the same arrangement as local development via the Vite proxy.
 *
 * Cold starts: Render's free tier sleeps after ~15 idle minutes and takes ~1 minute to wake.
 * While it wakes, Render's router answers 502/503/504 with a non-JSON body (our API always
 * answers JSON). Those responses mean the request never reached the app, so it is safe to
 * retry them — for a bounded time — instead of showing the visitor an error.
 *
 * Configure in Cloudflare Pages → Settings → Environment variables:
 *   BACKEND_URL = https://verdictiq-api.onrender.com
 * and keep VITE_API_BASE_URL unset (defaults to "/api").
 */
const WAKE_STATUSES = new Set([502, 503, 504]);
const WAKE_BUDGET_MS = 75_000;

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function isWakeResponse(res) {
  if (!WAKE_STATUSES.has(res.status)) return false;
  const type = res.headers.get('content-type') || '';
  return !type.includes('application/json');
}

export async function onRequest({ request, env, waitUntil }) {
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

  // Edge cache for reference data the API itself marks `public` (statutes, mappings, starters):
  // identical for every user, so a hit is served from the nearest Cloudflare location without
  // touching (or waking) the backend. Nothing else is ever cached here.
  const edgeCache = typeof caches !== 'undefined' ? caches.default : undefined;
  const cacheKey = new Request(url.toString(), { method: 'GET' });
  if (request.method === 'GET' && edgeCache) {
    const hit = await edgeCache.match(cacheKey).catch(() => undefined);
    if (hit) return hit;
  }

  // Buffer the body once so a request can be replayed while the backend wakes up.
  const hasBody = !['GET', 'HEAD'].includes(request.method);
  const body = hasBody ? await request.arrayBuffer() : undefined;

  const started = Date.now();
  let delay = 1500;
  for (;;) {
    const res = await fetch(target, { method: request.method, headers, body, redirect: 'manual' });
    // Streams (SSE progress, PDF downloads) and every app response pass straight through.
    if (!isWakeResponse(res) || Date.now() - started + delay > WAKE_BUDGET_MS) {
      if (request.method === 'GET' && edgeCache && isPublicCacheable(res)) {
        const copy = res.clone();
        const store = edgeCache.put(cacheKey, copy).catch(() => undefined);
        if (waitUntil) waitUntil(store);
      }
      return res;
    }
    await sleep(delay);
    delay = Math.min(delay * 1.6, 8000);
  }
}

function isPublicCacheable(res) {
  if (res.status !== 200 || res.headers.has('set-cookie')) return false;
  const cc = (res.headers.get('cache-control') || '').toLowerCase();
  return /\bpublic\b/.test(cc) && /s-maxage=\d+/.test(cc) && !/no-store|private/.test(cc);
}
