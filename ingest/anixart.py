"""Импорт списков аниме из приложения Anixart.

У Anixart нет официального публичного API. Импорт ходит в тот же API, что и
приложение (описан сообществом: github.com/theDesConnet/AnixartApiDocs).
Чужие списки и оценки открыты без входа, если профиль не скрыл их в настройках
приватности. Нужен только id профиля: он есть в ссылке «Поделиться профилем».

У Anixart только аниме, оценки 1–5 (приводим к 1–10), жанры строкой на русском,
id MyAnimeList нет: склеивать с другими сайтами придётся по названию.

Пример:
    python -m ingest.anixart https://anixart.tv/profile/123456 --out data
    python -m ingest.anixart 123456
"""

from __future__ import annotations

import argparse
import sys
import urllib.error
import urllib.parse
from pathlib import Path

from ingest.common import Entry, HttpClient, SourceError, as_int, save_entries, strip_html

# Адреса API, которые приложение берёт из github.com/AnixHelper/pages (urls.json):
# основной, российский и запасной. Пробуем по очереди, пока какой-то не ответит.
API_URLS = ("https://api-s.anixsekai.com", "https://api-s2.anixsekai.com", "https://api.anixsekai.com")
HOSTS = ("anixart.tv", "anixart.app", "anixsekai.com")
# Приложение не отвечает клиентам без своего User-Agent.
APP_USER_AGENT = "AnixartApp/10.0-26090418 (Android 14; SDK 34; x86_64; OnePlus NE2210; ru)"

# Числовые разделы закладок Anixart -> общие статусы.
LISTS = {1: "watching", 2: "planned", 3: "completed", 4: "on_hold", 5: "dropped"}
CATEGORY = {1: "tv", 2: "movie", 3: "ova", 6: "special"}
MAX_PAGES = 500  # страховка от бесконечного цикла, если сервер вернёт странную пагинацию


def parse_profile(profile: str) -> int:
    """Числовой id профиля из ссылки или как есть."""
    profile = profile.strip()
    if profile.isdigit():
        return int(profile)
    parsed = urllib.parse.urlparse(profile if "://" in profile else f"https://{profile}")
    host = parsed.netloc.lower().removeprefix("www.")
    segments = [s for s in parsed.path.split("/") if s]
    if not any(host == h or host.endswith("." + h) for h in HOSTS):
        raise ValueError(f"Не похоже на ссылку на профиль Anixart: {profile!r}")
    if len(segments) >= 2 and segments[0] == "profile" and segments[1].isdigit():
        return int(segments[1])
    raise ValueError(f"В ссылке нет id профиля Anixart (нужно …/profile/<число>): {profile!r}")


class AnixartClient:
    def __init__(self, http: HttpClient | None = None, api_urls: tuple[str, ...] = API_URLS):
        self.http = http or HttpClient(pause=0.7, headers={"User-Agent": APP_USER_AGENT})
        self.api_urls = api_urls
        self.base: str | None = None  # первый ответивший адрес, дальше ходим только в него

    def get(self, path: str) -> dict:
        bases = [self.base] if self.base else list(self.api_urls)
        last_error: Exception | None = None
        for base in bases:
            try:
                data = self.http.request(f"{base}{path}")
            except urllib.error.HTTPError:
                raise  # сервер ответил ошибкой: другой адрес тут не поможет
            except (urllib.error.URLError, TimeoutError, OSError) as error:
                last_error = error
                continue
            self.base = base
            return data
        raise SourceError(f"Anixart API недоступен ({', '.join(bases)}): {last_error}")

    def profile(self, profile_id: int) -> dict:
        try:
            data = self.get(f"/profile/{profile_id}")
        except urllib.error.HTTPError as error:
            if error.code == 404:
                raise SourceError(f"На Anixart нет профиля {profile_id}") from error
            raise
        profile = data.get("profile")
        if not profile:
            raise SourceError(f"На Anixart нет профиля {profile_id}")
        return profile

    def pages(self, path: str) -> list[dict]:
        """Все страницы постраничного ответа (страницы с нуля)."""
        items: list[dict] = []
        for page in range(MAX_PAGES):
            data = self.get(f"{path}/{page}")
            if data.get("code"):  # 0 = успех; остальное, например, закрытый список
                raise SourceError(f"Anixart вернул код {data['code']} для {path}: список скрыт или недоступен")
            batch = data.get("content") or []
            items += batch
            total_pages = as_int(data.get("total_page_count")) or 0
            if not batch or page + 1 >= total_pages:
                return items
        return items

    def bookmarks(self, profile_id: int, list_code: int) -> list[dict]:
        return self.pages(f"/profile/list/all/{profile_id}/{list_code}")

    def votes(self, profile_id: int) -> dict[int, int]:
        """Оценки профиля: id релиза -> 1..5."""
        votes = {}
        for release in self.pages(f"/profile/vote/release/voted/{profile_id}"):
            # Без токена your_vote пуст, оценка владельца списка в my_vote (по описанию API;
            # на живом ответе не проверено, поэтому берём то из двух полей, что заполнено).
            vote = as_int(release.get("my_vote")) or as_int(release.get("your_vote"))
            if vote:
                votes[release["id"]] = vote
        return votes


