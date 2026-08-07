import { apiClient } from './client';
import type { Bookmark } from '@/types';
import type { PaginatedResponse } from '@/types';

export interface AddBookmarkPayload {
  sessionId: string;
  judgmentId: string;
  note?: string;
  collection?: string;
}

export const bookmarksApi = {
  list: async (): Promise<Bookmark[]> => {
    const { data } = await apiClient.get<any>('/bookmarks');
    if (Array.isArray(data)) return data;
    if (data && Array.isArray(data.items)) return data.items;
    if (data && Array.isArray(data.data)) return data.data;
    return [];
  },

  listPaginated: async (page = 1, limit = 20): Promise<PaginatedResponse<Bookmark>> => {
    const { data } = await apiClient.get<PaginatedResponse<Bookmark>>('/bookmarks', {
      params: { page, limit },
    });
    return data;
  },

  add: async (payload: AddBookmarkPayload): Promise<Bookmark> => {
    const { data } = await apiClient.post<Bookmark>('/bookmarks', payload);
    return data;
  },

  remove: async (bookmarkId: string): Promise<void> => {
    await apiClient.delete(`/bookmarks/${bookmarkId}`);
  },

  update: async (bookmarkId: string, note: string): Promise<Bookmark> => {
    const { data } = await apiClient.patch<Bookmark>(`/bookmarks/${bookmarkId}`, { note });
    return data;
  },
};
