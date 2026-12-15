import tempfile
import unittest
import urllib.error
from pathlib import Path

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


# Строки как в настоящем экспорте приложения, включая сломанные кавычки в строке 205.
EXPORT = """\ufeff#,Русское название,Оригинальное название,Альтернативные названия,Добавлено в избранное,Статус просмотра,Моя оценка
1,"[УДАЛЕНО]","[УДАЛЕНО]",Не указаны,Не добавлено,Просмотрено,5 из 5
2,"91 день","91 Days",Не указаны,Не добавлено,Брошено,Не оценено
205,"Девочка, которая видит это","Mieruko-chan","Девочка, которая видит, The Girl That Sees "Them", Girl That Can See It",Не добавлено,Брошено,Не оценено
358,"Мёртвые-мёртвые демоны ONA","Dead Dead Demons Dededede Destruction (ONA)","DeDeDeDe, DDDD",Добавлено,Не смотрю,Не оценено
400,"Сага о Винланде","Vinland Saga",Не указаны,Добавлено,Просмотрено,4 из 5
"""


def shiki(i, name, russian, synonyms=(), genres=("Drama",)):
    return {
        "id": str(i), "malId": str(i), "name": name, "russian": russian, "english": None,
        "synonyms": list(synonyms), "kind": "tv", "score": 8.7, "airedOn": {"year": 2019},
        "poster": {"originalUrl": "p.jpg"}, "description": "Про [character=1]викингов[/character].",
        "genres": [{"name": g, "russian": "Драма", "kind": "genre"} for g in genres]
        + [{"name": "Historical", "russian": "Исторический", "kind": "theme"}],
    }


class ShikiSearchHttp:
    def __init__(self, found):
        self.found = found
        self.calls = []

    def request(self, url, body=None):
        self.calls.append(body)
        names = body["variables"]
        return {"data": {f"a{k[1:]}": self.found.get(v, []) for k, v in names.items()}}


class AnixartExportTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / "Anixart_Bookmarks.csv"
        self.path.write_text(EXPORT, encoding="utf-8")

    def tearDown(self):
        self.dir.cleanup()

    def test_read_export(self):
        entries = anixart.read_export(self.path)
        by_name = {e.name: e for e in entries}
        self.assertEqual(len(entries), 4)  # удалённый тайтл пропущен
        self.assertEqual(by_name["91 Days"].status, "dropped")
        self.assertIsNone(by_name["91 Days"].score)
        self.assertEqual(by_name["Vinland Saga"].score, 8.0)
        self.assertTrue(by_name["Vinland Saga"].favorite)
        broken = by_name["Mieruko-chan"]
        self.assertEqual(broken.rus_name, "Девочка, которая видит это")
        self.assertEqual(broken.status, "dropped")
        only_favourite = by_name["Dead Dead Demons Dededede Destruction (ONA)"]
        self.assertEqual(only_favourite.status, "completed")

    def test_not_an_export(self):
        self.path.write_text("a,b\n1,2\n", encoding="utf-8")
        with self.assertRaises(SourceError):
            anixart.read_export(self.path)

    def test_enrich_matches_exact_names_only(self):
        entries = anixart.read_export(self.path)
        http = ShikiSearchHttp({
            "Vinland Saga": [shiki(37521, "Vinland Saga", "Сага о Винланде")],
            # Поиск вернул другой тайтл: не должен прилипнуть к «91 Days».
            "91 Days": [shiki(1, "Ninety-One", "Другое")],
            "Mieruko-chan": [shiki(48483, "Mieruko-chan", "Девочка, которая видит это")],
        })
        cache = Path(self.dir.name) / "cache.json"
        found = anixart.enrich(entries, http, cache_path=cache, log=lambda m: None)
        by_name = {e.name: e for e in entries}
        self.assertEqual(found, 2)
        saga = by_name["Vinland Saga"]
        self.assertEqual(saga.mal_id, 37521)
        self.assertEqual(saga.genres, ["Драма"])
        self.assertEqual(saga.tags, ["Исторический"])
        self.assertEqual(saga.year, "2019")
        self.assertFalse(saga.details_missing)
        self.assertTrue(by_name["91 Days"].details_missing)
        # Повторный запуск берёт поиск из кеша и в сеть не ходит.
        again = ShikiSearchHttp({})
        anixart.enrich(anixart.read_export(self.path), again, cache_path=cache, log=lambda m: None)
        self.assertEqual(again.calls, [])

    def test_dispatch_csv(self):
        self.assertIs(module_for("Anixart_Bookmarks_15.12.2026.csv"), anixart)


if __name__ == "__main__":
    unittest.main()
