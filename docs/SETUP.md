# Перенос проекта на другой ПК

Короткое ТЗ: что уже сделано, как развернуть проект с нуля, чем проверять
и что делать дальше. Документ рассчитан на то, чтобы открыть его на новой
машине и продолжить работу без переписки.

## 0. Реквизиты

| Параметр | Значение |
|---|---|
| Репозиторий | <https://github.com/zargaterin9967-crypto/snowfall> (public) |
| Ветка | `master` |
| Движок | Panda3D 1.10.16 (Python-биндинги) |
| Python | 3.13.x (поддерживается 3.11–3.14, под 3.15 колёс Panda3D нет) |
| ОС | Windows 10/11 x64, OpenGL 3.3+, свежие драйверы GPU |
| Состояние | релизный прототип: меню, интро, сюжетная кампания из 4 уровней (12 минут), заставки, цели/задачи, живые жители, 89 тестов, `ruff` чисто |

Репозиторий **публичный**: клонировать и просматривать его может любой, а
для push нужен доступ к GitHub (логин + PAT/credential manager или
`gh auth login`).

## 1. Что это за проект

«Снегопад» — уютный новогодний 3D-платформер: снеговик-часовщик Тик возвращает
минутные часики, которые вьюга сорвала с часовой башни, чтобы стрелки
снова пошли и Новый год наступил. Сюжетная кампания из четырёх уровней
(«Снежный двор», «Крыши пекарни», «Почтовая тропа», «Бой курантов») с
деревней и жителями: по три часика на уровень, всего 12 минут, цели и
обязательные/необязательные задачи, открывающая и финальная заставки,
процедурная походка героя, живые жители (прогулки, занятия, приветствия и
диалоги), звук, стеклянный HUD с часами 23:48 → 00:00 и карточкой задач,
пауза и экран победы «ПОЛНОЧЬ».

Сейчас в кодовой базе **только платформер**. DLC-шутер (в духе Splatoon) —
отдельный будущий проект, его кода здесь быть не должно.

Ключевые документы (читать в этом порядке):

