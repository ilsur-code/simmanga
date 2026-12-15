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


class WeightsTest(unittest.TestCase):
    def test_score_and_drop_reason(self):
        from recs.recommend import title_weight

        best = lib("a", "completed", [])
        best.score = "masterpiece"
        meh = lib("b", "completed", [])
        meh.score = "meh"
        worse = lib("c", "dropped", [])
        worse.drop_reason = "got_worse"
        bored = lib("d", "dropped", [])
        bored.drop_reason = "lost_interest"
        self.assertGreater(title_weight(best), title_weight(lib("e", "completed", [])))
        self.assertGreater(title_weight(lib("e", "completed", [])), title_weight(meh))
        self.assertLess(title_weight(worse), title_weight(lib("f", "dropped", [])))
        self.assertEqual(title_weight(bored), 0.0)

    def test_recency_halves_old_titles(self):
        from datetime import datetime, timezone

        from recs.recommend import title_weight

        old = lib("a", "completed", [])
        old.updated_at = "2020-12-15T00:00:00.000000Z"
        now = datetime(2026, 12, 15, tzinfo=timezone.utc)
        self.assertEqual(title_weight(old, now, half_life=None), 1.0)
        self.assertAlmostEqual(title_weight(old, now, half_life=3.0), 0.3, places=2)  # упирается в пол

    def test_form_features(self):
        from recs.recommend import form_features

        got = form_features({"type": "Манхва", "status": "Онгоинг", "year": "2019"})
        self.assertEqual(got, {"Тип: Манхва", "Выпуск: онгоинг", "Год: 2018 и новее"})

    def test_feedback_file(self):
        from recs.library import apply_feedback

        titles = [lib("a", "completed", ["Месть"]), lib("c", "dropped", [])]
        feedback = {"a": {"score": "masterpiece"}, "c": {"drop_reason": "got_worse"},
                    "x": {"rec": "disliked", "name": "Икс"}}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "feedback.json"
            path.write_text(json.dumps(feedback), encoding="utf-8")
            titles = apply_feedback(titles, path)
        by = {t.slug_url: t for t in titles}
        self.assertEqual(by["a"].score, "masterpiece")
        self.assertEqual(by["c"].drop_reason, "got_worse")
        self.assertEqual((by["x"].status, by["x"].name), ("dropped", "Икс"))
