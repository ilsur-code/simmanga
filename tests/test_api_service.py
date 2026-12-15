"""Тесты логики сайта (api/service.py) без сети: MangaLib подменён заглушкой."""

import tempfile
import unittest
from pathlib import Path

from api import service
from ingest.mangalib import Title


def media(slug, name, tags=(), genres=(), rating="9.0", spoiler=()):
    return {
        "slug_url": slug,
        "name": name,
        "rus_name": name,
        "cover": {"default": f"https://cover.example/{slug}.jpg"},
        "type": {"label": "Манга"},
        "releaseDateString": "2015 г.",
        "rating": {"average": rating, "votes": 1000},
        "genres": [{"name": g} for g in genres],
        "tags": [{"name": t, "is_media_spoiler": t in spoiler, "is_general_spoiler": False} for t in tags],
    }


class FakeClient:
    """Отвечает как MangaLibClient: details() и _get() для похожих."""

    def __init__(self, titles: dict, similar: dict, cache_dir: Path | None = None):
        self.titles, self.similar_map, self.cache_dir = titles, similar, cache_dir

    def details(self, slug):
        return self.titles.get(slug)

    def _get(self, path, params=None):
        slug = path.split("/")[1]
        return {"data": self.similar_map.get(slug, [])}


def link(m, reason, up, down=0):
    return {"media": m, "similar": reason, "votes": {"up": up, "down": down}}


class MatchTest(unittest.TestCase):
    def test_liked_tags_raise_match_and_go_to_good(self):
        weights = {"Драма": 0.4, "Фэнтези": -0.3, "Спорт": 0.0}
        m = service.match(["Драма", "Фэнтези", "Спорт"], weights)
        self.assertEqual(m["good"], ["Драма"])
        self.assertEqual(m["bad"], ["Фэнтези"])
        self.assertGreater(m["pct"], 50)

    def test_no_known_tags_is_neutral(self):
        self.assertEqual(service.match(["Неизвестно"], {"Драма": 0.4})["pct"], 50)

    def test_pct_stays_in_range(self):
        self.assertLessEqual(service.match(["a"], {"a": 100})["pct"], 99)
        self.assertGreaterEqual(service.match(["a"], {"a": -100})["pct"], 1)


class FeaturesTest(unittest.TestCase):
    def test_spoiler_tags_are_dropped(self):
        d = media("1--a", "A", tags=["Смерть героя", "Драма"], genres=["Сэйнэн"], spoiler=("Смерть героя",))
        self.assertEqual(service.features(d), ["Сэйнэн", "Драма"])


class SimilarTest(unittest.TestCase):
    def setUp(self):
        a = media("1--a", "A", tags=["Драма"])
        b = media("2--b", "B", tags=["Драма"])
        c = media("3--c", "C", tags=["Фэнтези"])
        hidden = media("4--hidden", "Hidden")
        titles = {m["slug_url"]: m for m in (a, b, c)}  # 4--hidden отдаёт 404, как 18+ без токена
        similar = {"1--a": [link(c, "Схож по сюжету", 50), link(b, "Схож по рисовке", 5), link(b, "Схож по жанрам", 3), link(hidden, "Схож по сюжету", 99)]}
        self.client = FakeClient(titles, similar)

    def test_duplicates_are_merged_and_hidden_skipped(self):
        items = service.similar(lambda: self.client, "1--a", None)
        self.assertEqual([i["slug"] for i in items], ["3--c", "2--b"])
        self.assertEqual(items[1]["votes_similar"], 8)
        self.assertEqual(items[1]["reason"], "Схож по рисовке, схож по жанрам")

    def test_with_user_sorted_by_match(self):
        user = {"weights": {"Драма": 0.5, "Фэнтези": -0.5}, "library": {"2--b": "completed"}}
        items = service.similar(lambda: self.client, "1--a", user)
        self.assertEqual(items[0]["slug"], "2--b")
        self.assertEqual(items[0]["in_library"], "completed")
        self.assertIn("match", items[0])


