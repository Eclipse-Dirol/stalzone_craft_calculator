#!/usr/bin/env python3
"""Добавляет или обновляет рецепт крафта в seed.json.

Умеет также создавать отсутствующие предметы (интерактивно или через
``--create-missing``). Цвет нового предмета указывает пользователь.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from stalzone_calc.core.catalog import CatalogError, load_catalog  # noqa: E402

DEFAULT_SEED = SRC / "stalzone_calc" / "data" / "seed.json"


COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


class ScriptError(Exception):
    """Ошибка входных данных или невозможности добавить рецепт."""


class ItemNotFoundError(ScriptError):
    def __init__(self, query: str) -> None:
        self.query = query
        super().__init__(f"Предмет «{query}» не найден в items.")


# ------------------------------------------------------------------ formatting


def _inline_value(value: Any) -> str:
    if isinstance(value, dict):
        if not value:
            return "{}"
        body = ", ".join(
            f"{json.dumps(key, ensure_ascii=False)}: {_inline_value(item)}"
            for key, item in value.items()
        )
        return "{ " + body + " }"
    if isinstance(value, list):
        if not value:
            return "[]"
        return "[" + ", ".join(_inline_value(item) for item in value) + "]"
    return json.dumps(value, ensure_ascii=False)


def _format_list(values: list, indent: int) -> str:
    if not values:
        return "[]"
    if all(isinstance(value, dict) for value in values):
        lines = ["["]
        for index, value in enumerate(values):
            comma = "," if index < len(values) - 1 else ""
            lines.append(" " * (indent + 2) + _inline_value(value) + comma)
        lines.append(" " * indent + "]")
        return "\n".join(lines)
    return _inline_value(values)


def _format_dict(value: dict, indent: int) -> str:
    if not value:
        return "{}"
    lines = ["{"]
    entries = list(value.items())
    for index, (key, item) in enumerate(entries):
        comma = "," if index < len(entries) - 1 else ""
        key_text = json.dumps(key, ensure_ascii=False)
        if isinstance(item, dict):
            rendered = _format_dict(item, indent + 2)
        elif isinstance(item, list):
            rendered = _format_list(item, indent + 2)
        else:
            rendered = _inline_value(item)
        lines.append(" " * (indent + 2) + f"{key_text}: {rendered}{comma}")
    lines.append(" " * indent + "}")
    return "\n".join(lines)


def dump_seed(data: dict) -> str:
    return _format_dict(data, 0) + "\n"


# ------------------------------------------------------------------ data helpers


def load_seed(path: Path) -> dict:
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError as error:
        raise ScriptError(f"Файл не найден: {path}") from error
    except OSError as error:
        raise ScriptError(f"Не удалось прочитать {path}: {error}") from error
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as error:
        raise ScriptError(
            f"{path.name}: ошибка JSON в строке {error.lineno}, столбец {error.colno}"
        ) from error
    if not isinstance(data, dict):
        raise ScriptError(f"{path.name}: корень файла должен быть объектом")
    for name in ("items", "recipes", "recipe_components"):
        if not isinstance(data.get(name), list):
            raise ScriptError(f"{path.name}: раздел {name} отсутствует или не является списком")
    return data


def find_item(items: list[dict], query: str) -> dict:
    text = str(query).strip()
    if not text:
        raise ScriptError("Пустое имя предмета")
    for entry in items:
        if isinstance(entry, dict) and str(entry.get("id", "")).strip() == text:
            return entry

    folded = text.casefold()
    exact = [
        entry
        for entry in items
        if isinstance(entry, dict)
        and str(entry.get("name", "")).casefold() == folded
    ]
    if len(exact) == 1:
        return exact[0]

    matches = [
        entry
        for entry in items
        if isinstance(entry, dict) and folded in str(entry.get("name", "")).casefold()
    ]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        lines = "\n".join(
            f"  {entry.get('id')} — {entry.get('name')}" for entry in matches
        )
        raise ScriptError(
            f"Найдено несколько предметов по запросу «{text}»:\n{lines}\n"
            "Уточните запрос или укажите id."
        )
    raise ItemNotFoundError(text)


def next_item_id(items: list[dict]) -> int:
    numbers: list[int] = []
    for entry in items:
        if not isinstance(entry, dict):
            continue
        value = entry.get("id")
        if isinstance(value, bool):
            continue
        try:
            numbers.append(int(str(value).strip()))
        except ValueError:
            continue
    return max(numbers, default=0) + 1


def _default_icon_path(name: str) -> str:
    fallback = f"icons/{name}.png"
    icons_dir = DEFAULT_SEED.parent / "icons"
    try:
        for candidate in icons_dir.iterdir():
            if (
                candidate.is_file()
                and candidate.suffix.lower() == ".png"
                and candidate.stem.casefold() == name.casefold()
            ):
                return f"icons/{candidate.name}"
    except OSError:
        pass
    return fallback


def normalize_color(data: dict, raw: str | None) -> str:
    """Приводит цвет к виду #rrggbb; принимает код или название из colors."""
    text = (raw or "").strip()
    if not text:
        raise ScriptError("Цвет предмета не указан.")
    folded = text.casefold()
    for code, meaning in data.get("colors", {}).items():
        if isinstance(meaning, str) and meaning.strip().casefold() == folded:
            return str(code).strip().lower()
    if not text.startswith("#"):
        text = f"#{text}"
    if not COLOR_RE.fullmatch(text):
        raise ScriptError(
            f"Неверный цвет «{raw}». Нужен код в формате #RRGGBB "
            "или название из colors."
        )
    return text.lower()


