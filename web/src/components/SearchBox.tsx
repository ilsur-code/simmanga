"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Search, X } from "lucide-react";
import { api, type Card } from "@/lib/api";
import { Cover } from "./ui";

/** Поиск тайтла на MangaLib: «что тебе понравилось?» → экран похожих. */
export function SearchBox() {
  const [q, setQ] = useState("");
  const [items, setItems] = useState<Card[] | null>(null);
  const [state, setState] = useState<"idle" | "loading" | "error">("idle");
  const query = q.trim();

  useEffect(() => {
    if (query.length < 2) return;
    let alive = true;
    const timer = setTimeout(() => {
      setState("loading");
      api<{ items: Card[] }>(`/search?q=${encodeURIComponent(query)}`)
        .then((r) => alive && (setItems(r.items), setState("idle")))
        .catch(() => alive && setState("error"));
    }, 350);
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [query]);

  const show = query.length >= 2;
  return (
    <div className="flex flex-col gap-2">
      <label className="flex h-14 items-center gap-3 rounded-2xl border border-bd bg-s1 px-4 focus-within:border-mu">
        <Search size={20} className="shrink-0 text-mu" aria-hidden />
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Манга, манхва или маньхуа"
          aria-label="Найти тайтл"
          className="h-full min-w-0 flex-1 bg-transparent text-base outline-none placeholder:text-mu"
          enterKeyHint="search"
        />
        {q && (
          <button onClick={() => setQ("")} aria-label="Очистить" className="press -mr-2 flex size-10 items-center justify-center text-mu">
            <X size={18} aria-hidden />
          </button>
        )}
      </label>
      {show && (
        <div className="flex flex-col rounded-xl bg-s1 p-1" aria-live="polite">
          {state === "loading" && !items && <p className="px-3 py-4 text-sm text-mu">Ищем…</p>}
          {state === "error" && <p className="px-3 py-4 text-sm text-err">Не получилось найти: MangaLib не отвечает. Попробуй ещё раз.</p>}
          {state !== "error" && items?.length === 0 && <p className="px-3 py-4 text-sm text-mu">Ничего не нашли. Попробуй название на английском или японском.</p>}
          {state !== "error" &&
            items?.map((it) => (
              <Link key={it.slug} href={`/similar/${it.slug}`} className="press flex items-center gap-3 rounded-lg p-2 hover:bg-s2">
                <Cover src={it.cover} alt="" name={it.title} w={40} h={56} className="rounded-md" />
                <span className="flex min-w-0 flex-col">
                  <span className="truncate text-[15px] font-medium">{it.title}</span>
                  <span className="truncate text-[13px] text-mu">{[it.type, it.year, it.original].filter(Boolean).join(" · ")}</span>
                </span>
              </Link>
            ))}
        </div>
      )}
    </div>
  );
}