class UsersTest(unittest.TestCase):
    def test_save_builds_lists_seeds_and_picks_without_library_titles(self):
        liked = media("10--liked", "Любимое", tags=["Драма"])
        new = media("11--new", "Новое", tags=["Драма"])
        owned = media("12--owned", "Уже есть", tags=["Драма"])
        client = FakeClient({m["slug_url"]: m for m in (liked, new, owned)}, {"10--liked": [link(new, "Схож по сюжету", 10), link(owned, "Схож по сюжету", 20)]})
        titles = [Title(slug_url="10--liked", name="Любимое", rus_name="Любимое", type="Манга", status="completed", tags=["Драма"], rating=9.0)]
        titles += [Title(slug_url=f"{i}--d", name=f"D{i}", rus_name=None, type="Манга", status="dropped", tags=["Фэнтези"]) for i in range(20, 29)]
        titles += [Title(slug_url=f"{i}--c", name=f"C{i}", rus_name=None, type="Манга", status="completed", tags=["Драма"]) for i in range(30, 38)]
        titles.append(Title(slug_url="12--owned", name="Уже есть", rus_name=None, type="Манга", status="planned"))
        with tempfile.TemporaryDirectory() as tmp:
            users = service.Users(Path(tmp), lambda: client)
            data = users.save("mangalib:1", titles)
            self.assertEqual(data["summary"]["counts"]["dropped"], 9)
            self.assertEqual(data["seeds"][0]["slug"], "10--liked")
            self.assertEqual([p["slug"] for p in data["picks"]], ["11--new"])
            self.assertEqual(data["picks"][0]["because"], ["Любимое"])
            self.assertEqual(users.status("mangalib:1")["stage"], "done")


class FeedTest(unittest.TestCase):
    def test_gems_are_rare_and_well_rated_and_library_is_skipped(self):
        seed = media("1--seed", "Семя", tags=["Драма"])
        gem = media("2--gem", "Жемчужина", tags=["Драма"], rating="9.2") | {"rating": {"average": "9.2", "votes": 300}}
        hit = media("3--hit", "Хит", tags=["Драма"], rating="9.5") | {"rating": {"average": "9.5", "votes": 90000}}
        owned = media("4--owned", "Уже есть")
        client = FakeClient(
            {m["slug_url"]: m for m in (seed, gem, hit, owned)},
            {"1--seed": [link(gem, "По сюжету", 5), link(hit, "По жанрам", 50), link(owned, "По жанрам", 9)]},
        )
        user = {"seeds": [{"slug": "1--seed", "title": "Семя"}], "library": {"4--owned": "planned"}, "weights": {"Драма": 0.3}}
        data = service.feed(lambda: client, user)
        self.assertEqual({e["slug"] for e in data["for_you"]}, {"2--gem", "3--hit"})
        self.assertEqual([e["slug"] for e in data["gems"]], ["2--gem"])
        self.assertEqual(data["swipe"][0]["slug"], "3--hit")
        self.assertEqual(data["for_you"][0]["because"], ["Семя"])
        self.assertNotIn("_votes", data["for_you"][0])


class CollectionsTest(unittest.TestCase):
    def test_skips_adult_and_small_and_dedupes_items(self):
        items = [{"item_type": "manga", "related": media(f"{i}--t", f"T{i}")} for i in range(5)]
        pages = {
            "page=1": {"data": [
                {"id": 1, "name": " Хорошая ", "type": "titles", "votes": {"up": 10, "down": 0}},
                {"id": 2, "name": "18+", "type": "titles", "adult": True, "votes": {"up": 99, "down": 0}},
                {"id": 3, "name": "Мало", "type": "titles", "votes": {"up": 5, "down": 0}},
                {"id": 4, "name": "Персонажи", "type": "character", "votes": {"up": 50, "down": 0}},
            ]},
            "collections/1": {"data": {"blocks": [{"items": items}, {"items": items[:2]}]}},
            "collections/3": {"data": {"blocks": [{"items": items[:2]}]}},
        }

        def fetch(url):
            return next((v for k, v in pages.items() if url.endswith(k) or f"{k}" in url), {"data": []})

        found = service.collections(fetch)
        self.assertEqual([c["name"] for c in found], ["Хорошая"])
        self.assertEqual(found[0]["count"], 5)


class CoverTest(unittest.TestCase):
    def test_takes_shikimori_cover_only_for_matching_name(self):
        found = [
            {"name": "Vinland Saga Sequel", "russian": "Другое", "image": {"original": "/system/mangas/original/1.jpg"}},
            {"name": "Vinland Saga", "russian": "Сага о Винланде", "image": {"original": "/system/mangas/original/642.jpg"}},
        ]
        details = {"name": "Vinland Saga", "rus_name": "Сага о Винланде"}
        self.assertEqual(service.shikimori_cover(details, lambda url: found), "https://shikimori.io/system/mangas/original/642.jpg")

    def test_no_match_or_missing_image_gives_none(self):
        found = [{"name": "Vinland Saga", "image": {"original": "/assets/globals/missing_original.jpg"}}]
        self.assertIsNone(service.shikimori_cover({"name": "Vinland Saga"}, lambda url: found))
        self.assertIsNone(service.shikimori_cover({"name": "Nothing"}, lambda url: []))


if __name__ == "__main__":
    unittest.main()
