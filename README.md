# stalzone_craft_calculator

Калькулятор крафта Stalzone — desktop-приложение на Python и PySide6.
Предметы, рецепты и базовые цены сейчас берутся из `seed.json`.

## Запуск для проверки

Из папки проекта:

```powershell
.\.venv\Scripts\python.exe -m stalzone_calc
```

Либо активировать окружение и запустить модуль:

```powershell
.\.venv\Scripts\Activate.ps1
python -m stalzone_calc
```

После `pip install -e .` доступна команда `stalzone-calc`.

Если окружение ещё не создано:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
python -m stalzone_calc
```

Тесты:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

## Где лежат данные

- `src/stalzone_calc/data/seed.json` — единственный источник предметов, рецептов и цен по умолчанию.
- `src/stalzone_calc/data/prices.json` — создаётся автоматически, когда вы меняете цены во вкладке «Цены». Хранит только отличия от `seed.json`; кнопка «Сбросить цены» очищает файл. В git не попадает.
- `src/stalzone_calc/data/database.db` — SQLite-база и слой `core/db.py` оставлены как заготовка/справочник для будущих проектов. Текущее приложение её не использует, каталог читается из JSON.

## Как добавить крафт

1. Откройте `src/stalzone_calc/data/seed.json`.
2. Если предмета ещё нет, добавьте его в массив `items`:

```json
{ "key": "antirad", "name": "Антирад", "icon": "vial", "color": "#4fd88a", "price": 7500 }
```

`key` — уникальный латинский идентификатор, по нему рецепты ссылаются на предмет.
Доступные иконки: `med`, `roll`, `vial`, `ammo`, `tool`, `cell`, `filter`, `box`.

3. Добавьте рецепт в массив `recipes`:

```json
{
  "output": "antirad",
  "quantity": 1,
  "components": { "antiseptic": 1, "reagent": 3 }
}
```

- `output` — `key` предмета, который крафтится.
- `quantity` — сколько штук получается за один цикл (например, у патронов `30`).
- `components` — объект «ключ компонента»: количество на один цикл.

Сейчас в стартовом наборе три рецепта: `medkit`, `bandage`, `antiseptic`. Остальные предметы
(включая `antirad`, `ammo`, `repair`, `parts`, `battery`, `filter`, `detector`) пока
существуют только как покупаемые товары. Чтобы включить их крафт, достаточно добавить
рецепт по образцу выше.

4. Сохраните файл и перезапустите приложение. Если JSON сломан или указан неизвестный
   `key`, приложение покажет диалог с ошибкой и номером строки.

Пример добавления патронов:

```json
{
  "output": "ammo",
  "quantity": 30,
  "components": { "powder": 1, "metal": 2 }
}
```

Не забудьте запятую между соседними объектами в массиве и не оставляйте висячих запятых.
