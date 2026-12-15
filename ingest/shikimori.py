"""Импорт списков аниме и манги с Shikimori через официальный API.

Списки на Shikimori открыты, ключ не нужен. Жанры и описания берутся одним
GraphQL-запросом вместе со списком, поэтому даже 1000 тайтлов выгружаются
за пару десятков запросов. Лимит сайта: 5 запросов в секунду, 90 в минуту.

Пример:
    python -m ingest.shikimori https://shikimori.one/Nickname --out data
"""

from __future__ import annotations

import argparse
import sys
import urllib.error
import urllib.parse
from pathlib import Path

from ingest.common import Entry, HttpClient, SourceError, as_int, progress_status, save_entries, strip_html

BASE = "https://shikimori.one"  # shikimori.io и shikimori.me отдают то же самое
HOSTS = ("shikimori.one", "shikimori.io", "shikimori.me", "shikimori.org", "shiki.one")
PAGE_SIZE = 50  # максимум GraphQL userRates

STATUS = {
    "planned": "planned",
    "watching": None,  # аниме: watching, манга: reading
    "rewatching": None,
    "completed": "completed",
    "on_hold": "on_hold",
    "dropped": "dropped",
}

_TITLE_FIELDS = """
      id malId name russian english kind score url description
      airedOn { year } releasedOn { year }
      poster { originalUrl }
      genres { name russian kind }
"""

QUERY = (
    """
query ($userId: ID!, $page: PositiveInt!, $limit: PositiveInt!, $targetType: UserRateTargetTypeEnum!) {
  userRates(userId: $userId, page: $page, limit: $limit, targetType: $targetType,
            order: {field: id, order: asc}) {
    status score episodes chapters
    anime {"""
    + _TITLE_FIELDS
    + """}
    manga {"""
    + _TITLE_FIELDS
    + """}
  }
}"""
)


def parse_profile(profile: str) -> str:
    """Никнейм или id пользователя из ссылки на профиль, или как есть."""
    profile = profile.strip()
    if "/" not in profile:
        return profile
    parsed = urllib.parse.urlparse(profile if "://" in profile else f"https://{profile}")
    host = parsed.netloc.lower().removeprefix("www.")
    segments = [s for s in parsed.path.split("/") if s]
    if host not in HOSTS or not segments:
        raise ValueError(f"Не похоже на ссылку на профиль Shikimori: {profile!r}")
    return urllib.parse.unquote_plus(segments[0])


class ShikimoriClient:
    def __init__(self, http: HttpClient | None = None, base: str = BASE):
        self.http = http or HttpClient(pause=0.7)
        self.base = base

    def user_id(self, nickname_or_id: str) -> int:
        if nickname_or_id.isdigit():
            return int(nickname_or_id)
        url = f"{self.base}/api/users/{urllib.parse.quote(nickname_or_id)}?is_nickname=1"
        try:
            return int(self.http.request(url)["id"])
        except urllib.error.HTTPError as error:
            if error.code == 404:
                raise SourceError(f"На Shikimori нет пользователя {nickname_or_id!r}") from error
            raise

    def user_rates(self, user_id: int, target_type: str) -> list[dict]:
        rates: list[dict] = []
        page = 1
        while True:
            variables = {"userId": str(user_id), "page": page, "limit": PAGE_SIZE, "targetType": target_type}
            data = self.http.request(f"{self.base}/api/graphql", {"query": QUERY, "variables": variables})
            if data.get("errors"):
                raise SourceError(f"Shikimori: {data['errors'][0].get('message')}")
            batch = data["data"]["userRates"]
            rates.extend(batch)
            if len(batch) < PAGE_SIZE:
                return rates
            page += 1

    def favourites(self, user_id: int) -> dict[str, set[str]]:
        data = self.http.request(f"{self.base}/api/users/{user_id}/favourites")
        mangas = {str(x["id"]) for key in ("mangas", "ranobe") for x in data.get(key) or []}
        return {"anime": {str(x["id"]) for x in data.get("animes") or []}, "manga": mangas}


def to_entry(rate: dict, kind: str, favourites: set[str] = frozenset(), base: str = BASE) -> Entry:
    media = rate[kind]
    genres = media.get("genres") or []
    status = STATUS.get(rate["status"], rate["status"]) or progress_status(kind)
    url = media.get("url") or ""
    year = (media.get("airedOn") or {}).get("year") or (media.get("releasedOn") or {}).get("year")
    return Entry(
        source="shikimori",
        source_id=str(media["id"]),
        kind=kind,
        name=media["name"],
        rus_name=media.get("russian") or None,
        eng_name=media.get("english") or None,
        type=media.get("kind"),
        status=status,
        score=float(rate["score"]) if rate.get("score") else None,
        favorite=str(media["id"]) in favourites,
        progress=as_int(rate.get("episodes" if kind == "anime" else "chapters")),
        url=url if url.startswith("http") else f"{base}{url}",
        cover=(media.get("poster") or {}).get("originalUrl"),
        # На Shikimori «genre» это жанр, а «theme» и «demographic» ближе к тегам.
        genres=[g["russian"] or g["name"] for g in genres if g.get("kind") == "genre"],
        tags=[g["russian"] or g["name"] for g in genres if g.get("kind") != "genre"],
        rating=float(media["score"]) if media.get("score") else None,
        year=str(year) if year else None,
        summary=strip_html(media.get("description")),
        mal_id=as_int(media.get("malId")),
        details_missing=not genres,
    )


def fetch_lists(profile: str, client: ShikimoriClient | None = None, kinds=("anime", "manga"), log=print) -> list[Entry]:
    client = client or ShikimoriClient()
    user_id = client.user_id(parse_profile(profile))
    favourites = client.favourites(user_id)
    entries: list[Entry] = []
    for kind in kinds:
        rates = client.user_rates(user_id, kind.capitalize())
        log(f"shikimori {kind}: {len(rates)}")
        entries += [to_entry(r, kind, favourites[kind], client.base) for r in rates if r.get(kind)]
    return entries


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("profile", help="ссылка на профиль Shikimori, никнейм или id")
    parser.add_argument("--out", type=Path, default=Path("data"), help="папка для результата")
    args = parser.parse_args(argv)
    try:
        entries = fetch_lists(args.profile, log=lambda m: print(m, file=sys.stderr))
    except SourceError as error:
        parser.exit(1, f"{error}\n")
    out = args.out / f"shikimori_{parse_profile(args.profile)}.json"
    save_entries(entries, out)
    print(f"Сохранено {len(entries)} тайтлов: {out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
