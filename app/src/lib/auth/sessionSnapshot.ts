import type { User } from '@/types';

/**
 * Cached session: the signed-in user's own profile (never a token), kept so the app can paint the
 * signed-in shell and cached data at once on the next visit — before a sleeping free-tier API has
 * woken up. The real session (HTTP-only refresh cookie) is still checked in the background, and a
 * failed check signs the user out.
 *
 * Where it lives follows the user's choice at sign-in: "Remember me" → localStorage (survives the
 * browser closing); otherwise sessionStorage (this tab only). Signing out removes both.
 */
export const SNAPSHOT_KEY = 'vq.user';
export type SnapshotStore = 'local' | 'session';

function storage(where: SnapshotStore): Storage | undefined {
  try {
    return where === 'local' ? window.localStorage : window.sessionStorage;
  } catch {
    return undefined; // private mode / blocked storage: the app simply waits for the server
  }
}

export function readSnapshot(): { user: User; where: SnapshotStore } | null {
  for (const where of ['session', 'local'] as const) {
    try {
      const raw = storage(where)?.getItem(SNAPSHOT_KEY);
      if (!raw) continue;
      const user = JSON.parse(raw) as User;
      if (user && typeof user === 'object' && user.id && user.email) return { user, where };
    } catch {
      /* unreadable entry: ignore it */
    }
  }
  return null;
}

export function writeSnapshot(user: User, where: SnapshotStore): void {
  try {
    storage(where)?.setItem(SNAPSHOT_KEY, JSON.stringify(user));
    storage(where === 'local' ? 'session' : 'local')?.removeItem(SNAPSHOT_KEY);
  } catch {
    /* storage full or blocked: not fatal */
  }
}

export function clearSnapshot(): void {
  for (const where of ['local', 'session'] as const) {
    try {
      storage(where)?.removeItem(SNAPSHOT_KEY);
    } catch {
      /* ignore */
    }
  }
}

/** True when this device was asked to remember the user (snapshot in localStorage). */
export function isRememberedDevice(): boolean {
  try {
    return !!window.localStorage.getItem(SNAPSHOT_KEY);
  } catch {
    return false;
  }
}
