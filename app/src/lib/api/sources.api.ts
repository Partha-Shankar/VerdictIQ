import { apiClient } from './client';

/** Official and open legal sources: India Code (every Central Act) and NyayKosh (NeGD Law as Code). */

export interface CentralAct {
  id: string;
  title: string;
  year: number | null;
  status: string; // in_force | repealed | spent
  url: string;
  sections: number;
}

export interface NyayKoshLawSummary {
  slug: string;
  title: string;
  year: number | null;
  category: string;
  status: string;
  summary: string;
  sections: number;
  lastUpdated: string;
  links: { pdf: string; xml: string; api: string; portal: string };
}

export interface NyayKoshLaw {
  slug: string;
  title: string;
  year: number | null;
  status: string;
  summary: string;
  provisions: { num: string; title: string; summary: string; obligations: string[] }[];
  penalties: { breach: string; maxAmount: number | null; unit: string; detail: string }[];
  links: { pdf: string; xml: string; api: string; portal: string };
  note: string;
}

export const sourcesApi = {
  searchActs: async (q: string): Promise<{ acts: CentralAct[]; totalActs: number; inForce: number }> =>
    (await apiClient.get('/sources/acts', { params: { q } })).data,
  officialLink: async (actId: string): Promise<{ title: string; url: string; source: string }> =>
    (await apiClient.get(`/sources/acts/official/${encodeURIComponent(actId)}`)).data,
  nyaykoshLaws: async (): Promise<NyayKoshLawSummary[]> => (await apiClient.get<{ laws: NyayKoshLawSummary[] }>('/sources/nyaykosh/laws')).data.laws,
  nyaykoshLaw: async (slug: string): Promise<NyayKoshLaw> =>
    (await apiClient.get<NyayKoshLaw>(`/sources/nyaykosh/laws/${encodeURIComponent(slug)}`)).data,
};
