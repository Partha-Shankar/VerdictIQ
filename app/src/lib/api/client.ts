import axios, { AxiosError, type InternalAxiosRequestConfig } from 'axios';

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

// ── Request interceptor: attach Bearer token ───────────────── //
apiClient.interceptors.request.use((config: InternalAxiosRequestConfig) => {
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
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as InternalAxiosRequestConfig & {
      _retry?: boolean;
    };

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
