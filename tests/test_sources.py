import unittest

from ingest import anilist, mal, shikimori
from ingest.__main__ import module_for
from ingest import mangalib
from ingest.common import Entry, strip_html
from recs.profile import build_taste_profile


class FakeHttp:
    """Отдаёт заранее заготовленные ответы и запоминает запросы."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def request(self, url, body=None):
        self.calls.append((url, body))
        return self.responses.pop(0)


def shiki_rate(i, status="completed", kind="anime"):
    return {
        "status": status,
        "score": 8,
        "episodes": 12,
        "chapters": 0,
        kind: {
            "id": str(i),
            "malId": str(i),
            "name": f"Title {i}",
            "russian": f"Тайтл {i}",
            "english": None,
            "kind": "tv",
            "score": 8.1,
            "url": f"/animes/{i}-title",
            "description": "Про [character=1]героя[/character].",
            "airedOn": {"year": 2014},
            "releasedOn": None,
            "poster": {"originalUrl": "p.jpg"},
            "genres": [
                {"name": "Drama", "russian": "Драма", "kind": "genre"},
                {"name": "School", "russian": "Школа", "kind": "theme"},
            ],
        },
    }


class ShikimoriTest(unittest.TestCase):
    def test_parse_profile(self):
        self.assertEqual(shikimori.parse_profile("https://shikimori.one/Some+Nick/list/anime"), "Some Nick")
        self.assertEqual(shikimori.parse_profile("https://shikimori.io/Nick"), "Nick")
        self.assertEqual(shikimori.parse_profile("Nick"), "Nick")
        with self.assertRaises(ValueError):
            shikimori.parse_profile("https://anilist.co/user/Nick")

    def test_to_entry(self):
        entry = shikimori.to_entry(shiki_rate(5, "watching"), "anime", {"5"})
        self.assertEqual(entry.status, "watching")
        self.assertEqual(entry.rus_name, "Тайтл 5")
        self.assertEqual(entry.genres, ["Драма"])
        self.assertEqual(entry.tags, ["Школа"])
        self.assertEqual(entry.url, "https://shikimori.one/animes/5-title")
        self.assertEqual(entry.summary, "Про героя.")
        self.assertEqual(entry.mal_id, 5)
        self.assertTrue(entry.favorite)
        self.assertEqual(entry.year, "2014")

    def test_manga_in_progress_is_reading(self):
        self.assertEqual(shikimori.to_entry(shiki_rate(1, "watching", "manga"), "manga").status, "reading")

    def test_pagination_and_favourites(self):
        page1 = [shiki_rate(i) for i in range(50)]
        page2 = [shiki_rate(i) for i in range(50, 53)]
        http = FakeHttp(
            [
                {"id": 77},
                {"animes": [{"id": 3}], "mangas": [], "ranobe": []},
                {"data": {"userRates": page1}},
                {"data": {"userRates": page2}},
            ]
        )
        entries = shikimori.fetch_lists(
            "https://shikimori.one/Nick", shikimori.ShikimoriClient(http), kinds=("anime",), log=lambda m: None
        )
        self.assertEqual(len(entries), 53)
        self.assertIn("is_nickname=1", http.calls[0][0])
        self.assertEqual(http.calls[3][1]["variables"]["page"], 2)
        self.assertEqual([e.source_id for e in entries if e.favorite], ["3"])


def anilist_item(media_id, status="COMPLETED", fmt="MANGA", country="KR"):
    return {
        "status": status,
        "score": 7.5,
        "progress": 40,
        "media": {
            "id": media_id,
            "idMal": 100 + media_id,
            "format": fmt,
            "countryOfOrigin": country,
            "siteUrl": f"https://anilist.co/manga/{media_id}",
            "isAdult": False,
            "title": {"romaji": "Na Honjaman", "english": "Solo Leveling", "native": None},
            "genres": ["Action", "Fantasy"],
            "tags": [
                {"name": "Dungeon", "rank": 90, "isMediaSpoiler": False},
                {"name": "Twist", "rank": 95, "isMediaSpoiler": True},
                {"name": "Noise", "rank": 20, "isMediaSpoiler": False},
            ],
            "averageScore": 84,
            "startDate": {"year": 2016},
            "description": "Hunter<br>story <i>here</i>",
            "coverImage": {"large": "c.jpg"},
        },
    }


class AniListTest(unittest.TestCase):
    def test_parse_profile(self):
        self.assertEqual(anilist.parse_profile("https://anilist.co/user/Nick/mangalist"), "Nick")
        with self.assertRaises(ValueError):
            anilist.parse_profile("https://anilist.co/manga/1")

    def test_to_entry(self):
        entry = anilist.to_entry(anilist_item(1, "CURRENT"), "manga", {"1"})
        self.assertEqual(entry.status, "reading")
        self.assertEqual(entry.type, "manhwa")
        self.assertEqual(entry.tags, ["Dungeon"])
        self.assertEqual(entry.rating, 8.4)
        self.assertEqual(entry.summary, "Hunter\nstory here")
        self.assertEqual(entry.mal_id, 101)
        self.assertTrue(entry.favorite)

    def test_custom_lists_do_not_duplicate(self):
        http = FakeHttp(
            [
                {"data": {"User": {"favourites": {
                    "anime": {"pageInfo": {"hasNextPage": False}, "nodes": []},
                    "manga": {"pageInfo": {"hasNextPage": False}, "nodes": [{"id": 2}]},
                }}}},
                {"data": {"MediaListCollection": {"lists": [
                    {"isCustomList": True, "entries": [anilist_item(1, "DROPPED")]},
                    {"isCustomList": False, "entries": [anilist_item(1), anilist_item(2)]},
                ]}}},
            ]
        )
        entries = anilist.fetch_lists("Nick", anilist.AniListClient(http), kinds=("manga",), log=lambda m: None)
        self.assertEqual([(e.source_id, e.status, e.favorite) for e in entries],
                         [("1", "completed", False), ("2", "completed", True)])


def mal_item(i, status="plan_to_read"):
    return {
        "node": {
            "id": i,
            "title": "Berserk",
            "main_picture": {"medium": "m.jpg", "large": "l.jpg"},
            "alternative_titles": {"en": "Berserk", "ja": "", "synonyms": []},
            "genres": [{"id": 1, "name": "Action"}, {"id": 2, "name": "Seinen"}],
            "mean": 9.47,
            "media_type": "manga",
            "start_date": "1989-08-25",
            "synopsis": "Guts.",
        },
        "list_status": {"status": status, "score": 0, "num_chapters_read": 0},
    }


class MalTest(unittest.TestCase):
    def test_parse_profile(self):
        self.assertEqual(mal.parse_profile("https://myanimelist.net/profile/Nick"), "Nick")
        self.assertEqual(mal.parse_profile("https://myanimelist.net/mangalist/Nick?status=2"), "Nick")
        with self.assertRaises(ValueError):
            mal.parse_profile("https://myanimelist.net/manga/2/Berserk")

    def test_to_entry(self):
        entry = mal.to_entry(mal_item(2), "manga")
        self.assertEqual(entry.status, "planned")
        self.assertIsNone(entry.score)
        self.assertEqual(entry.year, "1989")
        self.assertEqual(entry.url, "https://myanimelist.net/manga/2")
        self.assertEqual(entry.mal_id, 2)

    def test_follows_paging_next(self):
        http = FakeHttp(
            [
                {"data": [mal_item(1, "reading")], "paging": {"next": "https://api.myanimelist.net/next"}},
                {"data": [mal_item(2, "completed")], "paging": {}},
            ]
        )
        entries = mal.fetch_lists("Nick", mal.MalClient(http=http), kinds=("manga",), log=lambda m: None)
        self.assertEqual([e.status for e in entries], ["reading", "completed"])
        self.assertEqual(http.calls[1][0], "https://api.myanimelist.net/next")
        self.assertIn("nsfw=true", http.calls[0][0])


class CommonTest(unittest.TestCase):
    def test_strip_html(self):
        self.assertEqual(strip_html("a<br/>b"), "a\nb")
        self.assertIsNone(strip_html(""))

    def test_profile_accepts_entries(self):
        entries = [Entry("mal", str(i), "manga", "x", "completed", genres=["Action"]) for i in range(5)] + [
            Entry("mal", str(i + 10), "manga", "y", "dropped", genres=["Romance"]) for i in range(5)
        ]
        profile = build_taste_profile(entries)
        self.assertEqual(profile["totals"], {"completed": 5, "dropped": 5})

    def test_dispatch_by_url(self):
        self.assertIs(module_for("https://shikimori.one/Nick"), shikimori)
        self.assertIs(module_for("https://anilist.co/user/Nick"), anilist)
        self.assertIs(module_for("https://myanimelist.net/profile/Nick"), mal)
        self.assertIs(module_for("https://hentailib.me/ru/user/346151"), mangalib)


class MangaLibSitesTest(unittest.TestCase):
    def test_sister_site_url(self):
        bookmark = {"status": 4, "media": {"slug_url": "5829--x", "name": "X"}}
        title = mangalib.to_title(bookmark, None, site=4)
        self.assertEqual(title.source, "hentailib")
        self.assertEqual(title.url, "https://hentailib.me/ru/manga/5829--x")


if __name__ == "__main__":
    unittest.main()
