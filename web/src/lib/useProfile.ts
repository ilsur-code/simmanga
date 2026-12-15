"use client";
import { useEffect, useState } from "react";
import { api, type Profile } from "./api";

/** Профиль с сервера. Пока идёт импорт, опрашивает раз в 1,5 с. */
export function useProfile(user: string | null | undefined) {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    if (!user) return;
    let alive = true;
    let timer: ReturnType<typeof setTimeout>;
    const tick = async () => {
      try {
        const p = await api<Profile>(`/profile/${encodeURIComponent(user)}`);
        if (!alive) return;
        setProfile(p);
        setFailed(false);
        if (p.stage !== "done" && p.stage !== "error" && p.stage !== "none") timer = setTimeout(tick, 1500);
      } catch {
        if (!alive) return;
        setFailed(true);
        timer = setTimeout(tick, 5000);
      }
    };
    tick();
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [user]);
  return { profile: user ? profile : null, failed };
}
