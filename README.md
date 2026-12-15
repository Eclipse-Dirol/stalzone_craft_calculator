# Stalzone Craft Calculator

Калькулятор крафта Stalzone — desktop-приложение на Python и PySide6.
Текущая версия: **0.1.1**.

## Запуск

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

## Вкладки

- **Скуп** — список товаров с ценой и количеством, суммы по карточкам, итог, «Сбросить» и «Копировать».
- **Крафт** — плитки крафтов, граф зависимостей, себестоимость и список «Нужно купить».
  Узлы можно перетаскивать; клик по узлу с жёлтым кольцом переключает «крафтить / купить».
- **Цены** — редактирование цен покупки с поиском; изменённые цены сохраняются в `prices.json`.

## Данные

Все данные лежат в `src/stalzone_calc/data/`:

- `seed.json` — предметы, рецепты, ингредиенты и цены по умолчанию.
- `icons/` — изображения предметов (PNG). Имя файла в `icon` указывается относительно `data/`.
- `prices.json` — создаётся автоматически при изменении цен; хранит только отличия от `seed.json`.
  Кнопка «Сбросить цены» очищает файл. В git не попадает.
- `database.db` — SQLite-заготовка для будущих проектов; текущее приложение её не использует
  (слой `core/db.py` умеет заполняться из `seed.json`).

### Формат `seed.json`

```json
{
  "items": [
    { "id": 1, "name": "Аномальная плазма", "icon": "icons/Аномальная плазма.png", "color": "#b07cf0" }
  ],
  "recipes": [
    { "id": "r_1", "output_item_id": 4, "output_quantity": 30, "energy_required": 1200 }
  ],
  "recipe_components": [
    { "recipe_id": "r_1", "item_id": 1, "quantity": 1 }
  ],
  "prices": [
    { "item_id": 1, "purchase_price": 1200 }
  ]
}
```

- `items[].id` — числовой id предмета (уникальный). На него ссылаются рецепты, ингредиенты и цены.
- `items[].icon` — путь к картинке относительно `data/` (например `icons/Железо.png`).
  Если файла нет, показывается нейтральная иконка-заглушка.
- `items[].color` — цвет акцента карточки/графа (`#RRGGBB`), необязателен.
- `recipes[].output_item_id` / `output_quantity` — что и сколько получается за один цикл крафта.
- `recipe_components` — расход ингредиентов на один цикл; порядок строк задаёт порядок в графе.
- `prices[].purchase_price` — цена покупки по умолчанию; `null` или отсутствие = 0.
- У предмета может быть только один рецепт; циклические рецепты запрещены и дают понятную ошибку.

### Цвета

Используется палитра акцентов:

| Цвет | Код | Для чего |
|---|---|---|
| Фиолетовый | `#b07cf0` | аномалии и аномальные крафты |
| Зелёный | `#4fd88a` | органика, реагенты |
| Синий | `#4db8f0` | газы, жидкости |
| Бежевый | `#b9ad97` | металлы, детали, части |
| Янтарный | `#e8a83a` | топливо, технические компоненты |
| Красный | `#f0605d` | опасные/особые материалы |

### Как добавить крафт

1. Добавьте предмет в `items` (если его ещё нет) и положите картинку в `data/icons/`.
2. Добавьте рецепт в `recipes` с новым `id` (например `r_11`).
3. Добавьте строки в `recipe_components` с тем же `recipe_id` и нужными `item_id`/`quantity`.
4. При необходимости добавьте цену в `prices`.
5. Перезапустите приложение. При ошибке в JSON или неизвестном id появится диалог с причиной.

## Сборка exe

Локально (Windows):

```powershell
.\scripts\build_exe.ps1
```

Скрипт создаст `.venv` при необходимости, поставит зависимости и PyInstaller,
затем соберёт `dist\StalzoneCraftCalculator.exe`. Повторная сборка без установки:

```powershell
.\scripts\build_exe.ps1 -NoInstall
```

Готовый файл — один exe, установка не нужна. `seed.json` и все картинки
запакованы внутрь. Изменённые цены сохраняются отдельно:
`%APPDATA%\StalzoneCraftCalculator\prices.json`.

Вручную:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[build]"
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean packaging\stalzone_calc.spec
```

## Релиз на GitHub

Релиз собирается автоматически по тегу (workflow `.github/workflows/release.yml`):

```powershell
git tag -a v0.2.0 -m "Version 0.2.0"
git push origin main
git push origin v0.2.0
```

После отправки тега GitHub Actions соберёт Windows-exe и опубликует релиз
`Stalzone Craft Calculator v0.2.0` с файлами:

- `StalzoneCraftCalculator.exe` — готовое приложение;
- `StalzoneCraftCalculator-v0.2.0-win64.zip` — exe + README.

Релиз можно запустить и вручную: вкладка **Actions** → **Release** →
**Run workflow** (сборка без публикации тега).

