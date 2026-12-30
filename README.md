# Stalzone Craft Calculator

Настольный калькулятор крафта и торговли для Stalzone. Помогает посчитать
затраты на закупку ресурсов, стоимость крафта по цепочке рецептов, цены
предметов и чистую прибыль от продажи.

Работает на Windows, написан на Python и PySide6.

Текущая версия: **0.3.1**.

## Возможности

- **Скуп** — список закупаемых предметов: цена за лот, количество в лоте и
  нужное количество; цена за штуку и сумма по строке считаются автоматически.
  Внизу — итоговая сумма и общее количество; итог можно скопировать в буфер
  обмена, количество — сбросить одной кнопкой.
- **Крафт** — расчёт стоимости крафта с деревом ингредиентов и учётом
  стоимости энергии. Стоимость узлов графа считается по количеству, нужному
  для следующего крафта. Для промежуточных предметов с рецептом можно
  выбрать, крафтить их или закупать по цене.
- **Цены** — цены всех предметов за штуку и цена энергии за единицу, поиск по
  названию и сброс к значениям по умолчанию. Изменённые цены сохраняются
  между запусками.
- **Прибыль** — список продаваемых товаров: цена продажи, количество и
  итоговая стоимость строки. Внизу — начальная сумма, итого и чистый профит
  (итого минус начальная сумма).
- Тёмная тема и неоновая подсветка карточек в цвет предмета.

## Установка и запуск

### Готовая сборка (Windows)

Скачайте последний релиз со страницы
[GitHub Releases](https://github.com/Eclipse-Dirol/stalzone_craft_calculator/releases/latest).

- **Установщик** `StalzoneCraftCalculator-Setup-<версия>.exe` — установит
  приложение в `%LOCALAPPDATA%\Programs\StalzoneCraftCalculator` и создаст
  ярлык в меню «Пуск».
- **Portable-версия** `StalzoneCraftCalculator-<версия>-win64.zip` —
  распакуйте архив и запустите `StalzoneCraftCalculator.exe`.

### Запуск из исходников

Нужен Python 3.11 или новее.

```powershell
git clone https://github.com/Eclipse-Dirol/stalzone_craft_calculator.git
cd stalzone_craft_calculator
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
python -m stalzone_calc
```

После установки также доступна команда `stalzone-calc`.

## Сборка приложения

Локальная сборка portable-папки и установщика:

```powershell
.\scripts\build_exe.ps1
```

- `-SkipInstaller` — собрать только portable-папку без установщика.
- `-NoInstall` — не переустанавливать зависимости.

Для сборки установщика нужен установленный Inno Setup 6.

Релизы собираются автоматически в GitHub Actions при пуше тега `vX.Y.Z`.
Версия в теге должна совпадать с версией в `pyproject.toml` и
`src/stalzone_calc/__init__.py`.

## Каталог и свои данные

Предметы, рецепты, цвета и цены по умолчанию лежат в
`src/stalzone_calc/data/seed.json`, иконки — в `src/stalzone_calc/data/icons/`.

- `colors` — палитра: код цвета и его расшифровка.
- `items` — предметы: `id`, `name`, `icon`, `color`.
- `recipes`, `recipe_components` — рецепты и ингредиенты.
- `prices.buy` — цены закупки по умолчанию; `prices.sell` — задел для
  будущих версий.

Изменённые во вкладке «Цены» значения хранятся отдельно, в `prices.json`:

- при запуске из исходников — `src/stalzone_calc/data/prices.json`;
- в установленной или portable-версии —
  `%APPDATA%\StalzoneCraftCalculator\prices.json`.

### Добавление рецептов

Для правки `seed.json` есть скрипт `scripts/add_craft.py`:

```powershell
# интерактивный режим
python scripts/add_craft.py

# заменить рецепт существующего предмета
python scripts/add_craft.py --replace --output "Светящийся сахар" `
  --qty 30 --energy 1200 --component "Аномальная плазма=5"

# создать отсутствующие предметы (цвет обязателен)
python scripts/add_craft.py --create-missing --color "#b07cf0" `
  --output "Новый предмет" --component "Железо=2"
```

Полезные параметры: `--color` (код `#RRGGBB` или название из `colors`),
`--dry-run` (проверить без записи), `--seed` (другой путь к `seed.json`).
Запуск без аргументов спрашивает всё по шагам и сам предлагает создать
недостающие предметы.

## Структура проекта

```text
src/stalzone_calc/
  app.py            точка входа
  core/             каталог, модели, расчёты, сервис
  ui/               окно, вкладки, виджеты, тема, граф крафта
  data/             seed.json и иконки предметов
packaging/          PyInstaller spec и скрипт Inno Setup
scripts/            add_craft.py и build_exe.ps1
```

## Автор

Сделано by **CHERRY_SPORT** (ник в stalzone).

## Лицензия

Проект распространяется под лицензией
[GNU General Public License v3.0](LICENSE).

История изменений — в [CHANGELOG.md](CHANGELOG.md).
