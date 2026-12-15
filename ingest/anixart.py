"""Импорт списков аниме из приложения Anixart: из файла экспорта или через API.

Основной способ: файл экспорта закладок (CSV), который делает само приложение.
В нём только названия, статус, избранное и оценка 1–5. Жанры, год, описание и
id MyAnimeList добираются с Shikimori поиском по названию (--no-enrich отключает).

Запасной способ: API приложения (описан сообществом:
github.com/theDesConnet/AnixartApiDocs) по id профиля, если списки не скрыты.
На живом сервере не проверен.

Пример:
    python -m ingest.anixart Anixart_Bookmarks_15.12.2026.csv --out data
    python -m ingest.anixart https://anixart.tv/profile/123456 --out data
"""

from __future__ import annotations

import argparse
import csv
import json
import re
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


# ---------- Файл экспорта (CSV из приложения) ----------

EXPORT_STATUS = {
    "Смотрю": "watching",
    "В планах": "planned",
    "Просмотрено": "completed",
    "Отложено": "on_hold",
    "Брошено": "dropped",
    # Только в избранном, без списка. Избранное = понравилось, считаем как просмотренное.
    "Не смотрю": "completed",
}
NO_VALUE = {"", "Не указаны", "Не оценено", "[УДАЛЕНО]"}


def read_export(path: Path) -> list[Entry]:
    """Строки CSV-экспорта закладок Anixart -> Entry без жанров.

    Колонки: #, русское название, оригинальное, альтернативные, избранное, статус,
    оценка. Приложение не экранирует кавычки внутри названий, поэтому строка может
    развалиться на лишние поля: первые три и последние три колонки берём по краям,
    всё между ними считаем альтернативными названиями.
    """
    entries = []
    with path.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.reader(file))
    if not rows or len(rows[0]) < 7 or "Статус просмотра" not in rows[0]:
        raise SourceError(f"{path} не похож на экспорт закладок Anixart")
    for row in rows[1:]:
        if len(row) < 7:
            continue
        number, rus, original = row[0], row[1].strip(), row[2].strip()
        alt, fav, status, vote = ",".join(row[3:-3]), row[-3].strip(), row[-2].strip(), row[-1].strip()
        if rus in NO_VALUE and original in NO_VALUE:
            continue  # тайтл удалён из каталога Anixart, о нём ничего не известно
        match = re.match(r"(\d)\s*из\s*5", vote)
        entries.append(
            Entry(
                source="anixart",
                source_id=f"export-{number}",
                kind="anime",
                name=original if original not in NO_VALUE else rus,
                rus_name=rus if rus not in NO_VALUE else None,
                status=EXPORT_STATUS.get(status, "completed" if fav == "Добавлено" else "planned"),
                score=float(int(match.group(1)) * 2) if match else None,
                favorite=fav == "Добавлено",
                details_missing=True,
            )
        )
        # Не поле Entry (в файл не сохраняется), нужно только для поиска на Shikimori.
        entries[-1].alt_names = [a.strip() for a in alt.split(",") if a.strip() and alt.strip() not in NO_VALUE]
    return entries


# ---------- Жанры и id MAL с Shikimori ----------

SHIKI_FIELDS = "id malId name russian english synonyms kind score airedOn { year } poster { originalUrl } description genres { name russian kind }"
SHIKI_BASE = "https://shikimori.io"  # то же, что shikimori.one, но открывается и там, где .one закрыт
SEARCH_BATCH = 8  # поисков в одном GraphQL-запросе: при 10 Shikimori отказывает по «сложности» (лимит 190)


def norm(text: str | None) -> str:
    return re.sub(r"[^0-9a-zа-яё]+", "", (text or "").lower().replace("ё", "е"))


