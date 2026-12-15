import json
import tempfile
import unittest
from pathlib import Path

from recs.evaluate import evaluate
from recs.library import LibraryTitle, load_library
from recs.recommend import Recommender, format_reason


def lib(slug, status, tags):
    return LibraryTitle(slug_url=slug, name=slug.upper(), status=status, tags=list(tags))


def card(slug, tags, votes=100, rating=9.0):
    return {"slug_url": slug, "name": slug, "rus_name": None, "type": "Манга",
            "genres": [], "tags": list(tags), "rating": rating, "votes": votes}


LIBRARY = [
    lib("a", "completed", ["Месть", "Драма"]),
    lib("b", "completed", ["Месть", "Психология"]),
    lib("c", "dropped", ["Исекай", "Гарем"]),
    lib("d", "dropped", ["Исекай", "Система"]),
]
CATALOG = {
    "titles": {
        "x": card("x", ["Месть", "Психология"]),
        "y": card("y", ["Исекай", "Гарем"], votes=10000),
        "z": card("z", ["Комедия"]),
        "a": card("a", ["Месть", "Драма"]),
        **{f"f{i}": card(f"f{i}", ["Комедия", "Драма"]) for i in range(5)},
    },
    "similar": {"a": [{"slug_url": "x", "reason": "Схож по сюжету", "up": 50, "down": 1}],
                "c": [{"slug_url": "y", "reason": "Схож по жанрам", "up": 50, "down": 1}]},
    "top": ["y", "z", "a"] + [f"f{i}" for i in range(5)],
}


class RecommenderTest(unittest.TestCase):
    def test_liked_tags_and_links_beat_dropped(self):
        ranked = Recommender(LIBRARY, CATALOG).score()
        slugs = [r["slug_url"] for r in ranked]
        self.assertEqual(slugs[0], "x")
        self.assertLess(slugs.index("x"), slugs.index("y"))
        self.assertNotIn("a", slugs)  # уже в библиотеке

    def test_reason_names_library_title(self):
        top = Recommender(LIBRARY, CATALOG).score()[0]
        text = format_reason(top["reason"])
        self.assertIn("«A» (по сюжету)", text)
        self.assertIn("Месть", text)

    def test_evaluate_runs(self):
        report = evaluate(LIBRARY, CATALOG, k=2)
        self.assertEqual(report["totals"]["pos"], 2)


class LoadLibraryTest(unittest.TestCase):
    def test_old_export_format(self):
        rows = [{"slug": "1--a", "name": "А", "status": 4, "status_name": "completed", "genres": ["Драма"], "tags": []},
                {"slug": "2--b", "name": "Б", "status": 3, "err": "404"}]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "lib.json"
            path.write_text(json.dumps(rows), encoding="utf-8")
            a, b = load_library(path)
        self.assertEqual((a.slug_url, a.status, a.details_missing), ("1--a", "completed", False))
        self.assertEqual((b.status, b.details_missing), ("dropped", True))


if __name__ == "__main__":
    unittest.main()
