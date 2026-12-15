"use client";
import Link from "next/link";
import { RefreshCw } from "lucide-react";
import clsx from "clsx";
import type { ReactNode } from "react";
import { Header } from "@/components/ui";
import { api } from "@/lib/api";
import { useProfile } from "@/lib/useProfile";
import { useUser } from "@/lib/user";

export default function ProfilesPage() {
  const user = useUser();
  const { profile } = useProfile(user ?? null);
  const done = profile?.stage === "done" ? profile : null;
  const busy = !!profile && ["list", "details", "picks"].includes(profile.stage);

  const refresh = () => {
    if (!user) return;
    api("/profile", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ url: user.split(":")[1] }) })
      .then(() => location.reload())
      .catch(() => alert("Не получилось связаться с сервером"));
  };

  return (
    <>
      <Header back="/me" title="Профили" />
      <p className="px-4 pt-2 text-sm leading-5 text-mu">Привязываем по ссылке или нику, пароль не нужен. Читаем только открытые списки и оценки.</p>
      <div className="grid gap-3 px-4 pt-4 md:grid-cols-2">
        <Account
          letter="M"
          color="#FF7A2F"
          name="MangaLib"
          linked={!!user}
          state={!user ? "Не привязан" : done ? `Привязан · обновлено ${when(done.updated)}` : busy ? "Загружаем список…" : "Привязан"}
          action={
            user ? (
              <button onClick={refresh} disabled={busy || !!done?.demo} className="press flex h-9 items-center gap-1.5 rounded-[10px] border border-bd px-3 text-[13px] font-semibold disabled:opacity-40">
                <RefreshCw size={16} aria-hidden />Обновить
              </button>
            ) : (
              <Link href="/me" className="press flex h-9 items-center rounded-[10px] bg-tx px-3 text-[13px] font-semibold text-bg">Привязать</Link>
            )
          }
        >
          {done && (
            <div className="grid grid-cols-3 gap-2">
              {[
                ["тайтлов", done.summary.total],
                ["читаю", done.summary.counts.reading ?? 0],
                ["брошено", done.summary.counts.dropped ?? 0],
              ].map(([k, v]) => (
                <span key={k} className="flex flex-col gap-0.5 rounded-[10px] bg-s2 p-2">
                  <span className="num text-base font-semibold">{v}</span>
                  <span className="text-xs text-mu">{k}</span>
                </span>
              ))}
            </div>
          )}
        </Account>
        <Account letter="S" color="#2F6FDE" name="Shikimori" state="Скоро" />
        <Account letter="A" color="#02A9FF" name="AniList" state="Скоро" />
        <Account letter="M" color="#2E51A2" name="MyAnimeList" state="Скоро" />
      </div>
      <p className="px-4 pt-4 text-xs leading-4 text-mu">
        Импорт Shikimori, AniList и MyAnimeList уже умеет наш сервер, на сайт подключим следующим шагом. Если профиль закрыт, покажем, как открыть список в настройках сайта.
        Отвязать можно в любой момент.
      </p>
    </>
  );
}

function Account({ letter, color, name, state, linked, action, children }: { letter: string; color: string; name: string; state: string; linked?: boolean; action?: ReactNode; children?: ReactNode }) {
  return (
    <section className="flex flex-col gap-3 rounded-2xl bg-s1 p-3">
      <div className="flex items-center gap-3">
        <span className="flex size-10 shrink-0 items-center justify-center rounded-[10px] font-bold text-white" style={{ background: color }} aria-hidden>{letter}</span>
        <span className="flex min-w-0 flex-1 flex-col gap-0.5">
          <span className="text-[15px] font-semibold">{name}</span>
          <span className="flex items-center gap-1.5 text-[13px] text-mu">
            <span className={clsx("size-1.5 rounded-full", linked ? "bg-ok" : "bg-mu")} aria-hidden />{state}
          </span>
        </span>
        {action}
      </div>
      {children}
    </section>
  );
}

function when(ts: number) {
  const days = Math.floor((Date.now() / 1000 - ts) / 86400);
  if (days <= 0) return "сегодня";
  if (days === 1) return "вчера";
  return new Date(ts * 1000).toLocaleDateString("ru", { day: "numeric", month: "long" });
}
