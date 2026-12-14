# Снегопад / Snowfall

3D-платформер про снеговика-часовщика, который возвращает украденные минуты,
чтобы Новый год наступил. Python + Panda3D, Windows.

## Документы

| Документ | О чём |
|---|---|
| [docs/CONCEPT.md](docs/CONCEPT.md) | концепция игры, механики, уровни, scope |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | слои, паттерны, контракты, правила |
| [docs/ASSETS.md](docs/ASSETS.md) | сторонние CC0-ассеты и пайплайн |
| [docs/SETUP.md](docs/SETUP.md) | перенос на другой ПК, установка, проверки |
| [docs/adr/](docs/adr/) | принятые архитектурные решения |

## Что готово (M0 + M1)

- кинематический контроллер на Bullet: бег, присед на `Shift`, прыжок,
  двойной прыжок, coyote-time 0.12 с, jump buffer 0.15 с, переменная высота;
- фиксированный шаг симуляции 1/60 с и интерполяция визуала между тиками;
- следящая камера с пружинным сглаживанием: во время движения держит
  направление, а когда персонаж остановился — плавно встаёт ему за спину;
  ручного вращения нет, зум — колесом;
- песочница «Серый двор»: ступени, узкий мост, яма, башня под двойной прыжок, стена;
- персонаж Kenney Blocky Characters (модель, шапка и шарф, тень);
- процедурная анимация по суставам модели: походка с махом рук и ног,
  покачивание торса, дыхание в покое, поза в воздухе, присед на `Shift`
  и короткое приседание на приземлении, снежная пыль из-под ног;
  шапка и шарф едут за головой и торсом;
- конвейер GLB → BAM (`tools/build_models.py`), декор уровня: ёлки, подарки,
  фонари, забор, сани, олень, камни, сугробы; тёплые точечные фонари с
  ореолами, контактные тени, снежная текстура пола;
- снежинки-собирашки из Kenney: вращение в плоскости экрана, пульсация,
  покачивание и мягкое свечение; процедурный снегопад и небо со звёздами,
  луной и авророй;
- цель уровня: собрать все снежинки → таймер, экран «Уровень пройден»,
  рестарт по `Enter`;
- звук (Kenney, CC0): хруст снега на шагах, прыжок/приземление, сбор
  снежинки и джингл победы;
- sRGB-корректная палитра; HUD, пауза, отладочный оверлей;
- ввод: `Space` принадлежит `ActionMap`, меню его не отбирает (регрессия в тестах);
- контент в JSON/YAML с горячей перезагрузкой тюнинга в dev-режиме;
- 44 теста + headless-смоук, `ruff` без замечаний.

Скриншоты: `docs/shots/m1.png` — вид игры, `docs/shots/m1-wide.png` — обзор
уровня, `docs/shots/m2.png` — кадр шага, `docs/shots/anim-walk.png` — шесть фаз
походки, `docs/shots/snowflake-anim.png` — фазы вращения снежинки,
`docs/shots/crouch.png` — присед на `Shift`, `docs/shots/jump.png` — поза
в прыжке, `docs/shots/win.png` — финиш; `docs/shots/characters.png` — лист
персонажей для выбора скина.

## Окружение

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -U pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

Python 3.13: под 3.15 колёс Panda3D пока нет. Подробно про перенос на другую
машину — [docs/SETUP.md](docs/SETUP.md).

## Ассеты

```powershell
.\.venv\Scripts\python.exe tools\fetch_assets.py
.\.venv\Scripts\python.exe tools\build_models.py
```

`fetch_assets.py` скачивает CC0-паки Kenney в `assets/third_party/`
(идемпотентно, `--force` для перекачки). `build_models.py` конвертирует
GLB → BAM в `content/models/` — эти файлы уже лежат в репозитории, поэтому
для запуска игры скачивать паки не нужно.

## Запуск

```powershell
.\.venv\Scripts\python.exe main.py
```

Флаги окружения:

| Переменная | Значение |
|---|---|
| `SNOWFALL_HEADLESS=1` | запуск без окна (для тестов) |
| `SNOWFALL_FRAMES=<n>` | выйти после n кадров |
| `SNOWFALL_AUTOSTART=play` | пропустить меню |

## Управление

| Действие | Клавиши |
|---|---|
| Движение | WASD / стрелки; A/D — боком |
| Присед | Shift (удерживать) |
| Прыжок, двойной прыжок | Space |
| Камера | автоматически встаёт за спину, когда персонаж стоит |
| Зум | колесо мыши |
| Пауза | Esc |
| Рестарт после победы | Enter |
| Начать уровень заново | F2 |
| Вернуться на точку старта | F3 |
| Отладочный оверлей | F1 |

## Тюнинг

Ощущение прыжка настраивается в `content/tuning/platformer.yaml` — гравитация,
скорости (`run_speed`, `crouch_speed`), coyote-time, буфер, сила двойного
прыжка, камера, биндинги.
В запущенной игре файл перечитывается на лету (раз в 0.5 с).

Уровень — `content/levels/graybox.json`: список боксов `pos/size/color/grid`,
снежинок `pos/value` и декоративных `props` (модель, позиция, высота, поворот).
Формат версионирован (`version: 1`), ошибки валидации сообщают точный путь до поля.

Модель персонажа выбирается там же, в тюнинге: `player.model` (сейчас
`content/models/characters/character-k.bam`), плюс `height`, `yaw`, `accessories`
и `animation` (процедурная походка; `false` — откат к простому bob/lean).
Листы для выбора скина — `docs/shots/characters.png` и `characters-back.png`.

## Тесты и проверки

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
```

## Инструменты разработки

```powershell
# без окна: 240 кадров, сразу в игре
.\.venv\Scripts\python.exe tools\run_headless.py

# числа «ощущения»: высота прыжка, скорость бега, время приземления
.\.venv\Scripts\python.exe tools\feel_probe.py

# прыжок по реальному пути меню → игра (регрессия ввода)
.\.venv\Scripts\python.exe tools\jump_check.py

# победа: собрать все снежинки и увидеть экран «Уровень пройден»
.\.venv\Scripts\python.exe tools\win_check.py

# скриншот сцены (offscreen), обзор уровня и кадр шага
.\.venv\Scripts\python.exe tools\screenshot.py m1
.\.venv\Scripts\python.exe tools\screenshot.py m1-wide --wide
.\.venv\Scripts\python.exe tools\screenshot.py m2 --walk
.\.venv\Scripts\python.exe tools\screenshot.py jump --jump
.\.venv\Scripts\python.exe tools\screenshot.py win --win

# контактный лист походки (6 фаз), вращение снежинки, листы персонажей и герой
.\.venv\Scripts\python.exe tools\anim_sheet.py
.\.venv\Scripts\python.exe tools\flake_sheet.py
.\.venv\Scripts\python.exe tools\character_sheet.py
.\.venv\Scripts\python.exe tools\hero_shot.py
```

## Структура

```
snowfall/            пакет игры
├─ core/             движковые подсистемы (не знают про геймплей)
└─ modes/platformer/ геймплей платформера
content/             данные: тюнинг, уровни, конвертированные модели (models/)
assets/              third_party (CC0), source, export, build
tools/               скрипты сборки, загрузки ассетов, проверок
docs/                концепция, архитектура, ADR, SETUP, скриншоты
tests/               unit + headless
```

Правило зависимостей: `modes → core → panda3d`, обратных импортов нет.
Ядро не содержит кода платформера: режим подключается через `GameMode`
и регистрируется в `snowfall/game.py`.
