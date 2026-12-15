import unittest
import urllib.error

from ingest import anixart
from ingest.__main__ import module_for
from ingest.common import SourceError


def release(i, **extra):
    return {
        "id": i,
        "title_ru": f"Аниме {i}",
        "title_original": f"Anime {i}",
        "genres": "драма, школа,  романтика",
        "category": {"id": 1, "name": "Сериал"},
        "grade": 4.3,
        "year": "2019",
        "image": f"https://s.anixmirai.com/posters/{i}.jpg",
        "description": "Про <b>героя</b>.",
        "is_favorite": False,
        "your_vote": None,
        **extra,
    }


def page(items, total_pages=1):
    return {"code": 0, "content": items, "total_page_count": total_pages, "current_page": 0}


class FakeHttp:
    """Отвечает по пути запроса; путь без адреса сервера."""

    def __init__(self, routes, fail_hosts=()):
        self.routes = routes
        self.fail_hosts = fail_hosts
        self.calls = []

    def request(self, url, body=None):
        self.calls.append(url)
        for host in self.fail_hosts:
            if url.startswith(host):
                raise urllib.error.URLError("blocked")
        path = url.split("anixsekai.com", 1)[1]
        if path not in self.routes:
            return page([])
        return self.routes[path]


class AnixartTest(unittest.TestCase):
    def test_parse_profile(self):
        self.assertEqual(anixart.parse_profile("https://anixart.tv/profile/123456"), 123456)
        self.assertEqual(anixart.parse_profile("anixart.app/profile/42/"), 42)
        self.assertEqual(anixart.parse_profile(" 77 "), 77)
        with self.assertRaises(ValueError):
            anixart.parse_profile("https://shikimori.one/Nick")
        with self.assertRaises(ValueError):
            anixart.parse_profile("https://anixart.tv/release/5")

    def test_to_entry(self):
        entry = anixart.to_entry(release(5, is_favorite=True), "completed", vote=4)
        self.assertEqual(entry.kind, "anime")
        self.assertEqual(entry.name, "Anime 5")
        self.assertEqual(entry.rus_name, "Аниме 5")
        self.assertEqual(entry.genres, ["драма", "школа", "романтика"])
        self.assertEqual(entry.score, 8.0)
        self.assertEqual(entry.rating, 8.6)
        self.assertEqual(entry.type, "tv")
        self.assertTrue(entry.favorite)
        self.assertEqual(entry.summary, "Про героя.")
        self.assertEqual(entry.url, "https://anixart.tv/release/5")

    def test_category_as_number_and_empty_fields(self):
        entry = anixart.to_entry(release(6, category=2, genres="", grade=0, image="", year=None), "planned")
        self.assertEqual(entry.type, "movie")
        self.assertEqual(entry.genres, [])
        self.assertTrue(entry.details_missing)
        self.assertIsNone(entry.rating)
        self.assertIsNone(entry.cover)
        self.assertIsNone(entry.score)

    def test_fetch_lists_pages_votes_and_fallback_host(self):
        routes = {
            "/profile/9": {"code": 0, "profile": {"id": 9, "login": "ilsur"}},
            "/profile/vote/release/voted/9/0": page([release(1, my_vote=5), release(3, your_vote=2)]),
            "/profile/list/all/9/3/0": page([release(1), release(2)], total_pages=2),
            "/profile/list/all/9/3/1": page([release(3)], total_pages=2),
            "/profile/list/all/9/5/0": page([release(4), release(1)]),
        }
        http = FakeHttp(routes, fail_hosts=("https://api-s.anixsekai.com",))
        entries = anixart.fetch_lists("https://anixart.tv/profile/9", anixart.AnixartClient(http), log=lambda m: None)
        by_id = {e.source_id: e for e in entries}
        self.assertEqual(sorted(by_id), ["1", "2", "3", "4"])  # релиз 1 из «Брошено» не задвоился
        self.assertEqual(by_id["1"].status, "completed")
        self.assertEqual(by_id["4"].status, "dropped")
        self.assertEqual(by_id["1"].score, 10.0)
        self.assertEqual(by_id["3"].score, 4.0)
        self.assertIsNone(by_id["2"].score)
        # Основной адрес не ответил: дальше все запросы идут на запасной, без новых попыток.
        self.assertTrue(all(c.startswith("https://api-s2.anixsekai.com") for c in http.calls[1:]))

    def test_hidden_list_code(self):
        routes = {
            "/profile/9": {"code": 0, "profile": {"id": 9}},
            "/profile/vote/release/voted/9/0": {"code": 2},
        }
        client = anixart.AnixartClient(FakeHttp(routes))
        with self.assertRaises(SourceError):
            anixart.fetch_lists("9", client, log=lambda m: None)

    def test_all_hosts_down(self):
        http = FakeHttp({}, fail_hosts=("https://api",))
        with self.assertRaises(SourceError):
            anixart.AnixartClient(http).profile(9)

    def test_dispatch_by_url(self):
        self.assertIs(module_for("https://anixart.tv/profile/123"), anixart)


if __name__ == "__main__":
    unittest.main()
