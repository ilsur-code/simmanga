"""Подбор новых тайтлов по библиотеке MangaLib.

Каждый кандидат получает три оценки:
  * «теги»: насколько его жанры и теги похожи на то, что ты дочитываешь,
    и не похожи на то, что бросаешь (сравнение идёт с каталогом в целом,
    поэтому теги, которые есть почти везде, вроде «ГГ мужчина», весят мало);
  * «похожие»: сколько дочитанных тобой тайтлов ссылаются на него в блоке «Похожие»
    на MangaLib (за связи голосуют читатели), минус ссылки из брошенного;
  * «популярность»: сколько людей оценили тайтл на сайте;
  * «качество»: средняя оценка на сайте с поправкой на число голосов.
Оценки приводятся к одной шкале и складываются с весами WEIGHTS.

    python -m recs.recommend data/mangalib_346151_library.json --catalog data/catalog.json
"""

from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

# on_hold: свои папки вроде «Копим главы» и «Онгоинг», где лежат догнанные онгоинги.
POSITIVE = {"completed", "favorite", "on_hold"}
NEGATIVE = {"dropped"}
# Веса подобраны офлайн-проверкой (recs.evaluate) на одной библиотеке, это первая прикидка.
# Оценка сайта в проверке только мешала, поэтому её вес 0; популярность чуть помогает.
WEIGHTS = {"tags": 1.0, "graph": 0.35, "popularity": 0.2, "quality": 0.0}
DROP_PENALTY = 1.0  # насколько сильно теги брошенного тянут оценку вниз
GRAPH_DROP_PENALTY = 1.0  # то же для ссылок «Похожие» из брошенного
RATING_PRIOR_VOTES = 500  # голосов, после которых оценке сайта можно верить


@dataclass
class Reason:
    liked_tags: list[str] = field(default_factory=list)
    risky_tags: list[str] = field(default_factory=list)
    similar_to: list[tuple[str, str, int]] = field(default_factory=list)  # (тайтл, чем похож, голоса)
    similar_to_dropped: list[str] = field(default_factory=list)


def _features(title) -> set[str]:
    return set(title.get("genres") or []) | set(title.get("tags") or []) if isinstance(title, dict) else (
        set(title.genres) | set(title.tags)
    )


def _zscores(values: dict[str, float]) -> dict[str, float]:
    if not values:
        return {}
    mean = sum(values.values()) / len(values)
    var = sum((v - mean) ** 2 for v in values.values()) / len(values)
    std = math.sqrt(var) or 1.0
    return {k: (v - mean) / std for k, v in values.items()}


def _edge_weight(link: dict) -> float:
    return 1.0 + math.log1p(max(link["up"] - link["down"], 0))


class Recommender:
    def __init__(
        self,
        library: Iterable,
        catalog: dict,
        weights: dict[str, float] | None = None,
        drop_penalty: float = DROP_PENALTY,
        graph_drop_penalty: float = GRAPH_DROP_PENALTY,
    ):
        self.library = list(library)
        self.titles: dict[str, dict] = catalog["titles"]
        self.similar: dict[str, list[dict]] = catalog["similar"]
        self.top: list[str] = catalog["top"]
        self.weights = weights or WEIGHTS
        self.drop_penalty = drop_penalty
        self.graph_drop_penalty = graph_drop_penalty
        self.names = {t.slug_url: t.name for t in self.library}
        self.positive = [t for t in self.library if t.status in POSITIVE]
        self.negative = [t for t in self.library if t.status in NEGATIVE]
        self.seen = {t.slug_url for t in self.library}
        self._fit_tags()

    # --- теги ---------------------------------------------------------------
    def _fit_tags(self) -> None:
        pos = [_features(t) for t in self.positive if not t.details_missing]
        neg = [_features(t) for t in self.negative if not t.details_missing]
        base = [_features(t) for t in self.titles.values()]
        p, n, q = Counter(), Counter(), Counter()
        for fs in pos:
            p.update(fs)
        for fs in neg:
            n.update(fs)
        for fs in base:
            q.update(fs)

        def share(count, total):
            return math.log((count + 1) / (total + 2))

        self.tag_weight: dict[str, float] = {}
        for f in p.keys() | n.keys():
            like = share(p[f], len(pos)) - share(q[f], len(base))  # чаще ли, чем в каталоге
            drop = share(n[f], len(neg)) - share(p[f], len(pos))  # чаще ли в брошенном, чем в дочитанном
            self.tag_weight[f] = like - self.drop_penalty * max(drop, 0.0)

    def tag_score(self, title: dict) -> float:
        fs = _features(title)
        if not fs:
            return 0.0
        return sum(self.tag_weight.get(f, 0.0) for f in fs) / math.sqrt(len(fs))

    # --- связи «Похожие» ----------------------------------------------------
    def graph_scores(self) -> tuple[dict[str, float], dict[str, Reason]]:
        scores: dict[str, float] = Counter()
        reasons: dict[str, Reason] = {}
        for group, sign in ((self.positive, 1.0), (self.negative, -self.graph_drop_penalty)):
            for title in group:
                for link in self.similar.get(title.slug_url, []):
                    slug = link["slug_url"]
                    scores[slug] += sign * _edge_weight(link)
                    reason = reasons.setdefault(slug, Reason())
                    if sign > 0:
                        reason.similar_to.append((title.name, link.get("reason") or "", link["up"]))
                    else:
                        reason.similar_to_dropped.append(title.name)
        return scores, reasons

    # --- качество -----------------------------------------------------------
    def quality(self, title: dict, mean_rating: float) -> float:
        votes, rating = title.get("votes") or 0, title.get("rating") or mean_rating
        return (votes * rating + RATING_PRIOR_VOTES * mean_rating) / (votes + RATING_PRIOR_VOTES)

    # --- итог ---------------------------------------------------------------
    def candidates(self) -> list[str]:
        """Верх каталога и всё, на что ссылаются тайтлы библиотеки, кроме уже знакомого."""
        linked = [link["slug_url"] for t in self.library for link in self.similar.get(t.slug_url, [])]
        pool = dict.fromkeys(self.top + linked)
        return [s for s in pool if s in self.titles and s not in self.seen]

    def score(self, slugs: list[str] | None = None, explain: bool = True) -> list[dict]:
        slugs = slugs if slugs is not None else self.candidates()
        graph, reasons = self.graph_scores()
        ratings = [t["rating"] for t in self.titles.values() if t.get("rating")]
        mean_rating = sum(ratings) / len(ratings) if ratings else 8.0
        parts = {
            "tags": _zscores({s: self.tag_score(self.titles[s]) for s in slugs}),
            "graph": _zscores({s: graph.get(s, 0.0) for s in slugs}),
            "quality": _zscores({s: self.quality(self.titles[s], mean_rating) for s in slugs}),
            "popularity": _zscores({s: math.log1p(self.titles[s].get("votes") or 0) for s in slugs}),
        }
        result = []
        for slug in slugs:
            total = sum(self.weights.get(k, 0.0) * parts[k][slug] for k in parts)
            result.append({"slug_url": slug, "score": total, **{k: parts[k][slug] for k in parts}})
        result.sort(key=lambda r: r["score"], reverse=True)
        for r in result if explain else []:
            r["reason"] = self.explain(self.titles[r["slug_url"]], reasons.get(r["slug_url"]))
        return result

    def explain(self, title: dict, graph_reason: Reason | None) -> Reason:
        reason = graph_reason or Reason()
        reason.similar_to = sorted(reason.similar_to, key=lambda x: -x[2])
        weighted = sorted(((self.tag_weight.get(f, 0.0), f) for f in _features(title)), reverse=True)
        reason.liked_tags = [f for w, f in weighted if w > 0.3][:3]
        reason.risky_tags = [f for w, f in sorted(weighted) if w < -0.3][:2]
        return reason


