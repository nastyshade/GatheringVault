'use client';

import { useEffect, useState, type SetStateAction } from 'react';

export function useViewPreference<T extends string = string>(
  scope: string,
  field: string,
  fallback: NoInfer<T>,
  persist = true,
) {
  const key = `gv-view:${scope}:${field}`;
  const [entry, setEntry] = useState<{ key: string; value: T }>();

  useEffect(() => {
    let value = fallback;
    try {
      if (persist) value = (localStorage.getItem(key) as T | null) ?? fallback;
    } catch {
      // The controls still work when local storage is unavailable.
    }
    setEntry({ key, value });
  }, [key, fallback, persist]);

  useEffect(() => {
    if (!persist || entry?.key !== key) return;
    try {
      if (entry.value === fallback) localStorage.removeItem(key);
      else localStorage.setItem(key, entry.value);
    } catch {
      // Keep the current choice in memory for this visit.
    }
  }, [entry, key, fallback, persist]);

  function setValue(next: SetStateAction<T>) {
    setEntry((old) => ({
      key,
      value: typeof next === 'function' ? next(old?.key === key ? old.value : fallback) : next,
    }));
  }

  return [entry?.key === key ? entry.value : fallback, setValue] as const;
}
