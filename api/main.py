"""HTTP API для сайта: тонкая обёртка над api/service.py.

Запуск: uvicorn api.main:app --port 8000
Сайт (web/) ходит сюда через /api/... (rewrites в web/next.config.ts).
"""

from __future__ import annotations

import logging
import os
import re
import urllib.error
from pathlib import Path

import json
import time
import urllib.request

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

from api import service
from ingest.mangalib import MangaLibClient, parse_user_id

DATA = Path(os.environ.get("SIMMANGA_DATA", "data"))
CACHE = DATA / "cache" / "mangalib"


def client() -> MangaLibClient:
    return MangaLibClient(cache_dir=CACHE)


app = FastAPI(title="simmanga")
log = logging.getLogger("simmanga")
users = service.Users(DATA / "users", client)
_shiki_last = [0.0]


def shiki_fetch(url: str):
    """Запрос к API Shikimori: не чаще 3 раз в секунду (их лимит — 5)."""
    wait = 0.35 - (time.monotonic() - _shiki_last[0])
    if wait > 0:
        time.sleep(wait)
    request = urllib.request.Request(url, headers={"User-Agent": "simmanga/0.1 (+https://github.com/ilsur-code/simmanga)"})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return json.load(response)
    finally:
        _shiki_last[0] = time.monotonic()


covers = service.Covers(DATA / "cache" / "shikimori_covers.json", shiki_fetch)
USER_RE = re.compile(r"^mangalib:\d+$")
SLUG_RE = re.compile(r"^\d+--[\w-]+$")


def _user(user: str | None) -> dict | None:
    if user and not USER_RE.match(user):
        raise HTTPException(400, "user должен быть вида mangalib:<id>")
    return users.load(user)


def _slug(slug: str) -> str:
    if not SLUG_RE.match(slug):
        raise HTTPException(400, "Неверный адрес тайтла")
    return slug


def _upstream(call):
    """Сбой сети к MangaLib повторяем один раз, потом отдаём 502:
    сайт покажет экран «не получилось загрузить» с кнопкой «Повторить»."""
    for attempt in (1, 2):
        try:
            return call()
        except urllib.error.HTTPError as error:
            if error.code < 500 or attempt == 2:
                log.warning("MangaLib %s", error)
                raise HTTPException(502, "MangaLib не отвечает") from error
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            log.warning("MangaLib %r", error)
            if attempt == 2:
                raise HTTPException(502, "MangaLib не отвечает") from error


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/search")
def search(q: str = Query(min_length=2, max_length=80)):
    return {"items": _upstream(lambda: service.search(client(), q))}


@app.get("/similar/{slug}")
def similar(slug: str, user: str | None = None):
    slug, profile = _slug(slug), _user(user)
    base = _upstream(lambda: client().details(slug))
    if base is None:
        raise HTTPException(404, "Тайтл не найден")
    items = _upstream(lambda: service.similar(client, slug, profile))
    return {"base": service.card(base), "items": items}


@app.get("/title/{slug}")
def title(slug: str, user: str | None = None):
    slug, profile = _slug(slug), _user(user)
    result = _upstream(lambda: service.title(client(), slug, profile))
    if result is None:
        raise HTTPException(404, "Тайтл не найден")
    return result


@app.get("/cover/{slug}")
def cover(slug: str):
    """Редирект на обложку с Shikimori; 404 — сайт покажет плашку с буквой."""
    slug = _slug(slug)
    try:
        url = covers.get(slug, client().details(slug))
    except (urllib.error.URLError, TimeoutError, ConnectionError):
        url = None
    if not url:
        raise HTTPException(404, "Нет обложки")
    return RedirectResponse(url, status_code=302, headers={"Cache-Control": "public, max-age=604800"})


def lib_social(url: str):
    request = urllib.request.Request(url, headers={"Site-Id": "1", "Accept": "application/json", "User-Agent": "simmanga/0.1"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


FEED_KINDS = ("for_you", "gems", "swipe")


def _feed(user: str | None) -> dict:
    if user:
        _user(user)
        data = _upstream(lambda: users.feed(user))
        if data is not None:
            return data
    return _upstream(lambda: service.cached(DATA / "cache" / "feed_starter.json", 86400, lambda: service.feed(client, None)))


@app.get("/feed")
def feed(kind: str = "for_you", user: str | None = None):
    if kind not in FEED_KINDS:
        raise HTTPException(400, "kind: for_you, gems или swipe")
    return {"items": _feed(user)[kind], "personal": bool(user and users.load(user))}


def _collections() -> list[dict]:
    return _upstream(lambda: service.cached(DATA / "cache" / "collections.json", 86400, lambda: service.collections(lib_social)))


@app.get("/collections")
def collections():
    """Без полных списков: обложки для превью и адреса тайтлов, чтобы сайт посчитал «новых для тебя»."""
    return {"items": [
        {k: v for k, v in c.items() if k != "items"} | {"covers": c["items"][:4], "slugs": [i["slug"] for i in c["items"]]}
        for c in _collections()
    ]}


@app.get("/collection/{cid}")
def collection(cid: int):
    found = next((c for c in _collections() if c["id"] == cid), None)
    if found is None:
        raise HTTPException(404, "Коллекция не найдена")
    return found


class Link(BaseModel):
    url: str


@app.post("/profile")
def link_profile(body: Link):
    try:
        user_id = parse_user_id(body.url)
    except ValueError as error:
        raise HTTPException(400, "Это не похоже на ссылку на профиль MangaLib") from error
    return {"user": users.start(user_id)}


@app.get("/profile/{user}")
def profile(user: str):
    if not USER_RE.match(user):
        raise HTTPException(400, "user должен быть вида mangalib:<id>")
    status = users.status(user)
    if status["stage"] == "done":
        data = users.load(user)
        return status | {"lists": data["lists"], "picks": data["picks"], "updated": data["updated"]}
    return status