def add_item(
    data: dict,
    name: str,
    color: str | None,
    icon: str | None = None,
) -> dict:
    items: list[dict] = data["items"]
    item_name = name.strip()
    if not item_name:
        raise ScriptError("Название предмета не может быть пустым.")
    folded = item_name.casefold()
    if any(
        isinstance(entry, dict)
        and str(entry.get("name", "")).casefold() == folded
        for entry in items
    ):
        raise ScriptError(f"Предмет «{item_name}» уже есть в items.")
    entry = {
        "id": next_item_id(items),
        "name": item_name,
        "icon": (icon or "").strip() or _default_icon_path(item_name),
        "color": normalize_color(data, color),
    }
    items.append(entry)
    return entry


def resolve_item(
    data: dict,
    query: str,
    create_missing: bool = False,
    color: str | None = None,
) -> dict:
    try:
        return find_item(data["items"], query)
    except ItemNotFoundError:
        if not create_missing:
            raise
        if color is None:
            raise ScriptError(
                f"Предмет «{query}» отсутствует в items. "
                "Для создания укажите цвет через --color (#RRGGBB или название из colors)."
            )
        return add_item(data, query, color)


def find_recipe(recipes: list[dict], output_id: Any) -> tuple[int, dict] | tuple[None, None]:
    key = str(output_id).strip()
    for index, entry in enumerate(recipes):
        if not isinstance(entry, dict):
            continue
        if str(entry.get("output_item_id", "")).strip() == key:
            return index, entry
    return None, None


def next_recipe_id(recipes: list[dict]) -> str:
    used = {
        str(entry.get("id"))
        for entry in recipes
        if isinstance(entry, dict) and entry.get("id") is not None
    }
    numbers = [
        int(match.group(1))
        for recipe_id in used
        if (match := re.fullmatch(r"r_(\d+)", recipe_id))
    ]
    number = max(numbers, default=0) + 1
    while f"r_{number}" in used:
        number += 1
    return f"r_{number}"


