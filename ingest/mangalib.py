"""Выгрузка библиотеки пользователя MangaLib и сестринских сайтов через публичный API.

API неофициальный: это тот же JSON, который использует сам mangalib.org.
У всей сети Lib один API и один аккаунт, сайт выбирается заголовком Site-Id,
поэтому по одному id пользователя выгружаются закладки и с MangaLib,
и с SlashLib (бывший YaoiLib), HentaiLib и RanobeLib.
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
# Сайты сети Lib: Site-Id -> (короткое имя, адрес страницы тайтла).
# AnimeLib (Site-Id 5) сюда не входит: у него свой формат закладок.
SITES = {
    1: ("mangalib", "https://mangalib.org/ru/manga"),
    2: ("slashlib", "https://slashlib.me/ru/manga"),
    3: ("ranobelib", "https://ranobelib.me/ru/book"),
    4: ("hentailib", "https://hentailib.me/ru/manga"),
}
DEFAULT_SITES = (1, 2, 3, 4)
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

# Свои папки пользователя (например «Копим главы» или «Онгоинг») идут с большими id.
# Брошенные папки помечены is_abandoned, остальные считаем «отложено»: обычно это
# онгоинги, которые человек догнал и ждёт новых глав.
CUSTOM_STATUS = "on_hold"
ANIME_FOLDERS = range(21, 28)  # папки AnimeLib, у них свой формат закладок

BOOKMARKS_CAP = 100  # больше 100 закладок на одну сортировку API не отдаёт
BOOKMARK_ORDERS = (
    ("name", "asc"), ("name", "desc"), ("rus_name", "asc"), ("rus_name", "desc"),
    ("created_at", "desc"), ("created_at", "asc"),
)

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
    site: int = 1
    folder: str | None = None  # название папки закладок, если она своя
    added_at: str | None = None  # когда тайтл попал в закладки
    updated_at: str | None = None  # когда закладку последний раз меняли (смена статуса, глава)
    user_rating: int | None = None  # твоя оценка тайтла на сайте, 1–10, если ставил

    @property
    def source(self) -> str:
        return SITES[self.site][0]

    @property
    def url(self) -> str:
        return f"{SITES[self.site][1]}/{self.slug_url}"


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

    def _get(
        self, path: str, params: list[tuple[str, str]] | None = None, site: int = 1
    ) -> dict:
        query = urllib.parse.urlencode(params or [])
        url = f"{API_BASE}/{path}" + (f"?{query}" if query else "")
        wait = self.pause - (time.monotonic() - self._last_request)
        if wait > 0:
            time.sleep(wait)
        request = urllib.request.Request(
            url,
            headers={
                "Site-Id": str(site),
                "Accept": "application/json",
                "User-Agent": USER_AGENT,
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.load(response)
        finally:
            self._last_request = time.monotonic()

    def folders(self, user_id: int) -> list[dict]:
        """Папки закладок пользователя: стандартные и свои, с числом тайтлов."""
        return self._get(f"bookmarks/folder/{user_id}").get("data", [])

    def _bookmark_pages(self, user_id: int, status: int, site: int, sort_by: str, sort_type: str) -> list[dict]:
        items: list[dict] = []
        page = 1
        while True:
            data = self._get(
                "bookmarks",
                [
                    ("user_id", str(user_id)),
                    ("status", str(status)),
                    ("page", str(page)),
                    ("sort_by", sort_by),
                    ("sort_type", sort_type),
                ],
                site=site,
            ).get("data", [])
            if not data:
                return items
            items.extend(data)
            page += 1

    def bookmarks(self, user_id: int, status: int, site: int = 1, expected: int | None = None) -> list[dict]:
        """Все закладки пользователя с одним статусом.

        API отдаёт не больше BOOKMARKS_CAP закладок на один запрос, сколько страниц ни листай.
        Поэтому, если упёрлись в предел, идём заново с другой сортировкой и склеиваем,
        пока не наберём expected (число тайтлов в папке) или не кончатся сортировки.
        """
        found: dict[str, dict] = {}
        for sort_by, sort_type in BOOKMARK_ORDERS:
            batch = self._bookmark_pages(user_id, status, site, sort_by, sort_type)
            for item in batch:
                found.setdefault(item["media"]["slug_url"], item)
            if len(batch) < BOOKMARKS_CAP or (expected is not None and len(found) >= expected):
                break
        return list(found.values())

    def details(self, slug_url: str, site: int = 1) -> dict | None:
        """Карточка тайтла (жанры, теги, описание, оценка). None, если 404."""
        name = slug_url if site == 1 else f"{SITES[site][0]}_{slug_url}"
        cache_file = self.cache_dir / f"{name}.json" if self.cache_dir else None
        if cache_file and cache_file.exists():
            return json.loads(cache_file.read_text(encoding="utf-8"))
        try:
            data = self._get(
                f"manga/{urllib.parse.quote(slug_url)}",
                [("fields[]", f) for f in DETAIL_FIELDS],
                site=site,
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


def _user_rating(rating: object) -> int | None:
    """Оценка из закладки: число или {"rating": N}, а без оценки None."""
    if isinstance(rating, dict):
        rating = rating.get("rating") or rating.get("value")
    try:
        return int(rating) if rating else None
    except (TypeError, ValueError):
        return None


def folder_status(folder: dict) -> str:
    if folder["id"] in STATUSES:
        return STATUSES[folder["id"]]
    return "dropped" if folder.get("is_abandoned") else CUSTOM_STATUS


def to_title(bookmark: dict, details: dict | None, site: int = 1, folder: dict | None = None) -> Title:
    media = bookmark["media"]
    title = Title(
        slug_url=media["slug_url"],
        name=media.get("name") or media.get("eng_name") or media["slug_url"],
        rus_name=media.get("rus_name"),
        type=(media.get("type") or {}).get("label"),
        status=STATUSES.get(bookmark.get("status"), str(bookmark.get("status"))),
        cover=(media.get("cover") or {}).get("default"),
        site=site,
        added_at=bookmark.get("created_at"),
        updated_at=bookmark.get("updated_at"),
        user_rating=_user_rating(bookmark.get("rating")),
    )
    if folder is not None:
        title.status = folder_status(folder)
        if folder["id"] not in STATUSES:
            title.folder = folder.get("name")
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


def fetch_library(
    user_id: int, client: MangaLibClient, log=print, sites=DEFAULT_SITES
) -> list[Title]:
    titles: list[Title] = []
    folders = [
        f for f in client.folders(user_id)
        if f["id"] not in ANIME_FOLDERS and (f.get("count") or f["id"] in STATUSES)
    ]
    for site in sites:
        for folder in folders:
            bookmarks = client.bookmarks(user_id, folder["id"], site)
            if bookmarks:
                log(f"{SITES[site][0]} {folder.get('name')}: {len(bookmarks)}")
            for bookmark in bookmarks:
                details = client.details(bookmark["media"]["slug_url"], site)
                titles.append(to_title(bookmark, details, site, folder))
    return titles


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("profile", help="ссылка на профиль MangaLib или id пользователя")
    parser.add_argument("--out", type=Path, default=Path("data"), help="папка для результата")
    parser.add_argument(
        "--sites",
        default=",".join(SITES[s][0] for s in DEFAULT_SITES),
        help="какие сайты сети Lib выгружать, через запятую (по умолчанию все)",
    )
    args = parser.parse_args(argv)

    from recs.profile import build_taste_profile, format_profile

    user_id = parse_user_id(args.profile)
    client = MangaLibClient(cache_dir=args.out / "cache" / "mangalib")
    by_name = {name: site for site, (name, _) in SITES.items()}
    try:
        sites = [by_name[name.strip()] for name in args.sites.split(",") if name.strip()]
    except KeyError as error:
        parser.error(f"неизвестный сайт {error}, есть: {', '.join(by_name)}")
    titles = fetch_library(user_id, client, log=lambda m: print(m, file=sys.stderr), sites=sites)

    args.out.mkdir(parents=True, exist_ok=True)
    library_file = args.out / f"mangalib_{user_id}_library.json"
    library_file.write_text(
        json.dumps([asdict(t) | {"source": t.source, "url": t.url} for t in titles], ensure_ascii=False, indent=1),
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
