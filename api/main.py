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

from fastapi import FastAPI, HTTPException, Query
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
