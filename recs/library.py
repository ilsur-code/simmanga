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
            )
        )
    return titles
