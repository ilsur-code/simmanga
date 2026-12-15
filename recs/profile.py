"""Профиль вкуса: какие жанры и теги ты дочитываешь, а какие бросаешь."""

from __future__ import annotations

from collections import Counter
from typing import Iterable, Protocol

# on_hold: свои папки вроде «Копим главы» и «Онгоинг», где лежат догнанные онгоинги.
POSITIVE = {"completed", "favorite", "on_hold"}
NEGATIVE = {"dropped"}
MIN_SUPPORT = 8  # тег должен встретиться хотя бы в 8 тайтлах, иначе это шум
TOP_N = 12


class TitleLike(Protocol):
    status: str
    genres: list[str]
    tags: list[str]
    details_missing: bool
    type: str | None
    rus_name: str | None
    name: str
    slug_url: str


def _features(title: TitleLike) -> set[str]:
    return set(title.genres) | set(title.tags)


def tag_scores(titles: Iterable[TitleLike], min_support: int = MIN_SUPPORT) -> list[dict]:
    """Для каждого тега: доля среди дочитанного минус доля среди брошенного.

    Плюс значит «чаще дочитываешь», минус значит «чаще бросаешь».
    """
    known = [t for t in titles if not t.details_missing]
    positive = [t for t in known if t.status in POSITIVE]
    negative = [t for t in known if t.status in NEGATIVE]
    if not positive or not negative:
        return []
    pos_counts = Counter(f for t in positive for f in _features(t))
    neg_counts = Counter(f for t in negative for f in _features(t))
    scores = []
    for feature in pos_counts.keys() | neg_counts.keys():
        p, n = pos_counts[feature], neg_counts[feature]
        if p + n < min_support:
            continue
        scores.append(
            {
                "tag": feature,
                "completed": p,
                "dropped": n,
                "score": round(p / len(positive) - n / len(negative), 3),
            }
        )
    scores.sort(key=lambda s: s["score"], reverse=True)
    return scores


def planned_risk(titles: Iterable[TitleLike], scores: list[dict]) -> list[dict]:
    """Тайтлы из «В планах», отсортированные от «скорее дочитаешь» к «скорее бросишь»."""
    weight = {s["tag"]: s["score"] for s in scores}
    result = []
    for title in titles:
        if title.status != "planned" or title.details_missing:
            continue
        features = _features(title)
        score = sum(weight.get(f, 0.0) for f in features)
        result.append(
            {
                "title": title.rus_name or title.name,
                "slug_url": title.slug_url,
                "score": round(score, 3),
            }
        )
    result.sort(key=lambda r: r["score"], reverse=True)
    return result


def build_taste_profile(titles: list[TitleLike]) -> dict:
    status_counts = Counter(t.status for t in titles)
    type_counts = Counter(t.type for t in titles if t.status in POSITIVE)
    scores = tag_scores(titles)
    return {
        "totals": dict(status_counts),
        "missing_details": sum(t.details_missing for t in titles),
        "completed_by_type": dict(type_counts.most_common()),
        "likes": [s for s in scores if s["score"] > 0][:TOP_N],
        "dislikes": [s for s in reversed(scores) if s["score"] < 0][:TOP_N],
        "planned_ranked": planned_risk(titles, scores),
        "all_tag_scores": scores,
    }


def format_profile(profile: dict) -> str:
    lines = ["Тайтлов по статусам: " + ", ".join(f"{k} {v}" for k, v in profile["totals"].items())]
    if profile["missing_details"]:
        lines.append(f"Без жанров и тегов (404, скорее всего 18+): {profile['missing_details']}")
    lines.append("\nЧаще дочитываешь:")
    lines += [f"  {s['tag']}: {s['completed']} дочитано / {s['dropped']} брошено" for s in profile["likes"]]
    lines.append("\nЧаще бросаешь:")
    lines += [f"  {s['tag']}: {s['completed']} дочитано / {s['dropped']} брошено" for s in profile["dislikes"]]
    planned = profile["planned_ranked"]
    if planned:
        lines.append("\nИз «В планах» скорее дочитаешь:")
        lines += [f"  {p['title']}" for p in planned[:5]]
        lines.append("Из «В планах» скорее бросишь:")
        lines += [f"  {p['title']}" for p in planned[-5:][::-1]]
    return "\n".join(lines)
