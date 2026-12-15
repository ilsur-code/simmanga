"use client";
import { useSyncExternalStore } from "react";

// Привязанный профиль хранится только в браузере: аккаунтов на старте нет.
const KEY = "simmanga.user";
const listeners = new Set<() => void>();

function subscribe(cb: () => void) {
  listeners.add(cb);
  window.addEventListener("storage", cb);
  return () => {
    listeners.delete(cb);
    window.removeEventListener("storage", cb);
  };
}

export function setUser(user: string | null) {
  if (user) localStorage.setItem(KEY, user);
  else localStorage.removeItem(KEY);
  listeners.forEach((cb) => cb());
}

/** undefined — ещё не прочитали (сервер), null — профиля нет. */
export function useUser(): string | null | undefined {
  return useSyncExternalStore(
    subscribe,
    () => localStorage.getItem(KEY),
    () => undefined,
  );
}
