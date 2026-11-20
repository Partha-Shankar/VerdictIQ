import { apiClient } from './client';

/** Find cases: keywords, party names, judges, case numbers and citations across the official SC catalogue
 *  (AWS Open Data / eSCR), VerdictIQ's case index and Indian Kanoon. */

export type CaseSource = 'sc_catalogue' | 'kanoon' | 'case_index';
export type MatchedOn = 'citation' | 'case_number' | 'cnr' | 'party' | 'judge' | 'keywords';

export interface CaseLinks {
  officialPdf?: string;
  translations?: { code: string; label: string; url: string }[];
  scrPortal?: string;
  kanoon?: string;
  kanoonSearch?: string;
}

export interface CaseResult {
  id: string;
  source: CaseSource;
  title: string;
  court: string;
  decisionDate: string;
  year: number;
  neutralCitation: string;
  scrCitation: string;
  otherCitations: string;
  caseNumbers: string[];
  judges: string[];
  author: string;
  bench: number;
  disposal: string;
  snippet: string;
  matchedOn: MatchedOn;
  languages: { code: string; label: string }[];
  numCitedBy: number;
  kanoonId: string;
  catalogueKey: string;
  score: number;
  links: CaseLinks;
  alsoIn: CaseSource[];
  headnote?: string;
}

export interface CaseSearchResponse {
  query: string;
  recognised: { kind: string; display: string }[];
  keywords: string;
  court: string;
  results: CaseResult[];
  sources: Record<string, 'ok' | 'unavailable' | 'limit'>;
  notes: string[];
  page: number;
}

export interface CaseSearchParams {
  q: string;
  court?: string;
  yearFrom?: number;
  yearTo?: number;
  judge?: string;
  page?: number;
}

export interface CaseRefItem {
  kanoonId: string;
  title: string;
  kind?: 'case' | 'statute';
}

export interface CaseText {
  found?: boolean;
  reason?: string;
  kanoonId: string;
  title: string;
  court: string;
  decisionDate: string;
  citation: string;
  judges: string[];
  paragraphs: { n: number; text: string }[];
  cites: CaseRefItem[];
  citedBy: CaseRefItem[];
  numCites: number;
  numCitedBy: number;
  topics: string[];
  relatedSearches: string[];
  links: CaseLinks;
  catalogue?: CaseResult;
}

export interface CourtOption {
  id: string;
  label: string;
}

const SLOW = { timeout: 45_000 };

export const casesApi = {
  courts: async (): Promise<CourtOption[]> => (await apiClient.get<{ courts: CourtOption[] }>('/cases/courts')).data.courts,
  search: async (p: CaseSearchParams): Promise<CaseSearchResponse> =>
    (await apiClient.get<CaseSearchResponse>('/cases/search', { params: p, ...SLOW })).data,
  scCase: async (key: string): Promise<CaseResult> => (await apiClient.get<CaseResult>(`/cases/sc/${encodeURIComponent(key)}`)).data,
  scText: async (key: string): Promise<CaseText> =>
    (await apiClient.get<CaseText>(`/cases/sc/${encodeURIComponent(key)}/text`, SLOW)).data,
  kanoonCase: async (tid: string): Promise<CaseText> =>
    (await apiClient.get<CaseText>(`/cases/kanoon/${encodeURIComponent(tid)}`, SLOW)).data,
  fragments: async (tid: string, q: string): Promise<string[]> =>
    (await apiClient.get<{ fragments: string[] }>(`/cases/kanoon/${encodeURIComponent(tid)}/fragments`, { params: { q } })).data.fragments,
  addToMatter: async (body: { sessionId: string; source: 'sc' | 'kanoon'; ref: string }) =>
    (await apiClient.post<{ added: boolean; alreadyInMatter?: boolean; judgmentId: string; similarityScore?: number; title?: string }>(
      '/cases/add-to-matter',
      body,
      { timeout: 90_000 },
    )).data,
};
