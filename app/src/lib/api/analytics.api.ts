import { apiClient } from './client';

export interface ApiCallLog {
  id: string;
  timestamp: string;
  model?: string;
  endpoint?: string;
  latencyMs: number;
  tokens?: number;
  type?: string;
  queryOrDocId?: string;
  status: 'success' | 'error';
  purpose?: string;
}

export interface ApiUsageData {
  groq: {
    totalCalls: number;
    successfulCalls: number;
    failedCalls: number;
    totalPromptTokens: number;
    totalCompletionTokens: number;
    totalTokens: number;
    estimatedCostUsd: number;
    primaryModel: string;
    fallbackModel: string;
    recentCalls: ApiCallLog[];
  };
  indianKanoon: {
    totalCalls: number;
    searchCalls: number;
    documentCalls: number;
    successfulCalls: number;
    failedCalls: number;
    rateLimitMin: number;
    recentCalls: ApiCallLog[];
  };
  summary: {
    totalApiCalls: number;
    systemStatus: string;
    lastUpdated: string;
  };
}

export const analyticsApi = {
  getUsage: async (): Promise<ApiUsageData> => {
    const { data } = await apiClient.get<ApiUsageData>('/analytics/api-usage');
    return data;
  },
  triggerTestCall: async (target: 'groq' | 'kanoon' | 'all' = 'all') => {
    const { data } = await apiClient.post('/analytics/test-call', null, {
      params: { target },
    });
    return data;
  },
};
