"use client";
import Link from "next/link";
import { UserPlus } from "lucide-react";
import { SearchBox } from "@/components/SearchBox";
import { PickCard } from "@/components/PickCard";
import { ProfileProgress } from "@/components/ProfileProgress";
import { Cover } from "@/components/ui";
import { useUser } from "@/lib/user";
import { useProfile } from "@/lib/useProfile";

export default function Home() {
  const user = useUser();
  const { profile, failed } = useProfile(user);
  const done = profile?.stage === "done" ? profile : null;
  const recent = done ? [...(done.lists.reading ?? []), ...(done.lists.completed ?? [])].slice(0, 4) : [];

  return (
    <>
      <header className="flex h-11 items-center px-4 pt-4 md:hidden">
        <span className="text-lg font-bold tracking-tight">похожее<span className="text-ac">.</span></span>
      </header>

      <section className="flex flex-col gap-4 px-4 pt-8 md:max-w-2xl md:pt-12">
        <h1 className="text-[32px] leading-9 font-bold tracking-tight md:text-5xl md:leading-[1.05]">Что тебе<br />понравилось?</h1>
        <SearchBox />

        {user === null && <p className="text-sm text-mu">Можно без регистрации: просто введи название.</p>}

        {recent.length > 0 && (
          <div className="flex flex-col gap-2">
            <span className="text-[13px] text-mu">Недавно читал в MangaLib</span>
            <div className="flex flex-wrap gap-2">
              {recent.map((t) => (
                <Link key={t.slug} href={`/similar/${t.slug}`} className="press flex h-10 max-w-full items-center gap-2 rounded-full border border-bd bg-s1 pr-3 pl-1">
                  <Cover src={t.cover} alt="" name={t.title} w={32} h={32} className="rounded-full" />
                  <span className="truncate text-sm font-medium">{t.title}</span>
                </Link>
              ))}
            </div>
          </div>
        )}

        {done && done.picks.length > 0 && (
          <a href="#picks" className="press mt-2 flex h-12 items-center justify-center rounded-xl bg-ac font-semibold text-act md:self-start md:px-8">10 под мой вкус</a>
        )}
      </section>

      {user === null && (
        <section className="mx-4 mt-8 flex flex-col gap-4 rounded-2xl border border-bd bg-s1 p-4 md:max-w-2xl">
          <div className="flex flex-col gap-1">
            <span className="text-lg font-semibold">Подбор по твоей истории</span>
            <span className="text-sm text-mu">Привяжи MangaLib по ссылке на профиль. Пароль не нужен. Покажем % метча и подберём 10 тайтлов.</span>
          </div>
          <Link href="/me" className="press flex h-12 items-center justify-center gap-2 rounded-xl bg-ac font-semibold text-act">
            <UserPlus size={20} aria-hidden />Привязать профиль
          </Link>
        </section>
      )}

      <div className="flex flex-col gap-4 px-4 pt-6">
        {profile && "done" in profile && <ProfileProgress profile={profile} />}
        {failed && !profile && <p className="rounded-2xl bg-s1 p-4 text-[15px] text-mu" role="status">Сервер не отвечает, пробуем снова…</p>}
        {profile?.stage === "error" && (
          <Link href="/me" className="rounded-2xl bg-s1 p-4 text-[15px]">
            <span className="text-err">Не получилось загрузить профиль.</span> <span className="text-mu">{profile.error}. Открой «Я», чтобы попробовать снова.</span>
          </Link>
        )}
      </div>

      {done && (
        <section id="picks" className="flex scroll-mt-4 flex-col gap-3 px-4 pt-6 pb-4">
          <div className="flex flex-col gap-1">
            <h2 className="text-lg font-semibold">10 под твой вкус</h2>
            <p className="text-[13px] text-mu">Соседи твоих любимых тайтлов по «Похожим» на MangaLib, которых ещё нет в твоих списках.</p>
          </div>
          {done.picks.length === 0 && <p className="text-sm text-mu">Пока не из чего выбрать: добавь на MangaLib пару дочитанных тайтлов.</p>}
          <div className="flex flex-col gap-3 md:grid md:grid-cols-2 md:gap-4">
          {done.picks.map((p) => (
            <PickCard
              key={p.slug}
              slug={p.slug}
              title={p.title}
              cover={p.cover}
              url={p.url}
              meta={[p.type, p.year, p.rating ? `★ ${p.rating.toFixed(1)}` : null].filter(Boolean).join(" · ")}
              match={p.match}
              note={p.because.length ? `Потому что ты читал «${p.because[0]}»` : undefined}
            />
          ))}
          </div>
        </section>
      )}
    </>
  );
}
