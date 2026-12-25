"""The map's data and the pages built from it. Run tools/build_pages.py first."""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import build_pages
import update_from_table as table

PLACES = json.loads((ROOT / "data/places.json").read_text(encoding="utf-8"))
build_pages.add_slugs(PLACES)
QUIZ = json.loads((ROOT / "data/quiz.json").read_text(encoding="utf-8"))


class Data(unittest.TestCase):
    def test_every_place_is_complete(self):
        for p in PLACES:
            with self.subTest(p["name"]):
                self.assertTrue(p["name"].strip() and p["url"].startswith("https://") and p["categories"])
                self.assertEqual(p["category"], p["categories"][0])
                self.assertIn(p["rating"], (1, 2, 3, 4, 5))
                self.assertIsInstance(p["visited"], bool)
                self.assertTrue(-35 < p["lat"] < 6 and -75 < p["lng"] < -33)
                self.assertIn(p["price_usd"], table.PRICES | {""})
                self.assertIn(p.get("bar_level"), (None, 1, 2, 3))
                self.assertFalse(table.looks_portuguese(p["review"]), "the review looks Portuguese")

    def test_no_place_is_there_twice(self):
        urls = [p["url"] for p in PLACES]
        self.assertEqual({u for u in urls if urls.count(u) > 1}, set())

    def test_quiz_only_names_places_on_the_map(self):
        slugs, urls = {p["slug"] for p in PLACES}, {p["url"] for p in PLACES}
        self.assertEqual({q["slug"] for q in QUIZ["places"] + QUIZ["food"]} - slugs, set())
        self.assertEqual({q["url"] for q in QUIZ["food"]} - urls, set())


class Pages(unittest.TestCase):
    def test_every_place_has_its_page(self):
        self.assertEqual({f.stem for f in (ROOT / "places").glob("*.html")}, {p["slug"] for p in PLACES})

    def test_lists_hold_their_places(self):
        for topic in build_pages.TOPICS:
            html = (ROOT / f'{topic["slug"]}.html').read_text(encoding="utf-8")
            self.assertEqual(html.count('<div class="name">'), len(build_pages.places_of(topic, PLACES)), topic["slug"])

    def test_sitemap_addresses_exist(self):
        for address in re.findall("<loc>(.*?)</loc>", (ROOT / "sitemap.xml").read_text(encoding="utf-8")):
            path = address.removeprefix(build_pages.SITE) or "index"
            self.assertTrue((ROOT / f"{path}.html").exists(), address)

    def test_google_can_still_verify_the_owner(self):
        self.assertTrue((ROOT / "googleca31f91fe1210426.html").exists())


if __name__ == "__main__":
    unittest.main()
