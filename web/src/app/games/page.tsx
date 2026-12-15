"use client";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import clsx from "clsx";
import { ArrowLeft, RefreshCw } from "lucide-react";
import { Btn, Cover, ErrorScreen } from "@/components/ui";
import { withUser, type FeedItem } from "@/lib/api";
import { useApi } from "@/lib/useApi";
import { useStored } from "@/lib/stored";
import { useUser } from "@/lib/user";

// Ответы игр пока хранятся только в браузере. Когда подключим рекомендатель, отправим их в профиль.
type Answer = "read" | "top" | "unread" | "nope";
type Dir = "right" | "up" | "left" | "down";
const DIRS: Record<Dir, { answer: Answer; stamp: string; label: string; color: string; arrow: string }> = {
  right: { answer: "read", stamp: "ЧИТАЛ", label: "читал", color: "#5BD68A", arrow: "→" },
  up: { answer: "top", stamp: "ТОП", label: "супер топ", color: "#F2C94C", arrow: "↑" },
  left: { answer: "unread", stamp: "НЕ ЧИТАЛ", label: "не читал", color: "#8FB2FF", arrow: "←" },
  down: { answer: "nope", stamp: "НЕ МОЁ", label: "не моё", color: "#FF6B6B", arrow: "↓" },
};
const GOAL = 20;
const THRESHOLD = 100;
const KEYS: Record<string, Dir> = { ArrowRight: "right", ArrowUp: "up", ArrowLeft: "left", ArrowDown: "down" };

export default function GamesPage() {
  const [mode, setMode] = useState(0);
  return (
    <>
      <header className="flex flex-col gap-3 px-4 pt-4">
        <h1 className="text-2xl font-bold tracking-tight">Игры</h1>
        <div role="tablist" className="grid grid-cols-2 gap-1 rounded-[14px] bg-s1 p-1 md:max-w-md">
          {["Свайпы", "Колода на вечер"].map((name, i) => (
            <button
              key={name}
              role="tab"
              aria-selected={mode === i}
              onClick={() => setMode(i)}
              className={clsx("press h-10 rounded-[10px] text-sm font-semibold", mode === i ? "bg-s2 text-tx" : "text-mu")}
            >
              {name}
            </button>
          ))}
        </div>
      </header>
      {mode === 0 ? <Swipes /> : <Deck />}
    </>
  );
}

function useAnswers() {
  return useStored<Record<string, Answer>>("simmanga.swipes", {});
}