def pick_match(entry: Entry, candidates: list[dict]) -> dict | None:
    """Кандидат с Shikimori, у которого одно из названий совпало точно (без знаков и регистра)."""
    wanted = {norm(n) for n in [entry.name, entry.rus_name, *getattr(entry, "alt_names", [])] if norm(n)}
    for item in candidates:
        names = [item.get("name"), item.get("russian"), item.get("english"), *(item.get("synonyms") or [])]
        if wanted & {norm(n) for n in names if norm(n)}:
            return item
    return None


def apply_shikimori(entry: Entry, item: dict) -> None:
    genres = item.get("genres") or []
    year = (item.get("airedOn") or {}).get("year")
    entry.mal_id = as_int(item.get("malId"))
    entry.type = item.get("kind")
    entry.eng_name = item.get("english") or None
    entry.genres = [g["russian"] or g["name"] for g in genres if g.get("kind") == "genre"]
    entry.tags = [g["russian"] or g["name"] for g in genres if g.get("kind") != "genre"]
    entry.rating = float(item["score"]) if item.get("score") else None
    entry.year = str(year) if year else None
    entry.cover = (item.get("poster") or {}).get("originalUrl")
    entry.summary = strip_html(item.get("description"))
    entry.url = f"{SHIKI_BASE}/animes/{item['id']}"
    entry.details_missing = not genres


def enrich(entries: list[Entry], http: HttpClient | None = None, cache_path: Path | None = None, log=print) -> int:
    """Добавляет жанры, год, описание и id MAL с Shikimori. Возвращает число найденных."""
    http = http or HttpClient(pause=0.7)
    cache: dict[str, list] = {}
    if cache_path and cache_path.exists():
        cache = json.loads(cache_path.read_text(encoding="utf-8"))
    queries = sorted({e.name for e in entries} - cache.keys())
    for start in range(0, len(queries), SEARCH_BATCH):
        batch = queries[start : start + SEARCH_BATCH]
        params = ", ".join(f"$s{i}: String!" for i in range(len(batch)))
        body = " ".join(f"a{i}: animes(search: $s{i}, limit: 5) {{ {SHIKI_FIELDS} }}" for i in range(len(batch)))
        try:
            data = http.request(
                f"{SHIKI_BASE}/api/graphql",
                {"query": f"query ({params}) {{ {body} }}", "variables": {f"s{i}": q for i, q in enumerate(batch)}},
            )
        except urllib.error.URLError as error:
            raise SourceError(f"Shikimori недоступен ({error}); запустите с --no-enrich или позже") from error
        if data.get("errors"):
            raise SourceError(f"Shikimori: {data['errors'][0].get('message')}")
        for i, name in enumerate(batch):
            cache[name] = data["data"][f"a{i}"]
        log(f"shikimori поиск: {min(start + SEARCH_BATCH, len(queries))}/{len(queries)}")
        if cache_path:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    found = 0
    for entry in entries:
        item = pick_match(entry, cache.get(entry.name) or [])
        if item:
            apply_shikimori(entry, item)
            found += 1
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("profile", help="файл экспорта закладок (.csv), ссылка на профиль Anixart или его id")
    parser.add_argument("--out", type=Path, default=Path("data"), help="папка для результата")
    parser.add_argument("--api", help="свой адрес API, если стандартные не открываются")
    parser.add_argument("--no-enrich", action="store_true", help="не искать жанры на Shikimori (для файла экспорта)")
    args = parser.parse_args(argv)
    log = lambda m: print(m, file=sys.stderr)  # noqa: E731
    if args.profile.lower().endswith(".csv"):
        try:
            entries = read_export(Path(args.profile))
            log(f"anixart экспорт: {len(entries)} тайтлов")
            if not args.no_enrich:
                found = enrich(entries, cache_path=args.out / "cache" / "anixart_shikimori.json", log=log)
                log(f"нашлись на Shikimori: {found} из {len(entries)}")
        except SourceError as error:
            parser.exit(1, f"{error}\n")
        out = args.out / "anixart_export.json"
        save_entries(entries, out)
        log(f"Сохранено {len(entries)} тайтлов: {out}")
        return 0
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
