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
  }
  return fallback;
}
