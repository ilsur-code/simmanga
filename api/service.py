"""Логика сайта поверх ingest и recs: поиск, похожие с метчем, карточка тайтла, подбор.

Здесь нет FastAPI, только стандартная библиотека, чтобы всё проверялось тестами
без сервера. Сеть идёт через MangaLibClient; в тестах его подменяют заглушкой.

Метч считается по профилю вкуса из recs.profile: у каждого тега есть вес
«чаще дочитываешь» (плюс) или «чаще бросаешь» (минус). Это временная формула,
пока в main не появится рекомендатель из PR 3.
"""

from __future__ import annotations

import json
import math
import re
import threading
import time
import urllib.error
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ingest.mangalib import STATUSES, MangaLibClient, Title, _summary_text, to_title
from recs.profile import POSITIVE, build_taste_profile

SIMILAR_LIMIT = 20  # сколько похожих брать с MangaLib на один тайтл
PICK_SEEDS = 12  # с какого числа любимых тайтлов собирать кандидатов для «10 для тебя»
PICK_POOL = 40  # сколько кандидатов догружать подробно
PICKS = 10
WORKERS = 4  # параллельных запросов к MangaLib при импорте
READING_URL = "https://mangalib.org/ru/manga/{slug}"


# ---------- данные тайтла ----------

def _year(media: dict) -> str | None:
    text = media.get("releaseDateString") or media.get("releaseDate") or ""
    match = re.search(r"\d{4}", str(text))
    return match.group(0) if match else None


def card(media: dict) -> dict:
    """Короткая карточка для списков: из ответа поиска, похожих или карточки тайтла."""
    rating = (media.get("rating") or {}).get("average")
    return {
        "slug": media["slug_url"],
        "title": media.get("rus_name") or media.get("name") or media["slug_url"],
        "original": media.get("name"),
        "cover": f"/api/cover/{media['slug_url']}",
        "type": (media.get("type") or {}).get("label"),
        "year": _year(media),
        "rating": float(rating) if rating else None,
        "votes": (media.get("rating") or {}).get("votes"),
        "age": (media.get("ageRestriction") or {}).get("label"),
        "url": READING_URL.format(slug=media["slug_url"]),
    }


def features(details: dict) -> list[str]:
    """Жанры и теги без спойлерных: их нельзя показывать в «совпало»."""
    tags = [
        t["name"]
        for t in details.get("tags") or []
        if not t.get("is_media_spoiler") and not t.get("is_general_spoiler")
    ]
    return [g["name"] for g in details.get("genres") or []] + tags


# ---------- метч ----------

def match(feats: list[str], weights: dict[str, float]) -> dict:
    """Процент метча и разбор «совпало / может не зайти» по весам тегов пользователя."""
    known = [(f, weights[f]) for f in dict.fromkeys(feats) if f in weights]
    raw = sum(w for _, w in known)
    pct = round(50 + 49 * math.tanh(raw * 1.5))
    good = [f for f, w in sorted(known, key=lambda x: -x[1]) if w > 0.02][:4]
    bad = [f for f, w in sorted(known, key=lambda x: x[1]) if w < -0.02][:3]
    return {"pct": max(1, min(99, pct)), "good": good, "bad": bad}


# ---------- пользователь ----------

