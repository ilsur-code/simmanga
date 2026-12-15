"use client";
import { X } from "lucide-react";
import clsx from "clsx";
import { useEffect } from "react";
import { Btn } from "./ui";

export type Sort = "match" | "rating" | "new";
export type FilterState = { sort: Sort; tags: Record<string, 1 | 2>; hideLibrary: boolean };
export const EMPTY_FILTERS: FilterState = { sort: "match", tags: {}, hideLibrary: true };

const SORTS: { id: Sort; label: string }[] = [
  { id: "match", label: "По метчу" },
  { id: "rating", label: "По оценке" },
  { id: "new", label: "Новее" },
];

/** Нижняя шторка фильтров. Тег по кругу: хочу → исключить → сброс. */
export function FiltersSheet({
  open, onClose, value, onChange, tags, count, hasMatch,
}: {
  open: boolean; onClose: () => void; value: FilterState; onChange: (v: FilterState) => void;
  tags: string[]; count: number; hasMatch: boolean;
}) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);
  if (!open) return null;

  const cycle = (t: string) => {
    const next = { ...value.tags };
    const v = next[t];
    if (!v) next[t] = 1;
    else if (v === 1) next[t] = 2;
    else delete next[t];
    onChange({ ...value, tags: next });
  };

  return (
    <div className="fixed inset-0 z-30 mx-auto flex max-w-[480px] flex-col justify-end md:max-w-none md:items-center md:justify-center md:p-6">
      <button aria-label="Закрыть фильтры" className="absolute inset-0 bg-black/60" onClick={onClose} />
      <div role="dialog" aria-modal="true" aria-label="Фильтры" className="relative flex max-h-[85dvh] flex-col rounded-t-2xl bg-bg md:w-full md:max-w-lg md:rounded-2xl md:border md:border-bd">
        <div className="flex items-center gap-3 px-4 pt-3">
          <h2 className="flex-1 text-lg font-semibold">Фильтры</h2>
          <button className="press h-11 px-2 text-sm font-medium text-mu" onClick={() => onChange({ ...EMPTY_FILTERS, sort: value.sort })}>Сбросить</button>
          <button aria-label="Закрыть" className="press -mr-2 flex size-11 items-center justify-center" onClick={onClose}><X size={22} aria-hidden /></button>
        </div>
        <div className="flex flex-col gap-6 overflow-y-auto px-4 pt-2 pb-4">
          <section className="flex flex-col gap-3">
            <h3 className="font-semibold">Сортировка</h3>
            <div className="flex gap-1 rounded-xl bg-s1 p-1" role="radiogroup" aria-label="Сортировка">
              {SORTS.filter((s) => hasMatch || s.id !== "match").map((s) => (
                <button
                  key={s.id}
                  role="radio"
                  aria-checked={value.sort === s.id}
                  onClick={() => onChange({ ...value, sort: s.id })}
                  className={clsx("press h-10 flex-1 rounded-lg text-sm font-semibold", value.sort === s.id ? "bg-s2 text-tx" : "text-mu")}
                >
                  {s.label}
                </button>
              ))}
            </div>
          </section>
          <section className="flex flex-col gap-3">
            <div className="flex flex-col gap-1">
              <h3 className="font-semibold">Жанры и теги</h3>
              <p className="text-[13px] text-mu">Нажми раз, чтобы искать с ним. Второй раз, чтобы исключить.</p>
            </div>
            <div className="flex flex-wrap gap-2">
              {tags.map((t) => {
                const v = value.tags[t];
                return (
                  <button
                    key={t}
                    onClick={() => cycle(t)}
                    aria-pressed={!!v}
                    aria-label={`${t}${v === 1 ? ", хочу" : v === 2 ? ", исключён" : ""}`}
                    className={clsx(
                      "press flex h-9 items-center gap-1 rounded-full border px-3 text-sm font-medium",
                      !v && "border-bd text-tx",
                      v === 1 && "border-ac bg-ac/15 text-tx",
                      v === 2 && "border-err text-mu line-through decoration-err",
                    )}
                  >
                    {v === 1 && <span className="font-bold text-ac" aria-hidden>✓</span>}
                    {v === 2 && <span className="font-bold text-err" aria-hidden>✕</span>}
                    {t}
                  </button>
                );
              })}
            </div>
          </section>
          <label className="flex min-h-13 items-center gap-3 border-b border-bd text-[15px]">
            <span className="flex-1">Скрыть то, что уже есть в моих списках</span>
            <input
              type="checkbox"
              className="peer sr-only"
              checked={value.hideLibrary}
              onChange={(e) => onChange({ ...value, hideLibrary: e.target.checked })}
            />
            <span aria-hidden className="relative h-[26px] w-11 shrink-0 rounded-full bg-bd transition-colors peer-checked:bg-ac peer-focus-visible:outline-2 peer-focus-visible:outline-tx after:absolute after:top-[3px] after:left-[3px] after:size-5 after:rounded-full after:bg-tx after:transition-transform peer-checked:after:translate-x-[18px]" />
          </label>
        </div>
        <div className="border-t border-bd px-4 pt-3 pb-[calc(12px+env(safe-area-inset-bottom))]">
          <Btn className="w-full" onClick={onClose} disabled={count === 0}>
            {count === 0 ? "Ничего не подходит" : `Показать ${count}`}
          </Btn>
        </div>
      </div>
    </div>
  );
}

export function applyFilters<T extends { tags: string[]; rating?: number | null; year?: string | null; in_library?: string | null; match?: { pct: number } }>(
  items: T[], f: FilterState,
): T[] {
  const want = Object.keys(f.tags).filter((t) => f.tags[t] === 1);
  const ban = Object.keys(f.tags).filter((t) => f.tags[t] === 2);
  const out = items.filter(
    (it) =>
      (!f.hideLibrary || !it.in_library) &&
      want.every((t) => it.tags.includes(t)) &&
      !ban.some((t) => it.tags.includes(t)),
  );
  const key = (it: T) =>
    f.sort === "rating" ? it.rating ?? 0 : f.sort === "new" ? Number(it.year ?? 0) : it.match?.pct ?? 0;
  return out.sort((a, b) => key(b) - key(a));
}
