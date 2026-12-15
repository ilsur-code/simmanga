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
from datetime import datetime, timezone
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

# Сила сигнала от тайтла библиотеки. Шедевр тянет подбор вдвое сильнее обычного «прочитано»,
# а «так себе» почти не тянет. Брошенное «не зацепило с начала» это полноценный минус,
# «сначала нравилось, потом испортилось» слабый минус (завязка-то зашла), «просто забил» не считается.
SCORE_WEIGHT = {"masterpiece": 2.0, "ok": 1.0, "meh": 0.3}
DROP_WEIGHT = {"never_hooked": 1.0, "got_worse": 0.3, "lost_interest": 0.0}
RECENCY_HALF_LIFE = None  # лет; None значит без поправки на давность (см. recs.evaluate)
RECENCY_FLOOR = 0.3


def rating_weight(rating: int) -> float:
    """Твоя оценка 1–10 на сайте в силу сигнала, если своей метки нет."""
    return 1.3 if rating >= 10 else 1.15 if rating == 9 else 1.0 if rating == 8 else 0.7 if rating == 7 else 0.4


def title_weight(title, now: datetime | None = None, half_life: float | None = RECENCY_HALF_LIFE) -> float:
    if title.status in NEGATIVE:
        weight = DROP_WEIGHT.get(getattr(title, "drop_reason", None) or "", 1.0)
        rating = getattr(title, "user_rating", None)
        if rating and rating >= 8 and not getattr(title, "drop_reason", None):
            weight = DROP_WEIGHT["got_worse"]  # бросил, но оценил высоко: скорее «испортилось»
    else:
        score, rating = getattr(title, "score", None), getattr(title, "user_rating", None)
        weight = SCORE_WEIGHT[score] if score in SCORE_WEIGHT else rating_weight(rating) if rating else 1.0
    date = getattr(title, "updated_at", None) or getattr(title, "added_at", None)
    if half_life and date:
        now = now or datetime.now(timezone.utc)
        years = (now - _parse_date(date)).days / 365.25
        weight *= max(RECENCY_FLOOR, 0.5 ** (max(years, 0) / half_life))
    return weight


def _parse_date(value: str) -> datetime:
    value = value.replace("Z", "+00:00").replace(" ", "T")
    parsed = datetime.fromisoformat(value)
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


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


def form_features(card: dict | None) -> set[str]:
    """«Форма» тайтла как особые теги: тип, выходит ли ещё, эпоха.

    Бросают часто не жанр, а форму: например, онгоинги или манхву.
    """
    if not card:
        return set()
    result = set()
    if card.get("type"):
        result.add(f"Тип: {card['type']}")
    if card.get("status"):
        result.add(f"Выпуск: {card['status'].lower()}")
    year = str(card.get("year") or "")[:4]
    if year.isdigit():
        y = int(year)
        result.add("Год: до 2010" if y < 2010 else "Год: 2010–2017" if y < 2018 else "Год: 2018 и новее")
    return result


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
        half_life: float | None = RECENCY_HALF_LIFE,
        now: datetime | None = None,
        use_form: bool = True,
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
        self.use_form = use_form
        self.weight = {t.slug_url: title_weight(t, now, half_life) for t in self.library}
        self._fit_tags()

    # --- теги ---------------------------------------------------------------
    def _fit_tags(self) -> None:
        def known(group):
            """(признаки, вес) для тайтлов, у которых есть жанры и теги, здесь или в каталоге."""
            result = []
            for t in group:
                card = self.titles.get(t.slug_url)
                features = _features(t) if not t.details_missing else _features(card or {})
                if features and self.use_form:
                    features = features | form_features(card)
                if features and self.weight[t.slug_url] > 0:
                    result.append((features, self.weight[t.slug_url]))
            return result

        pos, neg = known(self.positive), known(self.negative)
        base = [self._all_features(t) for t in self.titles.values()]
        p, n, q = Counter(), Counter(), Counter()
        for fs, w in pos:
            for f in fs:
                p[f] += w
        for fs, w in neg:
            for f in fs:
                n[f] += w
        for fs in base:
            q.update(fs)
        pos_total, neg_total = sum(w for _, w in pos), sum(w for _, w in neg)

        def share(count, total):
            return math.log((count + 1) / (total + 2))

        self.tag_weight: dict[str, float] = {}
        for f in p.keys() | n.keys():
            like = share(p[f], pos_total) - share(q[f], len(base))  # чаще ли, чем в каталоге
            drop = share(n[f], neg_total) - share(p[f], pos_total)  # чаще ли в брошенном, чем в дочитанном
            self.tag_weight[f] = like - self.drop_penalty * max(drop, 0.0)

    def _all_features(self, card: dict) -> set[str]:
        return _features(card) | (form_features(card) if self.use_form else set())

    def tag_score(self, title: dict) -> float:
        fs = self._all_features(title)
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
                    scores[slug] += sign * self.weight[title.slug_url] * _edge_weight(link)
                    reason = reasons.setdefault(slug, Reason())
                    if self.weight[title.slug_url] <= 0:
                        continue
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
        weighted = sorted(((self.tag_weight.get(f, 0.0), f) for f in self._all_features(title)), reverse=True)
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
    from recs.library import apply_feedback, load_library

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("library", type=Path)
    parser.add_argument("--catalog", type=Path, default=Path("data/catalog.json"))
    parser.add_argument("-n", type=int, default=10)
    parser.add_argument("--feedback", type=Path, help="твои оценки и причины броска (json)")
    args = parser.parse_args(argv)
    catalog = json.loads(args.catalog.read_text(encoding="utf-8"))
    library = apply_feedback(load_library(args.library), args.feedback)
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