class Users:
    """Импорт библиотеки MangaLib в фоне и хранение профиля вкуса в data/users."""

    def __init__(self, root: Path, client_factory):
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        self.client_factory = client_factory
        self.jobs: dict[str, dict] = {}
        self.lock = threading.Lock()

    def _file(self, user: str) -> Path:
        return self.root / f"{user.replace(':', '_')}.json"

    def load(self, user: str | None) -> dict | None:
        if not user:
            return None
        path = self._file(user)
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def feed(self, user: str) -> dict | None:
        """Лента профиля; у профилей, привязанных до ленты, досчитываем и сохраняем."""
        data = self.load(user)
        if data is None:
            return None
        if "feed" not in data:
            data["feed"] = feed(self.client_factory, data)
            self._file(user).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return data["feed"]

    def status(self, user: str) -> dict:
        with self.lock:
            job = self.jobs.get(user)
        if job and job["stage"] != "done":
            return dict(job)
        data = self.load(user)
        if data:
            return {"stage": "done", "summary": data["summary"]}
        return {"stage": "none"}

    def start(self, user_id: int) -> str:
        user = f"mangalib:{user_id}"
        with self.lock:
            job = self.jobs.get(user)
            if job and job["stage"] not in ("done", "error"):
                return user
            self.jobs[user] = {"stage": "list", "done": 0, "total": 0}
        threading.Thread(target=self._run, args=(user, user_id), daemon=True).start()
        return user

    def _set(self, user: str, **fields) -> None:
        with self.lock:
            self.jobs[user].update(fields)

    def _run(self, user: str, user_id: int) -> None:
        try:
            self.save(user, self.import_library(user, user_id))
            self._set(user, stage="done")
        except urllib.error.HTTPError as error:
            message = "Профиль не найден" if error.code == 404 else f"MangaLib ответил {error.code}"
            self._set(user, stage="error", error=message)
        except Exception as error:  # сеть, таймаут: показываем коротко, без трейсбека
            self._set(user, stage="error", error=f"Не получилось загрузить: {type(error).__name__}")

    def import_library(self, user: str, user_id: int) -> list[Title]:
        client = self.client_factory()
        bookmarks = []
        for status in STATUSES:
            bookmarks += client.bookmarks(user_id, status)
        if not bookmarks:
            raise LookupError("пустая библиотека")
        self._set(user, stage="details", total=len(bookmarks))
        # Карточки грузим в несколько потоков: по одному выходит ~1,3 с на тайтл.
        titles = []
        slugs = [b["media"]["slug_url"] for b in bookmarks]
        for start in range(0, len(slugs), 20):
            chunk = details_many(self.client_factory, slugs[start:start + 20])
            titles += [to_title(b, d) for b, d in zip(bookmarks[start:start + 20], chunk)]
            self._set(user, done=len(titles))
        self._set(user, stage="picks")
        return titles

    def save(self, user: str, titles: list[Title]) -> dict:
        profile = build_taste_profile(titles)
        weights = {s["tag"]: s["score"] for s in profile["all_tag_scores"]}
        library = {t.slug_url: t.status for t in titles}
        lists = {name: [] for name in ("reading", "planned", "completed", "dropped", "favorite")}
        for t in titles:
            if t.status in lists:
                lists[t.status].append({"slug": t.slug_url, "title": t.rus_name or t.name, "cover": f"/api/cover/{t.slug_url}"})
        data = {
            "user": user,
            "updated": int(time.time()),
            "weights": weights,
            "library": library,
            "lists": lists,
            "summary": {
                "total": len(titles),
                "counts": {k: len(v) for k, v in lists.items()},
                "likes": [s["tag"] for s in profile["likes"][:6]],
                "dislikes": [s["tag"] for s in profile["dislikes"][:6]],
                "genres": genre_share(titles),
            },
            "seeds": seeds(titles),
        }
        data["picks"] = picks(self.client_factory, data)
        data["feed"] = feed(self.client_factory, data)
        self._file(user).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return data


def genre_share(titles: list[Title], top: int = 4) -> list[dict]:
    """В какой доле дочитанного есть жанр: для полоски «Мой вкус»."""
    liked = [t for t in titles if t.status in POSITIVE and t.genres]
    counts: dict[str, int] = {}
    for t in liked:
        for g in t.genres:
            counts[g] = counts.get(g, 0) + 1
    total = len(liked) or 1
    best = sorted(counts.items(), key=lambda kv: -kv[1])[:top]
    return [{"name": g, "pct": round(100 * n / total)} for g, n in best]


def seeds(titles: list[Title]) -> list[dict]:
    """Любимые тайтлы, от которых строится подбор: сначала «любимое», потом по оценке сайта."""
    liked = [t for t in titles if t.status in POSITIVE and not t.details_missing]
    liked.sort(key=lambda t: (t.status != "favorite", -(t.rating or 0)))
    return [{"slug": t.slug_url, "title": t.rus_name or t.name} for t in liked[:PICK_SEEDS]]


