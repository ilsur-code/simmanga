"use client";
import { useParams } from "next/navigation";
import { useMemo, useState } from "react";
import { ChevronRight, SlidersHorizontal } from "lucide-react";
import { applyFilters, EMPTY_FILTERS, FiltersSheet, type FilterState } from "@/components/Filters";
import { PickCard } from "@/components/PickCard";
import { Btn, CardSkeleton, ErrorScreen, Header, StateScreen } from "@/components/ui";
import { withUser, type Card, type SimilarItem } from "@/lib/api";
import { useApi } from "@/lib/useApi";
import { useUser } from "@/lib/user";

// Причины связи на MangaLib: «Схож по сюжету», «по жанрам», «по рисовке»…
const ASPECTS = [
  { id: "", label: "Всё" },
  { id: "сюжет", label: "Сюжет" },
  { id: "жанр", label: "Жанры" },
  { id: "рисов", label: "Рисовка" },
];
const SORT_LABEL = { match: "по метчу", rating: "по оценке", new: "сначала новые" };

export default function SimilarPage() {
  const { slug } = useParams<{ slug: string }>();
  const user = useUser();
  const { data, error, loading, retry } = useApi<{ base: Card; items: SimilarItem[] }>(
    user === undefined ? null : withUser(`/similar/${slug}`, user),
  );
  const [filters, setFilters] = useState<FilterState>(EMPTY_FILTERS);
  const [open, setOpen] = useState(false);
  const [aspect, setAspect] = useState("");

  const hasMatch = !!data?.items.some((i) => i.match);
  const effective = useMemo<FilterState>(
    () => (hasMatch || filters.sort !== "match" ? filters : { ...filters, sort: "rating" }),
    [hasMatch, filters],
  );
  const byAspect = useMemo(
    () => (data ? data.items.filter((i) => !aspect || (i.reason ?? "").toLowerCase().includes(aspect)) : []),
    [data, aspect],
  );
  const items = useMemo(() => applyFilters(byAspect, effective), [byAspect, effective]);
  const tags = useMemo(() => {
    const count = new Map<string, number>();
    data?.items.forEach((i) => i.tags.forEach((t) => count.set(t, (count.get(t) ?? 0) + 1)));
    return [...count.entries()].sort((a, b) => b[1] - a[1]).slice(0, 18).map(([t]) => t);
  }, [data]);
  const active = Object.keys(filters.tags).length + (filters.hideLibrary ? 0 : 1);

  return (
    <>
      <Header back="/" sub="Похоже на" title={data?.base.title ?? (loading ? "…" : "Тайтл")} />
      {error ? (
        error.status === 404 ? (
          <StateScreen face="(・_・;)" title="Такого тайтла нет" text="Возможно, ссылка устарела или тайтл скрыт на MangaLib." />
        ) : (
          <ErrorScreen onRetry={retry} />
        )
      ) : (
        <>
          <div className="no-scrollbar flex shrink-0 gap-2 overflow-x-auto px-4 pt-4" role="tablist" aria-label="Чем похоже">
            {ASPECTS.map((a) => (
              <button
                key={a.id}
                role="tab"
                aria-selected={aspect === a.id}
                onClick={() => setAspect(a.id)}
                className={`press h-9 shrink-0 rounded-full px-4 text-sm font-medium ${aspect === a.id ? "bg-tx text-bg" : "border border-bd"}`}
              >
                {a.label}
              </button>
            ))}
          </div>
          <div className="flex items-center justify-between gap-2 px-4 pt-3">
            <button className="press flex h-10 items-center gap-1 text-sm text-mu" onClick={() => setOpen(true)} disabled={!data}>
              Сортировка: <span className="font-semibold text-tx">{SORT_LABEL[effective.sort]}</span>
              <ChevronRight size={16} aria-hidden />
            </button>
            <button
              className="press flex h-10 items-center gap-2 rounded-xl border border-bd px-3 text-sm font-semibold"
              onClick={() => setOpen(true)}
              disabled={!data}
            >
              <SlidersHorizontal size={18} aria-hidden />
              Фильтры
              {active > 0 && <span className="num flex h-5 min-w-5 items-center justify-center rounded-full bg-ac px-1.5 text-xs font-bold text-act">{active}</span>}
            </button>
          </div>
          <div className="flex flex-col gap-3 px-4 pt-3 pb-4 md:grid md:grid-cols-2 md:items-start md:gap-4">
            {loading && !data && (
              <>
                <p className="col-span-full text-sm text-mu">Сравниваем похожие тайтлы с твоим вкусом… Первый раз до 15 секунд.</p>
                <CardSkeleton />
                <CardSkeleton />
                <CardSkeleton />
              </>
            )}
            {data && data.items.length === 0 && (
              <StateScreen face="(；・∀・)ゞ" title="Обыскали все миры. Даже исекай не помог" text="На MangaLib у этого тайтла пока нет «Похожих». Попробуй найти другой, который тебе понравился." />
            )}
            {data && data.items.length > 0 && items.length === 0 && byAspect.length === 0 && (
              <StateScreen face="(・・ )?" title="Таких связей нет" text="Никто ещё не отметил похожее именно по этому признаку. Посмотри вкладку «Всё».">
                <Btn kind="ghost" onClick={() => setAspect("")}>Показать всё</Btn>
              </StateScreen>
            )}
            {data && byAspect.length > 0 && items.length === 0 && (
              <StateScreen face="(；・∀・)ゞ" title="Под фильтры ничего не подошло" text="Сними пару фильтров или покажи то, что уже есть в твоих списках.">
                <Btn kind="ghost" onClick={() => setFilters({ ...EMPTY_FILTERS, sort: filters.sort })}>Сбросить фильтры</Btn>
              </StateScreen>
            )}
            {!hasMatch && data && data.items.length > 0 && user === null && (
              <p className="col-span-full rounded-xl bg-s1 p-3 text-[13px] text-mu">Привяжи MangaLib во вкладке «Я», и здесь появятся проценты метча.</p>
            )}
            {items.map((it) => (
              <PickCard
                key={it.slug}
                slug={it.slug}
                title={it.title}
                cover={it.cover}
                url={it.url}
                meta={[it.type, it.year, it.rating ? `★ ${it.rating.toFixed(1)}` : null].filter(Boolean).join(" · ")}
                match={it.match}
                tags={it.tags}
                note={it.reason ? `${it.reason} · ${it.votes_similar} голосов на MangaLib` : undefined}
              />
            ))}
          </div>
        </>
      )}
      <FiltersSheet
        open={open}
        onClose={() => setOpen(false)}
        value={effective}
        onChange={setFilters}
        tags={tags}
        count={items.length}
        hasMatch={hasMatch}
      />
    </>
  );
}
