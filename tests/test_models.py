"""Unit tests for the business logic. Run with:  python -m unittest -v"""

import json
import os
import tempfile
import unittest

from sushi_manager.errors import (
    DuplicateError,
    InsufficientStockError,
    InUseError,
    NotFoundError,
    StorageError,
    ValidationError,
)
from sushi_manager.export import export_cost_report, tech_card_text
from sushi_manager.models import Ingredient, Kitchen, Recipe
from sushi_manager.storage import load_kitchen, save_kitchen


def make_kitchen():
    k = Kitchen()
    k.add_ingredient(Ingredient("Rice", "g", 4, stock=1000, min_stock=200))
    k.add_ingredient(Ingredient("Nori", "pcs", 150, stock=10, min_stock=2))
    k.add_ingredient(Ingredient("Salmon", "g", 45, stock=300, min_stock=300))
    k.add_recipe(Recipe("Sake maki", "Hosomaki", 6000, 6, {"Rice": 100, "Nori": 0.5, "Salmon": 50}))
    return k


class TestIngredient(unittest.TestCase):
    def test_validation(self):
        with self.assertRaises(ValidationError):
            Ingredient("", "g", 1)
        with self.assertRaises(ValidationError):
            Ingredient("Rice", "kg", 1)
        with self.assertRaises(ValidationError):
            Ingredient("Rice", "g", -5)
        with self.assertRaises(ValidationError):
            Ingredient("Rice", "g", "abc")
        with self.assertRaises(ValidationError):
            Ingredient("Rice", "g", float("nan"))

    def test_is_low(self):
        self.assertTrue(Ingredient("Salmon", "g", 45, stock=300, min_stock=300).is_low())
        self.assertFalse(Ingredient("Rice", "g", 4, stock=1000, min_stock=200).is_low())


class TestKitchen(unittest.TestCase):
    def setUp(self):
        self.k = make_kitchen()

    def test_cost_and_margin(self):
        # 100*4 + 0.5*150 + 50*45 = 400 + 75 + 2250 = 2725
        self.assertAlmostEqual(self.k.cost("Sake maki"), 2725)
        self.assertAlmostEqual(self.k.margin("Sake maki"), 3275)
        self.assertAlmostEqual(self.k.food_cost_percent("Sake maki"), 2725 / 6000 * 100)

    def test_max_portions(self):
        # rice 1000/100=10, nori 10/0.5=20, salmon 300/50=6 -> 6
        self.assertEqual(self.k.max_portions("Sake maki"), 6)

    def test_produce_deducts_stock(self):
        self.k.produce("Sake maki", 2)
        self.assertEqual(self.k.get_ingredient("Rice").stock, 800)
        self.assertEqual(self.k.get_ingredient("Salmon").stock, 200)
        self.assertEqual(len(self.k.production_log), 1)

    def test_produce_is_all_or_nothing(self):
        with self.assertRaises(InsufficientStockError) as ctx:
            self.k.produce("Sake maki", 7)
        self.assertIn("Salmon", ctx.exception.shortages)
        self.assertEqual(self.k.get_ingredient("Rice").stock, 1000)  # unchanged

    def test_produce_bad_portions(self):
        for bad in (0, -1, "x", 2.5):
            with self.assertRaises(ValidationError):
                self.k.produce("Sake maki", bad)

    def test_duplicates_and_missing(self):
        with self.assertRaises(DuplicateError):
            self.k.add_ingredient(Ingredient("Rice", "g", 4))
        with self.assertRaises(NotFoundError):
            self.k.add_recipe(Recipe("Bad", "X", 1000, 6, {"Unicorn": 10}))
        with self.assertRaises(NotFoundError):
            self.k.cost("Nope")

    def test_cannot_delete_used_ingredient(self):
        with self.assertRaises(InUseError):
            self.k.remove_ingredient("Salmon")

    def test_rename_updates_recipes(self):
        self.k.update_ingredient("Salmon", Ingredient("Atlantic salmon", "g", 45, 300, 300))
        self.assertIn("Atlantic salmon", self.k.get_recipe("Sake maki").items)

    def test_low_stock(self):
        self.assertEqual([i.name for i in self.k.low_stock()], ["Salmon"])
        self.k.restock("Salmon", 500)
        self.assertEqual(self.k.low_stock(), [])


class TestStorageAndExport(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def test_save_load_roundtrip(self):
        k = make_kitchen()
        k.produce("Sake maki", 1)
        path = os.path.join(self.tmp, "kitchen.json")
        save_kitchen(k, path)
        k2 = load_kitchen(path)
        self.assertEqual(k2.to_dict(), k.to_dict())

    def test_corrupted_file(self):
        path = os.path.join(self.tmp, "bad.json")
        with open(path, "w") as f:
            f.write("{ not json")
        with self.assertRaises(StorageError):
            load_kitchen(path)

    def test_invalid_data_in_file(self):
        path = os.path.join(self.tmp, "bad2.json")
        with open(path, "w") as f:
            json.dump({"ingredients": [{"name": "Rice", "unit": "kg", "price_per_unit": 1}]}, f)
        with self.assertRaises(StorageError):
            load_kitchen(path)

    def test_missing_file_uses_sample(self):
        sample = os.path.join(os.path.dirname(__file__), "..", "data", "sample_kitchen.json")
        k = load_kitchen(os.path.join(self.tmp, "new.json"), sample)
        self.assertIn("Philadelphia", k.recipes)

    def test_exports(self):
        k = make_kitchen()
        self.assertIn("TECH CARD: Sake maki", tech_card_text(k, "Sake maki"))
        path = os.path.join(self.tmp, "report.csv")
        export_cost_report(k, path)
        with open(path, encoding="utf-8-sig") as f:
            self.assertIn("Sake maki", f.read())


if __name__ == "__main__":
    unittest.main()