function Swipes() {
  const user = useUser();
  const { data, error, loading, retry } = useApi<{ items: FeedItem[] }>(user === undefined ? null : withUser("/feed?kind=swipe", user));
  const [answers, setAnswers, ready] = useAnswers();
  const [hist, setHist] = useState<{ slug: string; title: string; dir: Dir }[]>([]);
  const [drag, setDrag] = useState<{ dx: number; dy: number } | null>(null);
  const [fly, setFly] = useState<Dir | null>(null);
  const start = useRef<{ x: number; y: number } | null>(null);

  const queue = useMemo(() => (data?.items ?? []).filter((t) => !answers[t.slug]), [data, answers]);
  const card = queue[0];
  const next = queue[1];

  const go = useCallback(
    (dir: Dir) => {
      if (!card || fly) return;
      setFly(dir);
      setDrag(null);
      setTimeout(() => {
        setAnswers({ ...answers, [card.slug]: DIRS[dir].answer });
        setHist((h) => [...h, { slug: card.slug, title: card.title, dir }]);
        setFly(null);
      }, 220);
    },
    [card, fly, answers, setAnswers],
  );

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const dir = KEYS[e.key];
      if (dir && !(e.target instanceof HTMLInputElement)) {
        e.preventDefault();
        go(dir);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [go]);

  if (error) return <ErrorScreen onRetry={retry} />;

  const dx = drag?.dx ?? 0, dy = drag?.dy ?? 0;
  const dist = Math.max(Math.abs(dx), Math.abs(dy));
  const dragDir: Dir = Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? "right" : "left") : dy > 0 ? "down" : "up";
  const shown = fly ?? (dist > 8 ? dragDir : null);
  const prog = fly ? 1 : Math.min(1, dist / (THRESHOLD + 10));
  const tx = fly ? { left: -480, right: 480, up: 0, down: 0 }[fly] : dx;
  const ty = fly ? { up: -640, down: 640, left: 0, right: 0 }[fly] : dy;
  const d = DIRS[shown ?? dragDir];
  const last = hist[hist.length - 1];
  const finished = hist.length >= GOAL;

  const undo = () => {
    if (!last) return;
    const rest = { ...answers };
    delete rest[last.slug];
    setAnswers(rest);
    setHist(hist.slice(0, -1));
  };

  return (
    <div className="flex flex-col items-center gap-4 px-4 pt-4">
      <div className="flex w-full max-w-md flex-col gap-1">
        <div className="flex items-baseline justify-between">
          <h2 className="text-base font-semibold">Знаешь этот тайтл?</h2>
          <span className="num text-[13px] text-mu">{Math.min(hist.length, GOAL)} из {GOAL}</span>
        </div>
        <p className="text-[13px] leading-[18px] text-mu">
          <span className="md:hidden">Тяни карточку пальцем, так мы быстрее поймём твой вкус:</span>
          <span className="hidden md:inline">Тяни карточку мышкой, жми стрелки на клавиатуре или кнопки внизу:</span>
        </p>
        <ul className="grid grid-cols-2 gap-x-4 gap-y-2 pt-1 text-[13px] leading-4">
          {(["right", "up", "left", "down"] as Dir[]).map((k) => (
            <li key={k} className="flex items-center gap-2">
              <span className="flex size-6 items-center justify-center rounded-md bg-s1 font-bold" style={{ color: DIRS[k].color }} aria-hidden>{DIRS[k].arrow}</span>
              {DIRS[k].label}
            </li>
          ))}
        </ul>
      </div>

      {finished ? (
        <div className="flex w-full max-w-md flex-col gap-3 rounded-2xl bg-s1 p-4 text-center">
          <p className="text-lg font-semibold">Готово, {GOAL} ответов</p>
          <p className="text-[15px] leading-[22px] text-mu">Сохранили в этом браузере. Учтём их в подборе, когда подключим новый рекомендатель.</p>
          <Btn onClick={() => setHist([])}>Ещё {GOAL}</Btn>
        </div>
      ) : (loading || !ready) ? (
        <span className="sk h-[368px] w-64 rounded-[20px]" aria-hidden />
      ) : !card ? (
        <p className="max-w-md py-12 text-center text-[15px] text-mu">Карточки кончились. Новые появятся, когда обновится лента.</p>
      ) : (
        <>
          <div className="relative flex h-[408px] w-80 items-end justify-center">
            <span className="absolute top-0 left-1/2 -translate-x-1/2 text-xs font-semibold" style={{ color: DIRS.up.color, opacity: shown === "up" ? 1 : 0.45 }}>↑ топ</span>
            {next && (
              <span className="absolute h-[368px] w-64 translate-y-3 scale-[0.94] overflow-hidden rounded-[20px] bg-s2 opacity-60" aria-hidden>
                <Cover key={next.slug} src={next.cover} alt="" name={next.title} fill className="rounded-none" />
              </span>
            )}
            <article
              key={card.slug}
              aria-label={`${card.title}. Стрелки: вправо — читал, вверх — супер топ, влево — не читал, вниз — не моё`}
              onPointerDown={(e) => {
                if (fly) return;
                e.currentTarget.setPointerCapture(e.pointerId);
                start.current = { x: e.clientX, y: e.clientY };
                setDrag({ dx: 0, dy: 0 });
              }}
              onPointerMove={(e) => {
                if (!start.current) return;
                setDrag({ dx: e.clientX - start.current.x, dy: e.clientY - start.current.y });
              }}
              onPointerUp={() => {
                if (!start.current) return;
                start.current = null;
                if (dist > THRESHOLD) go(dragDir);
                else setDrag(null);
              }}
              onPointerCancel={() => {
                start.current = null;
                setDrag(null);
              }}
              className="relative h-[368px] w-64 cursor-grab touch-none overflow-hidden rounded-[20px] bg-s2 shadow-[0_12px_32px_rgba(0,0,0,0.5)] select-none active:cursor-grabbing"
              style={{
                transform: `translate(${tx}px, ${ty}px) rotate(${tx / 14}deg)`,
                transition: drag ? "none" : "transform 220ms cubic-bezier(0.23, 1, 0.32, 1)",
              }}
            >
              <Cover src={card.cover} alt="" name={card.title} fill className="pointer-events-none rounded-none" />
              <span className="pointer-events-none absolute inset-0" style={{ background: d.color, opacity: shown ? prog * 0.35 : 0 }} />
              <span
                className="pointer-events-none absolute top-4 left-1/2 flex h-8 -translate-x-1/2 items-center rounded-lg border-2 bg-bg/70 px-3 text-sm font-bold"
                style={{ color: d.color, borderColor: d.color, opacity: shown ? prog : 0 }}
              >
                {d.stamp}
              </span>
              <span className="pointer-events-none absolute inset-x-0 bottom-0 flex flex-col gap-1 bg-gradient-to-b from-transparent to-bg/95 to-60% px-4 pt-12 pb-4">
                <span className="text-[22px] leading-7 font-bold">{card.title}</span>
                <span className="text-[13px] leading-4 text-mu">{[card.type, card.year, card.tags.slice(0, 2).join(", ").toLowerCase()].filter(Boolean).join(" · ")}</span>
              </span>
            </article>
          </div>
          <div className="-mt-2 flex w-full max-w-80 justify-between text-xs font-semibold">
            {(["left", "down", "right"] as Dir[]).map((k) => (
              <span key={k} style={{ color: DIRS[k].color, opacity: shown === k ? 1 : 0.45 }}>
                {k === "right" ? `${DIRS[k].label} →` : `${DIRS[k].arrow} ${DIRS[k].label}`}
              </span>
            ))}
          </div>
          <div className="hidden gap-3 md:flex">
            {(["left", "down", "up", "right"] as Dir[]).map((k) => (
              <button
                key={k}
                onClick={() => go(k)}
                aria-label={DIRS[k].label}
                title={`${DIRS[k].label} (клавиша ${DIRS[k].arrow})`}
                className="press flex size-14 items-center justify-center rounded-full border"
                style={{ color: DIRS[k].color, borderColor: DIRS[k].color }}
              >
                <ArrowLeft size={22} strokeWidth={2.5} aria-hidden style={{ transform: `rotate(${{ left: 0, up: 90, right: 180, down: 270 }[k]}deg)` }} />
              </button>
            ))}
          </div>
        </>
      )}
      {last && !finished && (
        <button onClick={undo} className="press h-9 rounded-full border border-bd px-3 text-[13px]">
          Отменить: «{last.title}» → {DIRS[last.dir].label}
        </button>
      )}
    </div>
  );
}

