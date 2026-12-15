import unittest

from ingest.mangalib import Title, _summary_text, parse_user_id, to_title
from recs.profile import build_taste_profile, planned_risk, tag_scores


def make(status, tags, slug="x"):
    return Title(slug_url=slug, name=slug, rus_name=None, type="Манга", status=status, tags=list(tags))


class ParseUserIdTest(unittest.TestCase):
    def test_profile_url_with_query(self):
        url = "https://mangalib.org/ru/user/346151?page=1&sort_by=name&status=1"
        self.assertEqual(parse_user_id(url), 346151)

    def test_bare_id(self):
        self.assertEqual(parse_user_id(" 42 "), 42)

    def test_not_a_profile(self):
        with self.assertRaises(ValueError):
            parse_user_id("https://mangalib.org/ru/manga/123--abc")


class ToTitleTest(unittest.TestCase):
    bookmark = {
        "status": 3,
        "media": {
            "slug_url": "1--a",
            "name": "A",
            "rus_name": "А",
            "type": {"label": "Манхва"},
            "cover": {"default": "c.jpg"},
        },
    }

    def test_with_details(self):
        details = {
            "genres": [{"name": "Драма"}],
            "tags": [{"name": "Исекай"}],
            "rating": {"average": "8.84"},
            "releaseDate": "2014",
            "summary": {"type": "doc", "content": [{"type": "paragraph", "content": [{"type": "text", "text": "Текст"}]}]},
        }
        title = to_title(self.bookmark, details)
        self.assertEqual(title.status, "dropped")
        self.assertEqual(title.genres, ["Драма"])
        self.assertEqual(title.rating, 8.84)
        self.assertEqual(title.summary, "Текст")
        self.assertEqual(title.url, "https://mangalib.org/ru/manga/1--a")

    def test_missing_details(self):
        self.assertTrue(to_title(self.bookmark, None).details_missing)

    def test_summary_plain_string(self):
        self.assertEqual(_summary_text("abc"), "abc")


class TasteProfileTest(unittest.TestCase):
    def setUp(self):
        self.titles = (
            [make("completed", ["Мистика"], f"c{i}") for i in range(5)]
            + [make("dropped", ["Исекай"], f"d{i}") for i in range(5)]
            + [make("planned", ["Исекай"], "p1"), make("planned", ["Мистика"], "p2")]
        )

    def test_scores_sign(self):
        scores = {s["tag"]: s["score"] for s in tag_scores(self.titles, min_support=1)}
        self.assertGreater(scores["Мистика"], 0)
        self.assertLess(scores["Исекай"], 0)

    def test_min_support_filters_noise(self):
        self.assertEqual(tag_scores(self.titles, min_support=100), [])

    def test_planned_ranked_by_taste(self):
        ranked = planned_risk(self.titles, tag_scores(self.titles, min_support=1))
        self.assertEqual([r["slug_url"] for r in ranked], ["p2", "p1"])

    def test_profile_totals(self):
        profile = build_taste_profile(self.titles)
        self.assertEqual(profile["totals"], {"completed": 5, "dropped": 5, "planned": 2})


if __name__ == "__main__":
    unittest.main()
