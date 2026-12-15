"""Снимок данных для демо-версии сайта без сервера (web/src/demo/data.json).

Берёт ответы API для одного профиля: профиль, «похожее» для недавних и подборки,
страницы тайтлов из этих списков. Обложки сразу подставляются адресами Shikimori.

    python -m api.snapshot mangalib:346151
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from api.main import app, covers

OUT = Path("web/src/demo/data.json")
EXTRA = ["293--vinland-saga", "31604--sousou-no-frieren"]
DEMO_COLLECTION_ITEMS = 24  # в демо из каждой коллекции берём начало, чтобы снимок был лёгким


def main(user: str) -> int:
    api = TestClient(app)

    def get(path: str):
        r = api.get(path)
        return r.json() if r.status_code == 200 else None

    profile = get(f"/profile/{user}")
    if not profile or profile.get("stage") != "done":
        print("Профиль не загружен: сначала привяжи его на сайте", file=sys.stderr)
        return 1
    feed = {kind: get(f"/feed?kind={kind}&user={user}") for kind in ("for_you", "gems", "swipe")}
    collections = get("/collections")
    collection = {}
    for c in collections["items"]:
        full = get(f"/collection/{c['id']}")
        collection[str(c["id"])] = full | {"items": full["items"][:DEMO_COLLECTION_ITEMS]}
    lists = profile["lists"]
    roots = [t["slug"] for t in (lists["reading"] + lists["completed"])[:4]]
    roots += [p["slug"] for p in profile["picks"]] + EXTRA
    feed_slugs = [i["slug"] for r in feed.values() for i in r["items"]]
    similar, titles = {}, {}
    for slug in dict.fromkeys(roots):
        print("похожее", slug, file=sys.stderr)
        similar[slug] = get(f"/similar/{slug}?user={user}")
    for slug in dict.fromkeys(roots + feed_slugs + [i["slug"] for r in similar.values() if r for i in r["items"]]):
        titles[slug] = get(f"/title/{slug}?user={user}")
    data = {
        "user": user, "profile": profile, "similar": similar, "title": {k: v for k, v in titles.items() if v},
        "feed": feed, "collections": collections, "collection": collection,
    }

    def fix(node):
        if isinstance(node, dict):
            for k, v in node.items():
                if k == "cover" and isinstance(v, str) and v.startswith("/api/cover/"):
                    slug = v.rsplit("/", 1)[1]
                    api.get(v.removeprefix("/api"), follow_redirects=False)
                    node[k] = covers.map.get(slug)
                else:
                    fix(v)
        elif isinstance(node, list):
            for v in node:
                fix(v)

    fix(data)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{OUT}: {len(collection)} коллекций, {len(similar)} похожих, {len(data['title'])} тайтлов, {OUT.stat().st_size // 1024} КБ", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else "mangalib:346151"))