def parse_component_specs(
    data: dict,
    specs: list[str],
    create_missing: bool = False,
    color: str | None = None,
) -> list[tuple[dict, int]]:
    parsed: list[tuple[dict, int]] = []
    seen: set[str] = set()
    for spec in specs:
        name_part, separator, qty_part = spec.rpartition("=")
        if not separator or not name_part.strip():
            raise ScriptError(
                f"Неверный формат ингредиента «{spec}». Нужно: ПРЕДМЕТ=КОЛИЧЕСТВО"
            )
        try:
            quantity = int(qty_part.strip())
        except ValueError as error:
            raise ScriptError(
                f"Неверное количество в ингредиенте «{spec}»: нужно целое число."
            ) from error
        if quantity <= 0:
            raise ScriptError(f"Количество в ингредиенте «{spec}» должно быть больше нуля.")
        entry = resolve_item(data, name_part, create_missing, color)
        key = str(entry.get("id")).strip()
        if key in seen:
            raise ScriptError(f"Ингредиент «{entry.get('name')}» указан несколько раз.")
        seen.add(key)
        parsed.append((entry, quantity))
    return parsed


# ------------------------------------------------------------------ mutations


def build_recipe(
    data: dict,
    output: dict,
    quantity: int,
    energy: int,
    components: list[tuple[dict, int]],
    recipe_id: str | None,
    replace: bool,
) -> tuple[str, str]:
    recipes: list[dict] = data["recipes"]
    rows: list[dict] = data["recipe_components"]
    _, existing = find_recipe(recipes, output["id"])

    if existing is not None and not replace:
        raise ScriptError(
            f"У предмета «{output.get('name')}» уже есть рецепт {existing.get('id')}. "
            "Используйте --replace, чтобы заменить его."
        )

    if existing is not None:
        rid = str(existing.get("id"))
        if recipe_id is not None and str(recipe_id) != rid:
            raise ScriptError(
                f"У предмета уже есть рецепт с id «{rid}»; "
                "при --replace нельзя указать другой --id."
            )
        existing["output_quantity"] = quantity
        existing["energy_required"] = energy
        rows[:] = [
            row
            for row in rows
            if not (
                isinstance(row, dict)
                and str(row.get("recipe_id", "")).strip() == rid
            )
        ]
        action = f"Обновлён рецепт {rid}"
    else:
        rid = str(recipe_id).strip() if recipe_id is not None else next_recipe_id(recipes)
        if not rid:
            raise ScriptError("id рецепта не может быть пустым.")
        if any(
            isinstance(entry, dict) and str(entry.get("id")) == rid for entry in recipes
        ):
            raise ScriptError(f"Рецепт с id «{rid}» уже существует.")
        recipes.append(
            {
                "id": rid,
                "output_item_id": output["id"],
                "output_quantity": quantity,
                "energy_required": energy,
            }
        )
        action = f"Добавлен рецепт {rid}"

    for component, component_quantity in components:
        rows.append(
            {
                "recipe_id": rid,
                "item_id": component["id"],
                "quantity": component_quantity,
            }
        )
    return rid, action


def validate_and_save(seed_path: Path, data: dict, dry_run: bool) -> None:
    text = dump_seed(data)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w",
            encoding="utf-8",
            newline="\n",
            prefix="seed_check_",
            suffix=".json",
            dir=str(seed_path.parent),
            delete=False,
        ) as handle:
            handle.write(text)
            temporary = Path(handle.name)
        try:
            load_catalog(temporary)
        except CatalogError as error:
            raise ScriptError(f"Проверка каталога не пройдена: {error}") from error
        if not dry_run:
            temporary.replace(seed_path)
    except OSError as error:
        raise ScriptError(f"Не удалось сохранить {seed_path}: {error}") from error
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


# ------------------------------------------------------------------ output


def print_preview(
    action: str,
    output: dict,
    quantity: int,
    energy: int,
    components: list[tuple[dict, int]],
) -> None:
    print(f"{action}:")
    print(f"  результат: {output.get('name')} (id {output.get('id')}) × {quantity}")
    print(f"  energy_required: {energy}")
    print("  ингредиенты:")
    for entry, component_quantity in components:
        print(f"    {entry.get('name')} (id {entry.get('id')}) × {component_quantity}")


