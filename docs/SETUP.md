# Перенос проекта на другой ПК

Короткое ТЗ: что уже сделано, как развернуть проект с нуля, чем проверять
и что делать дальше. Документ рассчитан на то, чтобы открыть его на новой
машине и продолжить работу без переписки.

## 0. Реквизиты

| Параметр | Значение |
|---|---|
| Репозиторий | <https://github.com/zargaterin9967-crypto/snowfall> (private) |
| Ветка | `master` |
| Движок | Panda3D 1.10.16 (Python-биндинги) |
| Python | 3.13.x (поддерживается 3.11–3.14, под 3.15 колёс Panda3D нет) |
| ОС | Windows 10/11 x64, OpenGL 3.3+, свежие драйверы GPU |
| Состояние | играбельный прототип M1, 44 теста проходят, `ruff` чисто |

Репозиторий **приватный**: на новой машине нужен доступ к GitHub
(логин + PAT/credential manager или `gh auth login`).

## 1. Что это за проект

«Снегопад» — новогодний 3D-платформер: зимний герой-часовщик возвращает
украденные минуты, чтобы Новый год наступил. Один уровень-песочница
«Серый двор», снежинки-собирашки, процедурная походка героя, звук, HUD,
пауза, таймер и экран победы.

Сейчас в кодовой базе **только платформер**. DLC-шутер (в духе Splatoon) —
отдельный будущий проект, его кода здесь быть не должно.

Ключевые документы (читать в этом порядке):

| Документ | О чём |
|---|---|
| [CONCEPT.md](CONCEPT.md) | концепция, механики, уровни, scope |
| [ARCHITECTURE.md](ARCHITECTURE.md) | слои, паттерны, контракты, правила |
| [ASSETS.md](ASSETS.md) | сторонние CC0-ассеты и пайплайн |
| [adr/](adr/) | принятые архитектурные решения |

## 2. Быстрый старт (чистая машина)

