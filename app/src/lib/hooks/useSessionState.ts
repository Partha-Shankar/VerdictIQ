import { useEffect, useState } from 'react';

/**
 * useState that survives navigation within the browser tab (sessionStorage).
 * Used for long forms/drafts so Back/Forward or visiting another page doesn't lose work.
 * Storage failures (private mode, quota) silently fall back to in-memory state.
 */
export function useSessionState<T>(key: string, initial: T): [T, React.Dispatch<React.SetStateAction<T>>] {
  const [value, setValue] = useState<T>(() => {
    try {
      const raw = sessionStorage.getItem(key);
      return raw !== null ? (JSON.parse(raw) as T) : initial;
    } catch {
      return initial;
    }
  });

  useEffect(() => {
    try {
      if (value === null || value === undefined) sessionStorage.removeItem(key);
      else sessionStorage.setItem(key, JSON.stringify(value));
    } catch {
      /* ignore storage errors */
    }
  }, [key, value]);

  return [value, setValue];
}

/** Remove every key with the given prefix (e.g. on "Start new draft"). */
export function clearSessionState(prefix: string): void {
  try {
    Object.keys(sessionStorage).filter((k) => k.startsWith(prefix)).forEach((k) => sessionStorage.removeItem(k));
  } catch {
    /* ignore */
  }
}