def _ask_int(prompt: str, default: int | None = None, minimum: int = 0) -> int:
    while True:
        raw = input(prompt).strip()
        if raw == "" and default is not None:
            return default
        try:
            value = int(raw)
        except ValueError:
            print("  Нужно целое число.")
            continue
        if value < minimum:
            print(f"  Число должно быть не меньше {minimum}.")
            continue
        return value


def _ask_color(data: dict) -> str:
    colors = data.get("colors", {})
    if isinstance(colors, dict) and colors:
        print("  Доступные цвета:")
        for code, meaning in colors.items():
            print(f"    {code} — {meaning}")
    while True:
        raw = input("  Цвет нового предмета (#RRGGBB или название): ").strip()
        try:
            return normalize_color(data, raw)
        except ScriptError as error:
            print(f"  {error}")


def _offer_new_item(data: dict, query: str) -> dict | None:
    text = query.strip()
    print(f"  Предмет «{text}» не найден в items.")
    answer = input(f"  Добавить новый предмет «{text}»? [y/N]: ").strip().casefold()
    if answer not in ("y", "yes", "д", "да"):
        return None
    color = _ask_color(data)
    entry = add_item(data, text, color)
    print(
        f"  Добавлен предмет «{entry['name']}» "
        f"(id {entry['id']}, иконка {entry['icon']}, цвет {entry['color']})."
    )
    return entry


def _ask_item(prompt: str, data: dict) -> dict:
    items: list[dict] = data["items"]
    print(prompt)
    print("Введите id или часть названия (пусто — показать список):")
    while True:
        query = input("> ").strip()
        if not query:
            print("Доступные предметы:")
            for entry in items:
                if isinstance(entry, dict):
                    print(f"  {entry.get('id')} — {entry.get('name')}")
            continue
        try:
            return find_item(items, query)
        except ItemNotFoundError as error:
            entry = _offer_new_item(data, error.query)
            if entry is not None:
                return entry
        except ScriptError as error:
            print(f"  {error}")


def read_interactive(
    data: dict, replace_requested: bool
) -> tuple[dict, int, int, list[tuple[dict, int]], bool, str | None]:
    items: list[dict] = data["items"]
    print("Добавление рецепта крафта в seed.json\n")

    output = _ask_item("Что крафтим?", data)
    _, existing = find_recipe(data["recipes"], output["id"])
    replace = replace_requested
    if existing is not None and not replace:
        answer = input(
            f"У предмета «{output.get('name')}» уже есть рецепт "
            f"{existing.get('id')}. Заменить? [y/N]: "
        ).strip().casefold()
        if answer not in ("y", "yes", "д", "да"):
            raise ScriptError("Отменено.")
        replace = True

    quantity = _ask_int("Сколько получается за цикл? [1]: ", default=1, minimum=1)
    energy = _ask_int("energy_required (энергия за цикл)? [0]: ", default=0, minimum=0)

    components: list[tuple[dict, int]] = []
    seen: set[str] = set()
    print("\nДобавляйте ингредиенты (id или часть названия). Пустая строка — завершить.")
    while True:
        query = input("Ингредиент: ").strip()
        if not query:
            break
        try:
            entry = find_item(items, query)
        except ItemNotFoundError as error:
            entry = _offer_new_item(data, error.query)
            if entry is None:
                continue
        except ScriptError as error:
            print(f"  {error}")
            continue
        key = str(entry.get("id")).strip()
        if key in seen:
            print(f"  «{entry.get('name')}» уже добавлен.")
            continue
        component_quantity = _ask_int(
            f"Количество «{entry.get('name')}»: ", minimum=1
        )
        components.append((entry, component_quantity))
        seen.add(key)

    if not components:
        raise ScriptError("Нужен хотя бы один ингредиент.")
    return output, quantity, energy, components, replace, None


