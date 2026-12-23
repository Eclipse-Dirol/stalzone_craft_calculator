"""SQLite access: schema, first-run seeding and catalog loading."""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from pathlib import Path

from .models import Catalog, Item
from .paths import resource_dir, user_data_dir

DATA_DIR = resource_dir()
DB_PATH = user_data_dir() / "database.db"
SEED_PATH = DATA_DIR / "seed.json"

_SCHEMA = (
    """
    CREATE TABLE IF NOT EXISTS items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE COLLATE NOCASE,
        icon TEXT NOT NULL DEFAULT 'box',
        color TEXT NOT NULL DEFAULT '#8b919c',
        CHECK (length(trim(name)) > 0)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS recipes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        output_item_id INTEGER NOT NULL,
        name TEXT,
        output_quantity INTEGER NOT NULL,
        energy_required REAL NOT NULL DEFAULT 0,
        FOREIGN KEY (output_item_id) REFERENCES items(id) ON DELETE RESTRICT,
        CHECK (output_quantity > 0),
        CHECK (energy_required >= 0),
        CHECK (name IS NULL OR length(trim(name)) > 0)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS recipe_components (
        recipe_id INTEGER NOT NULL,
        item_id INTEGER NOT NULL,
        quantity INTEGER NOT NULL,
        PRIMARY KEY (recipe_id, item_id),
        FOREIGN KEY (recipe_id) REFERENCES recipes(id) ON DELETE CASCADE,
        FOREIGN KEY (item_id) REFERENCES items(id) ON DELETE RESTRICT,
        CHECK (quantity > 0)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS prices (
        item_id INTEGER PRIMARY KEY,
        purchase_price REAL NOT NULL,
        FOREIGN KEY (item_id) REFERENCES items(id) ON DELETE CASCADE,
        CHECK (purchase_price >= 0)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_recipes_output_item ON recipes(output_item_id)",
    "CREATE INDEX IF NOT EXISTS idx_components_item ON recipe_components(item_id)",
)


def read_seed() -> dict:
    with SEED_PATH.open(encoding="utf-8") as handle:
        return json.load(handle)


def seed_default_prices(seed: dict) -> dict[object, float]:
    """Maps seed item ids to default purchase prices from ``prices.buy``."""
    defaults: dict[object, float] = {}
    prices = seed.get("prices", {})
    if not isinstance(prices, dict):
        return defaults
    for entry in prices.get("buy", []):
        price = entry.get("purchase_price")
        defaults[entry.get("item_id")] = 0.0 if price is None else float(price)
    return defaults


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Creates missing tables and adds UI columns to older databases."""
    with conn:
        for query in _SCHEMA:
            conn.execute(query)
        for column, ddl in (
            ("icon", "ALTER TABLE items ADD COLUMN icon TEXT NOT NULL DEFAULT 'box'"),
            ("color", "ALTER TABLE items ADD COLUMN color TEXT NOT NULL DEFAULT '#8b919c'"),
        ):
            if column not in _columns(conn, "items"):
                conn.execute(ddl)


def seed_if_empty(conn: sqlite3.Connection) -> None:
    """Fills an empty database with the catalog from ``seed.json``."""
    count = conn.execute("SELECT COUNT(*) FROM items").fetchone()[0]
    if count:
        return

    seed = read_seed()
    prices = seed_default_prices(seed)
    item_ids: dict[object, int] = {}
    recipe_ids: dict[object, int] = {}
    with conn:
        for item in seed.get("items", []):
            seed_id = item.get("id")
            cursor = conn.execute(
                "INSERT INTO items (name, icon, color) VALUES (?, ?, ?)",
                (
                    item["name"],
                    item.get("icon", "box"),
                    item.get("color", "#8b919c"),
                ),
            )
            item_ids[seed_id] = int(cursor.lastrowid)
            price = prices.get(seed_id)
            if price is not None:
                conn.execute(
                    "INSERT OR REPLACE INTO prices (item_id, purchase_price) "
                    "VALUES (?, ?)",
                    (item_ids[seed_id], float(price)),
                )
        for recipe in seed.get("recipes", []):
            output_id = item_ids.get(recipe.get("output_item_id"))
            if output_id is None:
                continue
            cursor = conn.execute(
                "INSERT INTO recipes (output_item_id, name, output_quantity, "
                "energy_required) VALUES (?, ?, ?, ?)",
                (
                    output_id,
                    f"Рецепт: {recipe.get('id', output_id)}",
                    int(recipe.get("output_quantity", 1)),
                    float(recipe.get("energy_required", 0)),
                ),
            )
            recipe_ids[recipe.get("id")] = int(cursor.lastrowid)
        for component in seed.get("recipe_components", []):
            recipe_id = recipe_ids.get(component.get("recipe_id"))
            item_id = item_ids.get(component.get("item_id"))
            if recipe_id is None or item_id is None:
                continue
            conn.execute(
                "INSERT INTO recipe_components (recipe_id, item_id, quantity) "
                "VALUES (?, ?, ?)",
                (recipe_id, item_id, int(component["quantity"])),
            )


class Database:
    """Small wrapper around the project SQLite file."""

    def __init__(self, path: Path | str | None = None) -> None:
        self.path = Path(path) if path is not None else DB_PATH
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        ensure_schema(self.conn)
        seed_if_empty(self.conn)
        seed = read_seed()
        seed_prices = seed_default_prices(seed)
        self._seed_prices = {
            item["name"]: seed_prices.get(item.get("id"), 0.0)
            for item in seed.get("items", [])
        }

    def load(self) -> tuple[Catalog, dict[int, float], dict[int, float]]:
        """Returns the catalog, current prices and default (seed) prices."""
        recipe_rows = self.conn.execute(
            "SELECT id, output_item_id, output_quantity FROM recipes ORDER BY id"
        ).fetchall()
        components: dict[int, list[tuple[int, int]]] = defaultdict(list)
        for row in self.conn.execute(
            "SELECT recipe_id, item_id, quantity FROM recipe_components ORDER BY rowid"
        ):
            components[row["recipe_id"]].append((row["item_id"], row["quantity"]))

        by_output: dict[int, tuple[int, tuple[tuple[int, int], ...]]] = {}
        for row in recipe_rows:
            by_output.setdefault(
                row["output_item_id"],
                (row["output_quantity"], tuple(components[row["id"]])),
            )

        prices = {
            int(row["item_id"]): float(row["purchase_price"])
            for row in self.conn.execute("SELECT item_id, purchase_price FROM prices")
        }

        items: dict[int, Item] = {}
        order: list[int] = []
        defaults: dict[int, float] = {}
        for row in self.conn.execute("SELECT id, name, icon, color FROM items ORDER BY id"):
            item_id = int(row["id"])
            output_qty, recipe = by_output.get(item_id, (1, ()))
            items[item_id] = Item(
                id=item_id,
                name=row["name"],
                icon=row["icon"],
                color=row["color"],
                output_qty=output_qty,
                recipe=recipe,
            )
            order.append(item_id)
            default = self._seed_prices.get(row["name"], prices.get(item_id, 0.0))
            defaults[item_id] = float(default)
            prices.setdefault(item_id, float(default))

        return Catalog(items=items, order=tuple(order), defaults=defaults), prices, defaults

    def save_price(self, item_id: int, price: float) -> None:
        with self.conn:
            self.conn.execute(
                "INSERT INTO prices (item_id, purchase_price) VALUES (?, ?) "
                "ON CONFLICT(item_id) DO UPDATE SET purchase_price = excluded.purchase_price",
                (item_id, float(price)),
            )

    def reset_prices(self, defaults: dict[int, float]) -> None:
        with self.conn:
            for item_id, price in defaults.items():
                self.conn.execute(
                    "INSERT INTO prices (item_id, purchase_price) VALUES (?, ?) "
                    "ON CONFLICT(item_id) DO UPDATE SET purchase_price = excluded.purchase_price",
                    (item_id, float(price)),
                )

    def close(self) -> None:
        self.conn.close()

    def __enter__(self) -> "Database":
        return self

    def __exit__(self, *_exc_info) -> None:
        self.close()
