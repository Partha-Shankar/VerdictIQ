import { apiClient } from './client';
import type { StatutoryProvisionItem } from './chat.api';

const AI_TIMEOUT_MS = 90_000;

// ── Statutes & BNS transition ───────────────────────────────── //
export interface TransitionRequest {
  offence_date: string;
  fir_date?: string | null;
  proceeding_stage: string;
  proceeding_started_on?: string | null;
  sections: string[];
}

export interface TransitionResponse {
  substantive_law: string;
  procedural_law: string;
  evidence_law: string;
  converted_sections: { from: string; to: string[]; verified: boolean; heading: string }[];
  dual_citation_text: string;
  reasoning: {
    rule: string;
    provision: string;
    explanation: string;
    provision_text?: { act: string; number: string; heading: string; text: string }[];
  }[];
  warnings: string[];
}

export interface MapSectionResponse {
  from: { act: string; number: string; heading: string };
  to: { act: string; number: string; heading: string; note?: string }[];
  verified: boolean;
  source?: string;
}

// ── Citation verifier ───────────────────────────────────────── //
export interface VerifiedCase {
  name: string;
  citation_in_text: string;
  status: 'verified' | 'not_found' | 'unchecked';
  matched_title: string;
  court: string;
  date: string;
  reporter_citation: string;
  source: string;
  url: string;
  quotes: { quote: string; status: string; note: string }[];
  note: string;
}

export interface VerifyResponse {
  summary: {
    casesChecked: number;
    casesVerified: number;
    casesNotFound: number;
    quotesNotFound: number;
    statutesChecked: number;
    statutesNotFound: number;
  };
  cases: VerifiedCase[];
  statutes: { reference: string; status: 'valid' | 'not_found'; heading: string; note: string }[];
  reporterCitationsFound: string[];
  limitations: string[];
  fileName?: string;
}

// ── Research insights ───────────────────────────────────────── //
export interface CitationNetwork {
  nodes: { id: string; label: string; kind: 'retrieved' | 'cited'; court?: string; date?: string; citation?: string; citedBy?: number; hasCitationData?: boolean }[];
  edges: { from: string; to: string }[];
  commonAuthorities: { authority: string; citedBy: number }[];
  coverage?: { withCitationData: number; total: number };
  note: string;
}

export interface AdverseItem {
  title: string;
  court: string;
  date: string;
  citation: string;
  url: string;
  disposal: string;
  outcome: string;
  howToDistinguish: string[];
  confidence: string;
}

export interface CompareResponse {
  columns: {
    id: string;
    title: string;
    court: string;
    date: string;
    citation: string;
    source: string;
    scores: Record<string, number | null> | null;
    composite: number;
    summary: string;
    keyPassages: { paragraph_number: number; text: string; relevance_note?: string }[];
    method?: string | null;
    sharedProvisions?: string[];
  }[];
  analysis: {
    commonGround?: string;
    differences?: { aspect: string; notes: Record<string, string> }[];
    strongest?: { id: string; reason: string };
  };
  note: string;
}

export const toolsApi = {
  searchStatutes: async (q: string) =>
    (await apiClient.get<{ query: string; results: StatutoryProvisionItem[]; count: number }>('/statutes/search', { params: { q } })).data,
  getProvision: async (act: string, number: string) =>
    (await apiClient.get<StatutoryProvisionItem>(`/statutes/${encodeURIComponent(act)}/${encodeURIComponent(number)}`)).data,
  mapSection: async (act: string, number: string) =>
    (await apiClient.get<MapSectionResponse>('/statutes/map', { params: { act, number } })).data,
  transition: async (payload: TransitionRequest) =>
    (await apiClient.post<TransitionResponse>('/statutes/transition', payload)).data,

  verifyText: async (text: string) =>
    (await apiClient.post<VerifyResponse>('/verify/citations', { text }, { timeout: AI_TIMEOUT_MS })).data,
  verifyPdf: async (file: File) => {
    const form = new FormData();
    form.append('file', file);
    return (await apiClient.post<VerifyResponse>('/verify/upload', form, {
      headers: { 'Content-Type': 'multipart/form-data' }, timeout: AI_TIMEOUT_MS,
    })).data;
  },

  citationNetwork: async (sessionId: string) =>
    (await apiClient.get<CitationNetwork>(`/research/${sessionId}/citation-network`, { timeout: AI_TIMEOUT_MS })).data,
  adversePrecedents: async (sessionId: string) =>
    (await apiClient.get<{ items: AdverseItem[]; note: string }>(`/research/${sessionId}/adverse-precedents`, { timeout: AI_TIMEOUT_MS })).data,
  compare: async (sessionId: string, judgmentIds: string[]) =>
    (await apiClient.post<CompareResponse>(`/research/${sessionId}/compare`, { judgmentIds }, { timeout: AI_TIMEOUT_MS })).data,
};
