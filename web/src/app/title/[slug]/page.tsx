"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { ArrowLeft, BookOpen, Check, ChevronRight, X } from "lucide-react";
import { Cover, ErrorScreen, MatchBadge, StateScreen } from "@/components/ui";
import { STATUS_LABEL, withUser, type TitleData } from "@/lib/api";
import { useApi } from "@/lib/useApi";
import { useUser } from "@/lib/user";

function Section({ title, id, children, right }: { title: string; id?: string; children: React.ReactNode; right?: React.ReactNode }) {
  return (
    <section id={id} className="flex min-w-0 scroll-mt-24 flex-col gap-3 px-4 pt-8 md:col-start-2">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold">{title}</h2>
        {right}
      </div>
      {children}
    </section>
  );
}

export default function TitlePage() {
  const { slug } = useParams<{ slug: string }>();
  const user = useUser();
  const { data: t, error, loading, retry } = useApi<TitleData>(user === undefined ? null : withUser(`/title/${slug}`, user));
  const [more, setMore] = useState(false);

  if (error)
    return error.status === 404 ? (
      <StateScreen face="(・_・;)" title="Такого тайтла нет" text="Возможно, он скрыт на MangaLib или доступен только после входа (18+)." />
    ) : (
      <ErrorScreen onRetry={retry} />
    );

  if (loading || !t)
    return (
      <div className="flex flex-col gap-4 p-4" aria-busy="true">
        <span className="sk h-11 w-11 rounded-xl" />
        <div className="flex gap-4">
          <span className="sk h-[168px] w-[120px] rounded-xl" />
          <span className="flex flex-1 flex-col gap-2 pt-2"><span className="sk h-5 w-4/5 rounded" /><span className="sk h-3 w-1/2 rounded" /></span>
        </div>
        <span className="sk h-24 rounded-xl" />
      </div>
    );

  const summary = t.summary ?? "";
  const long = summary.length > 280;
  return (
    <article className="pb-8 md:grid md:grid-cols-[280px_1fr] md:gap-x-10 md:pt-8">
      <div className="relative overflow-hidden md:row-span-6 md:self-start md:overflow-visible md:sticky md:top-24">
        {t.cover && (
          // eslint-disable-next-line @next/next/no-img-element -- размытый фон, оптимизация не нужна
          <img src={t.cover} alt="" aria-hidden referrerPolicy="no-referrer" className="absolute -inset-10 h-[calc(100%+80px)] w-[calc(100%+80px)] object-cover opacity-50 blur-2xl saturate-125 md:hidden" />
        )}
        <div className="absolute inset-0 bg-gradient-to-b from-bg/20 to-bg md:hidden" />
        <div className="relative flex flex-col gap-4 px-4 pt-3 pb-2 md:p-0">
          <Link href={`/similar/${t.slug}`} aria-label="К похожим" className="press flex size-11 items-center justify-center rounded-xl bg-bg/60">
            <ArrowLeft size={24} aria-hidden />
          </Link>
          <div className="flex items-end gap-4 md:flex-col md:items-start">
            <span className="md:hidden"><Cover src={t.cover} alt={t.title} w={120} h={168} className="rounded-xl shadow-2xl" /></span>
            <span className="hidden md:block"><Cover src={t.cover} alt={t.title} w={280} h={392} className="rounded-2xl shadow-2xl" /></span>
            <div className="flex min-w-0 flex-col gap-2 pb-1">
              {t.match && (
                <a href="#match" className="flex items-center gap-1 self-start">
                  <MatchBadge pct={t.match.pct} className="h-7" />
                  <span className="text-[13px] font-semibold">твоё</span>
                  <ChevronRight size={14} aria-hidden />
                </a>
              )}
              <h1 className="text-xl leading-6 font-semibold md:text-2xl md:leading-8">{t.title}</h1>
              <p className="text-[13px] text-mu">
                {[t.type, t.year, t.status, t.rating ? `★ ${t.rating.toFixed(2)}` : null].filter(Boolean).join(" · ")}
              </p>
              {t.in_library && <span className="self-start rounded-md bg-s2 px-2 py-0.5 text-xs">В твоих: {STATUS_LABEL[t.in_library] ?? t.in_library}</span>}
            </div>
          </div>
        </div>
      </div>

      <div className="flex flex-col gap-4 px-4 pt-4 md:min-w-0 md:pt-0">
        <div className="flex flex-wrap gap-2">
          {t.genres.slice(0, 5).map((g) => (
            <span key={g} className="flex h-7 items-center rounded-full bg-s2 px-3 text-[13px]">{g}</span>
          ))}
        </div>
        {summary && (
          <div className="flex flex-col gap-1">
            <p className={`text-[15px] leading-[22px] whitespace-pre-line text-tx/90 ${!more && long ? "line-clamp-5" : ""}`}>{summary}</p>
            {long && (
              <button onClick={() => setMore(!more)} className="self-start text-sm font-semibold text-ac">{more ? "Свернуть" : "Читать дальше"}</button>
            )}
          </div>
        )}
        <a href={t.url} target="_blank" rel="noopener noreferrer" className="press flex h-12 items-center justify-center gap-2 rounded-xl bg-ac font-semibold text-act md:self-start md:px-8">
          <BookOpen size={20} aria-hidden />Читать на MangaLib
        </a>
      </div>

      {t.match && (
        <Section title={`Почему ${t.match.pct}% твоё`} id="match">
          <div className="flex flex-col gap-3 rounded-2xl bg-s1 p-4">
            <div className="flex gap-2">
              <Col title="Совпало" tone="ok" items={t.match.good} empty="Общих любимых тегов мало" />
              <Col title="Может не зайти" tone="err" items={t.match.bad} empty="Ничего из того, что ты бросаешь" />
            </div>
            {t.close_to && t.close_to.length > 0 && (
              <p className="text-[13px] leading-[18px] text-mu">
                На MangaLib его советуют читателям {t.close_to.map((c) => `«${c.title}»`).join(" и ")}, а ты это дочитал.
              </p>
            )}
            <p className="text-xs text-mu">Считаем по жанрам и тегам: что ты дочитываешь и что бросаешь. Теги-спойлеры не показываем.</p>
          </div>
        </Section>
      )}

      {t.rating && (
        <Section title="Оценки">
          <a href={t.url} target="_blank" rel="noopener noreferrer" className="press flex min-h-16 items-center gap-3 rounded-xl bg-s1 px-3">
            <span className="flex size-10 shrink-0 items-center justify-center rounded-[10px] bg-ac font-bold text-act">M</span>
            <span className="flex min-w-0 flex-1 flex-col">
              <span className="text-[15px] font-semibold">MangaLib</span>
              <span className="num text-[13px] text-mu">★ {t.rating.toFixed(1)}{t.votes ? ` · ${t.votes.toLocaleString("ru-RU")} оценок` : ""}</span>
            </span>
            <ChevronRight size={16} className="text-mu" aria-hidden />
          </a>
        </Section>
      )}

      {t.similar.length > 0 && (
        <Section title="Ещё похожее" right={<Link href={`/similar/${t.slug}`} className="flex h-11 items-center text-sm font-medium text-mu">Все<ChevronRight size={16} aria-hidden /></Link>}>
          <div className="no-scrollbar -mx-4 flex gap-3 overflow-x-auto px-4">
            {t.similar.map((s) => (
              <Link key={s.slug} href={`/title/${s.slug}`} className="press flex w-24 shrink-0 flex-col gap-2">
                <Cover src={s.cover} alt="" name={s.title} w={96} h={136} />
                <span className="line-clamp-2 text-sm leading-5 font-semibold">{s.title}</span>
              </Link>
            ))}
          </div>
        </Section>
      )}

      {t.tags.length > 0 && (
        <Section title="Теги">
          <p className="text-[13px] leading-5 text-mu">{t.tags.join(" · ")}</p>
        </Section>
      )}
    </article>
  );
}

function Col({ title, tone, items, empty }: { title: string; tone: "ok" | "err"; items: string[]; empty: string }) {
  const Icon = tone === "ok" ? Check : X;
  return (
    <div className="flex min-w-0 flex-1 flex-col gap-2 rounded-xl bg-s2 p-3">
      <span className={`text-xs font-semibold ${tone === "ok" ? "text-ok" : "text-err"}`}>{title}</span>
      {items.length === 0 ? (
        <span className="text-[13px] text-mu">{empty}</span>
      ) : (
        <ul className="flex flex-col gap-2">
          {items.map((i) => (
            <li key={i} className="flex items-start gap-2 text-[13px] leading-[18px]">
              <Icon size={16} strokeWidth={2.5} className={`mt-px shrink-0 ${tone === "ok" ? "text-ok" : "text-err"}`} aria-hidden />
              {i}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
