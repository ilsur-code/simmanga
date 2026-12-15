"""Выгрузка библиотеки пользователя MangaLib через публичный API сайта.

API неофициальный: это тот же JSON, который использует сам mangalib.org.
Логин не нужен, но 18+ и скрытые тайтлы без токена отдают 404.

Пример:
    python -m ingest.mangalib https://mangalib.org/ru/user/346151 --out data
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from pathlib import Path

API_BASE = "https://api2.mangalib.me/api"
SITE_ID = "1"  # 1 = MangaLib
USER_AGENT = "simmanga/0.1 (+https://github.com/ilsur-code/simmanga)"
REQUEST_PAUSE = 0.35  # секунды между запросами, чтобы не нагружать сайт

# Номера статусов закладок на MangaLib.
STATUSES = {
    1: "reading",
    2: "planned",
    3: "dropped",
    4: "completed",
    5: "favorite",
}

DETAIL_FIELDS = ("summary", "genres", "tags", "rate_avg", "releaseDate")


@dataclass
class Title:
    slug_url: str
    name: str
    rus_name: str | None
    type: str | None
    status: str
    cover: str | None = None
    genres: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    rating: float | None = None
    year: str | None = None
    summary: str | None = None
    details_missing: bool = False

    @property
    def url(self) -> str:
        return f"https://mangalib.org/ru/manga/{self.slug_url}"


def parse_user_id(profile: str) -> int:
    """Достаёт id пользователя из ссылки на профиль или из голого числа."""
    profile = profile.strip()
    if profile.isdigit():
        return int(profile)
    match = re.search(r"/user/(\d+)", urllib.parse.urlparse(profile).path)
    if not match:
        raise ValueError(f"Не похоже на ссылку на профиль MangaLib: {profile!r}")
    return int(match.group(1))


class MangaLibClient:
    def __init__(self, cache_dir: Path | None = None, pause: float = REQUEST_PAUSE):
        self.cache_dir = cache_dir
        self.pause = pause
        self._last_request = 0.0
        if cache_dir:
            cache_dir.mkdir(parents=True, exist_ok=True)

    def _get(self, path: str, params: list[tuple[str, str]] | None = None) -> dict:
        query = urllib.parse.urlencode(params or [])
        url = f"{API_BASE}/{path}" + (f"?{query}" if query else "")
        wait = self.pause - (time.monotonic() - self._last_request)
        if wait > 0:
            time.sleep(wait)
        request = urllib.request.Request(
            url,
            headers={
                "Site-Id": SITE_ID,
                "Accept": "application/json",
                "User-Agent": USER_AGENT,
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.load(response)
        finally:
            self._last_request = time.monotonic()

    def bookmarks(self, user_id: int, status: int) -> list[dict]:
        """Все закладки пользователя с одним статусом, со всех страниц."""
        items: list[dict] = []
        page = 1
        while True:
            data = self._get(
                "bookmarks",
                [
                    ("user_id", str(user_id)),
                    ("status", str(status)),
                    ("page", str(page)),
                    ("sort_by", "name"),
                    ("sort_type", "asc"),
                ],
            ).get("data", [])
            if not data:
                return items
            items.extend(data)
            page += 1

    def details(self, slug_url: str) -> dict | None:
        """Карточка тайтла (жанры, теги, описание, оценка). None, если 404."""
        cache_file = self.cache_dir / f"{slug_url}.json" if self.cache_dir else None
        if cache_file and cache_file.exists():
            return json.loads(cache_file.read_text(encoding="utf-8"))
        try:
            data = self._get(
                f"manga/{urllib.parse.quote(slug_url)}",
                [("fields[]", f) for f in DETAIL_FIELDS],
            ).get("data")
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return None
            raise
        if cache_file:
            cache_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return data


def _summary_text(summary: object) -> str | None:
    """Описание приходит либо строкой, либо деревом документа: собираем текст."""
    if summary is None or isinstance(summary, str):
        return summary or None
    parts: list[str] = []

    def walk(node: object) -> None:
        if isinstance(node, dict):
            if node.get("type") == "text":
                parts.append(node.get("text", ""))
            for child in node.get("content", []) or []:
                walk(child)
            if node.get("type") == "paragraph":
                parts.append("\n")

    walk(summary)
    return "".join(parts).strip() or None


def to_title(bookmark: dict, details: dict | None) -> Title:
    media = bookmark["media"]
    title = Title(
        slug_url=media["slug_url"],
        name=media.get("name") or media.get("eng_name") or media["slug_url"],
        rus_name=media.get("rus_name"),
        type=(media.get("type") or {}).get("label"),
        status=STATUSES.get(bookmark.get("status"), str(bookmark.get("status"))),
        cover=(media.get("cover") or {}).get("default"),
    )
    if details is None:
        title.details_missing = True
        return title
    title.genres = [g["name"] for g in details.get("genres") or []]
    title.tags = [t["name"] for t in details.get("tags") or []]
    rating = (details.get("rating") or {}).get("average")
    title.rating = float(rating) if rating else None
    title.year = details.get("releaseDate")
    title.summary = _summary_text(details.get("summary"))
    return title


def fetch_library(user_id: int, client: MangaLibClient, log=print) -> list[Title]:
    titles: list[Title] = []
    for status, name in STATUSES.items():
        bookmarks = client.bookmarks(user_id, status)
        log(f"{name}: {len(bookmarks)}")
        for bookmark in bookmarks:
            details = client.details(bookmark["media"]["slug_url"])
            titles.append(to_title(bookmark, details))
    return titles


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("profile", help="ссылка на профиль MangaLib или id пользователя")
    parser.add_argument("--out", type=Path, default=Path("data"), help="папка для результата")
    args = parser.parse_args(argv)

    from recs.profile import build_taste_profile, format_profile

    user_id = parse_user_id(args.profile)
    client = MangaLibClient(cache_dir=args.out / "cache" / "mangalib")
    titles = fetch_library(user_id, client, log=lambda m: print(m, file=sys.stderr))

    args.out.mkdir(parents=True, exist_ok=True)
    library_file = args.out / f"mangalib_{user_id}_library.json"
    library_file.write_text(
        json.dumps([asdict(t) | {"url": t.url} for t in titles], ensure_ascii=False, indent=1),
        encoding="utf-8",
    )

    profile = build_taste_profile(titles)
    profile_file = args.out / f"mangalib_{user_id}_taste.json"
    profile_file.write_text(json.dumps(profile, ensure_ascii=False, indent=1), encoding="utf-8")

    print(format_profile(profile))
    print(f"\nБиблиотека: {library_file}\nПрофиль вкуса: {profile_file}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
