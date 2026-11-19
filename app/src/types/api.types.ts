// ============================================================
// API RESPONSE TYPES
// ============================================================

export interface ApiResponse<T> {
  data: T;
  message?: string;
  success: boolean;
}

export interface PaginatedResponse<T> {
  data: T[];
  total: number;
  page: number;
  limit: number;
  hasMore: boolean;
}

export interface ApiError {
  message: string;
  code?: string;
  statusCode: number;
  details?: Record<string, string[]>;
}

// ── Dashboard ──────────────────────────────────────────────── //
export interface DashboardData {
  recentSessions: import('./session.types').ResearchSession[];
  pinnedJudgments: import('./session.types').Judgment[];
  stats: {
    totalSessions: number;
    totalJudgmentsRetrieved: number;
    totalBookmarks: number;
    creditsUsed: number;
    creditsTotal: number;
  };
  recentActivity: ActivityItem[];
}

export interface ActivityItem {
  id: string;
  type: 'research_created' | 'judgment_bookmarked' | 'session_shared';
  description: string;
  createdAt: string;
  sessionId?: string;
}

// ── History ────────────────────────────────────────────────── //
export interface HistoryGroup {
  label: 'Today' | 'Yesterday' | 'This Week' | 'Earlier';
  sessions: import('./session.types').ResearchSession[];
}

// ── Credits ───────────────────────────────────────────────── //
export interface CreditsInfo {
  used: number;
  total: number;
  plan: import('./auth.types').SubscriptionPlan;
  /** null: the allowance does not reset automatically */
  resetsAt: string | null;
}

// ── Profile ───────────────────────────────────────────────── //
export interface UpdateProfilePayload {
  firstName?: string;
  lastName?: string;
  organization?: string;
  practiceArea?: import('./auth.types').PracticeArea;
}