| Документ | О чём |
|---|---|
| [CONCEPT.md](CONCEPT.md) | концепция, механики, уровни, scope |
| [ARCHITECTURE.md](ARCHITECTURE.md) | слои, паттерны, контракты, правила |
| [UI.md](UI.md) | интро, меню, диорама, 2D-слой и обоснование |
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
.\.venv\Scripts\python.exe -m pytest -q            # 89 passed
.\.venv\Scripts\python.exe -m ruff check .         # All checks passed
.\.venv\Scripts\python.exe tools\run_headless.py   # смоук без окна
.\.venv\Scripts\python.exe tools\jump_check.py     # прыжок через путь меню → игра
.\.venv\Scripts\python.exe tools\win_check.py      # все 4 уровня кампании → 12/12 минут
.\.venv\Scripts\python.exe tools\ui_check.py       # UI-оверлеи не наслаиваются
.\.venv\Scripts\python.exe tools\screenshot.py m1  # docs/shots/m1.png
.\.venv\Scripts\python.exe tools\screenshot.py crouch --crouch  # docs/shots/crouch.png
.\.venv\Scripts\python.exe tools\screenshot.py opening --opening --shot 0
.\.venv\Scripts\python.exe tools\screenshot.py ending --ending --shot 1
.\.venv\Scripts\python.exe tools\screenshot.py dialogue --dialogue --npc 0
.\.venv\Scripts\python.exe tools\screenshot.py win --win --level 3
.\.venv\Scripts\python.exe tools\screenshot.py roofs --level 1
.\.venv\Scripts\python.exe tools\screenshot.py post --level 2
.\.venv\Scripts\python.exe tools\screenshot.py tower --level 3
```

Если `jump_check.py` печатает `OK` и высоту около 2.0 м — ввод и физика целы.

## 5. Ассеты (что в репозитории, а что нет)

| Что | Где | В git |
|---|---|---|
| Конвертированные модели `.bam` + текстуры | `content/models/` | да |
| Звуковые эффекты `.ogg` | `content/audio/` | да |
| Шрифты PT Sans + `OFL.txt` | `content/fonts/` | да |
| UI-текстуры Kenney + CC0 | `content/ui/kenney/` | да |
| Брендинг меню | `content/ui/branding.json` | да |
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
и складывает 51 модель (18 персонажей + 32 пропса + 1 дверь Platformer Kit):
персонажи — в `content/models/characters/`, пропсы — в `content/models/props/`,
дверь `door-rotate` — в отдельную `content/models/platformer/` со своей
`Textures/colormap.png` (у паков разные атласы). Список моделей — в начале
скрипта. Избы деревни и диорамы увеличены (площадь ×1.5, высота ×1.5) и
используют эту дверь. Минутные часики — не внешняя модель, а процедурная
геометрия (`core/render/graybox.py`). Модели Kenney смотрят в **-Y**, поэтому
персонажу в тюнинге задан `yaw: 180`.

## 6. Управление

| Действие | Клавиши |
|---|---|
| Движение | WASD / стрелки; A/D — боком |
| Присед | Shift (удерживать) |
| Прыжок, двойной прыжок | Space |
| Поговорить с жителем | E (рядом с NPC) |
| Диалог: далее / закрыть | E или Space / Esc |
| Пропустить катсцену | Space / Enter / Esc / клик |
| Камера | перспективная от третьего лица (вид со спины), в покое сама встаёт за спину |
| Зум | колесо мыши |
| Меню: выбор | W/S или стрелки |
| Меню: подтвердить / закрыть окно | Enter / Space |
| Меню: выход | Esc |
| Пауза | Esc |
| Из паузы в меню | Q |
| Рестарт после победы | Enter (следующий уровень или финальная заставка → меню) |
| Рестарт уровня | F2 |
| Телепорт на спавн | F3 |
| Отладочный оверлей | F1 |
| Полный экран (вкл/выкл) | F11 |

## 7. Где что настраивается

| Файл | Что внутри |
|---|---|
| `content/tuning/platformer.yaml` | движение (`run_speed`, `crouch_speed`), камера (`camera.fov: 88`, дистанция 7.0, зум до 9.2), биндинги (включая `crouch: [shift, lshift, rshift]`), модель персонажа (`player.model/height/yaw/accessories`), поведение жителей (`npcs`: скорость прогулки, паузы, занятия, радиусы и длительность приветствия) |
| `content/levels/campaign.json` | манифест кампании: порядок `{id, file}` четырёх уровней (всего 12 минут) |
| `content/levels/*.json` | уровни: боксы `pos/size/color/grid`, часики-минуты в `snowflakes` (`pos/value`, 3 на уровень), `objective`, `tasks` (`collect`/`talk`/`reach`, `required`), декор `props`; `graybox.json` — полигон для тестов загрузчика |
| `content/story/story.json` | планы и реплики открывающей и финальной заставок |
| `content/ui/branding.json` | название, подзаголовок, студия, версия, сайт и копирайт меню |
| `snowfall/core/ui/theme.py` | цвета, процедурные панели, стеклянные кнопки (normal/hover/pressed), стеклянный HUD, иконка часов, снежинка-логотип, виньетка, `FadeOverlay`, bin-слои |
| `snowfall/core/ui/hud.py` | стеклянный HUD: часы, «МИНУТЫ N/12», 12 делений, подсказка + карточка целей и задач справа (`set_objectives`) |
| `snowfall/modes/platformer/campaign.py` | загрузка и валидация `campaign.json` (уникальные id, безопасные имена, совпадение id со спецификацией) |
| `snowfall/modes/platformer/level.py` | задачи уровня `TaskSpec` (`collect`/`talk`/`reach`), сюжетные минуты и текст часов, `complete` |
| `snowfall/core/ui/story.py` | субтитры катсцен (полосы, плашка, «пропустить») и диалоговая плашка NPC |
| `snowfall/modes/platformer/menu.py` | интро, меню, модальные окна, переходы |
| `snowfall/modes/platformer/menu_scene.py` | композиция диорамы, три плана камеры, снег и свет меню |
| `snowfall/modes/platformer/npc.py` | чистое поведение жителей: маршрут, паузы, занятия по профессии, приветствие, диалог, взгляд; детерминированный RNG по ключу |
| `snowfall/modes/platformer/village.py` | избы, жители (мозг + риг + тень), диалоги, часовая башня, провисающие гирлянды |
| `snowfall/modes/platformer/story.py` | загрузка и валидация `story.json` |
| `snowfall/modes/platformer/cutscene.py` | катсцены: камера (`base.camera`), субтитры, пропуск, переход в меню |
| `snowfall/core/render/materials.py` | палитра. **Правило:** в `PALETTE` цвета задаются как sRGB, `color()` переводит их в линейные — окно работает с `framebuffer-srgb true` |
| `snowfall/core/camera/fov.py` | FOV с фиксированной вертикалью на 16:9 и расширением горизонтали на широких экранах |
| `snowfall/core/app/bootstrap.py` | окно, DPI-awareness, PRC, свет, туман, фон, F11 и пересчёт FOV 88° под aspect ratio |
| `snowfall/core/render/snow.py` | процедурный снегопад: `GeomPoints` + point-спрайты с мягкой круглой текстурой |
| `snowfall/core/render/sprites.py` | общие билборды и спрайты: `wrap_billboard_spin`, кешированная `soft_dot_texture` |
| `snowfall/core/render/sky.py` | небо-сфера: градиент, круглые звёзды-квады, луна, бесшовная периодичная аврора; текстура кешируется |
| `snowfall/core/render/models.py` | нормализованная загрузка BAM: высота/габарит, центр по X/Y, ступни на z=0; кеш шаблонов и `copy_to` |
| `snowfall/core/render/graybox.py` | боксы, аксессуары героя, blob-тень, процедурные часики-минута (`make_clock_pickup`); кеш примитивов |
| `snowfall/core/render/rig.py` | процедурная анимация: суставы `leg-*`, `arm-*`, `torso`, `head`; idle/walk/air, присед, жесты (`wave`/`talk`/`look`/`tilt`) и занятия жителей (`knead`/`tinker`/`sort`) |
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

## 9. Что готово

- кинематический контроллер: бег, присед на `Shift` (`crouch_speed`,
  визуальный присед без уменьшения капсулы), прыжок, двойной прыжок,
  coyote-time, jump buffer, переменная высота прыжка;
- фиксированный шаг 1/60 + интерполяция, камера от третьего лица
  (вид со спины, уровень глаз) с автодоворотом в покое;
- сюжетная кампания из 4 уровней (по 3 минуты, всего 12): «Снежный двор»,
  «Крыши пекарни», «Почтовая тропа», «Бой курантов»; избы, живые жители
  (прогулки по маршруту у дома, занятия по профессии, приветствие рукой,
  диалоги с поворотом и жестами), часовая башня, крыши, ящики, ступени и яма;
  стеклянный HUD с часами 23:48 → 00:00, «МИНУТЫ N/12» и карточкой
  цели/задач, пауза, оверлей, hot reload тюнинга;
- сюжет: открывающая заставка после «ИГРАТЬ» (запоминается показ),
  экран победы на уровнях 1–3 «УРОВЕНЬ ПРОЙДЕН» (`Enter` → следующий
  уровень), на финальном — «ПОЛНОЧЬ» (`Enter` → финальная заставка →
  главное меню); обе заставки пропускаются и не ломают камеру;
- персонаж Kenney Blocky Characters (сейчас `character-k`) с шапкой и шарфом,
  blob-тень по высоте над землёй;
- **процедурная анимация**: у модели отдельные узлы `leg-left/right`,
  `arm-left/right`, `torso`, `head`, поэтому код вращает суставы — походка,
  мах рук, скрутка торса, дыхание в покое, поза в воздухе, присед на `Shift`
  и короткое приседание на приземлении. GLB-анимации Kenney (idle/walk/sprint)
  не переносятся `gltf2bam` без скина, поэтому риг собран в
  `core/render/rig.py`; шапка и шарф привязаны к голове/торсу через
  `wrt_reparent_to`;
- снежная пыль из-под ног (`core/render/footsteps.py`);
- конвейер GLB → BAM (`tools/build_models.py`), декор уровня: ёлки, подарки,
  фонарь, забор, сани, олень, камни, сугробы;
- часики-собирашки — процедурные (`core/render/graybox.py::make_clock_pickup`):
  золотой обод, ледяной циферблат с двух сторон, угольные метки и стрелки,
  конфетная секундная, заводная головка; вращение вокруг вертикали, покачивание,
  пульсация и тёплый золотой ореол;
- процедурный снегопад (круглые point-спрайты) и небо без шва: периодичная
  аврора, круглые звёзды-квады, луна; мягкие ореолы и провисающие гирлянды;
- sRGB-корректная палитра (иначе красный выглядел розовым) и MSAA
  (`framebuffer-multisample true`, `multisamples 4`, `AntialiasAttrib.MMultisample`)
  вместо `MAuto`, который в OpenGL рисовал светлые диагональные швы по
  треугольникам стен и моделей;
- звук из CC0-паков Kenney: хруст снега на шагах, прыжок, приземление, коллект,
  джингл победы; в headless аудио отключено (`audio-library-name null`);
- **презентационный слой**: интро разработчика с пропуском, живая диорама за
  меню (изба, ёлка, герой, снег, три плана камеры), стеклянная панель,
  процедурные стеклянные кнопки (normal/hover/pressed), PT Sans, модальные
  окна и брендинг из JSON; подробности — [UI.md](UI.md);
- **предзагрузка ассетов**: процедурная текстура неба кешируется, модели
  грузятся через кеш шаблонов (`copy_to`), примитивы коробок/сфер — через
  кеш. Переходы меню ↔ игра ↔ катсцены идут без рывков (холодный вход в игру
  ~0.13 с, тёплый ~0.04 с, катсцены ~1–2 мс);
- **исправлен переход после пропуска катсцены**: встроенный трекбол ShowBase
  (`mouse2cam`) отключён через `disableMouse()`, поэтому на затемнении камера
  остаётся в кадре катсцены и не сбрасывается в (0, 0, 0) (раньше экран
  заполняли стены и полосы); регрессия — `tests/test_cutscene.py`;
- победа и пауза используют ту же тему: HUD скрывается, панель и затемнение
  не дают интерфейсу конфликтовать с игрой;
- исправлен ввод: меню больше не отбирает `Space`, добавлена регрессия
  `tests/test_jump_input.py`; победа проверяется `tools/win_check.py`;
- 89 тестов, включая `tests/test_campaign.py` (манифест, 4 уровня, 12 минут,
  задачи `collect`/`talk`/`reach`, сюжетные часы), `tests/test_rig.py`
  (позы суставов, присед, жесты и занятия), `tests/test_npc.py` (маршрут
  жителя в границах, детерминированность, приветствие с кулдауном и
  перевзводом, диалог, занятие по профессии, взгляд),
  `tests/test_render_settings.py` (sRGB, MSAA в prc и `MMultisample` вместо
  `MAuto`), `tests/test_cutscene.py` (отключённый трекбол и сохранение
  камеры при пропуске вступительной катсцены),
  `tests/test_movement.py` (скорость приседа), `tests/test_camera.py`
  (кратчайшая дуга автодоворота, вид со спины,
  FOV 88°/адаптация под aspect, объезд стен), `tests/test_sky.py`
  (отсутствие шва текстуры неба и кеш), `tests/test_fullscreen.py` (F11:
  полный экран ↔ окно, no-op в headless, FOV и DPI-хелпер),
  `tests/test_branding.py` (JSON и дефолты), `tests/test_story.py`,
  `tests/test_ui_overlays.py` (оверлеи не наслаиваются) и `tests/test_win.py`
  (прохождение всех 4 уровней до 12/12 минут).

## 10. Что дальше (backlog)

1. Подтвердить скин героя (или выбрать другой `character-*` и пересобрать
   `tools/hero_shot.py`).
2. Полировка анимации: переходы idle ↔ walk, ускорение цикла под скорость,
   колени/локти (сейчас суставов ровно столько, сколько в модели).
3. Враги/препятствия, чекпоинты, движущиеся платформы; финиш-ёлка как
   альтернатива сбору всех часиков.
4. Звук: фоновая музыка, миксер громкости, звук меню (эффекты уже есть).
5. Настройки графики/звука и выбор скина в меню.
6. Симулятор (отдельный режим после сюжетной кампании) — по согласованию
   с командой, в текущую сборку не входит.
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
