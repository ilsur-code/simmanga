"""Каталог кандидатов: тайтлы MangaLib, которых ещё нет в библиотеке.

Кандидаты берутся из двух мест:
  * верх каталога MangaLib по рейтингу и по просмотрам (то, что многие читают);
  * блок «Похожие» на страницах тайтлов из твоей библиотеки: туда читатели
    сами добавляют связи «схож по сюжету / по рисовке / по жанрам» и голосуют за них.

Для каждого кандидата сохраняются жанры, теги, оценка и число голосов.
Всё кешируется в data/cache/mangalib, повторный запуск на сайт почти не ходит.

    python -m recs.catalog data/mangalib_346151_library.json --out data
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ingest.mangalib import MangaLibClient

CATALOG_SORTS = {"rating_score": 20, "views": 10}  # сортировка -> сколько страниц по 60
SIMILAR_PER_TITLE = 15  # сколько «похожих» брать с каждого тайтла библиотеки
WORKERS = 3  # параллельных запросов: у каждого своя пауза, всего до ~3 запросов в секунду


def _cached(client: MangaLibClient, name: str, fetch):
    cache_file = client.cache_dir / name if client.cache_dir else None
    if cache_file and cache_file.exists():
        return json.loads(cache_file.read_text(encoding="utf-8"))
    data = fetch()
    if cache_file:
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


def catalog_page(client: MangaLibClient, sort_by: str, page: int) -> list[dict]:
    return _cached(
        client,
        f"catalog/{sort_by}_{page}.json",
        lambda: client._get("manga", [("sort_by", sort_by), ("page", str(page))]).get("data", []),
    )


def similar(client: MangaLibClient, slug_url: str) -> list[dict]:
    """Блок «Похожие»: [{slug_url, reason, up, down}], по убыванию голосов."""

    def fetch():
        try:
            data = client._get(f"manga/{urllib.parse.quote(slug_url)}/similar").get("data", [])
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return []
            raise
        return [
            {
                "slug_url": item["media"]["slug_url"],
                "reason": item.get("similar"),
                "up": (item.get("votes") or {}).get("up", 0),
                "down": (item.get("votes") or {}).get("down", 0),
            }
            for item in data
            if item.get("media")
        ]

    items = _cached(client, f"similar/{slug_url}.json", fetch)
    return sorted(items, key=lambda s: s["up"] - s["down"], reverse=True)


def relations(client: MangaLibClient, slug_url: str) -> list[str]:
    """Связанные тайтлы (продолжения, спин-оффы, цветные версии): список slug_url."""

    def fetch():
        try:
            data = client._get(f"manga/{urllib.parse.quote(slug_url)}/relations").get("data", [])
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return []
            raise
        return [item["media"]["slug_url"] for item in data if item.get("media")]

    return _cached(client, f"relations/{slug_url}.json", fetch)


def to_candidate(details: dict) -> dict:
    rating = details.get("rating") or {}
    return {
        "slug_url": details["slug_url"],
        "name": details.get("name"),
        "rus_name": details.get("rus_name"),
        "type": (details.get("type") or {}).get("label"),
        "age": (details.get("ageRestriction") or {}).get("label"),
        "genres": [g["name"] for g in details.get("genres") or []],
        "tags": [t["name"] for t in details.get("tags") or []],
        "rating": float(rating["average"]) if rating.get("average") else None,
        "votes": int(rating.get("votes") or 0),
        "year": details.get("releaseDate"),
        "status": (details.get("status") or {}).get("label"),
    }


def _parallel(client: MangaLibClient, fn, items: list[str], log, label: str) -> list:
    """Запускает fn(клиент, x) для всех x в WORKERS потоков, каждый со своим клиентом."""
    clients = [MangaLibClient(cache_dir=client.cache_dir, pause=client.pause) for _ in range(WORKERS)]
    chunks = [items[i::WORKERS] for i in range(WORKERS)]
    results: dict[str, object] = {}

    def run(worker: int) -> None:
        for x in chunks[worker]:
            results[x] = fn(clients[worker], x)
            if len(results) % 200 == 0:
                log(f"{label}: {len(results)}/{len(items)}")

    with ThreadPoolExecutor(WORKERS) as pool:
        list(pool.map(run, range(WORKERS)))
    return [results[x] for x in items]


def build_catalog(library_slugs: list[str], client: MangaLibClient, log=print) -> dict:
    """Возвращает {"titles": {slug: кандидат}, "similar": {slug: [...]}, "top": [slug]}."""
    top: list[str] = []
    for sort_by, pages in CATALOG_SORTS.items():
        for page in range(1, pages + 1):
            top += [m["slug_url"] for m in catalog_page(client, sort_by, page)]
        log(f"каталог {sort_by}: {len(top)} тайтлов")
    top = list(dict.fromkeys(top))

    lists = _parallel(client, similar, list(library_slugs), log, "похожие")
    similar_map = {slug: items[:SIMILAR_PER_TITLE] for slug, items in zip(library_slugs, lists)}

    # Карточки самих тайтлов библиотеки тоже нужны: по ним идёт офлайн-проверка.
    neighbours = [s["slug_url"] for items in similar_map.values() for s in items]
    wanted = list(dict.fromkeys(top + neighbours + list(library_slugs)))
    cards = _parallel(client, lambda c, slug: c.details(slug), wanted, log, "карточки")
    titles = {slug: to_candidate(d) for slug, d in zip(wanted, cards) if d}
    log(f"кандидатов с карточкой: {len(titles)} из {len(wanted)}")
    return {"titles": titles, "similar": similar_map, "top": top}


def main(argv: list[str] | None = None) -> int:
    from recs.library import apply_feedback, load_library

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("library", type=Path, help="выгрузка библиотеки MangaLib (json)")
    parser.add_argument("--out", type=Path, default=Path("data"))
    parser.add_argument("--feedback", type=Path, help="твои оценки и ответы на рекомендации (json)")
    args = parser.parse_args(argv)
    library = apply_feedback(load_library(args.library), args.feedback)
    client = MangaLibClient(cache_dir=args.out / "cache" / "mangalib")
    catalog = build_catalog([t.slug_url for t in library], client, log=lambda m: print(m, file=sys.stderr))
    out = args.out / "catalog.json"
    out.write_text(json.dumps(catalog, ensure_ascii=False), encoding="utf-8")
    print(f"Каталог: {out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
