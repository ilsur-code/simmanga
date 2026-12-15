"""Общий формат списков с разных сайтов и общий HTTP-клиент.

Каждый импорт (Shikimori, AniList, MyAnimeList) превращает список пользователя
в Entry. У Entry те же поля, которых ждёт recs.profile, поэтому профиль вкуса
строится по любому источнику или по их смеси.
"""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass, field
from pathlib import Path

USER_AGENT = "simmanga/0.1 (+https://github.com/ilsur-code/simmanga)"

# Общие статусы. Аниме в процессе = "watching", манга в процессе = "reading".
STATUSES = ("reading", "watching", "planned", "completed", "dropped", "on_hold")


class SourceError(RuntimeError):
    """Понятная пользователю ошибка: нет такого профиля, список закрыт и т. п."""


@dataclass
class Entry:
    source: str  # shikimori, anilist, mal
    source_id: str  # id тайтла на этом сайте
    kind: str  # anime или manga
    name: str
    status: str  # один из STATUSES
    rus_name: str | None = None
    eng_name: str | None = None
    type: str | None = None  # tv, movie, manga, manhwa, manhua, light_novel...
    score: float | None = None  # оценка пользователя, 1–10
    favorite: bool = False
    progress: int | None = None  # просмотрено серий или прочитано глав
    url: str | None = None
    cover: str | None = None
    genres: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    rating: float | None = None  # средняя оценка на сайте, 0–10
    year: str | None = None
    summary: str | None = None
    mal_id: int | None = None  # общий ключ: по нему склеиваются тайтлы с разных сайтов
    details_missing: bool = False

    @property
    def slug_url(self) -> str:
        return f"{self.source}:{self.kind}:{self.source_id}"


def progress_status(kind: str) -> str:
    return "watching" if kind == "anime" else "reading"


def strip_html(text: str | None) -> str | None:
    if not text:
        return None
    text = re.sub(r"<br\s*/?>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\[[^\]]+\]", "", text)  # BB-коды Shikimori: [character=1]...[/character]
    return text.strip() or None


def as_int(value: object) -> int | None:
    try:
        return int(value) if value not in (None, "", 0, "0") else None
    except (TypeError, ValueError):
        return None


class HttpClient:
    """JSON по HTTP с паузой между запросами и повтором при 429."""

    def __init__(self, pause: float = 0.5, headers: dict[str, str] | None = None):
        self.pause = pause
        self.headers = {"Accept": "application/json", "User-Agent": USER_AGENT} | (headers or {})
        self._last_request = 0.0

    def request(self, url: str, body: dict | None = None, retries: int = 3) -> object:
        data = json.dumps(body).encode() if body is not None else None
        headers = dict(self.headers)
        if data is not None:
            headers["Content-Type"] = "application/json"
        for attempt in range(retries + 1):
            wait = self.pause - (time.monotonic() - self._last_request)
            if wait > 0:
                time.sleep(wait)
            req = urllib.request.Request(url, data=data, headers=headers)
            try:
                with urllib.request.urlopen(req, timeout=30) as response:
                    return json.load(response)
            except urllib.error.HTTPError as error:
                if error.code == 429 and attempt < retries:
                    retry_after = error.headers.get("Retry-After")
                    time.sleep(float(retry_after) if retry_after and retry_after.isdigit() else 5)
                    continue
                raise
            finally:
                self._last_request = time.monotonic()
        raise AssertionError("unreachable")


def save_entries(entries: list[Entry], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps([asdict(e) for e in entries], ensure_ascii=False, indent=1), encoding="utf-8"
    )


def load_entries(path: Path) -> list[Entry]:
    return [Entry(**item) for item in json.loads(path.read_text(encoding="utf-8"))]