def format_reason(reason: Reason) -> str:
    parts = []
    if reason.similar_to:
        seen: dict[str, str] = {}
        for name, why, _ in reason.similar_to:  # один тайтл может прийти дважды, с разными причинами
            seen.setdefault(name, why)
        links = [f"«{name}» ({why.lower().removeprefix('схож ')})" if why else f"«{name}»"
                 for name, why in list(seen.items())[:3]]
        parts.append("читатели MangaLib называют похожим на " + ", ".join(links))
    if reason.liked_tags:
        parts.append("есть то, что ты обычно дочитываешь: " + ", ".join(reason.liked_tags))
    if reason.risky_tags:
        parts.append("но есть и то, что ты часто бросаешь: " + ", ".join(reason.risky_tags))
    if reason.similar_to_dropped:
        parts.append("похоже и на брошенное тобой: " + ", ".join(f"«{n}»" for n in reason.similar_to_dropped[:2]))
    return "; ".join(parts) or "высокая оценка на сайте"


def drop_related(ranked: list[dict], library_slugs: set[str], related, n: int) -> tuple[list[dict], list[dict]]:
    """Убирает продолжения и спин-оффы того, что уже есть в библиотеке или выше в подборе.

    related(slug) -> список связанных slug. Смотрим, пока не наберём n тайтлов.
    Возвращает (подбор, убранные продолжения).
    """
    kept, dropped = [], []
    for r in ranked:
        if len(kept) >= n:
            break
        slug = r["slug_url"]
        kept_slugs = {k["slug_url"] for k in kept}
        links = set(related(slug))
        if links & (library_slugs | kept_slugs) or any(slug in related(k) for k in kept_slugs):
            dropped.append(r)
        else:
            kept.append(r)
    return kept, dropped


def main(argv: list[str] | None = None) -> int:
    from ingest.mangalib import MangaLibClient
    from recs.catalog import relations
    from recs.library import load_library

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("library", type=Path)
    parser.add_argument("--catalog", type=Path, default=Path("data/catalog.json"))
    parser.add_argument("-n", type=int, default=10)
    args = parser.parse_args(argv)
    catalog = json.loads(args.catalog.read_text(encoding="utf-8"))
    library = load_library(args.library)
    model = Recommender(library, catalog)
    client = MangaLibClient(cache_dir=args.catalog.parent / "cache" / "mangalib")
    top, sequels = drop_related(
        model.score(), {t.slug_url for t in library}, lambda slug: relations(client, slug), args.n
    )
    if sequels:
        names = ", ".join(model.titles[r["slug_url"]]["rus_name"] or r["slug_url"] for r in sequels)
        print(f"Убраны продолжения того, что уже есть в библиотеке: {names}\n")
    for i, r in enumerate(top, 1):
        t = model.titles[r["slug_url"]]
        print(f"{i}. {t['rus_name'] or t['name']} ({t['type']}, {t.get('rating')}) https://mangalib.org/ru/manga/{t['slug_url']}")
        print(f"   {format_reason(r['reason'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