```powershell
git clone https://github.com/zargaterin9967-crypto/snowfall.git
cd snowfall

py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -U pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

`pip install -e ".[dev]"` берёт зависимости из `pyproject.toml`
(Panda3D, panda3d-gltf, PyYAML + pytest/ruff). Если editable-установка
не нужна, эквивалент:

```powershell
.\.venv\Scripts\python.exe -m pip install panda3d panda3d-gltf pyyaml pytest ruff
```

Запуск:

```powershell
.\.venv\Scripts\python.exe main.py
```

## 3. Если нет Git / нужен офлайн-перенос

1. На GitHub: **Code → Download ZIP**, распаковать в любую папку
   (путь без пробелов и кириллицы — так меньше сюрпризов с Python).
2. `.venv` **не копировать** между машинами: она привязана к пути и версии
   Python. Создать заново командами из раздела 2.
3. Переносить нужно всё, кроме `.venv/`, `__pycache__/`, `.pytest_cache/`,
   `.ruff_cache/`. Конвертированные модели `content/models/` **входят
   в репозиторий** — игра запускается без скачивания сторонних паков.

## 4. Проверка, что всё встало

```powershell
.\.venv\Scripts\python.exe -m pytest -q            # 44 passed
.\.venv\Scripts\python.exe -m ruff check .         # All checks passed
.\.venv\Scripts\python.exe tools\run_headless.py   # смоук без окна
.\.venv\Scripts\python.exe tools\jump_check.py     # прыжок через путь меню → игра
.\.venv\Scripts\python.exe tools\win_check.py      # сбор всех снежинок → победа
.\.venv\Scripts\python.exe tools\screenshot.py m1  # docs/shots/m1.png
.\.venv\Scripts\python.exe tools\screenshot.py crouch --crouch  # docs/shots/crouch.png
```

Если `jump_check.py` печатает `OK` и высоту около 2.0 м — ввод и физика целы.

## 5. Ассеты (что в репозитории, а что нет)

| Что | Где | В git |
|---|---|---|
| Конвертированные модели `.bam` + текстуры | `content/models/` | да |
| Звуковые эффекты `.ogg` | `content/audio/` | да |
| Исходные CC0-паки Kenney | `assets/third_party/` | нет (`.gitignore`) |
| Скачанные архивы | `assets/_downloads/` | нет |
| Промежуточная сборка | `assets/build/` | нет |

Для запуска игры исходники не нужны. Если нужно пересобрать модели
или добавить новые:

```powershell
.\.venv\Scripts\python.exe tools\fetch_assets.py   # скачать паки в assets/third_party
.\.venv\Scripts\python.exe tools\build_models.py   # GLB → BAM в content/models
```

`build_models.py` конвертирует через `gltf2bam --textures copy --legacy-materials`
и складывает 41 модель (18 персонажей + 23 пропса). Список пропсов — в начале
скрипта. Модели Kenney смотрят в **-Y**, поэтому персонажу в тюнинге задан
`yaw: 180`.

## 6. Управление

| Действие | Клавиши |
|---|---|
| Движение | WASD / стрелки; A/D — боком |
| Присед | Shift (удерживать) |
| Прыжок, двойной прыжок | Space |
| Камера | автоматически встаёт за спину, когда персонаж стоит |
| Зум | колесо мыши |
| Пауза | Esc |
| Рестарт после победы | Enter |
| Рестарт уровня | F2 |
| Телепорт на спавн | F3 |
| Отладочный оверлей | F1 |

## 7. Где что настраивается

| Файл | Что внутри |
|---|---|
| `content/tuning/platformer.yaml` | движение (`run_speed`, `crouch_speed`), камера, биндинги (включая `crouch: [shift, lshift, rshift]`), модель персонажа (`player.model/height/yaw/accessories`) |
| `content/levels/graybox.json` | боксы `pos/size/color/grid`, снежинки `pos/value`, декор `props` |
| `snowfall/core/render/materials.py` | палитра. **Правило:** в `PALETTE` цвета задаются как sRGB, `color()` переводит их в линейные — окно работает с `framebuffer-srgb true` |
| `snowfall/core/app/bootstrap.py` | окно, PRC, свет, туман, фон |
| `snowfall/core/render/snow.py` | процедурный снегопад |
| `snowfall/core/render/sky.py` | небо-сфера: градиент, звёзды |
| `snowfall/core/render/models.py` | нормализованная загрузка BAM: высота/габарит, центр по X/Y, ступни на z=0 |
| `snowfall/core/render/rig.py` | процедурная походка: суставы `leg-*`, `arm-*`, `torso`, `head`; idle/walk/air |
| `snowfall/core/render/footsteps.py` | пул снежных пылинок из-под ног |
| `snowfall/core/audio/sfx.py` | звуки через `loader.loadSfx`, безопасный фолбэк без аудио |
| `content/audio/` | `step-0…4.ogg`, `collect.ogg`, `win.ogg` (CC0 Kenney) |

Смена скина персонажа — одна строка в `platformer.yaml`:

```yaml
player:
  model: content/models/characters/character-k.bam
