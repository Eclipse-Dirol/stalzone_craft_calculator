"""JSON catalog: items, recipes and default prices are edited in ``seed.json``."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

from .models import Catalog, Item
from .paths import resource_dir, user_data_dir

DATA_DIR = resource_dir()
SEED_PATH = DATA_DIR / "seed.json"
PRICES_PATH = user_data_dir() / "prices.json"
ENERGY_PRICE_KEY = "__energy_price__"
ENERGY_QTY_KEY = "__energy_qty__"
STACK_QTY_PREFIX = "__stack_qty__:"


class CatalogError(ValueError):
    """Raised when ``seed.json`` cannot be turned into a catalog."""


def _as_int(value: object, where: str, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise CatalogError(f"{where}: ожидается целое число")
    number = int(value)
    if number < minimum:
        raise CatalogError(f"{where}: число должно быть не меньше {minimum}")
    return number


def _as_key(value: object, where: str) -> str:
    """id можно писать числом (1) или строкой ("1") — это одно и то же."""
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise CatalogError(f"{where}: нужен id (число или строка)")
    key = str(value).strip()
    if not key:
        raise CatalogError(f"{where}: id не может быть пустым")
    return key


def _as_list(data: dict, name: str, file_name: str) -> list:
    value = data.get(name, [])
    if not isinstance(value, list):
        raise CatalogError(f"{file_name}: {name} должен быть списком")
    return value


def _find(ids: dict[str, int], value: object, where: str) -> int:
    key = _as_key(value, where)
    if key not in ids:
        raise CatalogError(f"{where}: предмета с id «{key}» нет в items")
    return ids[key]


def _check_cycles(items: dict[int, Item]) -> None:
    """Рецепт не должен требовать сам себя (напрямую или по цепочке)."""
    done: set[int] = set()
    path: set[int] = set()

    def visit(item_id: int) -> None:
        if item_id in path:
            raise CatalogError(f"рецепты зациклены на предмете «{items[item_id].name}»")
        if item_id in done:
            return
        path.add(item_id)
        for component_id, _ in items[item_id].recipe or ():
            visit(component_id)
        path.remove(item_id)
        done.add(item_id)

    for item_id in items:
        visit(item_id)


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
    ids: dict[str, int] = {}  # id из файла -> внутренний номер предмета

    for position, entry in enumerate(raw_items):
        where = f"items[{position}]"
        if not isinstance(entry, dict):
            raise CatalogError(f"{where}: ожидается объект")
        key = _as_key(entry.get("id"), f"{where}.id")
        name = entry.get("name")
        if key in ids:
            raise CatalogError(f"{where}: id «{key}» повторяется")
        if not isinstance(name, str) or not name.strip():
            raise CatalogError(f"{where}: нужен непустой name")
        icon = entry.get("icon", "box")
        color = entry.get("color", "#8b919c")
        if not isinstance(icon, str) or not isinstance(color, str):
            raise CatalogError(f"{where}: icon и color должны быть строками")

        item_id = position + 1
        ids[key] = item_id
        order.append(item_id)
        items[item_id] = Item(id=item_id, name=name, key=key, icon=icon, color=color)

    # рецепты: сначала сами рецепты, затем их ингредиенты из recipe_components
    recipes: dict[str, tuple[int, int, int]] = {}  # id -> (предмет, выход, энергия)
    outputs: set[int] = set()
    for position, entry in enumerate(_as_list(data, "recipes", source.name)):
        where = f"recipes[{position}]"
        if not isinstance(entry, dict):
            raise CatalogError(f"{where}: ожидается объект")
        recipe_id = _as_key(entry.get("id"), f"{where}.id")
        if recipe_id in recipes:
            raise CatalogError(f"{where}: id «{recipe_id}» повторяется")
        output_id = _find(ids, entry.get("output_item_id"), f"{where}.output_item_id")
        if output_id in outputs:
            raise CatalogError(
                f"{where}: у предмета «{items[output_id].name}» уже есть рецепт, "
                "несколько рецептов программа пока не поддерживает"
            )
        outputs.add(output_id)
        quantity = _as_int(entry.get("output_quantity", 1), f"{where}.output_quantity", 1)
        energy = _as_int(entry.get("energy_required", 0), f"{where}.energy_required", 0)
        recipes[recipe_id] = (output_id, quantity, energy)

    components: dict[str, dict[int, int]] = {recipe_id: {} for recipe_id in recipes}
    for position, entry in enumerate(_as_list(data, "recipe_components", source.name)):
        where = f"recipe_components[{position}]"
        if not isinstance(entry, dict):
            raise CatalogError(f"{where}: ожидается объект")
        recipe_id = _as_key(entry.get("recipe_id"), f"{where}.recipe_id")
        if recipe_id not in recipes:
            raise CatalogError(f"{where}: неизвестный recipe_id «{recipe_id}»")
        item_id = _find(ids, entry.get("item_id"), f"{where}.item_id")
        if item_id in components[recipe_id]:
            raise CatalogError(f"{where}: этот ингредиент в рецепте уже есть")
        components[recipe_id][item_id] = _as_int(
            entry.get("quantity"), f"{where}.quantity", 1
        )

    for recipe_id, (output_id, quantity, energy) in recipes.items():
        if not components[recipe_id]:
            raise CatalogError(f"рецепт «{recipe_id}»: нет ни одного ингредиента")
        items[output_id] = replace(
            items[output_id],
            output_qty=quantity,
            energy=energy,
            recipe=tuple(components[recipe_id].items()),
        )
    _check_cycles(items)

    # цены по умолчанию (необязательный блок); цена не задана или null = 0
    raw_prices = data.get("prices", {})
    if not isinstance(raw_prices, dict):
        raise CatalogError(
            f"{source.name}: prices должен быть объектом с разделами buy и sell"
        )
    for section_name in ("buy", "sell"):
        if not isinstance(raw_prices.get(section_name, []), list):
            raise CatalogError(
                f"{source.name}: prices.{section_name} должен быть списком"
            )
    defaults: dict[int, float] = {item_id: 0.0 for item_id in order}
    for position, entry in enumerate(raw_prices.get("buy", [])):
        where = f"prices.buy[{position}]"
        if not isinstance(entry, dict):
            raise CatalogError(f"{where}: ожидается объект")
        item_id = _find(ids, entry.get("item_id"), f"{where}.item_id")
        price = entry.get("purchase_price")
        if price is not None:
            defaults[item_id] = float(_as_int(price, f"{where}.purchase_price", 0))

    raw_colors = data.get("colors", {})
    if not isinstance(raw_colors, dict):
        raise CatalogError(f"{source.name}: colors должен быть объектом")
    colors: dict[str, str] = {}
    for code, meaning in raw_colors.items():
        if not isinstance(code, str) or not code.strip():
            raise CatalogError(
                f"{source.name}: colors: ключ должен быть непустой строкой с кодом цвета"
            )
        if not isinstance(meaning, str) or not meaning.strip():
            raise CatalogError(
                f"{source.name}: colors.{code}: нужна непустая расшифровка"
            )
        colors[code] = meaning

    return Catalog(
        items=items,
        order=tuple(order),
        defaults=defaults,
        colors=colors,
    )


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
        overrides[key] = max(0.0, float(price))
        self._write_overrides(overrides)

    def reset_prices(self, _defaults: dict[int, float]) -> None:
        self._write_overrides({})

    def load_custom_item_ids(self) -> set[int]:
        keys = self._read_overrides()
        return {
            item_id
            for item_id, key in self._keys.items()
            if key in keys
        }

    def load_stack_qtys(self) -> dict[int, int]:
        overrides = self._read_overrides()
        result: dict[int, int] = {}
        for item_id, key in self._keys.items():
            value = overrides.get(f"{STACK_QTY_PREFIX}{key}")
            if value is not None:
                result[item_id] = max(1, int(round(value)))
        return result

    def save_stack_qty(self, item_id: int, qty: int) -> None:
        key = self._keys.get(item_id)
        if key is None:
            return
        overrides = self._read_overrides()
        stack_key = f"{STACK_QTY_PREFIX}{key}"
        value = max(1, int(qty))
        if value > 1:
            overrides[stack_key] = float(value)
        else:
            overrides.pop(stack_key, None)
        self._write_overrides(overrides)

    def load_energy_settings(self) -> tuple[float, int]:
        overrides = self._read_overrides()
        price = max(0.0, float(overrides.get(ENERGY_PRICE_KEY, 0.0)))
        qty = max(1, int(round(overrides.get(ENERGY_QTY_KEY, 1.0))))
        return price, qty

    def save_energy_settings(self, price: float, qty: int) -> None:
        overrides = self._read_overrides()
        value = max(0.0, float(price))
        count = max(1, int(qty))
        if value > 0.0:
            overrides[ENERGY_PRICE_KEY] = value
        else:
            overrides.pop(ENERGY_PRICE_KEY, None)
        if count > 1:
            overrides[ENERGY_QTY_KEY] = float(count)
        else:
            overrides.pop(ENERGY_QTY_KEY, None)
        self._write_overrides(overrides)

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
