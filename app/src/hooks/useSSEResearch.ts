import { useEffect, useRef, useState, useCallback } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { API_BASE_URL, tokenStore } from '@/lib/api/client';
import { queryKeys } from '@/lib/query/queryClient';
import type { ResearchStatus, SSEProgressEvent, SSECompleteEvent } from '@/types';

interface SSEState {
  status: ResearchStatus;
  message: string;
  progress: number;
  isStreaming: boolean;
  isComplete: boolean;
  error: string | null;
}

const INITIAL_STATE: SSEState = {
  status: 'idle',
  message: '',
  progress: 0,
  isStreaming: false,
  isComplete: false,
  error: null,
};

const POLLING_INTERVAL_MS = 3000;

/**
 * Streams research progress via SSE.
 * Falls back to polling GET /api/research/:id every 3s if EventSource is unavailable.
 *
 * @param sessionId - The research session ID to stream. Pass null to disable.
 */
export function useSSEResearch(sessionId: string | null) {
  const queryClient = useQueryClient();
  const [state, setState] = useState<SSEState>(INITIAL_STATE);
  const esRef = useRef<EventSource | null>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const cleanup = useCallback(() => {
    if (esRef.current) {
      esRef.current.close();
      esRef.current = null;
    }
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
  }, []);

  const handleComplete = useCallback(
    (sessionId: string) => {
      cleanup();
      setState((prev) => ({
        ...prev,
        status: 'complete',
        message: 'Research complete',
        progress: 100,
        isStreaming: false,
        isComplete: true,
      }));
      // Invalidate cache so the page automatically fetches fresh results
      void queryClient.invalidateQueries({ queryKey: queryKeys.research.detail(sessionId) });
      void queryClient.invalidateQueries({ queryKey: queryKeys.research.lists() });
      void queryClient.invalidateQueries({ queryKey: queryKeys.dashboard.all });
    },
    [cleanup, queryClient]
  );

  const handleError = useCallback(
    (message: string) => {
      cleanup();
      setState((prev) => ({
        ...prev,
        status: 'error',
        message,
        isStreaming: false,
        error: message,
      }));
    },
    [cleanup]
  );

  // ── Polling fallback ─────────────────────────────────────── //
  const startPolling = useCallback(
    (id: string) => {
      if (pollRef.current) return;
      pollRef.current = setInterval(async () => {
        try {
          const res = await fetch(`${API_BASE_URL}/research/${id}`, {
            headers: { Authorization: `Bearer ${tokenStore.get() ?? ''}` },
          });
          if (!res.ok) return;
          const session = (await res.json()) as { status: ResearchStatus; errorMessage?: string };
          if (session.status === 'complete' || (session.status as string) === 'completed') {
            handleComplete(id);
          } else if (session.status === 'error') {
            handleError(session.errorMessage ?? 'An error occurred');
          } else {
            const { RESEARCH_STATUS_MESSAGES, RESEARCH_STATUS_PROGRESS } =
              await import('@/types/session.types');
            setState((prev) => ({
              ...prev,
              status: session.status,
              message: RESEARCH_STATUS_MESSAGES[session.status] || 'Processing research...',
              progress: RESEARCH_STATUS_PROGRESS[session.status] || 50,
            }));
          }
        } catch (_) {
          // Retry on next interval
        }
      }, POLLING_INTERVAL_MS);
    },
    [handleComplete, handleError]
  );

  // ── SSE connection ───────────────────────────────────────── //
  useEffect(() => {
    if (!sessionId) return;

    setState({ ...INITIAL_STATE, isStreaming: true });
    startPolling(sessionId);

    // Try SSE
    if (typeof EventSource !== 'undefined') {
      const token = tokenStore.get();
      const url = `${API_BASE_URL}/research/${sessionId}/stream${token ? `?token=${encodeURIComponent(token)}` : ''}`;
      const es = new EventSource(url);
      esRef.current = es;

      es.addEventListener('progress', (e: MessageEvent) => {
        try {
          const data = JSON.parse(e.data as string) as SSEProgressEvent;
          setState((prev) => ({
            ...prev,
            status: data.status,
            message: data.message,
            progress: data.progress,
            isStreaming: true,
          }));
        } catch (_) {}
      });

      es.addEventListener('complete', (e: MessageEvent) => {
        try {
          const data = JSON.parse(e.data as string) as SSECompleteEvent;
          handleComplete(data.sessionId);
        } catch (_) {
          handleComplete(sessionId);
        }
      });

      es.onerror = () => {
        // Close SSE and rely on active polling fallback
        if (esRef.current) {
          esRef.current.close();
          esRef.current = null;
        }
      };
    }

    return cleanup;
  }, [sessionId, cleanup, handleComplete, handleError, startPolling]);

  const reset = useCallback(() => {
    cleanup();
    setState(INITIAL_STATE);
  }, [cleanup]);

  return { ...state, reset };
}
