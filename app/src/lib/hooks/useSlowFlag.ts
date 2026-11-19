import { useEffect, useState } from 'react';

/** True once `active` has stayed true for `afterMs` — used to explain slow free-tier cold starts. */
export function useSlowFlag(active: boolean, afterMs = 5000): boolean {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    if (!active) {
      setSlow(false);
      return;
    }
    const t = setTimeout(() => setSlow(true), afterMs);
    return () => clearTimeout(t);
  }, [active, afterMs]);
  return slow;
}
