"""Чтение выгрузки библиотеки MangaLib в общий вид.

Понимает и формат ingest.mangalib (slug_url, статус словом),
и более старую выгрузку (slug, статус числом, поле err у тайтлов без карточки).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from ingest.mangalib import STATUSES


@dataclass
class LibraryTitle:
    slug_url: str
    name: str
    status: str
    type: str | None = None
    rus_name: str | None = None
    genres: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    details_missing: bool = False
    added_at: str | None = None
    updated_at: str | None = None
    user_rating: int | None = None
    score: str | None = None  # своя оценка из feedback: masterpiece, ok, meh
    drop_reason: str | None = None  # почему бросил: never_hooked, got_worse, lost_interest


def _status(raw: dict) -> str:
    status = raw.get("status_name") or raw.get("status")
    if isinstance(status, int) or (isinstance(status, str) and status.isdigit()):
        return STATUSES.get(int(status), str(status))
    return status


def load_library(path: Path) -> list[LibraryTitle]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    titles = []
    for item in raw:
        genres = item.get("genres") or []
        tags = item.get("tags") or []
        titles.append(
            LibraryTitle(
                slug_url=item.get("slug_url") or item["slug"],
                name=item.get("rus_name") or item["name"],
                rus_name=item.get("rus_name"),
                status=_status(item),
                type=item.get("type"),
                genres=list(genres),
                tags=list(tags),
                details_missing=bool(item.get("details_missing") or item.get("err") or not (genres or tags)),
                added_at=item.get("added_at"),
                updated_at=item.get("updated_at"),
                user_rating=item.get("user_rating"),
            )
        )
    return titles


def apply_feedback(titles: list[LibraryTitle], path: Path | None) -> list[LibraryTitle]:
    """Добавляет к библиотеке твои ответы из файла обратной связи.

    Файл: {"<slug_url>": {"score": "masterpiece|ok|meh", "drop_reason": "never_hooked|got_worse|lost_interest",
    "rec": "liked|disliked", "name": "..."}}. score и drop_reason уточняют тайтлы из библиотеки,
    а rec это ответ на рекомендацию: такие тайтлы добавляются как дочитанное или брошенное.
    """
    if path is None or not Path(path).exists():
        return titles
    feedback: dict[str, dict] = json.loads(Path(path).read_text(encoding="utf-8"))
    by_slug = {t.slug_url: t for t in titles}
    for slug, answer in feedback.items():
        title = by_slug.get(slug)
        if title is None and answer.get("rec") in ("liked", "disliked"):
            title = LibraryTitle(
                slug_url=slug,
                name=answer.get("name") or slug,
                status="completed" if answer["rec"] == "liked" else "dropped",
                details_missing=True,  # жанры и теги подтянутся из каталога
            )
            titles.append(title)
            by_slug[slug] = title
        if title is None:
            continue
        title.score = answer.get("score") or title.score
        title.drop_reason = answer.get("drop_reason") or title.drop_reason
    return titles
