"""Tests for the JSON catalog and price overrides."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from stalzone_calc.core.catalog import (
    SEED_PATH,
    CatalogError,
    CatalogStore,
    load_catalog,
)


class LoadCatalogTests(unittest.TestCase):
    def test_starter_catalog(self) -> None:
        catalog = load_catalog()
        self.assertEqual(len(catalog.items), 16)
        self.assertEqual(len(catalog.order), 16)

        medkit = next(item for item in catalog.items.values() if item.key == "medkit")
        self.assertEqual(medkit.name, "Аптечка")
        self.assertTrue(medkit.craftable)
        components = [
            (catalog[component_id].key, quantity)
            for component_id, quantity in medkit.recipe
        ]
        self.assertEqual(
            components,
            [("bandage", 2), ("antiseptic", 1), ("plastic", 2)],
        )

        bandage = next(item for item in catalog.items.values() if item.key == "bandage")
        self.assertEqual(bandage.output_qty, 2)

        ammo = next(item for item in catalog.items.values() if item.key == "ammo")
        self.assertFalse(ammo.craftable)

    def test_default_prices_follow_json(self) -> None:
        catalog = load_catalog()
        medkit = next(item for item in catalog.items.values() if item.key == "medkit")
        self.assertEqual(catalog.defaults[medkit.id], 9000.0)

    def test_unknown_component_is_reported(self) -> None:
        data = {
            "items": [{"key": "a", "name": "A", "price": 1}],
            "recipes": [
                {"output": "a", "quantity": 1, "components": {"missing": 1}}
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "seed.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(CatalogError) as caught:
                load_catalog(path)
        self.assertIn("missing", str(caught.exception))

    def test_duplicate_key_is_reported(self) -> None:
        data = {
            "items": [
                {"key": "a", "name": "A", "price": 1},
                {"key": "a", "name": "B", "price": 2},
            ]
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "seed.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(CatalogError) as caught:
                load_catalog(path)
        self.assertIn("повторяется", str(caught.exception))


class CatalogStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.prices_path = Path(self._tmp.name) / "prices.json"
        self.store = CatalogStore(SEED_PATH, self.prices_path)

    def test_prices_start_from_defaults(self) -> None:
        catalog, prices, defaults = self.store.load()
        self.assertEqual(prices, defaults)
        medkit = next(item for item in catalog.items.values() if item.key == "medkit")
        self.assertEqual(prices[medkit.id], 9000.0)

    def test_override_is_saved_and_loaded(self) -> None:
        catalog, _, _ = self.store.load()
        medkit = next(item for item in catalog.items.values() if item.key == "medkit")
        self.store.save_price(medkit.id, 12345)

        self.assertTrue(self.prices_path.exists())
        data = json.loads(self.prices_path.read_text(encoding="utf-8"))
        self.assertEqual(data, {"medkit": 12345})

        _, prices, _ = self.store.load()
        self.assertEqual(prices[medkit.id], 12345)

    def test_reset_clears_overrides(self) -> None:
        catalog, _, defaults = self.store.load()
        medkit = next(item for item in catalog.items.values() if item.key == "medkit")
        self.store.save_price(medkit.id, 1)
        self.store.reset_prices(defaults)

        _, prices, _ = self.store.load()
        self.assertEqual(prices, defaults)
        self.assertEqual(
            json.loads(self.prices_path.read_text(encoding="utf-8")), {}
        )


if __name__ == "__main__":
    unittest.main()
