# Снегопад / Snowfall

3D-платформер про снеговика-часовщика, который возвращает украденные минуты,
чтобы Новый год наступил. Python + Panda3D, Windows.

## Документы

| Документ | О чём |
|---|---|
| [docs/CONCEPT.md](docs/CONCEPT.md) | концепция игры, механики, уровни, scope |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | слои, паттерны, контракты, правила |
| [docs/ASSETS.md](docs/ASSETS.md) | сторонние CC0-ассеты и пайплайн |
| [docs/adr/](docs/adr/) | принятые архитектурные решения |

## Что готово (M0)

- кинематический контроллер на Bullet: бег, прыжок, двойной прыжок,
  coyote-time 0.12 с, jump buffer 0.15 с, переменная высота прыжка;
- фиксированный шаг симуляции 1/60 с и интерполяция визуала между тиками;
- орбитальная камера с пружинным сглаживанием и зумом;
- песочница «Серый двор»: ступени, узкий мост, яма, башня под двойной прыжок, стена;
- снежинки-собирашки, HUD, пауза, отладочный оверлей;
- контент в JSON/YAML с горячей перезагрузкой тюнинга в dev-режиме;
- 33 теста + headless-смоук, `ruff` без замечаний.

Скриншоты: `docs/shots/m0.png` — вид игры, `docs/shots/m0-wide.png` — обзор уровня.

## Окружение

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -U pip
.\.venv\Scripts\python.exe -m pip install panda3d panda3d-gltf pyyaml pytest ruff
```

Python 3.13: под 3.15 колёс Panda3D пока нет.

## Ассеты

```powershell
.\.venv\Scripts\python.exe tools\fetch_assets.py
```

Скачивает CC0-паки в `assets/third_party/` (идемпотентно, `--force` для перекачки).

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
| Движение | WASD / стрелки |
| Прыжок, двойной прыжок | Space |
| Камера | Q/E |
| Зум | колесо мыши |
| Пауза | Esc |
| Начать уровень заново | F2 |
| Вернуться на точку старта | F3 |
| Отладочный оверлей | F1 |

## Тюнинг

Ощущение прыжка настраивается в `content/tuning/platformer.yaml` — гравитация,
скорости, coyote-time, буфер, сила двойного прыжка, камера, биндинги.
В запущенной игре файл перечитывается на лету (раз в 0.5 с).

Уровень — `content/levels/graybox.json`: список боксов `pos/size/color/grid`
и снежинок `pos/value`. Формат версионирован (`version: 1`), ошибки валидации
сообщают точный путь до поля.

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

# скриншот сцены (offscreen) и обзор уровня
.\.venv\Scripts\python.exe tools\screenshot.py m0
.\.venv\Scripts\python.exe tools\screenshot.py m0-wide --wide
```

## Структура

```
snowfall/            пакет игры
├─ core/             движковые подсистемы (не знают про геймплей)
└─ modes/platformer/ геймплей платформера
content/             данные: тюнинг, уровни
assets/              third_party (CC0), source, export, build
tools/               скрипты сборки, загрузки ассетов, проверок
docs/                концепция, архитектура, ADR, скриншоты
tests/               unit + headless
```

Правило зависимостей: `modes → core → panda3d`, обратных импортов нет.
Ядро не содержит кода платформера: режим подключается через `GameMode`
и регистрируется в `snowfall/game.py`.
