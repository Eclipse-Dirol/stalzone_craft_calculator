"""Tests for the SQLite layer: schema, seeding, prices."""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from stalzone_calc.core.db import Database


class DatabaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.path = Path(self._tmp.name) / "test.db"
        self.db = Database(self.path)
        self.addCleanup(self.db.close)

    def test_seeds_catalog(self) -> None:
        catalog, prices, defaults = self.db.load()
        self.assertEqual(len(catalog.items), 16)
        self.assertEqual(len(catalog.order), 16)
        self.assertEqual(catalog[1].name, "Аптечка")
        self.assertTrue(catalog[1].craftable)
        self.assertEqual(catalog[1].output_qty, 1)
        self.assertEqual(prices, defaults)

    def test_batch_output(self) -> None:
        catalog, _, _ = self.db.load()
        bandage = next(item for item in catalog.items.values() if item.name == "Бинт")
        self.assertEqual(bandage.output_qty, 2)
        self.assertEqual(len(bandage.recipe), 2)
        ammo = next(item for item in catalog.items.values() if item.name == "Патроны")
        self.assertFalse(ammo.craftable)

    def test_recipe_order_is_preserved(self) -> None:
        catalog, _, _ = self.db.load()
        medkit = next(item for item in catalog.items.values() if item.name == "Аптечка")
        names = [catalog[component_id].name for component_id, _ in medkit.recipe]
        self.assertEqual(names, ["Бинт", "Антисептик", "Пластик"])

    def test_save_and_reset_prices(self) -> None:
        catalog, prices, defaults = self.db.load()
        self.db.save_price(1, 12345)
        _, reloaded, _ = self.db.load()
        self.assertEqual(reloaded[1], 12345)

        self.db.reset_prices(defaults)
        _, reloaded, _ = self.db.load()
        self.assertEqual(reloaded[1], defaults[1])

    def test_migrates_old_schema(self) -> None:
        old_path = Path(self._tmp.name) / "old.db"
        conn = sqlite3.connect(old_path)
        conn.execute(
            "CREATE TABLE items (id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "name TEXT NOT NULL UNIQUE COLLATE NOCASE)"
        )
        conn.commit()
        conn.close()

        db = Database(old_path)
        self.addCleanup(db.close)
        columns = {
            row[1] for row in db.conn.execute("PRAGMA table_info(items)")
        }
        self.assertIn("icon", columns)
        self.assertIn("color", columns)
        catalog, _, _ = db.load()
        self.assertEqual(len(catalog.items), 16)


if __name__ == "__main__":
    unittest.main()
