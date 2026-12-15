import Link from "next/link";
import { BookOpen, Check, Minus } from "lucide-react";
import type { Match } from "@/lib/api";
import { Cover, MatchBadge } from "./ui";

/** Карточка тайтла в списке: обложка, метч, что совпало и чем отличается. */
export function PickCard({
  slug, title, cover, meta, match, note, tags, url,
}: { slug: string; title: string; cover?: string | null; meta: string; match?: Match; note?: string; tags?: string[]; url?: string }) {
  return (
    <article className="flex flex-col gap-3 rounded-2xl bg-s1 p-3">
      <div className="flex gap-3">
      <Link href={`/title/${slug}`} className="press shrink-0">
        <Cover src={cover} alt={title} w={88} h={124} />
      </Link>
      <div className="flex min-w-0 flex-1 flex-col gap-1">
        <div className="flex items-start gap-2">
          <Link href={`/title/${slug}`} className="min-w-0 flex-1 text-base leading-5 font-semibold">{title}</Link>
          {match && <MatchBadge pct={match.pct} />}
        </div>
        <span className="text-xs text-mu">{meta}</span>
        {match ? (
          <>
            {match.good.length > 0 && (
              <span className="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-[13px] leading-4">
                {match.good.slice(0, 3).map((g) => (
                  <span key={g} className="flex items-center gap-1"><Check size={14} strokeWidth={2.5} className="text-ok" aria-hidden />{g}</span>
                ))}
              </span>
            )}
            {match.bad.length > 0 && (
              <span className="flex items-start gap-1 text-[13px] leading-4 text-mu">
                <Minus size={14} strokeWidth={2.5} className="mt-px shrink-0" aria-hidden />может не зайти: {match.bad.slice(0, 2).join(", ").toLowerCase()}
              </span>
            )}
          </>
        ) : (
          tags && <span className="mt-1 line-clamp-2 text-[13px] leading-4 text-mu">{tags.slice(0, 5).join(" · ")}</span>
        )}
        {note && <span className="mt-auto pt-1 text-xs text-mu">{note}</span>}
      </div>
      </div>
      {url && (
        <div className="flex gap-2">
          <a href={url} target="_blank" rel="noopener noreferrer" className="press flex h-10 flex-1 items-center justify-center gap-2 rounded-xl bg-ac text-[15px] font-semibold text-act">
            <BookOpen size={18} aria-hidden />Читать
          </a>
          <Link href={`/similar/${slug}`} className="press flex h-10 flex-1 items-center justify-center rounded-xl bg-s2 text-[15px] font-semibold">Похожее</Link>
        </div>
      )}
    </article>
  );
}
