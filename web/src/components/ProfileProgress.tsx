import type { Profile } from "@/lib/api";

const STAGE: Record<string, string> = {
  list: "Читаем твои закладки на MangaLib…",
  details: "Смотрим жанры и теги каждого тайтла…",
  picks: "Подбираем 10 тайтлов под тебя…",
};

export function ProfileProgress({ profile }: { profile: Extract<Profile, { done: number }> }) {
  const pct = profile.stage === "details" && profile.total ? Math.round((profile.done / profile.total) * 100) : profile.stage === "picks" ? 100 : 4;
  return (
    <div className="flex flex-col gap-3 rounded-2xl bg-s1 p-4" role="status" aria-live="polite">
      <p className="text-[15px] font-semibold">{STAGE[profile.stage]}</p>
      <div className="h-1.5 overflow-hidden rounded-full bg-s2">
        <div className="h-full rounded-full bg-ac transition-[width] duration-500" style={{ width: `${pct}%` }} />
      </div>
      <p className="num text-[13px] text-mu">
        {profile.stage === "details" ? `${profile.done} из ${profile.total} тайтлов · ` : ""}
        первый раз это занимает пару минут, потом мгновенно
      </p>
    </div>
  );
}
