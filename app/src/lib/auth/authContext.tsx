import React, { createContext, useCallback, useEffect, useState } from 'react';
import { authApi } from '@/lib/api/auth.api';
import { tokenStore } from '@/lib/api/client';
import { queryClient } from '@/lib/query/queryClient';
import type { LoginPayload, RegisterPayload, User } from '@/types';

interface AuthContextValue {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (payload: LoginPayload) => Promise<void>;
  register: (payload: Omit<RegisterPayload, 'confirmPassword' | 'terms'>) => Promise<void>;
  logout: () => Promise<void>;
}

export const AuthContext = createContext<AuthContextValue | null>(null);

interface AuthProviderProps {
  children: React.ReactNode;
}

export function AuthProvider({ children }: AuthProviderProps) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true); // true until initial auth check done

  // ── Bootstrap: attempt silent token refresh on mount ──────── //
  useEffect(() => {
    const bootstrap = async () => {
      try {
        const timeoutPromise = new Promise((_, reject) =>
          setTimeout(() => reject(new Error('Auth check timeout')), 2500)
        );
        const authPromise = (async () => {
          const { accessToken } = await authApi.refresh();
          tokenStore.set(accessToken);
          const me = await authApi.me();
          return me;
        })();

        const me = (await Promise.race([authPromise, timeoutPromise])) as User;
        setUser(me);
      } catch {
        // No valid session or timeout — user stays unauthenticated
        tokenStore.clear();
        setUser(null);
      } finally {
        setIsLoading(false);
      }
    };
    void bootstrap();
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
      // Clear all cached query data on logout
      queryClient.clear();
      window.location.href = '/login';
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
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
