"""Импорт списков аниме и манги с AniList через официальный GraphQL API.

Ключ не нужен, если список пользователя открыт. Весь список одного типа
приходит одним запросом вместе с жанрами и тегами. Лимит API: 90 запросов
в минуту (временами снижают до 30).

Пример:
    python -m ingest.anilist https://anilist.co/user/Nickname --out data
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.parse
from pathlib import Path

from ingest.common import Entry, HttpClient, SourceError, as_int, progress_status, save_entries, strip_html

API = "https://graphql.anilist.co"
MIN_TAG_RANK = 60  # теги ниже этого ранга на AniList часто случайные

STATUS = {
    "CURRENT": None,  # аниме: watching, манга: reading
    "REPEATING": None,
    "PLANNING": "planned",
    "COMPLETED": "completed",
    "DROPPED": "dropped",
    "PAUSED": "on_hold",
}

# AniList отдаёт формат MANGA и для манхвы, и для маньхуа: различаем по стране.
COUNTRY_TYPE = {"KR": "manhwa", "CN": "manhua", "TW": "manhua"}

LIST_QUERY = """
query ($userName: String, $type: MediaType) {
  MediaListCollection(userName: $userName, type: $type) {
    lists {
      isCustomList
      entries {
        status score(format: POINT_10_DECIMAL) progress
        media {
          id idMal format countryOfOrigin siteUrl isAdult
          title { romaji english native }
          genres
          tags { name rank isMediaSpoiler }
          averageScore
          startDate { year }
          description(asHtml: false)
          coverImage { large }
        }
      }
    }
  }
}
"""

FAVOURITES_QUERY = """
query ($userName: String, $page: Int) {
  User(name: $userName) {
    favourites {
      anime(page: $page, perPage: 25) { pageInfo { hasNextPage } nodes { id } }
      manga(page: $page, perPage: 25) { pageInfo { hasNextPage } nodes { id } }
    }
  }
}
"""


def parse_profile(profile: str) -> str:
    """Имя пользователя из ссылки вида anilist.co/user/<name>/..., или как есть."""
    profile = profile.strip()
    if "/" not in profile:
        return profile
    parsed = urllib.parse.urlparse(profile if "://" in profile else f"https://{profile}")
    segments = [s for s in parsed.path.split("/") if s]
    if parsed.netloc.lower().removeprefix("www.") != "anilist.co" or len(segments) < 2 or segments[0] != "user":
        raise ValueError(f"Не похоже на ссылку на профиль AniList: {profile!r}")
    return urllib.parse.unquote(segments[1])


class AniListClient:
    def __init__(self, http: HttpClient | None = None):
        self.http = http or HttpClient(pause=1.0)

    def query(self, query: str, variables: dict) -> dict:
        try:
            data = self.http.request(API, {"query": query, "variables": variables})
        except urllib.error.HTTPError as error:
            try:
                data = json.load(error)
            except ValueError:
                raise error from None
        if data.get("errors"):
            message = data["errors"][0].get("message", "")
            if "not found" in message.lower() or "private" in message.lower():
                raise SourceError(f"AniList: пользователь {variables.get('userName')!r} не найден или скрыл список")
            raise SourceError(f"AniList: {message}")
        return data["data"]

    def media_list(self, user_name: str, media_type: str) -> list[dict]:
        data = self.query(LIST_QUERY, {"userName": user_name, "type": media_type})
        seen: set[int] = set()
        entries = []
        # Обычные списки первыми: одна запись может лежать ещё и в своём списке.
        for lst in sorted(data["MediaListCollection"]["lists"], key=lambda l: l["isCustomList"]):
            for entry in lst["entries"]:
                if entry["media"]["id"] not in seen:
                    seen.add(entry["media"]["id"])
                    entries.append(entry)
        return entries

    def favourites(self, user_name: str) -> dict[str, set[str]]:
        result = {"anime": set(), "manga": set()}
        page, more = 1, {"anime", "manga"}
        while more:
            favs = self.query(FAVOURITES_QUERY, {"userName": user_name, "page": page})["User"]["favourites"]
            for kind in list(more):
                result[kind] |= {str(n["id"]) for n in favs[kind]["nodes"]}
                if not favs[kind]["pageInfo"]["hasNextPage"]:
                    more.discard(kind)
            page += 1
        return result


def to_entry(item: dict, kind: str, favourites: set[str] = frozenset()) -> Entry:
    media = item["media"]
    title = media["title"]
    fmt = (media.get("format") or "").lower() or None
    if fmt == "manga":
        fmt = COUNTRY_TYPE.get(media.get("countryOfOrigin"), "manga")
    elif fmt == "novel":
        fmt = "light_novel"
    tags = [
        t["name"]
        for t in media.get("tags") or []
        if t.get("rank", 0) >= MIN_TAG_RANK and not t.get("isMediaSpoiler")
    ]
    score = item.get("score")
    rating = media.get("averageScore")
    year = (media.get("startDate") or {}).get("year")
    return Entry(
        source="anilist",
        source_id=str(media["id"]),
        kind=kind,
        name=title.get("romaji") or title.get("english") or title.get("native") or str(media["id"]),
        eng_name=title.get("english"),
        type=fmt,
        status=STATUS.get(item["status"], item["status"].lower()) or progress_status(kind),
        score=float(score) if score else None,
        favorite=str(media["id"]) in favourites,
        progress=as_int(item.get("progress")),
        url=media.get("siteUrl"),
        cover=(media.get("coverImage") or {}).get("large"),
        genres=list(media.get("genres") or []),
        tags=tags,
        rating=rating / 10 if rating else None,  # AniList считает в сотых
        year=str(year) if year else None,
        summary=strip_html(media.get("description")),
        mal_id=as_int(media.get("idMal")),
        details_missing=not media.get("genres"),
    )


def fetch_lists(profile: str, client: AniListClient | None = None, kinds=("anime", "manga"), log=print) -> list[Entry]:
    client = client or AniListClient()
    user_name = parse_profile(profile)
    favourites = client.favourites(user_name)
    entries: list[Entry] = []
    for kind in kinds:
        items = client.media_list(user_name, kind.upper())
        log(f"anilist {kind}: {len(items)}")
        entries += [to_entry(i, kind, favourites[kind]) for i in items]
    return entries


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("profile", help="ссылка на профиль AniList или имя пользователя")
    parser.add_argument("--out", type=Path, default=Path("data"), help="папка для результата")
    args = parser.parse_args(argv)
    try:
        entries = fetch_lists(args.profile, log=lambda m: print(m, file=sys.stderr))
    except SourceError as error:
        parser.exit(1, f"{error}\n")
    out = args.out / f"anilist_{parse_profile(args.profile)}.json"
    save_entries(entries, out)
    print(f"Сохранено {len(entries)} тайтлов: {out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
