"use client";
import { useState } from "react";
import Link from "next/link";
import clsx from "clsx";
import { ArrowLeft } from "lucide-react";
import type { ReactNode } from "react";

/** Обложка с MangaLib. Грузится браузером напрямую (без своего сервера-посредника);
 *  если CDN не отдал картинку, показываем плашку с первой буквой названия. */
export function Cover({
  src, alt, name, w = 0, h = 0, fill, className, style,
}: { src?: string | null; alt: string; name?: string; w?: number; h?: number; fill?: boolean; className?: string; style?: React.CSSProperties }) {
  const [failed, setFailed] = useState(false);
  const box = fill ? { width: "100%", height: "100%" } : { width: w, height: h };
  if (!src || failed)
    return (
      <span
        role={alt ? "img" : undefined}
        aria-label={alt || undefined}
        className={clsx("flex shrink-0 items-center justify-center rounded-lg bg-s2 font-semibold text-mu", className)}
        style={{ ...box, fontSize: fill ? 28 : Math.max(12, Math.round(w / 3)), ...style }}
      >
        {(alt || name || "").trim().charAt(0).toUpperCase()}
      </span>
    );
  return (
    // eslint-disable-next-line @next/next/no-img-element -- CDN MangaLib не отдаёт картинки нашему серверу, только браузеру
    <img
      src={src}
      alt={alt}
      width={fill ? undefined : w}
      height={fill ? undefined : h}
      loading="lazy"
      decoding="async"
      referrerPolicy="no-referrer"
      onError={() => setFailed(true)}
      className={clsx("shrink-0 rounded-lg bg-s2 object-cover", className)}
      style={{ ...box, ...style }}
    />
  );
}

export function MatchBadge({ pct, className }: { pct: number; className?: string }) {
  return (
    <span
      className={clsx(
        "num inline-flex h-6 shrink-0 items-center rounded-md px-2 text-[13px] font-bold",
        pct >= 90 ? "bg-ac text-act" : "bg-s2 text-tx",
        className,
      )}
      title="Насколько тайтл подходит под твой вкус"
    >
      {pct}%
    </span>
  );
}

export function Header({ back, sub, title, right }: { back?: string; sub?: string; title: string; right?: ReactNode }) {
  return (
    <header className="flex items-center gap-3 px-4 pt-3">
      {back && (
        <Link href={back} aria-label="Назад" className="press -ml-2 flex size-11 shrink-0 items-center justify-center rounded-xl">
          <ArrowLeft size={24} aria-hidden />
        </Link>
      )}
      <div className="flex min-w-0 flex-1 flex-col">
        {sub && <span className="text-xs text-mu">{sub}</span>}
        <h1 className={clsx("truncate font-semibold", sub ? "text-base" : "text-2xl")}>{title}</h1>
      </div>
      {right}
    </header>
  );
}

export function Btn({
  children,
  kind = "primary",
  className,
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & { kind?: "primary" | "secondary" | "ghost" }) {
  return (
    <button
      {...props}
      className={clsx(
        "press flex h-12 items-center justify-center gap-2 rounded-xl px-4 text-[15px] font-semibold disabled:opacity-50",
        kind === "primary" && "bg-ac text-act",
        kind === "secondary" && "bg-s2 text-tx",
        kind === "ghost" && "border border-bd text-tx",
        className,
      )}
    >
      {children}
    </button>
  );
}

/** Пустой результат и ошибка: смайлик, заголовок, текст, действия. */
export function StateScreen({ face, tone = "mu", title, text, children }: { face: string; tone?: "mu" | "err"; title: string; text: string; children?: ReactNode }) {
  return (
    <div className="col-span-full mx-auto flex max-w-md flex-1 flex-col items-center justify-center gap-4 px-8 py-16 text-center">
      <span className={clsx("text-[32px] leading-10 font-semibold whitespace-nowrap", tone === "err" ? "text-err" : "text-mu")} aria-hidden>
        {face}
      </span>
      <p className="text-xl font-semibold">{title}</p>
      <p className="text-[15px] leading-[22px] text-mu">{text}</p>
      {children && <div className="mt-2 flex w-full flex-col gap-2">{children}</div>}
    </div>
  );
}

export function ErrorScreen({ onRetry }: { onRetry: () => void }) {
  return (
    <StateScreen face="(×_×)" tone="err" title="Оборвалось на клиффхэнгере" text="Пропал интернет или MangaLib не отвечает. Продолжение следует: нажми «Повторить».">
      <Btn onClick={onRetry}>Повторить</Btn>
    </StateScreen>
  );
}

export function CardSkeleton() {
  return (
    <div className="flex gap-3 rounded-2xl bg-s1 p-3" aria-hidden>
      <span className="sk h-[124px] w-[88px] shrink-0 rounded-lg" />
      <span className="flex flex-1 flex-col gap-2">
        <span className="sk h-4 w-4/5 rounded" />
        <span className="sk h-3 w-2/5 rounded" />
        <span className="sk mt-2 h-3 w-11/12 rounded" />
        <span className="sk h-3 w-3/4 rounded" />
      </span>
    </div>
  );
}
