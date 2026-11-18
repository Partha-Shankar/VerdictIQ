import { apiClient } from './client';

/** AI calls can take tens of seconds when the free LLM tier rate-limits; don't abort at 8 s. */
const AI_TIMEOUT_MS = 90_000;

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

/** One tool call the JurisConsult agent made while answering. */
export interface AgentTraceStep {
  tool: string;
  args: Record<string, unknown>;
  summary?: string;
}

/** An authority named in the answer that matches a source the agent actually retrieved. */
export interface AgentCitation {
  title: string;
  court: string;
  date: string;
  url: string;
  kanoonId: string;
  read: boolean;
  verified: boolean;
}

export interface JurisConsultResponse {
  answer: string;
  detectedCases: string[];
  statutoryProvisions?: StatutoryProvisionItem[];
  reportedJudgments?: StatuteJudgmentItem[];
  suggestedFollowUps: string[];
  modelUsed: string;
  provider: string;
  trace?: AgentTraceStep[];
  citations?: AgentCitation[];
  unverifiedCitations?: string[];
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
  warnings?: string[];
  modelUsed?: string;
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
  /** 0–100 measured score; null = could not be measured from the stored text */
  scores: {
    factual: number | null;
    statutory: number | null;
    procedural: number | null;
    relief: number | null;
    ratio: number | null;
  };
  keyDistinction: string;
  evidence?: {
    method: string;
    sharedTerms: string[];
    sharedProvisions: string[];
    userStage: string[];
    precedentStage: string[];
  };
}

export interface SimilarityMatrixResponse {
  sessionId: string;
  sessionTitle: string;
  dimensions: SimilarityMatrixDimension[];
  matrix: SimilarityMatrixRow[];
  totalJudgments: number;
  method?: string;
  methodNote?: string;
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
    const { data } = await apiClient.post<JurisConsultResponse>('/chat', payload, { timeout: AI_TIMEOUT_MS });
    return data;
  },

  getCourtMemo: async (
    sessionId: string,
    params?: { courtType?: string; partySide?: string }
  ): Promise<CourtMemoResponse> => {
    const { data } = await apiClient.post<CourtMemoResponse>(
      `/research/${sessionId}/court-memo`,
      params || {}, { timeout: AI_TIMEOUT_MS });
    return data;
  },

  getSimilarityMatrix: async (sessionId: string): Promise<SimilarityMatrixResponse> => {
    const { data } = await apiClient.get<SimilarityMatrixResponse>(
      `/research/${sessionId}/similarity-matrix`, { timeout: AI_TIMEOUT_MS });
    return data;
  },

  chatWithSessionPrecedents: async (
    sessionId: string,
    payload: { message: string; history?: ChatMessage[] }
  ): Promise<GroundedRAGChatResponse> => {
    const { data } = await apiClient.post<GroundedRAGChatResponse>(
      `/research/${sessionId}/chat`,
      payload, { timeout: AI_TIMEOUT_MS });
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
