"use client";
import Link from "next/link";
import { useState } from "react";
import { ChevronRight, RefreshCw, User } from "lucide-react";
import { ProfileProgress } from "@/components/ProfileProgress";
import { Btn, Cover, Header } from "@/components/ui";
import { api, ApiError, STATUS_LABEL } from "@/lib/api";
import { setUser, useUser } from "@/lib/user";
import { useProfile } from "@/lib/useProfile";

const LIST_ORDER = ["reading", "planned", "completed", "dropped", "favorite"];

export default function MePage() {
  const user = useUser();
  const { profile, failed } = useProfile(user);
  const [url, setUrl] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const link = async (value: string) => {
    setBusy(true);
    setErr(null);
    try {
      const r = await api<{ user: string }>("/profile", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ url: value }),
      });
      setUser(r.user);
    } catch (e) {
      setErr(e instanceof ApiError && e.status === 400 ? "Нужна ссылка вида mangalib.org/ru/user/123456 или просто номер профиля." : "Не получилось связаться с сервером. Попробуй ещё раз.");
    } finally {
      setBusy(false);
    }
  };

  if (user === undefined) return <Header title="Я" />;

  if (!user)
    return (
      <>
        <Header title="Я" />
        <form
          className="flex flex-col gap-4 px-4 pt-4"
          onSubmit={(e) => {
            e.preventDefault();
            if (url.trim()) link(url.trim());
          }}
        >
          <div className="flex flex-col gap-2">
            <h2 className="text-lg font-semibold">Привяжи профиль MangaLib</h2>
            <p className="text-[15px] leading-[22px] text-mu">
              Вставь ссылку на свой профиль. Пароль не нужен: читаем только открытые закладки. По ним поймём, что ты дочитываешь, а что бросаешь.
            </p>
          </div>
          <label className="flex flex-col gap-2">
            <span className="text-[13px] text-mu">Ссылка или номер профиля</span>
            <input
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="mangalib.org/ru/user/346151"
              inputMode="url"
              autoComplete="off"
              className="h-12 rounded-xl border border-bd bg-s1 px-4 text-base outline-none placeholder:text-mu focus:border-mu"
            />
          </label>
          {err && <p className="text-sm text-err" role="alert">{err}</p>}
          <Btn type="submit" disabled={busy || !url.trim()}>{busy ? "Подключаем…" : "Привязать"}</Btn>
          <Link href="/me/profiles" className="text-[13px] text-mu">Shikimori, AniList и MyAnimeList добавим следующим шагом <span className="text-ac">›</span></Link>
        </form>
      </>
    );

  const id = user.split(":")[1];
  const done = profile?.stage === "done" ? profile : null;
  return (
    <>
      <div className="flex items-center gap-3 px-4 pt-4">
        <span className="flex size-12 items-center justify-center rounded-full bg-s2"><User size={24} aria-hidden /></span>
        <div className="flex flex-col">
          <h1 className="text-xl font-semibold">Профиль {id}</h1>
          <span className="num text-[13px] text-mu">{done ? `${done.summary.total} тайтлов в MangaLib` : "MangaLib"}</span>
        </div>
      </div>
      <div className="flex flex-col gap-6 px-4 pt-4">
        {profile && "done" in profile && <ProfileProgress profile={profile} />}
        {failed && !profile && (
          <p className="rounded-2xl bg-s1 p-4 text-[15px] text-mu" role="status">Сервер не отвечает, пробуем снова…</p>
        )}
        {profile?.stage === "error" && (
          <div className="flex flex-col gap-3 rounded-2xl bg-s1 p-4">
            <p className="text-[15px]"><span className="text-err">Не получилось.</span> <span className="text-mu">{profile.error}. Проверь, что профиль открыт.</span></p>
            <Btn kind="secondary" onClick={() => link(id)}>Попробовать снова</Btn>
          </div>
        )}
        {profile?.stage === "none" && (
          <div className="flex flex-col gap-3 rounded-2xl bg-s1 p-4">
            <p className="text-[15px] text-mu">Профиль ещё не загружен на этом сервере.</p>
            <Btn onClick={() => link(id)}>Загрузить</Btn>
          </div>
        )}
        <Link href="/me/profiles" className="press flex min-h-14 items-center gap-3 rounded-2xl bg-s1 px-4">
          <span className="flex-1">
            <span className="block text-[15px] font-semibold">Профили</span>
            <span className="block text-[13px] text-mu">MangaLib привязан · Shikimori, AniList, MAL скоро</span>
          </span>
          <ChevronRight size={20} className="text-mu" aria-hidden />
        </Link>
        {done?.demo && (
          <p className="rounded-2xl border border-ac/40 p-4 text-[13px] text-mu">
            <span className="font-semibold text-tx">Это демо.</span> Сайт показывает сохранённые данные профиля {id}: подборки, похожее и страницы тайтлов только для них. Поиск ищет внутри этого снимка.
          </p>
        )}
        {done && (
          <>
            <div className="flex flex-col gap-6 md:grid md:grid-cols-2 md:items-start">
            <TasteCard summary={done.summary} />
            <section className="flex flex-col gap-2">
              <h2 className="text-lg font-semibold">Мои списки</h2>
              {LIST_ORDER.filter((k) => done.summary.counts[k]).map((k) => (
                <details key={k} className="group rounded-xl bg-s1">
                  <summary className="press flex min-h-14 cursor-pointer list-none items-center gap-3 px-3">
                    <span className="flex">
                      {done.lists[k].slice(0, 3).map((t, i) => (
                        <Cover key={t.slug} src={t.cover} alt="" name={t.title} w={24} h={34} className={i ? "-ml-2 rounded ring-2 ring-s1" : "rounded"} />
                      ))}
                    </span>
                    <span className="flex-1 text-[15px] font-medium">{STATUS_LABEL[k]}</span>
                    <span className="num text-sm text-mu">{done.summary.counts[k]}</span>
                    <span className="text-mu transition-transform group-open:rotate-90" aria-hidden>›</span>
                  </summary>
                  <ul className="flex flex-col px-3 pb-2">
                    {done.lists[k].map((t) => (
                      <li key={t.slug}>
                        <Link href={`/similar/${t.slug}`} className="flex min-h-11 items-center gap-3 border-t border-bd text-sm">
                          <span className="min-w-0 flex-1 truncate">{t.title}</span>
                          <span className="shrink-0 text-xs text-mu">похожее ›</span>
                        </Link>
                      </li>
                    ))}
                  </ul>
                </details>
              ))}
            </section>
            </div>
          </>
        )}
        <section className="flex flex-col gap-2">
          {done && (
            <Btn kind="secondary" onClick={() => link(id)} disabled={busy}><RefreshCw size={18} aria-hidden />Обновить из MangaLib</Btn>
          )}
          <Btn kind="ghost" onClick={() => setUser(null)}>Отвязать профиль</Btn>
          <p className="text-[13px] text-mu">Отвязка убирает профиль только из этого браузера.</p>
        </section>
      </div>
    </>
  );
}

