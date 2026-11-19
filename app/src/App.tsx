import { BrowserRouter } from 'react-router-dom';
import { PersistQueryClientProvider } from '@tanstack/react-query-persist-client';
import { Toaster } from 'sonner';
import { AuthProvider } from '@/lib/auth/authContext';
import { CACHE_BUSTER, CACHE_MAX_AGE_MS, queryClient, queryPersister, shouldPersistQuery } from '@/lib/query/queryClient';
import { useServiceWorkerUpdates } from '@/lib/pwa/useServiceWorkerUpdates';
import { AppRouter } from '@/router';

export function App() {
  useServiceWorkerUpdates();
  return (
    <BrowserRouter>
      <PersistQueryClientProvider
        client={queryClient}
        persistOptions={{
          persister: queryPersister,
          maxAge: CACHE_MAX_AGE_MS,
          buster: CACHE_BUSTER,
          dehydrateOptions: { shouldDehydrateQuery: shouldPersistQuery },
        }}
      >
        <AuthProvider>
          <AppRouter />
          <Toaster
            position="bottom-right"
            toastOptions={{
              style: {
                fontFamily: 'var(--font-body)',
                fontSize: '14px',
                borderRadius: '12px',
                border: '1px solid var(--color-outline-variant)',
                boxShadow: '0 4px 20px rgba(0,0,0,0.08)',
              },
            }}
          />
        </AuthProvider>
      </PersistQueryClientProvider>
    </BrowserRouter>
  );
}
