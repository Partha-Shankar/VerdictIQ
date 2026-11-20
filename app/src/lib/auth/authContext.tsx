import React, { createContext, useCallback, useEffect, useRef, useState } from 'react';
import { authApi } from '@/lib/api/auth.api';
import { sessionGate, tokenStore } from '@/lib/api/client';
import { QUERY_CACHE_KEY, queryClient } from '@/lib/query/queryClient';
import { clearSessionState } from '@/lib/hooks/useSessionState';
import { isServerWakingError } from '@/lib/utils/apiError';
import { clearSnapshot, readSnapshot, writeSnapshot } from '@/lib/auth/sessionSnapshot';
import type { LoginPayload, RegisterPayload, User } from '@/types';

interface AuthContextValue {
  user: User | null;
  isAuthenticated: boolean;
  /** True only while the session is being checked AND there is no cached session to show meanwhile. */
  isLoading: boolean;
  /** True while the session is being restored in the background (the UI may already be showing). */
  isRestoring: boolean;
  login: (payload: LoginPayload) => Promise<void>;
  register: (payload: Omit<RegisterPayload, 'confirmPassword' | 'terms'>) => Promise<void>;
  logout: () => Promise<void>;
  /** Replace the signed-in user after a profile update. */
  updateUser: (user: User) => void;
}

export const AuthContext = createContext<AuthContextValue | null>(null);

interface AuthProviderProps {
  children: React.ReactNode;
}

export function AuthProvider({ children }: AuthProviderProps) {
  // Instant start: a returning user sees their workspace at once from the cached session, while the
  // real session (HTTP-only refresh cookie) is restored in the background — even if the free-tier
  // API is still waking up. API calls wait behind `sessionGate` until that restore has finished.
  const [initial] = useState(readSnapshot);
  const [user, setUser] = useState<User | null>(initial?.user ?? null);
  const [isLoading, setIsLoading] = useState(!initial);
  const [isRestoring, setIsRestoring] = useState(true);
  const signedInHere = useRef(false); // a sign-in during the restore must never be undone by it

  // ── Bootstrap: restore the session from the refresh cookie ── //
  useEffect(() => {
    let cancelled = false;
    const bootstrap = async () => {
      // A sleeping free-tier host can take a few minutes to start. Keep trying while the failure
      // is "server not up yet"; only a real answer (e.g. 401 = no session) ends the wait.
      const deadline = Date.now() + 5 * 60_000;
      let delay = 3000;
      try {
        for (;;) {
          try {
            const { accessToken } = await authApi.refresh();
            tokenStore.set(accessToken);
            sessionGate.open();
            const me = await authApi.me();
            if (!cancelled) {
              setUser(me);
              writeSnapshot(me, readSnapshot()?.where ?? 'session');
            }
            return;
          } catch (err) {
            if (cancelled || signedInHere.current) return;
            if (!isServerWakingError(err) || Date.now() + delay > deadline) throw err;
            await new Promise((resolve) => setTimeout(resolve, delay));
            delay = Math.min(delay * 1.5, 15_000);
          }
        }
      } catch {
        if (signedInHere.current) return;
        // No valid session: forget the cached one too.
        tokenStore.clear();
        clearSnapshot();
        if (!cancelled) setUser(null);
      } finally {
        if (!cancelled) {
          sessionGate.open();
          setIsLoading(false);
          setIsRestoring(false);
        }
      }
    };
    void bootstrap();
    return () => {
      cancelled = true;
    };
  }, []);

  const login = useCallback(async (payload: LoginPayload) => {
    const { accessToken, user } = await authApi.login(payload);
    signedInHere.current = true;
    tokenStore.set(accessToken);
    writeSnapshot(user, payload.rememberMe ? 'local' : 'session');
    sessionGate.open();
    setUser(user);
    setIsLoading(false);
    setIsRestoring(false);
  }, []);

  const register = useCallback(async (payload: Omit<RegisterPayload, 'confirmPassword' | 'terms'>) => {
    const { accessToken, user } = await authApi.register(payload);
    signedInHere.current = true;
    tokenStore.set(accessToken);
    writeSnapshot(user, 'session');
    sessionGate.open();
    setUser(user);
    setIsLoading(false);
    setIsRestoring(false);
  }, []);

  const logout = useCallback(async () => {
    try {
      await authApi.logout();
    } finally {
      tokenStore.clear();
      setUser(null);
      // Clear cached data, the cached session and this tab's saved drafts/chat
      queryClient.clear();
      clearSnapshot();
      clearSessionState('vq.');
      try {
        localStorage.removeItem(QUERY_CACHE_KEY);
      } catch {
        /* ignore */
      }
      // replace(): the Back button must not return to a protected page after logout
      window.location.replace('/login');
    }
  }, []);

  const updateUser = useCallback((next: User) => {
    setUser(next);
    writeSnapshot(next, readSnapshot()?.where ?? 'session');
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: user !== null,
        isLoading,
        isRestoring,
        login,
        register,
        logout,
        updateUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