# ---------- обложки ----------
# CDN MangaLib (cover.cdnlibs.org) отдаёт 403 и серверу, и браузеру по прямой ссылке.
# Обложки берём с Shikimori: ищем тайтл по названию, картинки там открыты.

SHIKI = "https://shikimori.io"
_cover_lock = threading.Lock()


def _norm(text: str | None) -> str:
    return re.sub(r"[^\w]+", "", (text or "").lower())


def shikimori_cover(details: dict, fetch) -> str | None:
    """Обложка с Shikimori для тайтла MangaLib. fetch(url) -> JSON (подменяется в тестах)."""
    names = [details.get("name"), details.get("eng_name")]
    rus = _norm(details.get("rus_name"))
    for name in filter(None, dict.fromkeys(names)):
        found = fetch(f"{SHIKI}/api/mangas?limit=5&search={urllib.parse.quote(name)}") or []
        for item in found:
            if _norm(item.get("name")) in {_norm(n) for n in names if n} or (rus and _norm(item.get("russian")) == rus):
                path = (item.get("image") or {}).get("original")
                if path and "missing" not in path:
                    return SHIKI + path
    return None


class Covers:
    """slug MangaLib -> адрес обложки на Shikimori, с кешем в файле."""

    def __init__(self, path: Path, fetch):
        self.path, self.fetch = path, fetch
        self.map: dict[str, str | None] = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}

    def get(self, slug: str, details: dict | None) -> str | None:
        if slug in self.map:
            return self.map[slug]
        url = shikimori_cover(details, self.fetch) if details else None
        with _cover_lock:
            self.map[slug] = url
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.map, ensure_ascii=False), encoding="utf-8")
        return url


# ---------- MangaLib ----------

def details_many(factory, slugs: list[str]) -> list[dict | None]:
    """Карточки нескольких тайтлов параллельно: у каждого потока свой клиент со своей паузой."""
    local = threading.local()

    def fetch(slug: str) -> dict | None:
        if not hasattr(local, "client"):
            local.client = factory()
        return local.client.details(slug)

    with ThreadPoolExecutor(WORKERS) as pool:
        return list(pool.map(fetch, slugs))


def search(client: MangaLibClient, q: str) -> list[dict]:
    data = client._get("manga", [("q", q), ("site_id[]", "1")]).get("data", [])
    return [card(m) for m in data[:12]]


def similar_raw(client: MangaLibClient, slug: str) -> list[dict]:
    """Блок «Похожие» с MangaLib: читатели сами связывают тайтлы и голосуют за связь."""
    cache = client.cache_dir / "similar" / f"{slug}.json" if client.cache_dir else None
    if cache and cache.exists():
        return _merge(json.loads(cache.read_text(encoding="utf-8")))
    try:
        data = client._get(f"manga/{urllib.parse.quote(slug)}/similar").get("data", [])
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return []
        raise
    items = [
        {
            "media": item["media"],
            "reason": item.get("similar"),
            "votes": (item.get("votes") or {}).get("up", 0) - (item.get("votes") or {}).get("down", 0),
        }
        for item in data
        if item.get("media")
    ]
    if cache:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    return _merge(items)


def _merge(items: list[dict]) -> list[dict]:
    """Один тайтл бывает связан несколько раз («по сюжету», «по рисовке»): склеиваем."""
    merged: dict[str, dict] = {}
    for item in items:
        slug = item["media"]["slug_url"]
        if slug in merged:
            entry = merged[slug]
            entry["votes"] += item["votes"]
            if item["reason"] and item["reason"].lower() not in (entry["reason"] or "").lower():
                entry["reason"] = f"{entry['reason']}, {item['reason'].lower()}" if entry["reason"] else item["reason"]
        else:
            merged[slug] = dict(item)
    return sorted(merged.values(), key=lambda i: -i["votes"])


