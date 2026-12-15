"use client";
import Link from "next/link";
import { useMemo, useState } from "react";
import clsx from "clsx";
import { Gem, Shuffle } from "lucide-react";
import { Cover, ErrorScreen } from "@/components/ui";
import { withUser, type CollectionBrief, type FeedItem } from "@/lib/api";
import { useApi } from "@/lib/useApi";
import { useProfile } from "@/lib/useProfile";
import { useUser } from "@/lib/user";
import { shuffled } from "@/lib/shuffle";
import { plural } from "@/lib/plural";

const TABS = ["Для тебя", "Жемчужины", "Коллекции"] as const;
const KINDS = ["for_you", "gems"] as const;
// Высоты плиток мозаики (как в макете): разные, чтобы колонки не шли ровной сеткой.
const RATIOS = [230, 190, 210, 250, 200, 220].map((h) => `164 / ${h}`);
const FRAME_RATIOS = [150, 180, 210].map((h) => `164 / ${h}`);
const FRAME_POS = ["50% 25%", "30% 60%", "70% 40%", "50% 75%"];

export default function FeedPage() {
  const [tab, setTab] = useState(0);
  return (
    <>
      <header className="flex flex-col gap-1 px-4 pt-4">
        <h1 className="text-2xl font-bold tracking-tight">Лента</h1>
        <div role="tablist" className="flex gap-6 border-b border-bd">
          {TABS.map((name, i) => (
            <button
              key={name}
              role="tab"
              aria-selected={tab === i}
              onClick={() => setTab(i)}
              className={clsx("press h-11 border-b-2 text-[15px] font-semibold", tab === i ? "border-ac text-tx" : "border-transparent text-mu")}
            >
              {name}
            </button>
          ))}
        </div>
      </header>
      {tab < 2 ? <Pins key={tab} kind={KINDS[tab]} /> : <Collections />}
    </>
  );
}

function Pins({ kind }: { kind: (typeof KINDS)[number] }) {
  const user = useUser();
  const [frames, setFrames] = useState(false);
  const [seed, setSeed] = useState(0);
  const { data, error, loading, retry } = useApi<{ items: FeedItem[]; personal: boolean }>(
    user === undefined ? null : withUser(`/feed?kind=${kind}`, user),
  );
  const items = useMemo(() => shuffled(data?.items ?? [], seed), [data, seed]);
  const gems = kind === "gems";

  if (error) return <ErrorScreen onRetry={retry} />;
  return (
    <>
      <div className="flex items-center gap-2 px-4 pt-3">
        <div className="flex gap-1 rounded-xl bg-s1 p-1" role="group" aria-label="Что показывать">
          {["Обложки", "Кадры"].map((name, i) => (
            <button
              key={name}
              aria-pressed={frames === !!i}
              onClick={() => setFrames(!!i)}
              className={clsx("press h-8 rounded-lg px-3 text-[13px] font-semibold", frames === !!i ? "bg-s2" : "text-mu")}
            >
              {name}
            </button>
          ))}
        </div>
        <button onClick={() => setSeed((s) => s + 1)} className="press ml-auto flex h-10 items-center gap-2 rounded-xl border border-bd px-3 text-[13px] font-semibold">
          <Shuffle size={18} aria-hidden />Перемешать
        </button>
      </div>
      <p className="px-4 pt-2 text-[13px] leading-4 text-mu">
        {frames
          ? "Пока это крупные фрагменты обложек. Настоящие кадры из глав добавим позже."
          : gems
            ? "Высокие оценки, но мало кто читал."
            : "Листай, а понравившееся открывай: там будет всё похожее."}
      </p>
      {data && !data.personal && (
        <p className="mx-4 mt-3 rounded-xl bg-s1 p-3 text-[13px] text-mu">
          Сейчас лента от известных тайтлов. <Link href="/me" className="font-semibold text-ac">Привяжи MangaLib</Link>, и она соберётся под тебя.
        </p>
      )}
      <div className="columns-2 gap-3 px-4 pt-3 sm:columns-3 md:columns-4">
        {loading &&
          Array.from({ length: 8 }, (_, i) => (
            <span key={i} className="sk mb-3 block rounded-xl" style={{ aspectRatio: RATIOS[i % RATIOS.length] }} aria-hidden />
          ))}
        {items.map((p, i) => (
          <Link key={p.slug} href={`/title/${p.slug}`} className="press mb-3 block break-inside-avoid">
            <span className="relative block">
              <span
                className="block overflow-hidden rounded-xl bg-s2"
                style={{ aspectRatio: (frames ? FRAME_RATIOS : RATIOS)[i % (frames ? 3 : 6)] }}
              >
                <Cover
                  src={p.cover}
                  alt=""
                  name={p.title}
                  fill
                  className="rounded-none"
                  style={frames ? { transform: "scale(1.8)", transformOrigin: FRAME_POS[i % 4], objectPosition: FRAME_POS[i % 4] } : undefined}
                />
              </span>
              {frames && <Badge>кадр</Badge>}
              {gems && !frames && (
                <span className="absolute top-2 left-2 flex h-6 items-center gap-1 rounded-md bg-bg/80 px-2 text-xs font-semibold text-[#7FD6FF]">
                  <Gem size={12} aria-hidden />жемчужина
                </span>
              )}
              {p.match && !frames && (
                <span className={clsx("num absolute top-2 right-2 flex h-6 items-center rounded-md px-2 text-xs font-bold", p.match.pct >= 90 ? "bg-ac text-act" : "bg-bg/80")}>
                  {p.match.pct}%
                </span>
              )}
            </span>
            <span className="block px-1 pt-2 text-sm leading-5 font-semibold">{p.title}</span>
            <span className="block px-1 text-xs leading-4 text-mu">{why(p, gems)}</span>
          </Link>
        ))}
      </div>
      {data && !items.length && <p className="px-4 py-12 text-center text-[15px] text-mu">Пока пусто. Загляни после обновления профиля.</p>}
    </>
  );
}

