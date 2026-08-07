import { BrowserRouter } from 'react-router-dom';
import { QueryClientProvider } from '@tanstack/react-query';
import { ReactQueryDevtools } from '@tanstack/react-query-devtools';
import { Toaster } from 'sonner';
import { AuthProvider } from '@/lib/auth/authContext';
import { queryClient } from '@/lib/query/queryClient';
import { AppRouter } from '@/router';

export function App() {
  return (
    <BrowserRouter>
      <QueryClientProvider client={queryClient}>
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
        {(import.meta as unknown as { env: { DEV: boolean } }).env.DEV && <ReactQueryDevtools initialIsOpen={false} />}
      </QueryClientProvider>
    </BrowserRouter>
  );
}