```

Доступные варианты: `character-a` … `character-r`. Контактные листы для
выбора: `docs/shots/characters.png` (спереди) и `characters-back.png` (сзади);
перегенерировать — `tools/character_sheet.py`.

## 8. Архитектура за минуту

```
modes/platformer  →  core  →  panda3d
```

- `core` не импортирует `modes.*`; правила и контракты — в ARCHITECTURE.md.
- Вход: `main.py` → `snowfall/game.py` → `core/app/bootstrap.py` → режим.
- Симуляция фиксированным шагом 1/60 с, визуал интерполируется.
- Физика персонажа — `BulletCharacterControllerNode` + собственный
  `probe_ground` (лучи), гравитация своя.
- Контент data-driven: YAML/JSON, схема версионируется.
- `Space` принадлежит `ActionMap`; состояния **не должны** делать
  `base.ignore("space")` — на этом уже ломался прыжок после меню.

## 9. Что готово (M0 + M1)

M0 — каркас:

- кинематический контроллер: бег, присед на `Shift` (`crouch_speed`),
  прыжок, двойной прыжок, coyote-time, jump buffer, переменная высота прыжка;
- фиксированный шаг 1/60 + интерполяция, следящая камера без ручного вращения;
- песочница «Серый двор», снежинки, HUD, пауза, оверлей, hot reload тюнинга;
- тесты + headless-смоук.

M1 — внешний вид, движение и звук:

- персонаж Kenney Blocky Characters (сейчас `character-k`) с шапкой и шарфом,
  blob-тень по высоте над землёй;
- **процедурная анимация**: у модели отдельные узлы `leg-left/right`,
  `arm-left/right`, `torso`, `head`, поэтому код вращает суставы — походка,
  мах рук, скрутка торса, дыхание в покое, поза в воздухе, присед на `Shift`
  и короткое приседание на приземлении. GLB-анимации Kenney (idle/walk/sprint)
  не переносятся `gltf2bam` без скина, поэтому риг собран в
  `core/render/rig.py`;
  шапка и шарф привязаны к голове/торсу через `wrt_reparent_to`;
- снежная пыль из-под ног (`core/render/footsteps.py`);
- конвейер GLB → BAM (`tools/build_models.py`), декор уровня: ёлки, подарки,
  фонарь, забор, сани, олень, камни, сугробы;
- снежинки-собирашки из Kenney (`snowflake-a/b/c`): билборд к камере,
  вращение в плоскости экрана, пульсация и покачивание; центрирование и
  обёртка `billboard → spin` вынесены в `core/render/sprites.py`;
- процедурный снегопад и небо со звёздами;
- sRGB-корректная палитра (иначе красный выглядел розовым);
- цель уровня и таймер: собрал все снежинки → экран «Уровень пройден»,
  `Enter` — ещё раз, `Esc` — пауза;
- звук из CC0-паков Kenney: хруст снега на шагах, прыжок, приземление, коллект,
  джингл победы; в headless аудио отключено (`audio-library-name null`);
- исправлен ввод: меню больше не отбирает `Space`, добавлена регрессия
  `tests/test_jump_input.py`; победа проверяется `tools/win_check.py`;
- 44 теста, включая `tests/test_rig.py` (позы суставов, присед),
  `tests/test_movement.py` (скорость приседа), `tests/test_camera.py`
  (кратчайшая дуга автодоворота) и `tests/test_win.py`.

## 10. Что дальше (backlog)

1. Подтвердить скин героя (или выбрать другой `character-*` и пересобрать
   `tools/hero_shot.py`).
2. Полировка анимации: переходы idle ↔ walk, ускорение цикла под скорость,
   колени/локти (сейчас суставов ровно столько, сколько в модели).
3. Враги/препятствия, чекпоинты, движущиеся платформы; финиш-ёлка как
   альтернатива сбору всех снежинок.
4. Звук: фоновая музыка, миксер громкости, звук меню (эффекты уже есть).
5. UI: меню/настройки на `kenney_ui_pack`.
6. Дополнительные уровни и переходы между ними.
7. Quaternius Platformer Kit не скачан (квота Google Drive) — команда повтора
   в [ASSETS.md](ASSETS.md), на текущую сборку не влияет.

## 11. Известные особенности

- В offscreen-скриншотах FPS нестабильный (45–65) — это артефакт рендера
  без окна, а не производительность игры.
- В headless-режиме аудио отключено (`audio-library-name null`), поэтому
  скриншоты и тесты не издают звуков.
- Panda3D в PowerShell может писать служебный шум в stderr и возвращать
  код 1 из-за пайплайна; проверять реальный результат по строкам `OK`
  и `$LASTEXITCODE` после перенаправления в лог.
- Кракозябры в консоли: `chcp 65001` и `$env:PYTHONIOENCODING = "utf-8"`.
- Если окно чёрное — обновить драйверы GPU и запустить `tools/run_headless.py`,
  чтобы отделить проблему рендера от логики.
- `get_tight_bounds()` возвращает границы в пространстве родителя и меняется
  после `set_scale` — загрузчик моделей учитывает это, не «нормализовать» повторно.