def similar(factory, slug: str, user: dict | None) -> list[dict]:
    weights = (user or {}).get("weights", {})
    library = (user or {}).get("library", {})
    items = similar_raw(factory(), slug)[:SIMILAR_LIMIT]
    out = []
    for item, details in zip(items, details_many(factory, [i["media"]["slug_url"] for i in items])):
        if details is None:  # 18+ и скрытое без токена не отдаются
            continue
        feats = features(details)
        entry = card(details) | {
            "reason": item["reason"],
            "votes_similar": item["votes"],
            "tags": feats[:12],
            "in_library": library.get(details["slug_url"]),
        }
        if weights:
            entry["match"] = match(feats, weights)
        out.append(entry)
    if weights:
        out.sort(key=lambda e: -e["match"]["pct"])
    return out


def title(client: MangaLibClient, slug: str, user: dict | None) -> dict | None:
    details = client.details(slug)
    if details is None:
        return None
    feats = features(details)
    result = card(details) | {
        "summary": _summary_text(details.get("summary")),
        "genres": [g["name"] for g in details.get("genres") or []],
        "tags": feats,
        "status": (details.get("status") or {}).get("label"),
        "in_library": (user or {}).get("library", {}).get(slug),
        "similar": [card(i["media"]) | {"reason": i["reason"]} for i in similar_raw(client, slug)[:8]],
    }
    if user and user.get("weights"):
        result["match"] = match(feats, user["weights"])
        result["close_to"] = close_to(client, slug, user)
    return result


def close_to(client: MangaLibClient, slug: str, user: dict) -> list[dict]:
    """Какие из твоих дочитанных тайтлов ссылаются на этот в «Похожих»."""
    found = []
    for seed in user.get("seeds", []):
        cache = client.cache_dir / "similar" / f"{seed['slug']}.json" if client.cache_dir else None
        if cache and cache.exists() and any(
            i["media"]["slug_url"] == slug for i in json.loads(cache.read_text(encoding="utf-8"))
        ):
            found.append(seed)
    return found[:2]


def _pool(client: MangaLibClient, seeds: list[dict], library: dict, per_seed: int) -> dict[str, dict]:
    """Соседи тайтлов-«семян» по «Похожим» MangaLib, без того, что уже есть в библиотеке."""
    pool: dict[str, dict] = {}
    for seed in seeds:
        for item in similar_raw(client, seed["slug"])[:per_seed]:
            slug = item["media"]["slug_url"]
            if slug in library:
                continue
            entry = pool.setdefault(slug, {"votes": 0, "because": []})
            entry["votes"] += max(item["votes"], 1)
            if seed.get("title") and len(entry["because"]) < 2:
                entry["because"].append(seed["title"])
    return pool


def picks(factory, user: dict) -> list[dict]:
    """10 тайтлов: соседи твоих любимых по «Похожим», которых нет в библиотеке, по метчу."""
    library, weights = user["library"], user["weights"]
    pool = _pool(factory(), user["seeds"], library, 15)
    ranked = sorted(pool.items(), key=lambda kv: -kv[1]["votes"])[:PICK_POOL]
    result = []
    for (slug, info), details in zip(ranked, details_many(factory, [slug for slug, _ in ranked])):
        if details is None:
            continue
        m = match(features(details), weights)
        score = m["pct"] + 8 * math.log1p(info["votes"]) / math.log(50)
        result.append(card(details) | {"match": m, "because": info["because"], "_score": score})
    result.sort(key=lambda e: -e["_score"])
    for entry in result:
        entry.pop("_score")
    return result[:PICKS]


# ---------- лента и игры ----------
# Временные правила: «Для тебя» — соседи любимого по метчу, «Жемчужины» — высокая оценка
# при малом числе голосов, игры — самые известные тайтлы пула. Подстроим, когда будут ответы.

STARTER = [  # без профиля лента и игры строятся от известных тайтлов
    "31604--sousou-no-frieren", "293--vinland-saga", "3595--kimetsu-no-yaiba", "4464--jujutsu-kaisen",
    "7965--chainsaw-man", "206--one-piece", "6478--the-beginning-after-the-end", "34466--jeonjijeog-dogja-sijeom_",
    "89959--yeokdagp-yeongji-sulgyesa", "29759--oshi-no-ko", "706--onepunchman", "733--boku_no_hero_academia",
]
FEED_POOL = 80
FEED_SIZE = 40
GEM_RATING = 8.5
GEM_VOTES = 3000
SWIPES = 50


