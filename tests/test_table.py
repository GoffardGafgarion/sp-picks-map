"""The rules of tools/update_from_table.py. Run from the repository's root: python3 -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import update_from_table as table

LINK = "https://maps.app.goo.gl/"


def place(name="Alfa", **more):
    return {"name": name, "address": "Rua A, 1", "lat": -23.5, "lng": -46.6, "visited": True, "rating": 4, "price_usd": "", "review": "",
            "category": "Restaurants", "categories": ["Restaurants"], "cuisine": ["Pizza"], "dishes": [], "url": LINK + name, **more}


def row(name="Alfa", **more):
    return {"Place": name, "Stars": 4, "Visited": "Yes", "Categories": "Restaurants", "Google Maps link": LINK + name, "Review": None,
            "Restaurant type": "Pizza", "Main dishes": None, "Price per person (USD)": None, "Address": "Rua A, 1", "Latitude": -23.5,
            "Longitude": -46.6, "Instagram": None, "Bar level": None, "Gian's pick": False, **more}


def merge(rows, places, **options):
    options.setdefault("locate", lambda url: None)
    return table.merge(list(enumerate(rows, 2)), places, **options)


class Merge(unittest.TestCase):
    def test_same_table_changes_nothing(self):
        merged, report = merge([row()], [place()])
        self.assertEqual(merged, [place()])
        self.assertFalse(any(report.values()))

    def test_edits_reach_the_place(self):
        merged, _ = merge([row(Stars=5, Review="Great. ", **{"Main dishes": "Pizza; Cannoli"})], [place()])
        self.assertEqual(merged, [place(rating=5, review="Great.", dishes=["Pizza", "Cannoli"])])

    def test_an_emptied_cell_empties_the_value(self):
        self.assertEqual(merge([row()], [place(review="Old", instagram="https://www.instagram.com/a/")])[0], [place()])

    def test_order_of_the_table_does_not_matter(self):
        places = [place("Alfa"), place("Beta")]
        self.assertEqual(merge([row("Beta"), row("Alfa")], places)[0], places)

    def test_new_row_goes_last_at_the_spot_of_its_link(self):
        merged, report = merge([row("Beta", Latitude=None, Longitude=None), row()], [place()], locate=lambda url: (-23.6, -46.7))
        self.assertEqual(merged, [place(), place("Beta", lat=-23.6, lng=-46.7)])
        self.assertIn("-23.6", report["Write back into the table"][0])

    def test_unfinished_new_row_waits(self):
        for missing in ({"Stars": None}, {"Visited": None}, {"Categories": None}, {"Latitude": None, "Longitude": None}, {"Google Maps link": None}):
            merged, report = merge([row(), row("Beta", **missing)], [place()])
            self.assertEqual(merged, [place()], missing)
            self.assertEqual(len(report["Held back"]), 1, missing)

    def test_bad_value_keeps_the_old_one_and_the_rest_goes_ahead(self):
        merged, report = merge([row(Stars=7, Categories="Nonsense", Review="New")], [place()])
        self.assertEqual(merged, [place(review="New")])
        self.assertEqual(len(report["Held back"]), 1)

    def test_portuguese_review_waits(self):
        merged, _ = merge([row(Review="Lugar muito bom, com ótimo atendimento")], [place(review="Old")])
        self.assertEqual(merged[0]["review"], "Old")

    def test_missing_row_stays_until_named(self):
        places = [place("Alfa"), place("Beta")]
        merged, report = merge([row("Alfa")], places)
        self.assertEqual(merged, places)
        self.assertIn("--remove", report["Held back"][0])
        self.assertEqual(merge([row("Alfa")], places, remove=["Beta"])[0], [place("Alfa")])

    def test_remove_refuses_a_place_that_has_a_row_or_is_unknown(self):
        for name in ("Alfa", "Gamma"):
            with self.assertRaises(SystemExit):
                merge([row("Alfa")], [place("Alfa")], remove=[name])

    def test_changed_link_is_the_same_place(self):
        merged, _ = merge([row(**{"Google Maps link": LINK + "other"})], [place()])
        self.assertEqual(merged, [place(url=LINK + "other")])

    def test_two_rows_with_one_link(self):
        merged, report = merge([row(), row("Copy", **{"Google Maps link": LINK + "Alfa"})], [place()])
        self.assertEqual((merged, len(report["Held back"])), ([place()], 1))

    def test_picks_wait_for_the_option(self):
        ticked, before = [row(Review="Great.", **{"Gian's pick": True})], place(review="Great.")
        self.assertEqual(merge(ticked, [before])[0], [before])
        self.assertEqual(merge(ticked, [before], picks=True)[0], [{**before, "pick": True}])
        self.assertEqual(merge([row()], [place(pick=True)])[0], [place(pick=True)])
        self.assertEqual(merge([row()], [place(pick=True)], picks=True)[0], [place()])

    def test_a_pick_needs_a_review(self):
        merged, report = merge([row(**{"Gian's pick": True})], [place()], picks=True)
        self.assertEqual((merged, len(report["Held back"])), ([place()], 1))
        self.assertEqual(merge([row(**{"Gian's pick": True})], [place(pick=True)], picks=True)[0], [place()])

    def test_words_the_owner_types(self):
        merged, _ = merge([row(Categories="Restaurant", **{"Restaurant type": "Desserts"})], [place(cuisine=["Dessert"])])
        self.assertEqual(merged, [place(cuisine=["Dessert"])])
        merged, _ = merge([row(Categories="Pizza", **{"Restaurant type": None})], [place()])   # a type among the categories
        self.assertEqual(merged, [place()])

    def test_links_beside_the_place(self):
        merged, _ = merge([row(Instagram="https://www.instagram.com/a/?hl=pt")], [place()])
        self.assertEqual(merged, [place(instagram="https://www.instagram.com/a/")])
        merged, _ = merge([row(Instagram="https://example.com/")], [place()])
        self.assertEqual(merged, [place(website="https://example.com/")])

    def test_bar_level(self):
        bar = dict(category="Bars", categories=["Bars"])
        merged, report = merge([row(Categories="Bars", **{"Bar level": "Boteco"})], [place(**bar)])
        self.assertEqual((merged, report["Check"]), ([place(**bar, bar_level=1)], []))


if __name__ == "__main__":
    unittest.main()
