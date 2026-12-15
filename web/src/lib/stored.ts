"use client";
import { useCallback, useMemo, useSyncExternalStore } from "react";

// Значение в localStorage, общее для всех компонентов и вкладок браузера.
const listeners = new Set<() => void>();

function subscribe(cb: () => void) {
  listeners.add(cb);
  window.addEventListener("storage", cb);
  return () => {
    listeners.delete(cb);
    window.removeEventListener("storage", cb);
  };
}

export function useStored<T>(key: string, initial: T): [T, (next: T) => void, boolean] {
  const raw = useSyncExternalStore(subscribe, () => localStorage.getItem(key), () => undefined);
  const value = useMemo(() => {
    if (!raw) return initial;
    try {
      return JSON.parse(raw) as T;
    } catch {
      return initial;
    }
    // initial — константа у вызывающего, в зависимостях не нужна
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [raw]);
  const set = useCallback(
    (next: T) => {
      localStorage.setItem(key, JSON.stringify(next));
      listeners.forEach((cb) => cb());
    },
    [key],
  );
  return [value, set, raw !== undefined];
}