# ------------------------------------------------------------------ cli


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Добавляет или обновляет рецепт крафта в seed.json."
    )
    parser.add_argument(
        "--seed",
        type=Path,
        default=DEFAULT_SEED,
        help="Путь к seed.json (по умолчанию data/seed.json проекта).",
    )
    parser.add_argument(
        "--output",
        "-o",
        help="Предмет, который крафтится: id или название.",
    )
    parser.add_argument(
        "--qty",
        type=int,
        default=None,
        help="Сколько получается за один цикл (по умолчанию 1).",
    )
    parser.add_argument(
        "--energy",
        type=int,
        default=None,
        help="energy_required рецепта (по умолчанию 0).",
    )
    parser.add_argument(
        "--component",
        "-c",
        action="append",
        default=[],
        metavar="ПРЕДМЕТ=КОЛИЧЕСТВО",
        help="Ингредиент и количество; можно повторять несколько раз.",
    )
    parser.add_argument(
        "--create-missing",
        action="store_true",
        help=(
            "Автоматически создавать отсутствующие предметы "
            "(иконка icons/ИМЯ.png; цвет задаётся через --color)."
        ),
    )
    parser.add_argument(
        "--color",
        help=(
            "Цвет создаваемых предметов: код #RRGGBB или название из colors "
            "(обязателен вместе с --create-missing)."
        ),
    )
    parser.add_argument(
        "--id",
        dest="recipe_id",
        help="id рецепта (по умолчанию следующий свободный r_N).",
    )
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Заменить существующий рецепт предмета.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Показать рецепт и проверить каталог, но не записывать файл.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    recipe_flags = any(
        (
            args.qty is not None,
            args.energy is not None,
            bool(args.component),
            args.recipe_id is not None,
            args.replace,
            args.create_missing,
            args.color is not None,
        )
    )
    if args.output is None and recipe_flags:
        parser.error(
            "Укажите --output (что крафтится) или запустите без аргументов "
            "для интерактивного режима."
        )

    try:
        data = load_seed(args.seed)
        if args.output is None:
            output, quantity, energy, components, replace, recipe_id = read_interactive(
                data, args.replace
            )
        else:
            color = (
                normalize_color(data, args.color) if args.color is not None else None
            )
            output = resolve_item(data, args.output, args.create_missing, color)
            quantity = 1 if args.qty is None else args.qty
            energy = 0 if args.energy is None else args.energy
            if quantity < 1:
                raise ScriptError("Количество результата должно быть больше нуля.")
            if energy < 0:
                raise ScriptError("energy_required не может быть отрицательным.")
            components = parse_component_specs(
                data, args.component, args.create_missing, color
            )
            if not components:
                raise ScriptError(
                    "Нужен хотя бы один ингредиент (--component ПРЕДМЕТ=КОЛИЧЕСТВО)."
                )
            replace = args.replace
            recipe_id = args.recipe_id

        _, action = build_recipe(
            data, output, quantity, energy, components, recipe_id, replace
        )
        print_preview(action, output, quantity, energy, components)

        if args.output is None:
            answer = input("\nСохранить изменения? [y/N]: ").strip().casefold()
            if answer not in ("y", "yes", "д", "да"):
                print("Изменения отменены.")
                return 0

        validate_and_save(args.seed, data, args.dry_run)
        if args.dry_run:
            print("\nDry-run: seed.json не изменён.")
        else:
            print(f"\nСохранено в {args.seed}")
        return 0
    except (KeyboardInterrupt, EOFError):
        print("\nОтменено.", file=sys.stderr)
        return 130
    except ItemNotFoundError as error:
        print(
            f"Ошибка: {error} "
            "Добавьте --create-missing, чтобы создать предмет автоматически.",
            file=sys.stderr,
        )
        return 1
    except (ScriptError, CatalogError) as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
