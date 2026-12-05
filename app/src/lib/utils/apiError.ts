import axios from 'axios';

/**
 * Human-readable, honest explanation of an API failure.
 * The backend never fabricates an answer when AI is down — it returns 503 AI_UNAVAILABLE —
 * so the UI must say plainly that nothing was generated.
 */
export function describeApiError(err: unknown, fallback = 'Something went wrong. Please retry.'): string {
  if (axios.isAxiosError(err)) {
    const status = err.response?.status;
    const code = (err.response?.data as { code?: string } | undefined)?.code;
    if (status === 503 || code === 'AI_UNAVAILABLE') {
      return 'The AI service is busy or unavailable right now, so no answer was generated. Please retry in a minute.';
    }
    if (status === 502 || code === 'AI_ERROR') {
      return 'The AI returned an unusable response. Nothing was saved — please retry.';
    }
    if (status === 429) return 'Too many requests. Please wait a moment and retry.';
    if (err.code === 'ECONNABORTED') return 'The request took too long and was cancelled. Please retry.';
    if (!err.response) return 'Cannot reach the VerdictIQ server. Check your connection and retry.';
    // Other 4xx answers carry a plain explanation from the API ("The PDF is larger than 20 MB", the demo
    // account's daily limit, …): show it rather than a generic line. Validation arrays and HTML are skipped.
    if (status && status >= 400 && status < 500 && status !== 401) {
      const data = err.response?.data as { message?: unknown; detail?: unknown } | undefined;
      const message = typeof data?.message === 'string' ? data.message : typeof data?.detail === 'string' ? data.detail : '';
      if (message && message.length <= 300) return message;
    }
  }
  return fallback;
}

/**
 * True when the request failed because the free-tier API host is asleep or still starting:
 * no response / client timeout, or a 502/503/504 that is not one of our JSON API errors
 * (our API's own 502/503 — e.g. AI_UNAVAILABLE — are JSON and mean something else).
 */
export function isServerWakingError(err: unknown): boolean {
  if (!axios.isAxiosError(err)) return false;
  if (!err.response) return true; // network error or timeout (ECONNABORTED)
  const { status, headers } = err.response;
  if (![502, 503, 504].includes(status)) return false;
  const type = String(headers?.['content-type'] ?? '');
  return !type.includes('application/json');
}

export const SERVER_WAKING_MESSAGE =
  'The VerdictIQ server is still waking up — it runs on free hosting that sleeps when idle and can take a few minutes to start. Please try again in a moment.';