def feed(factory, user: dict | None) -> dict:
    """Пул для ленты и игр: «Для тебя», «Жемчужины» и карточки для свайпов."""
    if user:
        seeds_, library, weights = user["seeds"], user["library"], user["weights"]
    else:
        seeds_, library, weights = [{"slug": s} for s in STARTER], {}, {}
    pool = _pool(factory(), seeds_, library, 25)
    ranked = sorted(pool.items(), key=lambda kv: -kv[1]["votes"])[:FEED_POOL]
    items = []
    for (slug, info), details in zip(ranked, details_many(factory, [slug for slug, _ in ranked])):
        if details is None:
            continue
        feats = features(details)
        entry = card(details) | {"tags": feats[:8], "because": info["because"], "_votes": info["votes"]}
        if weights:
            entry["match"] = match(feats, weights)
        items.append(entry)

    def score(e: dict) -> float:
        return (e["match"]["pct"] if weights else 50) + 8 * math.log1p(e["_votes"]) / math.log(50)

    for_you = sorted(items, key=lambda e: -score(e))[:FEED_SIZE]
    gems = [e for e in items if (e["rating"] or 0) >= GEM_RATING and (e["votes"] or 0) < GEM_VOTES]
    gems.sort(key=lambda e: -(e["match"]["pct"] if weights else e["rating"]))
    swipe = sorted(items, key=lambda e: -(e["votes"] or 0))[:SWIPES]
    if not user:  # сами стартовые тайтлы известнее соседей: с них игра и начинается
        starters = [d for d in details_many(factory, STARTER) if d]
        swipe = [card(d) | {"tags": features(d)[:8], "because": []} for d in starters] + swipe
        swipe = list({e["slug"]: e for e in reversed(swipe)}.values())[::-1]
    clean = lambda rows: [{k: v for k, v in e.items() if k != "_votes"} for e in rows]
    return {"for_you": clean(for_you), "gems": clean(gems[:FEED_SIZE]), "swipe": clean(swipe)}


def cached(path: Path, max_age: float, compute):
    """Результат compute(), сохранённый в файл на max_age секунд."""
    if path.exists() and time.time() - path.stat().st_mtime < max_age:
        return json.loads(path.read_text(encoding="utf-8"))
    data = compute()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


# ---------- коллекции MangaLib ----------
# Подборки читателей; берём через тот же api.lib.social.

LIB_SOCIAL = "https://api.lib.social/api"  # = ingest.mangalib.API_BASE
COLLECTION_PAGES = 3
COLLECTIONS = 12


def collection_items(data: dict) -> list[dict]:
    """Тайтлы коллекции из её блоков, без повторов."""
    seen, out = set(), []
    for block in data.get("blocks") or []:
        for item in block.get("items") or []:
            media = item.get("related") or {}
            if item.get("item_type") == "manga" and media.get("slug_url") and media["slug_url"] not in seen:
                seen.add(media["slug_url"])
                out.append(card(media))
    return out


def collections(fetch) -> list[dict]:
    """Самые одобряемые свежие коллекции тайтлов, без 18+. fetch(url) -> JSON."""
    found = []
    for page in range(1, COLLECTION_PAGES + 1):
        found += fetch(f"{LIB_SOCIAL}/collections?site_id[]=1&page={page}").get("data", [])
    found = [c for c in found if c.get("type") == "titles" and not c.get("adult") and not c.get("private")]
    found.sort(key=lambda c: -((c.get("votes") or {}).get("up", 0) - (c.get("votes") or {}).get("down", 0)))
    out = []
    for c in found[:COLLECTIONS]:
        data = fetch(f"{LIB_SOCIAL}/collections/{c['id']}").get("data", {})
        items = collection_items(data)
        if len(items) < 4:
            continue
        out.append({
            "id": c["id"],
            "name": c["name"].strip(),
            "description": _summary_text(data.get("description")),
            "count": len(items),
            "likes": (c.get("votes") or {}).get("up", 0),
            "views": c.get("views"),
            "spoiler": bool(c.get("spoiler")),
            "url": f"https://mangalib.org/ru/collections/{c['id']}",
            "items": items,
        })
    return out
