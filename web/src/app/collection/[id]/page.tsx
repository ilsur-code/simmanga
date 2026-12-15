"use client";
import Link from "next/link";
import { use, useMemo } from "react";
import { ExternalLink } from "lucide-react";
import { Cover, ErrorScreen, Header, StateScreen } from "@/components/ui";
import { STATUS_LABEL, type Collection } from "@/lib/api";
import { plural } from "@/lib/plural";
import { useApi } from "@/lib/useApi";
import { useProfile } from "@/lib/useProfile";
import { useUser } from "@/lib/user";

export default function CollectionPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const user = useUser();
  const { profile } = useProfile(user ?? null);
  const { data, error, loading, retry } = useApi<Collection>(`/collection/${encodeURIComponent(id)}`);
  const status = useMemo(() => {
    const map = new Map<string, string>();
    if (profile?.stage === "done") for (const [k, list] of Object.entries(profile.lists)) for (const t of list) map.set(t.slug, k);
    return map;
  }, [profile]);

  if (error?.status === 404)
    return (
      <>
        <Header back="/feed" title="Коллекция" />
        <StateScreen face="(・_・;)" title="Коллекция не найдена" text="Её могли удалить, или в демо её нет." />
      </>
    );
  if (error) return <><Header back="/feed" title="Коллекция" /><ErrorScreen onRetry={retry} /></>;

  const known = data ? data.items.filter((t) => status.has(t.slug)).length : 0;
  return (
    <>
      <Header back="/feed" sub="Коллекция MangaLib" title={data?.name ?? "…"} />
      {data && (
        <div className="flex flex-col gap-2 px-4 pt-3">
          <p className="num text-[13px] text-mu">
            {data.count} {plural(data.count, "тайтл", "тайтла", "тайтлов")} · ♥ {data.likes}
            {status.size > 0 && ` · у тебя уже ${known}`}
          </p>
          {data.description && <p className="line-clamp-4 text-[15px] leading-[22px] text-mu">{data.description}</p>}
          {data.spoiler && <p className="text-[13px] text-mu">Автор пометил: в описании есть спойлеры.</p>}
          <a href={data.url} target="_blank" rel="noopener noreferrer" className="press flex items-center gap-1 self-start text-[13px] font-semibold text-ac">
            Открыть на MangaLib<ExternalLink size={14} aria-hidden />
          </a>
        </div>
      )}
      <div className="grid grid-cols-3 gap-x-3 gap-y-4 px-4 pt-4 sm:grid-cols-4 md:grid-cols-6">
        {loading && Array.from({ length: 9 }, (_, i) => <span key={i} className="sk block aspect-[2/3] rounded-xl" aria-hidden />)}
        {data?.items.map((t) => {
          const mine = status.get(t.slug);
          return (
            <Link key={t.slug} href={`/title/${t.slug}`} className="press flex min-w-0 flex-col gap-1">
              <span className="relative block aspect-[2/3] overflow-hidden rounded-xl bg-s2">
                <Cover src={t.cover} alt="" name={t.title} fill className="rounded-none" />
                {mine && <span className="absolute bottom-1 left-1 rounded-md bg-bg/85 px-1.5 py-0.5 text-[11px]">{STATUS_LABEL[mine]}</span>}
              </span>
              <span className="line-clamp-2 text-[13px] leading-4 font-medium">{t.title}</span>
            </Link>
          );
        })}
      </div>
      {data && data.items.length < data.count && (
        <p className="px-4 pt-4 text-center text-[13px] text-mu">В демо показано начало коллекции. Целиком — на MangaLib.</p>
      )}
    </>
  );
}