function why(p: FeedItem, gem: boolean) {
  if (gem) return `★ ${p.rating?.toFixed(1)} · всего ${p.votes ?? 0} оценок`;
  if (p.because[0]) return `как «${p.because[0]}»`;
  return [p.type, p.year].filter(Boolean).join(" · ");
}

function Badge({ children }: { children: string }) {
  return <span className="absolute bottom-2 left-2 flex h-6 items-center rounded-md bg-bg/80 px-2 text-xs">{children}</span>;
}

function Collections() {
  const user = useUser();
  const { profile } = useProfile(user ?? null);
  const { data, error, loading, retry } = useApi<{ items: CollectionBrief[] }>("/collections");
  const known = useMemo(() => {
    if (profile?.stage !== "done") return null;
    return new Set(Object.values(profile.lists).flat().map((t) => t.slug));
  }, [profile]);
  const items = useMemo(() => {
    const rows = (data?.items ?? []).map((c) => ({ ...c, fresh: known ? c.slugs.filter((s) => !known.has(s)).length : null }));
    return known ? rows.sort((a, b) => (b.fresh ?? 0) - (a.fresh ?? 0)) : rows;
  }, [data, known]);

  if (error) return <ErrorScreen onRetry={retry} />;
  return (
    <>
      <p className="px-4 pt-3 text-[13px] leading-4 text-mu">
        Подборки читателей MangaLib.{known ? " Сверху те, где больше всего незнакомого тебе." : ""}
      </p>
      <div className="grid gap-3 px-4 pt-3 md:grid-cols-2">
        {loading && Array.from({ length: 4 }, (_, i) => <span key={i} className="sk block h-32 rounded-2xl" aria-hidden />)}
        {items.map((c) => (
          <Link key={c.id} href={`/collection/${c.id}`} className="press flex gap-3 rounded-2xl bg-s1 p-3">
            <span className="relative h-[104px] w-24 shrink-0" aria-hidden>
              {c.covers.slice(0, 3).map((t, i) => (
                <Cover
                  key={t.slug}
                  src={t.cover}
                  alt=""
                  name={t.title}
                  w={64}
                  h={92}
                  className={clsx("absolute", i && "ring-2 ring-s1")}
                  style={{ left: i * 16, top: 8 - i * 4 }}
                />
              ))}
            </span>
            <span className="flex min-w-0 flex-1 flex-col gap-1">
              <span className="line-clamp-2 text-[15px] leading-5 font-semibold">{c.name}</span>
              <span className="num text-xs text-mu">{c.count} {plural(c.count, "тайтл", "тайтла", "тайтлов")} · ♥ {c.likes}</span>
              {c.fresh !== null && (
                <span className="num mt-auto self-start rounded-md bg-s2 px-2 py-1 text-xs font-semibold text-ok">
                  {c.fresh} {plural(c.fresh, "новый", "новых", "новых")} для тебя
                </span>
              )}
            </span>
          </Link>
        ))}
      </div>
    </>
  );
}
