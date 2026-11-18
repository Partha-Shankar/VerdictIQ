import { apiClient } from './client';

export interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
}

export interface ChatStarterCategory {
  id: string;
  label: string;
  icon: string;
  prompts: string[];
}

export interface ChatStartersResponse {
  categories: ChatStarterCategory[];
}

export interface StatuteJudgmentItem {
  cnr?: string | null;
  title: string;
  court: string;
  date?: string | null;
  citation?: string | null;
  precedential_value?: string | null;
  ratio_decidendi: string;
  applied_to_this_section: string;
  url?: string | null;
}

export interface StatutoryProvisionItem {
  act_id: string;
  act_title: string;
  provision_type: string;
  number: string;
  heading: string;
  text: string;
  html?: string;
  url: string;
  in_force?: boolean;
  judgments?: StatuteJudgmentItem[];
  mappings?: Array<Record<string, any>>;
}

export interface JurisConsultResponse {
  answer: string;
  detectedCases: string[];
  statutoryProvisions?: StatutoryProvisionItem[];
  reportedJudgments?: StatuteJudgmentItem[];
  suggestedFollowUps: string[];
  modelUsed: string;
  provider: string;
}

export interface CourtMemoResponse {
  courtHeader: string;
  causeTitle: string;
  documentTitle: string;
  synopsis: string;
  listOfDates: Array<{ date: string; event: string }>;
  questionsOfLaw: string[];
  submissions: Array<{
    groundHeading: string;
    argument: string;
    citedPrecedent?: {
      title: string;
      citation: string;
      ratioQuote: string;
      applicationToCase: string;
    };
  }>;
  precedentsDistinguished?: Array<{
    adverseArgument: string;
    distinguishingFactor: string;
  }>;
  prayer: string;
  fullDraftMarkdown: string;
}

export interface SimilarityMatrixDimension {
  key: string;
  label: string;
  weight: number;
  icon?: string;
}

export interface SimilarityMatrixRow {
  judgmentId: string;
  title: string;
  citation: string;
  court: string;
  judgmentDate: string | null;
  compositeScore: number;
  scores: {
    factual: number;
    statutory: number;
    procedural: number;
    relief: number;
    ratio: number;
  };
  keyDistinction: string;
}

export interface SimilarityMatrixResponse {
  sessionId: string;
  sessionTitle: string;
  dimensions: SimilarityMatrixDimension[];
  matrix: SimilarityMatrixRow[];
  totalJudgments: number;
}

export interface GroundedRAGChatResponse {
  answer: string;
  citations: Array<{
    judgmentId: string;
    title: string;
    citation: string;
    court: string;
  }>;
  statutoryProvisions?: StatutoryProvisionItem[];
  suggestedFollowUps: string[];
  sessionId: string;
}

export const chatApi = {
  getStarters: async (): Promise<ChatStartersResponse> => {
    const { data } = await apiClient.get<ChatStartersResponse>('/chat/starters');
    return data;
  },

  sendJurisConsultChat: async (payload: {
    message: string;
    history?: ChatMessage[];
    sessionId?: string;
    focusPrecedent?: Record<string, any> | string;
  }): Promise<JurisConsultResponse> => {
    const { data } = await apiClient.post<JurisConsultResponse>('/chat', payload);
    return data;
  },

  getCourtMemo: async (
    sessionId: string,
    params?: { courtType?: string; partySide?: string }
  ): Promise<CourtMemoResponse> => {
    const { data } = await apiClient.post<CourtMemoResponse>(
      `/research/${sessionId}/court-memo`,
      params || {}
    );
    return data;
  },

  getSimilarityMatrix: async (sessionId: string): Promise<SimilarityMatrixResponse> => {
    const { data } = await apiClient.get<SimilarityMatrixResponse>(
      `/research/${sessionId}/similarity-matrix`
    );
    return data;
  },

  chatWithSessionPrecedents: async (
    sessionId: string,
    payload: { message: string; history?: ChatMessage[] }
  ): Promise<GroundedRAGChatResponse> => {
    const { data } = await apiClient.post<GroundedRAGChatResponse>(
      `/research/${sessionId}/chat`,
      payload
    );
    return data;
  },

  getStatuteProvision: async (
    act: string,
    provisionType: string,
    number: string
  ): Promise<StatutoryProvisionItem> => {
    const { data } = await apiClient.get<StatutoryProvisionItem>(
      `/chat/statute/${act}/${provisionType}/${number}`
    );
    return data;
  },

  searchStatutes: async (query: string): Promise<{ query: string; results: any[]; count: number }> => {
    const { data } = await apiClient.get<{ query: string; results: any[]; count: number }>(
      '/chat/statute/search',
      { params: { q: query } }
    );
    return data;
  },
};
