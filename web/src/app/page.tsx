"use client";
import Link from "next/link";
import { Link2 } from "lucide-react";
import { SearchBox } from "@/components/SearchBox";
import { PickCard } from "@/components/PickCard";
import { ProfileProgress } from "@/components/ProfileProgress";
import { Cover, Header } from "@/components/ui";
import { useUser } from "@/lib/user";
import { useProfile } from "@/lib/useProfile";

export default function Home() {
  const user = useUser();
  const { profile, failed } = useProfile(user);
  const done = profile?.stage === "done" ? profile : null;
  const recent = done ? [...(done.lists.reading ?? []), ...(done.lists.completed ?? [])].slice(0, 6) : [];

  return (
    <>
      <Header title="Похожее" />
      <div className="flex flex-col gap-6 px-4 pt-4">
        <SearchBox />

        {user === null && (
          <Link href="/me" className="press flex items-center gap-3 rounded-2xl border border-bd p-4">
            <span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-s2 text-ac"><Link2 size={20} aria-hidden /></span>
            <span className="flex flex-col">
              <span className="text-[15px] font-semibold">Привяжи MangaLib</span>
              <span className="text-[13px] text-mu">Покажем % метча и подберём 10 тайтлов под твой вкус. Без пароля.</span>
            </span>
          </Link>
        )}

        {profile && "done" in profile && <ProfileProgress profile={profile} />}
        {failed && !profile && (
          <p className="rounded-2xl bg-s1 p-4 text-[15px] text-mu" role="status">Сервер не отвечает, пробуем снова…</p>
        )}
        {profile?.stage === "error" && (
          <Link href="/me" className="rounded-2xl bg-s1 p-4 text-[15px]">
            <span className="text-err">Не получилось загрузить профиль.</span> <span className="text-mu">{profile.error}. Открой «Я», чтобы попробовать снова.</span>
          </Link>
        )}

        {recent.length > 0 && (
          <section className="flex flex-col gap-3">
            <h2 className="text-lg font-semibold">Похоже на то, что ты читал</h2>
            <div className="no-scrollbar -mx-4 flex gap-2 overflow-x-auto px-4">
              {recent.map((t) => (
                <Link key={t.slug} href={`/similar/${t.slug}`} className="press flex h-12 shrink-0 items-center gap-2 rounded-xl bg-s1 pr-3 pl-1.5">
                  <Cover src={t.cover} alt="" name={t.title} w={28} h={38} className="rounded" />
                  <span className="max-w-[160px] truncate text-sm font-medium">{t.title}</span>
                </Link>
              ))}
            </div>
          </section>
        )}

        {done && (
          <section className="flex flex-col gap-3">
            <div className="flex flex-col gap-1">
              <h2 className="text-lg font-semibold">10 для тебя</h2>
              <p className="text-[13px] text-mu">Соседи твоих любимых тайтлов по «Похожим» на MangaLib, которых ещё нет в твоих списках.</p>
            </div>
            {done.picks.length === 0 && <p className="text-sm text-mu">Пока не из чего выбрать: добавь на MangaLib пару дочитанных тайтлов.</p>}
            {done.picks.map((p) => (
              <PickCard
                key={p.slug}
                slug={p.slug}
                title={p.title}
                cover={p.cover}
                meta={[p.type, p.year, p.rating ? `★ ${p.rating.toFixed(1)}` : null].filter(Boolean).join(" · ")}
                match={p.match}
                note={p.because.length ? `Потому что ты читал «${p.because[0]}»` : undefined}
              />
            ))}
          </section>
        )}
      </div>
    </>
  );
}