const TASTE_COLORS = ["bg-ac", "bg-[#7FA8FF]", "bg-ok", "bg-[#FF9EC4]"];

function TasteCard({ summary }: { summary: { likes: string[]; dislikes: string[]; genres?: { name: string; pct: number }[] } }) {
  const genres = summary.genres ?? [];
  const sum = genres.reduce((s, g) => s + g.pct, 0) || 1;
  return (
    <section className="flex flex-col gap-3 rounded-2xl bg-s1 p-4">
      <div className="flex items-center justify-between gap-2">
        <h2 className="font-semibold">Мой вкус</h2>
        {summary.likes[0] && <span className="truncate text-[13px] font-semibold text-ac">{summary.likes[0]}</span>}
      </div>
      {genres.length > 0 && (
        <>
          <div className="flex h-2 gap-0.5 overflow-hidden rounded-full" aria-hidden>
            {genres.map((g, i) => (
              <span key={g.name} className={TASTE_COLORS[i]} style={{ width: `${(g.pct / sum) * 100}%` }} />
            ))}
          </div>
          <ul className="grid grid-cols-2 gap-x-4 gap-y-1 text-[13px]">
            {genres.map((g, i) => (
              <li key={g.name} className="flex items-center gap-2">
                <span className={`size-2 shrink-0 rounded-sm ${TASTE_COLORS[i]}`} aria-hidden />
                <span className="min-w-0 flex-1 truncate">{g.name}</span>
                <span className="num text-mu">{g.pct}%</span>
              </li>
            ))}
          </ul>
          <p className="text-xs text-mu">Процент — в какой доле дочитанного есть жанр.</p>
        </>
      )}
      <p className="text-[13px] text-mu">Дочитываешь: <span className="text-tx">{summary.likes.join(", ").toLowerCase() || "пока мало данных"}</span></p>
      <p className="text-[13px] text-mu">Чаще бросаешь: <span className="text-tx">{summary.dislikes.join(", ").toLowerCase() || "пока мало данных"}</span></p>
    </section>
  );
}
