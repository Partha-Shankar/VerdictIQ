import { apiClient } from './client';
import type { AuthResponse, LoginPayload, RegisterPayload, User } from '@/types';

/** Auth calls may hit a sleeping free-tier backend (cold start ~30-50 s): allow time instead of failing. */
// Covers a free-tier cold start (~1 min) plus the proxy's wake-up retries.
const AUTH_TIMEOUT_MS = 90_000;

export const authApi = {
  login: async (payload: LoginPayload): Promise<AuthResponse> => {
    const { data } = await apiClient.post<AuthResponse>('/auth/login', payload, { timeout: AUTH_TIMEOUT_MS });
    return data;
  },

  register: async (payload: Omit<RegisterPayload, 'confirmPassword' | 'terms'>): Promise<AuthResponse> => {
    const { data } = await apiClient.post<AuthResponse>('/auth/register', payload, { timeout: AUTH_TIMEOUT_MS });
    return data;
  },

  logout: async (): Promise<void> => {
    await apiClient.post('/auth/logout');
  },

  refresh: async (): Promise<{ accessToken: string }> => {
    const { data } = await apiClient.post<{ accessToken: string }>('/auth/refresh', undefined, { timeout: AUTH_TIMEOUT_MS });
    return data;
  },

  changePassword: async (payload: { currentPassword: string; newPassword: string }): Promise<void> => {
    await apiClient.post('/auth/change-password', payload);
  },

  me: async (): Promise<User> => {
    const { data } = await apiClient.get<User>('/auth/me', { timeout: AUTH_TIMEOUT_MS });
    return data;
  },
};
