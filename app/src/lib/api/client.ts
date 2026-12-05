import axios, { AxiosError, type InternalAxiosRequestConfig } from 'axios';
import { toast } from 'sonner';
import { clearSnapshot } from '@/lib/auth/sessionSnapshot';

/** Must match queryClient's persisted-cache key (kept here to avoid an import cycle). */
const QUERY_CACHE_KEY = 'vq.query-cache';

// ── Token store (in-memory — never in localStorage) ────────── //
let accessToken: string | null = null;

export const tokenStore = {
  get: () => accessToken,
  set: (token: string) => { accessToken = token; },
  clear: () => { accessToken = null; },
};

// ── Axios instance ─────────────────────────────────────────── //
// VITE_API_BASE_URL = e.g. https://lawassist-backend-5vfj.onrender.com/api  (set in Cloudflare Pages env)
// Falls back to /api for local dev (proxied to FastAPI via Vite config)
export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '/api').replace(/\/$/, '');

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  withCredentials: true,     // send HTTP-only refresh token cookie
  headers: { 'Content-Type': 'application/json' },
  timeout: 8000,             // 8s timeout to prevent hanging loaders
});

// ── Cloudflare challenge fallback ────────────────────────────
// *.pages.dev sits on Cloudflare's platform zone: its security layer sometimes answers
// POSTs with a managed challenge (HTTP 429 + `Cf-Mitigated: challenge` + "Just a moment"
// HTML). A fetch() can never execute that challenge, so the call would 429 forever —
// observed on /api/auth/register from flagged IPs. When we detect it we switch to calling
// the Render origin directly for the rest of the session: CORS already allows our origin
// and production sets SameSite=None; Secure on the refresh cookie. Render's edge does not
// challenge. The flag is sticky so the refresh cookie stays on one host.
const DIRECT_API_BASE_URL = (
  import.meta.env.VITE_DIRECT_API_BASE_URL ?? 'https://verdictiq-api.onrender.com/api'
).replace(/\/$/, '');
const DIRECT_FLAG_KEY = 'vq.direct-api';
let useDirectApi = (() => {
  try {
    return sessionStorage.getItem(DIRECT_FLAG_KEY) === '1';
  } catch {
    return false;
  }
})();

function setDirectApi(): void {
  useDirectApi = true;
  try {
    sessionStorage.setItem(DIRECT_FLAG_KEY, '1');
  } catch {
    /* ignore */
  }
}

/** True when a response is a Cloudflare managed challenge, not an app answer. */
export function isCloudflareChallenge(err: unknown): boolean {
  if (!axios.isAxiosError(err)) return false;
  const res = err.response;
  if (!res || ![403, 429].includes(res.status)) return false;
  const mitigated = String(res.headers?.['cf-mitigated'] ?? '');
  const type = String(res.headers?.['content-type'] ?? '');
  return mitigated.includes('challenge') || type.includes('text/html');
}

// ── Free-tier cold start ───────────────────────────────────── //
// The API host sleeps after ~15 idle minutes and needs up to a minute to wake. If this tab has
// been idle that long, wake it with a health check first (one shared ping, generous timeout)
// instead of letting the real request hit the 8 s timeout. Nothing is ever replayed, so a
// submission can't be sent twice.
const IDLE_BEFORE_WAKE_MS = 10 * 60_000;
const WAKE_TIMEOUT_MS = 60_000; // per ping
let lastResponseAt = Date.now(); // app start: the auth bootstrap (60–90 s timeout) wakes the server
let waking: Promise<void> | null = null;

function ensureAwake(): Promise<void> {
  if (Date.now() - lastResponseAt < IDLE_BEFORE_WAKE_MS) return Promise.resolve();
  if (!waking) {
    const notice = setTimeout(() => {
      toast.loading('Waking up the server…', {
        id: 'vq-wake',
        description: 'VerdictIQ runs on free hosting that sleeps when idle. This can take a few minutes.',
      });
    }, 3000);
    waking = (async () => {
      // Provisioning a sleeping instance can take a few minutes: keep pinging until it answers.
      const deadline = Date.now() + 5 * 60_000;
      while (Date.now() < deadline) {
        try {
          const base = useDirectApi ? DIRECT_API_BASE_URL : API_BASE_URL;
          await axios.get(`${base}/health`, { timeout: WAKE_TIMEOUT_MS });
          lastResponseAt = Date.now();
          return;
        } catch (err) {
          if (isCloudflareChallenge(err)) setDirectApi(); // next ping goes direct
          await new Promise((resolve) => setTimeout(resolve, 3000));
        }
      }
      /* still down: the real request will report the problem */
    })()
      .finally(() => {
        clearTimeout(notice);
        toast.dismiss('vq-wake');
        waking = null;
      });
  }
  return waking;
}

