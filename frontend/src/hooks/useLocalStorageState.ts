import { useEffect, useState } from "react";

// Like useState, but the value is remembered in this browser between visits.
export function useLocalStorageState<T>(key: string, initial: T) {
  const [value, setValue] = useState<T>(() => {
    try {
      const raw = localStorage.getItem(key);
      return raw === null ? initial : (JSON.parse(raw) as T);
    } catch {
      // Storage blocked or the saved text is corrupt: use the default.
      return initial;
    }
  });

  useEffect(() => {
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch {
      // Storage blocked or full: the preference just won't be remembered.
    }
  }, [key, value]);

  return [value, setValue] as const;
}