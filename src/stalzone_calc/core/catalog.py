"""JSON catalog: items, recipes and default prices are edited in ``seed.json``."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

from .models import Catalog, Item

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
SEED_PATH = DATA_DIR / "seed.json"
PRICES_PATH = DATA_DIR / "prices.json"


class CatalogError(ValueError):
    """Raised when ``seed.json`` cannot be turned into a catalog."""


def _as_int(value: object, where: str, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise CatalogError(f"{where}: ожидается целое число")
    number = int(value)
    if number < minimum:
        raise CatalogError(f"{where}: число должно быть не меньше {minimum}")
    return number


def load_catalog(path: Path | str = SEED_PATH) -> Catalog:
    """Reads items and recipes from the JSON file."""
    source = Path(path)
    try:
        with source.open(encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError as error:
        raise CatalogError(f"Файл не найден: {source}") from error
    except json.JSONDecodeError as error:
        raise CatalogError(
            f"{source.name}: ошибка JSON в строке {error.lineno}, столбец {error.colno}"
        ) from error
    except OSError as error:
        raise CatalogError(f"Не удалось прочитать {source.name}: {error}") from error

    if not isinstance(data, dict):
        raise CatalogError(f"{source.name}: корень файла должен быть объектом")

    raw_items = data.get("items")
    if not isinstance(raw_items, list) or not raw_items:
        raise CatalogError(f"{source.name}: список items пуст или отсутствует")

    items: dict[int, Item] = {}
    order: list[int] = []
    defaults: dict[int, float] = {}
    ids: dict[str, int] = {}

    for position, entry in enumerate(raw_items, start=1):
        where = f"items[{position - 1}]"
        if not isinstance(entry, dict):
            raise CatalogError(f"{where}: ожидается объект")
        key = entry.get("key")
        name = entry.get("name")
        if not isinstance(key, str) or not key.strip():
            raise CatalogError(f"{where}: нужен непустой key")
        if key in ids:
            raise CatalogError(f"{where}: key «{key}» повторяется")
        if not isinstance(name, str) or not name.strip():
            raise CatalogError(f"{where}: нужен непустой name")
        icon = entry.get("icon", "box")
        color = entry.get("color", "#8b919c")
        if not isinstance(icon, str) or not isinstance(color, str):
            raise CatalogError(f"{where}: icon и color должны быть строками")
        try:
            price = float(entry.get("price", 0))
        except (TypeError, ValueError) as error:
            raise CatalogError(f"{where}: price должен быть числом") from error
        if price < 0:
            raise CatalogError(f"{where}: price не может быть отрицательным")

        item_id = position
        ids[key] = item_id
        order.append(item_id)
        defaults[item_id] = price
        items[item_id] = Item(
            id=item_id, name=name, key=key, icon=icon, color=color
        )

    raw_recipes = data.get("recipes", [])
    if not isinstance(raw_recipes, list):
        raise CatalogError(f"{source.name}: recipes должен быть списком")

    for position, entry in enumerate(raw_recipes):
        where = f"recipes[{position}]"
        if not isinstance(entry, dict):
            raise CatalogError(f"{where}: ожидается объект")
        output_key = entry.get("output")
        if output_key not in ids:
            raise CatalogError(
                f"{where}: неизвестный output «{output_key}» — сначала добавьте предмет"
            )
        quantity = _as_int(entry.get("quantity", 1), f"{where}.quantity", 1)
        raw_components = entry.get("components")
        if not isinstance(raw_components, dict) or not raw_components:
            raise CatalogError(f"{where}: components должен быть непустым объектом")

        components: list[tuple[int, int]] = []
        for component_key, component_qty in raw_components.items():
            if component_key not in ids:
                raise CatalogError(
                    f"{where}: неизвестный компонент «{component_key}»"
                )
            components.append(
                (
                    ids[component_key],
                    _as_int(component_qty, f"{where}.{component_key}", 1),
                )
            )

        output_id = ids[output_key]
        items[output_id] = replace(
            items[output_id], output_qty=quantity, recipe=tuple(components)
        )

    return Catalog(items=items, order=tuple(order), defaults=defaults)


class CatalogStore:
    """Loads the JSON catalog and keeps user price overrides in ``prices.json``."""

    def __init__(
        self,
        seed_path: Path | str = SEED_PATH,
        prices_path: Path | str = PRICES_PATH,
    ) -> None:
        self.seed_path = Path(seed_path)
        self.prices_path = Path(prices_path)
        self._keys: dict[int, str] = {}

    def load(self) -> tuple[Catalog, dict[int, float], dict[int, float]]:
        catalog = load_catalog(self.seed_path)
        self._keys = {item_id: catalog[item_id].key for item_id in catalog.order}
        defaults = dict(catalog.defaults)
        prices = dict(defaults)

        ids_by_key = {
            catalog[item_id].key: item_id for item_id in catalog.order
        }
        for key, value in self._read_overrides().items():
            item_id = ids_by_key.get(key)
            if item_id is not None:
                prices[item_id] = value

        return catalog, prices, defaults

    def save_price(self, item_id: int, price: float) -> None:
        key = self._keys.get(item_id)
        if key is None:
            return
        overrides = self._read_overrides()
        overrides[key] = max(0, int(round(float(price))))
        self._write_overrides(overrides)

    def reset_prices(self, _defaults: dict[int, float]) -> None:
        self._write_overrides({})

    def close(self) -> None:
        """Compatibility with the SQLite store; JSON needs no cleanup."""

    def _read_overrides(self) -> dict[str, float]:
        if not self.prices_path.exists():
            return {}
        try:
            with self.prices_path.open(encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, json.JSONDecodeError):
            return {}
        if not isinstance(data, dict):
            return {}

        overrides: dict[str, float] = {}
        for key, value in data.items():
            if not isinstance(key, str) or isinstance(value, bool):
                continue
            try:
                number = float(value)
            except (TypeError, ValueError):
                continue
            if number >= 0:
                overrides[key] = number
        return overrides

    def _write_overrides(self, overrides: dict[str, float]) -> None:
        self.prices_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.prices_path.with_suffix(".tmp")
        with temporary.open("w", encoding="utf-8") as handle:
            json.dump(overrides, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
        temporary.replace(self.prices_path)


__all__ = [
    "CatalogError",
    "CatalogStore",
    "DATA_DIR",
    "PRICES_PATH",
    "SEED_PATH",
    "load_catalog",
]
