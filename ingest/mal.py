"""Импорт списков аниме и манги с MyAnimeList через официальный API v2.

Нужен бесплатный Client ID: зарегистрируй приложение на
https://myanimelist.net/apiconfig и положи ID в переменную окружения
MAL_CLIENT_ID. Логин пользователя не нужен, если его список открыт.

Пример:
    MAL_CLIENT_ID=... python -m ingest.mal https://myanimelist.net/profile/Nickname --out data
"""

from __future__ import annotations

import argparse
import os
import sys
import urllib.error
import urllib.parse
from pathlib import Path

from ingest.common import Entry, HttpClient, SourceError, as_int, progress_status, save_entries

API = "https://api.myanimelist.net/v2"
PAGE_SIZE = 1000  # максимум для списков пользователя
FIELDS = "list_status,genres,mean,media_type,start_date,synopsis,alternative_titles"

STATUS = {
    "watching": None,  # аниме: watching, манга: reading
    "reading": None,
    "plan_to_watch": "planned",
    "plan_to_read": "planned",
    "completed": "completed",
    "dropped": "dropped",
    "on_hold": "on_hold",
}


def parse_profile(profile: str) -> str:
    """Ник из ссылок myanimelist.net/profile/<nick>, /animelist/<nick>, /mangalist/<nick>."""
    profile = profile.strip()
    if "/" not in profile:
        return profile
    parsed = urllib.parse.urlparse(profile if "://" in profile else f"https://{profile}")
    segments = [s for s in parsed.path.split("/") if s]
    if (
        parsed.netloc.lower().removeprefix("www.") != "myanimelist.net"
        or len(segments) < 2
        or segments[0] not in ("profile", "animelist", "mangalist")
    ):
        raise ValueError(f"Не похоже на ссылку на профиль MyAnimeList: {profile!r}")
    return urllib.parse.unquote(segments[1])


class MalClient:
    def __init__(self, client_id: str | None = None, http: HttpClient | None = None):
        client_id = client_id or os.environ.get("MAL_CLIENT_ID")
        if not client_id and http is None:
            raise SourceError(
                "Для MyAnimeList нужен Client ID: создай приложение на "
                "https://myanimelist.net/apiconfig и задай MAL_CLIENT_ID"
            )
        self.http = http or HttpClient(pause=0.5, headers={"X-MAL-CLIENT-ID": client_id})

    def user_list(self, user_name: str, kind: str) -> list[dict]:
        params = urllib.parse.urlencode({"fields": FIELDS, "limit": PAGE_SIZE, "nsfw": "true"})
        url: str | None = f"{API}/users/{urllib.parse.quote(user_name)}/{kind}list?{params}"
        items: list[dict] = []
        while url:
            try:
                data = self.http.request(url)
            except urllib.error.HTTPError as error:
                if error.code in (403, 404):
                    raise SourceError(f"MyAnimeList: пользователь {user_name!r} не найден или скрыл список") from error
                if error.code == 401:
                    raise SourceError("MyAnimeList не принял MAL_CLIENT_ID") from error
                raise
            items.extend(data.get("data") or [])
            url = (data.get("paging") or {}).get("next")
        return items


def to_entry(item: dict, kind: str) -> Entry:
    node, list_status = item["node"], item.get("list_status") or {}
    alt = node.get("alternative_titles") or {}
    status = list_status.get("status", "")
    fmt = node.get("media_type")
    if fmt == "novel":
        fmt = "light_novel"
    genres = [g["name"] for g in node.get("genres") or []]
    start = node.get("start_date") or ""
    picture = node.get("main_picture") or {}
    progress = list_status.get("num_episodes_watched" if kind == "anime" else "num_chapters_read")
    return Entry(
        source="mal",
        source_id=str(node["id"]),
        kind=kind,
        name=node["title"],
        eng_name=alt.get("en") or None,
        type=fmt,
        status=STATUS.get(status, status) or progress_status(kind),
        score=float(list_status["score"]) if list_status.get("score") else None,
        progress=as_int(progress),
        url=f"https://myanimelist.net/{kind}/{node['id']}",
        cover=picture.get("large") or picture.get("medium"),
        # MAL не делит жанры и темы, все они приходят одним списком.
        genres=genres,
        rating=float(node["mean"]) if node.get("mean") else None,
        year=start[:4] or None,
        summary=node.get("synopsis") or None,
        mal_id=int(node["id"]),
        details_missing=not genres,
    )


def fetch_lists(profile: str, client: MalClient | None = None, kinds=("anime", "manga"), log=print) -> list[Entry]:
    client = client or MalClient()
    user_name = parse_profile(profile)
    entries: list[Entry] = []
    for kind in kinds:
        items = client.user_list(user_name, kind)
        log(f"mal {kind}: {len(items)}")
        entries += [to_entry(i, kind) for i in items]
    return entries


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("profile", help="ссылка на профиль MyAnimeList или ник")
    parser.add_argument("--out", type=Path, default=Path("data"), help="папка для результата")
    args = parser.parse_args(argv)
    try:
        entries = fetch_lists(args.profile, log=lambda m: print(m, file=sys.stderr))
    except SourceError as error:
        parser.exit(1, f"{error}\n")
    out = args.out / f"mal_{parse_profile(args.profile)}.json"
    save_entries(entries, out)
    print(f"Сохранено {len(entries)} тайтлов: {out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
