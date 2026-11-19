import type { SubscriptionPlan } from '@/types';

// ── Date Formatters ────────────────────────────────────────── //

export function formatDate(isoString: string): string {
  if (!isoString || typeof isoString !== 'string' || !isoString.trim()) {
    return 'N/A';
  }
  const date = new Date(isoString);
  if (isNaN(date.getTime())) {
    // If string is e.g. "17 February, 2022" or custom non-ISO format, return as-is
    return isoString;
  }
  try {
    return new Intl.DateTimeFormat('en-IN', {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
    }).format(date);
  } catch {
    return isoString;
  }
}

export function formatRelativeDate(isoString: string): string {
  if (!isoString || typeof isoString !== 'string' || !isoString.trim()) {
    return 'N/A';
  }
  const date = new Date(isoString);
  if (isNaN(date.getTime())) {
    return isoString;
  }
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffMins = Math.floor(diffMs / 60000);
  const diffHours = Math.floor(diffMins / 60);
  const diffDays = Math.floor(diffHours / 24);

  if (diffMins < 1) return 'Just now';
  if (diffMins < 60) return `${diffMins}m ago`;
  if (diffHours < 24) return `${diffHours}h ago`;
  if (diffDays === 1) return 'Yesterday';
  if (diffDays < 7) return `${diffDays}d ago`;
  return formatDate(isoString);
}

export function formatDateGroup(isoString: string): 'Today' | 'Yesterday' | 'This Week' | 'Earlier' {
  if (!isoString || typeof isoString !== 'string' || !isoString.trim()) {
    return 'Earlier';
  }
  const date = new Date(isoString);
  if (isNaN(date.getTime())) {
    return 'Earlier';
  }
  const now = new Date();
  const diffDays = Math.floor((now.getTime() - date.getTime()) / 86400000);

  if (diffDays < 1) return 'Today';
  if (diffDays < 2) return 'Yesterday';
  if (diffDays < 7) return 'This Week';
  return 'Earlier';
}

// ── File Size Formatter ────────────────────────────────────── //

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

// ── Similarity Score ───────────────────────────────────────── //

export function formatSimilarityScore(score: number): string {
  return `${Math.round(score)}%`;
}

export function getSimilarityColor(score: number): string {
  if (score >= 80) return 'text-green-700 bg-green-50';
  if (score >= 60) return 'text-primary bg-primary/8';
  if (score >= 40) return 'text-warning bg-warning-bg';
  return 'text-on-surface-variant bg-surface-container';
}

// ── Citation Formatter ─────────────────────────────────────── //

export function formatCitation(citation: string): string {
  return citation.trim().replace(/\s+/g, ' ');
}

export function copyCitation(citation: string): Promise<void> {
  return navigator.clipboard.writeText(citation);
}

// ── Plan Labels ────────────────────────────────────────────── //

export const PLAN_LABELS: Record<SubscriptionPlan, string> = {
  free:       'Free access',
  pro:        'Pro',
  max:        'Max',
  enterprise: 'Enterprise',
};

export const PLAN_COLORS: Record<SubscriptionPlan, string> = {
  free:       'text-on-surface-variant bg-surface-container',
  pro:        'text-primary bg-primary/10',
  max:        'text-secondary bg-secondary/10',
  enterprise: 'text-tertiary bg-tertiary/10',
};

// ── Practice Area Labels ───────────────────────────────────── //

export const PRACTICE_AREA_LABELS: Record<string, string> = {
  litigation:  'Litigation',
  corporate:   'Corporate',
  criminal:    'Criminal',
  family:      'Family',
  ip:          'Intellectual Property',
  tax:         'Tax',
  real_estate: 'Real Estate',
  other:       'Other',
};

// ── String utilities ───────────────────────────────────────── //

export function truncate(str: string, maxLength: number): string {
  if (str.length <= maxLength) return str;
  return `${str.slice(0, maxLength)}...`;
}

export function capitalize(str: string): string {
  return str.charAt(0).toUpperCase() + str.slice(1);
}

const SMALL_WORDS = new Set(['of', 'and', 'the', 'for', 'in', 'on', 'at', 'by', 'to', 'an', 'a', 'or']);

/**
 * Index titles arrive in capitals ("RAHNA JALAL versus STATE OF KERALA"); show them as a lawyer
 * would write them ("Rahna Jalal v. State of Kerala"). Titles already in mixed case are left alone.
 */
export function formatCaseTitle(title: string | null | undefined): string {
  const t = (title ?? '').trim();
  const letters = t.replace(/[^A-Za-z]/g, '');
  const upper = letters.replace(/[^A-Z]/g, '').length;
  const withV = t.replace(/\s+versus\s+/i, ' v. ').replace(/\s+vs\.?\s+/i, ' v. ');
  if (!letters || upper / letters.length < 0.6) return withV;
  return withV
    .split(/\s+/)
    .map((w, i) => {
      if (w === 'v.') return w;
      const lw = w.toLowerCase();
      if (i > 0 && SMALL_WORDS.has(lw)) return lw;
      return lw.replace(/(^|[.\-/(&'])([a-z])/g, (_m, p: string, c: string) => p + c.toUpperCase());
    })
    .join(' ');
}
