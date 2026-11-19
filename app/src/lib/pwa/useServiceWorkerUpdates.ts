import { useEffect } from 'react';
import { toast } from 'sonner';

/**
 * Registers the service worker that precaches the app shell (instant repeat loads, works on a
 * flaky connection). When a new version is deployed it is downloaded in the background and the
 * user is offered a reload — never forced, so nobody loses what they are typing.
 */
export function useServiceWorkerUpdates(): void {
  useEffect(() => {
    if (!import.meta.env.PROD || !('serviceWorker' in navigator)) return;
    let interval: ReturnType<typeof setInterval> | undefined;
    let cancelled = false;

    import('virtual:pwa-register')
      .then(({ registerSW }) => {
        if (cancelled) return;
        const updateSW = registerSW({
          onNeedRefresh() {
            toast('A new version of VerdictIQ is ready', {
              id: 'vq-update',
              duration: Infinity,
              description: 'Reload to get the latest improvements. Your drafts are kept.',
              action: { label: 'Reload', onClick: () => void updateSW(true) },
            });
          },
          onRegisteredSW(_url, registration) {
            // Check for a new deploy every 30 minutes while the app is open.
            if (registration) interval = setInterval(() => void registration.update(), 30 * 60_000);
          },
        });
      })
      .catch(() => undefined);

    return () => {
      cancelled = true;
      if (interval) clearInterval(interval);
    };
  }, []);
}
