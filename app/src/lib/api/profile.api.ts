import { apiClient } from './client';
import type { User, CreditsInfo } from '@/types';
import type { UpdateProfilePayload } from '@/types';

export const profileApi = {
  get: async (): Promise<User> => {
    const { data } = await apiClient.get<User>('/profile');
    return data;
  },

  update: async (payload: UpdateProfilePayload): Promise<User> => {
    const { data } = await apiClient.put<User>('/profile', payload);
    return data;
  },

  getCredits: async (): Promise<CreditsInfo> => {
    const { data } = await apiClient.get<CreditsInfo>('/profile/credits');
    return data;
  },
};
