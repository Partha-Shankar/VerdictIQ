import { apiClient } from './client';
import type {
  ResearchSession,
  CreateResearchPayload,
  CreateResearchResponse,
} from '@/types';
import type { PaginatedResponse } from '@/types';

export const researchApi = {
  /** Create a new research session from pasted case facts */
  createFromText: async (payload: CreateResearchPayload): Promise<CreateResearchResponse> => {
    const { data } = await apiClient.post<CreateResearchResponse>('/research', payload);
    return data;
  },

  /** Create a new research session from PDF upload */
  createFromUpload: async (file: File): Promise<CreateResearchResponse> => {
    const formData = new FormData();
    formData.append('file', file);
    const { data } = await apiClient.post<CreateResearchResponse>(
      '/research/upload',
      formData,
      { headers: { 'Content-Type': 'multipart/form-data' } }
    );
    return data;
  },

  /** Fetch a complete research session by ID */
  getSession: async (sessionId: string): Promise<ResearchSession> => {
    const { data } = await apiClient.get<ResearchSession>(`/research/${sessionId}`);
    return data;
  },

  /** List all sessions for the current user (paginated) */
  listSessions: async (page = 1, limit = 20): Promise<PaginatedResponse<ResearchSession>> => {
    const { data } = await apiClient.get<PaginatedResponse<ResearchSession>>('/research', {
      params: { page, limit },
    });
    return data;
  },

  /** Delete a research session */
  deleteSession: async (sessionId: string): Promise<void> => {
    await apiClient.delete(`/research/${sessionId}`);
  },

  /** Short-lived link to the uploaded PDF. A plain <a href> cannot send the Bearer token, so ask for the link. */
  documentLink: async (sessionId: string): Promise<{ url: string; fileName: string }> => {
    const { data } = await apiClient.get<{ url: string; fileName: string }>(`/research/${sessionId}/document`);
    return data;
  },
};