type DeckState = { day: string; idx: number[]; open: boolean[]; next: number; tossed: number; redeals: number };
const HAND = 5;
const today = () => new Date().toLocaleDateString("sv");
const freshDeck = (): DeckState => ({ day: today(), idx: [0, 1, 2, 3, 4], open: Array(HAND).fill(false), next: HAND, tossed: 0, redeals: 3 });

function Deck() {
  const user = useUser();
  const { data, error, loading, retry } = useApi<{ items: FeedItem[] }>(user === undefined ? null : withUser("/feed?kind=for_you", user));
  const [answers] = useAnswers();
  const [saved, setDeck, ready] = useStored<DeckState | null>("simmanga.deck", null);
  // Колода раздаётся на день: назавтра — новые пять карт.
  const deck = saved && saved.day === today() ? saved : freshDeck();
  // Уже знакомое по свайпам («читал», «топ», «не моё») в колоду не кладём.
  const pool = useMemo(() => (data?.items ?? []).filter((t) => !answers[t.slug] || answers[t.slug] === "unread"), [data, answers]);

  if (error) return <ErrorScreen onRetry={retry} />;
  const update = (patch: Partial<DeckState>) => setDeck({ ...deck, ...patch });

  return (
    <div className="flex flex-col gap-3 px-4 pt-4">
      <div className="flex flex-col gap-1">
        <h2 className="text-lg font-semibold">Пять карт на сегодня</h2>
        <p className="text-[13px] leading-4 text-mu">Открывай по одной. Не зашло: в сброс, ляжет новая.</p>
      </div>
      <div className="grid grid-cols-3 gap-2 sm:grid-cols-5 md:max-w-3xl">
        {deck.idx.map((pi, n) => {
          const t = pool[pi % Math.max(pool.length, 1)];
          if (loading || !ready || !t) return <span key={n} className="sk block h-40 rounded-xl md:h-56" aria-hidden />;
          return (
            <div key={n} className="flex flex-col gap-2">
              {deck.open[n] ? (
                <>
                  <Link href={`/title/${t.slug}`} className="press relative block h-40 overflow-hidden rounded-xl bg-s2 md:h-56">
                    <Cover src={t.cover} alt={t.title} name={t.title} fill className="rounded-none" />
                    {t.match && <span className="num absolute top-1.5 right-1.5 rounded-md bg-bg/85 px-1.5 py-0.5 text-[11px] font-bold">{t.match.pct}%</span>}
                  </Link>
                  <span className="line-clamp-2 text-xs leading-4 font-medium">{t.title}</span>
                  <button
                    onClick={() => {
                      const open = deck.open.slice(), idx = deck.idx.slice();
                      open[n] = false;
                      idx[n] = deck.next;
                      update({ open, idx, next: deck.next + 1, tossed: deck.tossed + 1 });
                    }}
                    className="press h-8 rounded-lg border border-bd text-xs text-mu"
                  >
                    В сброс
                  </button>
                </>
              ) : (
                <button
                  onClick={() => {
                    const open = deck.open.slice();
                    open[n] = true;
                    update({ open });
                  }}
                  aria-label={`Открыть карту ${n + 1}`}
                  className="press flex h-40 flex-col items-center justify-center gap-2 rounded-xl border border-bd bg-s1 text-xl font-bold text-ac md:h-56"
                >
                  {n + 1}
                  <span className="text-xs font-medium text-mu">открыть</span>
                </button>
              )}
            </div>
          );
        })}
      </div>
      <div className="flex items-center gap-2">
        <button
          disabled={deck.redeals === 0}
          onClick={() =>
            update({ open: Array(HAND).fill(false), idx: deck.idx.map((_, i) => deck.next + i), next: deck.next + HAND, redeals: deck.redeals - 1 })
          }
          className="press flex h-11 items-center gap-2 rounded-xl border border-bd px-4 text-sm font-semibold disabled:opacity-40"
        >
          <RefreshCw size={18} aria-hidden />Пересдать
        </button>
        <span className="num text-[13px] text-mu">осталось {deck.redeals} · в сбросе {deck.tossed}</span>
      </div>
    </div>
  );
}
