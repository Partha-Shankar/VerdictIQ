import React, { createContext, useCallback, useEffect, useState } from 'react';
import { authApi } from '@/lib/api/auth.api';
import { tokenStore } from '@/lib/api/client';
import { queryClient } from '@/lib/query/queryClient';
import { clearSessionState } from '@/lib/hooks/useSessionState';
import type { LoginPayload, RegisterPayload, User } from '@/types';

interface AuthContextValue {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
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
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true); // true until initial auth check done

  // ── Bootstrap: restore the session from the HTTP-only refresh cookie ── //
  // No short timeout: a free-tier backend can take ~30-50 s to wake up, and giving up early
  // would log a valid user out on every page refresh. A 401 means "no session".
  useEffect(() => {
    let cancelled = false;
    const bootstrap = async () => {
      try {
        const { accessToken } = await authApi.refresh();
        tokenStore.set(accessToken);
        const me = await authApi.me();
        if (!cancelled) setUser(me);
      } catch {
        tokenStore.clear();
        if (!cancelled) setUser(null);
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    };
    void bootstrap();
    return () => {
      cancelled = true;
    };
  }, []);

  const login = useCallback(async (payload: LoginPayload) => {
    const { accessToken, user } = await authApi.login(payload);
    tokenStore.set(accessToken);
    setUser(user);
  }, []);

  const register = useCallback(
    async (payload: Omit<RegisterPayload, 'confirmPassword' | 'terms'>) => {
      const { accessToken, user } = await authApi.register(payload);
      tokenStore.set(accessToken);
      setUser(user);
    },
    []
  );

  const logout = useCallback(async () => {
    try {
      await authApi.logout();
    } finally {
      tokenStore.clear();
      setUser(null);
      // Clear all cached query data and this tab's saved drafts/chat on logout
      queryClient.clear();
      clearSessionState('vq.');
      // replace(): the Back button must not return to a protected page after logout
      window.location.replace('/login');
    }
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: user !== null,
        isLoading,
        login,
        register,
        logout,
        updateUser: setUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