// ── Session gate ───────────────────────────────────────────── //
// The app paints at once from a cached session (see lib/auth/sessionSnapshot.ts). Calls that need
// the access token wait here until the background session restore has finished — or a sign-in has
// happened — instead of firing without a token. Sign-in, refresh, health and public reference
// calls never wait.
let openSessionGate: () => void = () => undefined;
let sessionGateOpen = false;
const sessionGateReady = new Promise<void>((resolve) => {
  openSessionGate = resolve;
});
export const sessionGate = {
  open(): void {
    if (sessionGateOpen) return;
    sessionGateOpen = true;
    openSessionGate();
  },
};
const UNGATED = /^\/?(auth\/|health|public\/)/;

// ── Request interceptor: attach Bearer token ───────────────── //
apiClient.interceptors.request.use(async (config: InternalAxiosRequestConfig) => {
  if (useDirectApi) config.baseURL = DIRECT_API_BASE_URL; // bypass the challenged pages.dev proxy
  if (!sessionGateOpen && !UNGATED.test(config.url ?? '')) await sessionGateReady;
  await ensureAwake();
  const token = tokenStore.get();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// ── Track refresh state to prevent infinite loops ──────────── //
let isRefreshing = false;
let failedQueue: Array<{
  resolve: (token: string) => void;
  reject: (err: unknown) => void;
}> = [];

function processQueue(error: unknown, token: string | null) {
  failedQueue.forEach((prom) => {
    if (error) prom.reject(error);
    else prom.resolve(token!);
  });
  failedQueue = [];
}

// ── Response interceptor: silent token refresh on 401 ─────── //
apiClient.interceptors.response.use(
  (response) => {
    lastResponseAt = Date.now();
    return response;
  },
  async (error: AxiosError) => {
    if (error.response) lastResponseAt = Date.now();
    const originalRequest = error.config as
      | (InternalAxiosRequestConfig & { _retry?: boolean; _challengeRetried?: boolean })
      | undefined;
    if (!originalRequest) return Promise.reject(error);

    // A Cloudflare challenge is unanswerable inside fetch(): switch to the Render origin
    // (cross-origin; CORS + SameSite=None cookie allow it) and retry the request once.
    if (isCloudflareChallenge(error) && !originalRequest._challengeRetried) {
      setDirectApi();
      originalRequest._challengeRetried = true;
      originalRequest.baseURL = DIRECT_API_BASE_URL;
      return apiClient(originalRequest);
    }

    // Only attempt refresh on 401, not on the refresh endpoint itself
    if (
      error.response?.status === 401 &&
      !originalRequest._retry &&
      originalRequest.url !== '/auth/refresh' &&
      originalRequest.url !== '/auth/login'
    ) {
      if (isRefreshing) {
        // Queue request until refresh completes
        return new Promise<string>((resolve, reject) => {
          failedQueue.push({ resolve, reject });
        })
          .then((token) => {
            originalRequest.headers.Authorization = `Bearer ${token}`;
            return apiClient(originalRequest);
          })
          .catch((err) => Promise.reject(err));
      }

      originalRequest._retry = true;
      isRefreshing = true;

      try {
        const { data } = await apiClient.post<{ accessToken: string }>('/auth/refresh');
        tokenStore.set(data.accessToken);
        processQueue(null, data.accessToken);
        originalRequest.headers.Authorization = `Bearer ${data.accessToken}`;
        return apiClient(originalRequest);
      } catch (refreshError) {
        processQueue(refreshError, null);
        tokenStore.clear();
        clearSnapshot(); // the cached session is no longer valid
        try {
          localStorage.removeItem(QUERY_CACHE_KEY);
        } catch {
          /* ignore */
        }
        // Session expired: go to login, remember where the user was, and don't leave the
        // protected page in history (replace) so Back doesn't bounce them around.
        const here = window.location.pathname + window.location.search;
        if (!/^\/(auth\/)?(login|signin)/.test(window.location.pathname)) {
          window.location.replace(`/login?session=expired&from=${encodeURIComponent(here)}`);
        }
        return Promise.reject(refreshError);
      } finally {
        isRefreshing = false;
      }
    }

    return Promise.reject(error);
  }
);

// ── Helper to extract error message ───────────────────────── //
export function extractApiError(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const data = error.response?.data as { message?: string; detail?: string } | undefined;
    return data?.message ?? data?.detail ?? error.message ?? 'An unexpected error occurred';
  }
  if (error instanceof Error) return error.message;
  return 'An unexpected error occurred';
}
