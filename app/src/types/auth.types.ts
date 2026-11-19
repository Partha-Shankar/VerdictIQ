// ============================================================
// AUTH TYPES
// ============================================================

export interface User {
  id: string;
  email: string;
  firstName: string;
  lastName: string;
  fullName: string;
  practiceArea: PracticeArea;
  organization: string;
  plan: SubscriptionPlan;
  avatarUrl: string | null;
  createdAt: string;
  emailVerified: boolean;
  /** The shared public demo account (profile and password are read-only). */
  isDemo?: boolean;
}

export type PracticeArea =
  | 'litigation'
  | 'corporate'
  | 'criminal'
  | 'family'
  | 'ip'
  | 'tax'
  | 'real_estate'
  | 'other';

export type SubscriptionPlan = 'free' | 'pro' | 'max' | 'enterprise';

export interface LoginPayload {
  email: string;
  password: string;
  rememberMe?: boolean;
}

export interface RegisterPayload {
  firstName: string;
  lastName: string;
  email: string;
  password: string;
  confirmPassword: string;
  organization: string;
  practiceArea: PracticeArea;
}

export interface AuthTokens {
  accessToken: string;
}

export interface AuthResponse {
  accessToken: string;
  user: User;
}
