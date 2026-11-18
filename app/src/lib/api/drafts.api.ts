import { apiClient } from './client';

export interface ChronologyEntry {
  date: string;
  event: string;
}

export interface DraftTemplateInfo {
  id: string;
  name: string;
  description: string;
  category: string;
  defaultCourt: string;
  keySections: string[];
  sampleFacts: string;
}

export interface DraftGenerateRequest {
  draftType: string;
  court: string;
  petitioner: string;
  respondent: string;
  caseFacts: string;
  firDetails?: string;
  statutorySections?: string[];
  sessionId?: string;
  advocateName?: string;
  advocateEnrollment?: string;
  advocateAddress?: string;
  interimReliefNeeded?: boolean;
}

export interface DraftModel {
  id: string;
  draftType: string;
  courtHeader: string;
  caseNumber: string;
  matterTitle: string;
  petitioner: string;
  respondent: string;
  synopsis: string;
  chronology: ChronologyEntry[];
  facts: string[];
  statutoryProvisions: string[];
  precedentsCited: string[];
  grounds: string[];
  interimPrayer?: string | null;
  mainPrayer: string;
  verification: string;
  advocateName: string;
  advocateEnrollment: string;
  advocateAddress: string;
}

export const draftsApi = {
  getTemplates: async (): Promise<DraftTemplateInfo[]> => {
    const res = await apiClient.get<DraftTemplateInfo[]>('/drafts/templates');
    return res.data;
  },

  generateDraft: async (payload: DraftGenerateRequest): Promise<DraftModel> => {
    const res = await apiClient.post<DraftModel>('/drafts/generate', payload, { timeout: 90000 });
    return res.data;
  },

  exportPdf: async (draft: DraftModel): Promise<Blob> => {
    const res = await apiClient.post('/drafts/pdf', { draft }, { responseType: 'blob', timeout: 30000 });
    return res.data as Blob;
  },

  downloadPdfBlob: (blob: Blob, filename: string) => {
    const url = window.URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.setAttribute('download', filename);
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
  },
};
