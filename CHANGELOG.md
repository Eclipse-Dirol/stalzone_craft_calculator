# Changelog

Все заметные изменения проекта.
Формат основан на [Keep a Changelog](https://keepachangelog.com/ru/1.1.0/),
версии — по [Semantic Versioning](https://semver.org/lang/ru/).

## [Unreleased]

### Changed

- Поле начальной суммы на вкладке «Прибыль» разделяет разряды пробелами
  так же, как итоговые суммы.

## [0.3.1] - 2026-12-30

### Changed

- Вкладка «Прибыль» упрощена: убраны расчёт себестоимости и прибыль по
  строкам; внизу теперь начальная сумма, итого и чистый профит
  (итого минус начальная сумма).

## [0.3.0] - 2026-12-30

### Added

- Вкладка «Прибыль»: список товаров с ценой продажи, количеством и итоговой
  стоимостью строки; считает выручку, себестоимость и прибыль по каждому
  товару и общую прибыль.
- Скрипт `scripts/add_craft.py` для добавления и замены рецептов крафта
  в `seed.json` (CLI-аргументы или интерактивный режим, проверка каталогом).
  Отсутствующие предметы можно создать на месте: интерактивно по запросу
  или автоматически через `--create-missing`.
- В `seed.json` добавлена закупочная цена «Мякоть лимонника» — 1500.

### Changed

- В `seed.json` блок `prices` разделён на секции `buy` и `sell`: текущие
  закупочные цены перенесены в `buy`, `sell` пока пустой задел для будущей вкладки.
- Панель вкладок в шапке отделена от верхней и нижней линий небольшими
  отступами и выглядит как отдельный «островок».

## [0.2.3] - 2026-12-18

### Fixed

- Кнопки «+» и «−» в карточке скупа теперь обновляют количество в расчёте:
  раньше менялось только поле, а сумма строки и итог оставались прежними.

## [0.2.2] - 2026-12-17

### Changed

- При запуске вкладки «Скуп» и «Крафт» пусты: предметы больше не добавляются
  автоматически, их нужно выбирать вручную.

## [0.2.1] - 2026-12-16

### Fixed

- Убраны мелькающие окна при запуске: карточки страницы «Цены» больше не
  показываются как отдельные окна до добавления в сетку.

## [0.2.0] - 2026-12-16

### Added

- Установщик Inno Setup: установка для текущего пользователя в
  `%LOCALAPPDATA%\Programs\StalzoneCraftCalculator`, ярлык в меню «Пуск»,
  необязательный ярлык на рабочем столе, запуск после установки и штатное удаление.
- Локальный скрипт сборки собирает и папку приложения, и установщик,
  если установлен Inno Setup.
- Проверка в workflow: версия в теге должна совпадать с версией
  в `pyproject.toml` и `stalzone_calc.__version__`.

### Changed

- Приложение собирается как папка (exe + `data` + `libs`) вместо одного exe:
  запуск быстрее, меньше ложных срабатываний антивирусов.
- Каталог `seed.json` и иконки лежат в `data` рядом с exe и правятся
  без пересборки приложения.
- В релиз публикуются установщик `StalzoneCraftCalculator-Setup-<версия>.exe`
  и портативный архив `StalzoneCraftCalculator-<версия>-win64.zip`.

### Removed

- Публикация одиночного `StalzoneCraftCalculator.exe`: без папок `data` и `libs`
  он не работает.

## [0.1.2] - 2026-12-16

### Changed

- Все расчёты, форматирование и фильтрация перенесены из интерфейса
  в `core/service.py`; интерфейс только отображает готовые данные.

## [0.1.1] - 2026-12-15

### Added

- Сборка автономного Windows-exe через PyInstaller и публикация в GitHub Releases
  по тегу.
- Скрипт локальной сборки `scripts/build_exe.ps1`.

## [0.1.0] - 2026-12-15

### Added

- Каталог из `seed.json`: предметы, рецепты, цены, цвета и иконки.
- Настоящие иконки предметов вместо заглушек.
- Сохранение изменённых цен в `prices.json`.

### Changed

- Калькулятор переведён на PySide6 с JSON-каталогом.

[Unreleased]: https://github.com/Eclipse-Dirol/stalzone_craft_calculator/compare/v0.3.1...HEAD
[0.3.1]: https://github.com/Eclipse-Dirol/stalzone_craft_calculator/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/Eclipse-Dirol/stalzone_craft_calculator/compare/v0.2.3...v0.3.0
[0.2.3]: https://github.com/Eclipse-Dirol/stalzone_craft_calculator/compare/v0.2.2...v0.2.3
[0.2.2]: https://github.com/Eclipse-Dirol/stalzone_craft_calculator/compare/v0.2.1...v0.2.2
[0.2.1]: https://github.com/Eclipse-Dirol/stalzone_craft_calculator/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/Eclipse-Dirol/stalzone_craft_calculator/compare/v0.1.2...v0.2.0
[0.1.2]: https://github.com/Eclipse-Dirol/stalzone_craft_calculator/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/Eclipse-Dirol/stalzone_craft_calculator/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/Eclipse-Dirol/stalzone_craft_calculator/releases/tag/v0.1.0