def _category(release: dict) -> str | None:
    category = release.get("category")
    if isinstance(category, dict):
        return CATEGORY.get(as_int(category.get("id")) or 0) or (category.get("name") or "").lower() or None
    return CATEGORY.get(as_int(category) or 0)


def to_entry(release: dict, status: str, vote: int | None = None) -> Entry:
    genres = [g.strip() for g in (release.get("genres") or "").split(",") if g.strip()]
    grade = release.get("grade")
    image = release.get("image") or None
    return Entry(
        source="anixart",
        source_id=str(release["id"]),
        kind="anime",
        name=release.get("title_original") or release.get("title_ru") or str(release["id"]),
        rus_name=release.get("title_ru") or None,
        type=_category(release),
        status=status,
        score=float(vote * 2) if vote else None,
        favorite=bool(release.get("is_favorite")),
        url=f"https://anixart.tv/release/{release['id']}",
        cover=image if image and image.startswith("http") else None,
        genres=genres,
        rating=round(float(grade) * 2, 2) if grade else None,
        year=str(release["year"]) if release.get("year") else None,
        summary=strip_html(release.get("description")),
        details_missing=not genres,
    )


def fetch_lists(profile: str, client: AnixartClient | None = None, log=print) -> list[Entry]:
    client = client or AnixartClient()
    profile_id = parse_profile(profile)
    info = client.profile(profile_id)
    log(f"anixart: профиль {info.get('login') or profile_id}")
    votes = client.votes(profile_id)
    log(f"anixart оценки: {len(votes)}")
    entries: list[Entry] = []
    seen: set[int] = set()
    for code, status in LISTS.items():
        releases = client.bookmarks(profile_id, code)
        log(f"anixart {status}: {len(releases)}")
        for release in releases:
            if release["id"] in seen:
                continue
            seen.add(release["id"])
            entries.append(to_entry(release, status, votes.get(release["id"])))
    if not entries and info.get("is_private"):
        raise SourceError(f"Профиль Anixart {profile_id} закрыт: откройте списки в настройках приватности")
    return entries


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("profile", help="ссылка на профиль Anixart или его числовой id")
    parser.add_argument("--out", type=Path, default=Path("data"), help="папка для результата")
    parser.add_argument("--api", help="свой адрес API, если стандартные не открываются")
    args = parser.parse_args(argv)
    client = AnixartClient(api_urls=(args.api.rstrip("/"),) if args.api else API_URLS)
    try:
        profile_id = parse_profile(args.profile)
        entries = fetch_lists(str(profile_id), client, log=lambda m: print(m, file=sys.stderr))
    except (SourceError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    out = args.out / f"anixart_{profile_id}.json"
    save_entries(entries, out)
    print(f"Сохранено {len(entries)} тайтлов: {out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
