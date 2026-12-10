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
| Состояние | играбельный прототип M1, 34 теста проходят, `ruff` чисто |

Репозиторий **приватный**: на новой машине нужен доступ к GitHub
(логин + PAT/credential manager или `gh auth login`).

## 1. Что это за проект

«Снегопад» — новогодний 3D-платформер: зимний герой-часовщик возвращает
украденные минуты, чтобы Новый год наступил. Один уровень-песочница
«Серый двор», снежинки-собирашки, HUD, пауза, отладочный оверлей.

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
.\.venv\Scripts\python.exe -m pytest -q            # 34 passed
.\.venv\Scripts\python.exe -m ruff check .         # All checks passed
.\.venv\Scripts\python.exe tools\run_headless.py   # смоук без окна
.\.venv\Scripts\python.exe tools\jump_check.py     # прыжок через путь меню → игра
.\.venv\Scripts\python.exe tools\screenshot.py m1  # docs/shots/m1.png
```

Если `jump_check.py` печатает `OK` и высоту около 2.0 м — ввод и физика целы.

## 5. Ассеты (что в репозитории, а что нет)

| Что | Где | В git |
|---|---|---|
| Конвертированные модели `.bam` + текстуры | `content/models/` | да |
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
| Движение | WASD / стрелки |
| Прыжок, двойной прыжок | Space |
| Камера | Q/E |
| Зум | колесо мыши |
| Пауза | Esc |
| Рестарт уровня | F2 |
| Телепорт на спавн | F3 |
| Отладочный оверлей | F1 |

## 7. Где что настраивается

| Файл | Что внутри |
|---|---|
| `content/tuning/platformer.yaml` | движение, камера, биндинги, модель персонажа (`player.model/height/yaw/accessories`) |
| `content/levels/graybox.json` | боксы `pos/size/color/grid`, снежинки `pos/value`, декор `props` |
| `snowfall/core/render/materials.py` | палитра. **Правило:** в `PALETTE` цвета задаются как sRGB, `color()` переводит их в линейные — окно работает с `framebuffer-srgb true` |
| `snowfall/core/app/bootstrap.py` | окно, PRC, свет, туман, фон |
| `snowfall/core/render/snow.py` | процедурный снегопад |
| `snowfall/core/render/sky.py` | небо-сфера: градиент, звёзды |
| `snowfall/core/render/models.py` | нормализованная загрузка BAM: высота/габарит, центр по X/Y, ступни на z=0 |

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

- кинематический контроллер: бег, прыжок, двойной прыжок, coyote-time,
  jump buffer, переменная высота прыжка;
- фиксированный шаг 1/60 + интерполяция, орбитальная камера;
- песочница «Серый двор», снежинки, HUD, пауза, оверлей, hot reload тюнинга;
- тесты + headless-смоук.

M1 — внешний вид и материалы:

- персонаж Kenney Blocky Characters (сейчас `character-k`) с шапкой и шарфом,
  bob/lean, blob-тень по высоте над землёй;
- конвейер GLB → BAM (`tools/build_models.py`), декор уровня: ёлки, подарки,
  фонарь, забор, сани, олень, камни, сугробы;
- снежинки-собирашки из Kenney (`snowflake-a/b/c`): билборд к камере, покачивание;
- процедурный снегопад и небо со звёздами;
- sRGB-корректная палитра (иначе красный выглядел розовым);
- исправлен ввод: меню больше не отбирает `Space`, добавлена регрессия
  `tests/test_jump_input.py`.

## 10. Что дальше (backlog)

1. Подтвердить скин героя (или выбрать другой `character-*` и пересобрать
   `tools/hero_shot.py`).
2. Анимации Kenney (idle/run/jump) вместо процедурного bob/lean.
3. Враги/препятствия, чекпоинты, финиш уровня и экран победы.
4. Звук: шаги по снегу, коллект, джингл финиша (паки уже в `assets`).
5. UI: меню/настройки на `kenney_ui_pack`.
6. Дополнительные уровни и переходы между ними.
7. Quaternius Platformer Kit не скачан (квота Google Drive) — команда повтора
   в [ASSETS.md](ASSETS.md), на текущую сборку не влияет.

## 11. Известные особенности

- В offscreen-скриншотах FPS низкий (≈45) — это артефакт рендера без окна,
  а не производительность игры.
- Panda3D в PowerShell может писать служебный шум в stderr и возвращать
  код 1 из-за пайплайна; проверять реальный результат по строкам `OK`
  и `$LASTEXITCODE` после перенаправления в лог.
- Кракозябры в консоли: `chcp 65001` и `$env:PYTHONIOENCODING = "utf-8"`.
- Если окно чёрное — обновить драйверы GPU и запустить `tools/run_headless.py`,
  чтобы отделить проблему рендера от логики.
- `get_tight_bounds()` возвращает границы в пространстве родителя и меняется
  после `set_scale` — загрузчик моделей учитывает это, не «нормализовать» повторно.
