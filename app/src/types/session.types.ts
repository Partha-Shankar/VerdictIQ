// ============================================================
// RESEARCH SESSION TYPES
// ============================================================

export type ResearchStatus =
  | 'idle'
  | 'understanding'
  | 'extracting'
  | 'querying'
  | 'searching'
  | 'retrieving'
  | 'ranking'
  | 'summarizing'
  | 'complete'
  | 'error';

export const RESEARCH_STATUS_MESSAGES: Record<ResearchStatus, string> = {
  idle:         'Ready',
  understanding:'Understanding your case...',
  extracting:   'Extracting legal issues...',
  querying:     'Generating search query...',
  searching:    'Searching the case index and Indian Kanoon...',
  retrieving:   'Retrieving judgments...',
  ranking:      'Ranking precedents...',
  summarizing:  'Generating AI summaries...',
  complete:     'Research complete',
  error:        'An error occurred',
};

export const RESEARCH_STATUS_PROGRESS: Record<ResearchStatus, number> = {
  idle:         0,
  understanding:10,
  extracting:   25,
  querying:     40,
  searching:    55,
  retrieving:   68,
  ranking:      80,
  summarizing:  92,
  complete:     100,
  error:        0,
};

// ── AI Analysis Output ─────────────────────────────────────── //
export interface AIAnalysis {
  caseType: string;
  legalIssues: string[];
  relevantActs: string[];
  relevantSections: string[];
  keywords: string[];
  searchIntent: string;
  optimizedQuery: string;
  importantFacts: string[];
}

// ── Uploaded Document ──────────────────────────────────────── //
export interface UploadedDocument {
  id: string;
  fileName: string;
  fileSize: number;      // bytes
  mimeType: string;
  uploadedAt: string;
  storageUrl: string;    // API path that returns a short-lived link to the file
  stored?: boolean;      // false when only the extracted text was kept (no file storage configured)
  extractedText?: string;
}

// ── Judgment (Research Result) ─────────────────────────────── //
export interface Judgment {
  id: string;            // Indian Kanoon doc ID
  title: string;
  court: string;
  judges: string[];
  citation: string;
  decisionDate: string;
  similarityScore: number;   // 0–100
  aiSummary: string;
  importantParagraphs: ImportantParagraph[];
  legalIssues: string[];
  whyItMatches: string;
  indianKanoonUrl: string;
  /** "case_index" = VerdictIQ Supreme Court index, "kanoon" = live Indian Kanoon */
  source?: string;
  bookmarked: boolean;
}

export interface ImportantParagraph {
  id: string;
  paragraphNumber: number;
  text: string;
  relevanceNote: string;
}

// ── Bookmark ───────────────────────────────────────────────── //
export interface Bookmark {
  id: string;
  sessionId: string;
  judgment: Judgment;
  note: string | null;
  collection: string | null;
  createdAt: string;
}

// ── Research Session (Primary Entity) ─────────────────────── //
export interface ResearchSession {
  id: string;
  title: string;
  status: ResearchStatus;
  createdAt: string;
  updatedAt: string;
  // Input
  caseFacts: string | null;
  uploadedDocument: UploadedDocument | null;
  // AI Output
  aiAnalysis: AIAnalysis | null;
  // Results
  judgments: Judgment[];
  judgmentCount: number;
  // Meta
  errorMessage: string | null;
}

// ── SSE Progress Event ─────────────────────────────────────── //
export interface SSEProgressEvent {
  status: ResearchStatus;
  message: string;
  progress: number;
}

export interface SSECompleteEvent {
  sessionId: string;
  judgmentCount: number;
}

export interface SSEErrorEvent {
  message: string;
}

export interface CreateResearchPayload {
  caseFacts: string;
}

export interface CreateResearchResponse {
  sessionId: string;
}



