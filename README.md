# Снегопад / Snowfall

3D-платформер про снеговика-часовщика Тика, который возвращает минутные
часики, сорванные вьюгой с часовой башни, чтобы Новый год наступил.
Python + Panda3D, Windows.

## Документы

| Документ | О чём |
|---|---|
| [docs/CONCEPT.md](docs/CONCEPT.md) | концепция игры, механики, уровни, scope |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | слои, паттерны, контракты, правила |
| [docs/UI.md](docs/UI.md) | интро, меню, диорама, 2D-слой и обоснование |
| [docs/ASSETS.md](docs/ASSETS.md) | сторонние CC0-ассеты и пайплайн |
| [docs/SETUP.md](docs/SETUP.md) | перенос на другой ПК, установка, проверки |
| [docs/adr/](docs/adr/) | принятые архитектурные решения |

## Что готово

- кинематический контроллер на Bullet: бег, присед на `Shift`
  (визуальный, без уменьшения капсулы), прыжок, двойной прыжок,
  coyote-time 0.12 с, jump buffer 0.15 с, переменная высота;
- фиксированный шаг симуляции 1/60 с и интерполяция визуала между тиками;
- камера от третьего лица (вид со спины, уровень глаз, обзор 88° на 16:9;
  на более широких экранах горизонтальный FOV расширяется, чтобы герой не
  «раздувался») с пружинным сглаживанием: `A/D` — боковой шаг, а когда Тик
  останавливается, камера плавно встаёт ему за спину; ручного вращения мышью
  нет, зум — колесом; камера не заходит в дома и рельеф (луч от точки взгляда);
  присед на `Shift` визуальный и не меняет капсулу;
- `F11` — полноэкранный режим (`SnowfallApp.toggle_fullscreen`, offscreen — no-op),
  на Windows включён DPI-awareness, поэтому кадр занимает весь экран без
  серой рамки при масштабировании дисплея;
- сюжетная кампания из четырёх уровней «Снежный двор» → «Крыши пекарни» →
  «Почтовая тропа» → «Бой курантов»: по три минутных часика на уровень,
  всего 12 минут; у каждого уровня своя цель, список задач
  (`collect` / `talk` / `reach`, обязательные и необязательные) и карточка
  задач в HUD; жители (Марта, Гриша, Полина) с диалогами по `E`;
- сюжет: часы 23:48 → 00:00; открывающая и финальная катсцены с субтитрами
  и пропуском; после победы `Enter` ведёт на следующий уровень (плашка
  «УРОВЕНЬ ПРОЙДЕН»), а на последнем — финальная заставка «ПОЛНОЧЬ» → меню;
- персонаж Kenney Blocky Characters (модель, шапка и шарф, тень);
- процедурная анимация по суставам модели: походка с махом рук и ног,
  покачивание торса, дыхание в покое, поза в воздухе, присед на `Shift`
  и короткое приседание на приземлении, снежная пыль из-под ног;
  шапка и шарф едут за головой и торсом;
- конвейер GLB → BAM (`tools/build_models.py`), декор уровня: ёлки, подарки,
  фонари, забор, сани, олень, камни, сугробы, гирлянды; тёплые точечные
  фонари с мягкими ореолами, контактные тени, снежная текстура пола;
- часики-собирашки — процедурная геометрия: толстый золотой обод, ледяной
  циферблат с двух сторон, угольные метки и стрелки, конфетная секундная,
  заводная головка; вращение вокруг вертикали, покачивание, пульсация и
  тёплое золотое свечение; снегопад — круглые point-спрайты, небо — без шва:
  периодичная аврора, круглые звёзды-квады и луна;
- звук (Kenney, CC0): хруст снега на шагах, прыжок/приземление, сбор
  часиков и джингл победы;
- sRGB-корректная палитра; стеклянный HUD в левом верхнем углу (иконка часов,
  время 23:48 → 00:00, «МИНУТЫ N/12», 12 золотых делений и строка подсказки;
  скрывается в диалогах, катсценах и на победе), справа — стеклянная карточка
  уровня с целью и списком задач; пауза, отладочный оверлей;
- ввод: `Space` принадлежит `ActionMap`, меню его не отбирает (регрессия в тестах);
- контент в JSON/YAML с горячей перезагрузкой тюнинга в dev-режиме;
- **презентационный слой**: интро разработчика, живая 3D-диорама за меню,
  три кинематографических плана, стеклянная панель, процедурные стеклянные
  кнопки (normal / hover / pressed) со скруглёнными прозрачными углами
  (`TransparencyAttrib.MAlpha`), PT Sans, модальные окна «Управление» и
  «Об игре», брендинг из JSON;
- **предзагрузка ассетов**: шаблоны моделей, примитивы и процедурная текстура
  неба кешируются, поэтому переходы меню ↔ игра ↔ катсцены идут без рывков;
- 77 тестов + headless-смоук, `ruff` без замечаний.

## Меню и интро

При запуске показывается короткое интро студии, затем главное меню. Его можно
пропустить `Space`, `Enter`, `Esc` или кликом. Из паузы возврат идёт сразу в
меню, без повторного интро.

Пункт «ИГРАТЬ» запускает кампанию с начала: открывающая заставка (пропуск —
`Space`, `Enter`, `Esc` или клик), затем первый уровень «Снежный двор».
После выполнения обязательных задач уровня (собрать три минуты; диалоги и
точки на карте — необязательные задачи) появляется экран победы. На первых
трёх уровнях это плашка «УРОВЕНЬ ПРОЙДЕН» с названием следующего уровня:
`Enter` запускает его сразу, без перезагрузки меню. На четвёртом уровне
«Бой курантов» показывается «ПОЛНОЧЬ», `Enter` запускает финальную заставку,
которая завершается возвратом в главное меню. Возврат в меню или выбор
«ИГРАТЬ» заново сбрасывают прогресс кампании.

- фон — не картинка, а живая сцена из Kenney Holiday Kit: изба с тёплыми
  окнами, декорированная ёлка, герой, сани, фонари, снегопад и свечения;
- панель, снежинка-логотип, виньетка, нижнее затемнение и стеклянные кнопки
  меню/модалок (normal, hover, pressed) генерируются процедурно в
  `snowfall/core/ui/theme.py`; готовые иконки Kenney UI Pack 2.0 (CC0) лежат
  в `content/ui/kenney/`;
- шрифт PT Sans Regular/Bold и лицензия OFL лежат в `content/fonts/`;
- название, студия, слоган, версия и сайт меняются в
  `content/ui/branding.json` без правок кода;
- все решения и обоснование — в [docs/UI.md](docs/UI.md).

Скриншоты: `docs/shots/menu.png` — главное меню, `docs/shots/menu-1.png` и
`docs/shots/menu-2.png` — другие планы диорамы, `docs/shots/intro.png` и
`docs/shots/intro-title.png` — фазы интро, `docs/shots/controls.png` и
`docs/shots/about.png` — справка, `docs/shots/pause.png` — пауза,
`docs/shots/win.png` — финиш, `docs/shots/roofs.png`,
`docs/shots/post.png` и `docs/shots/tower.png` — три следующих уровня
кампании, `docs/shots/opening.png` и `docs/shots/ending.png` — сюжетные
заставки, `docs/shots/dialogue.png` — разговор с жителем.

Скриншоты игры: `docs/shots/m1.png` — вид игры, `docs/shots/m1-wide.png` —
обзор уровня, `docs/shots/m2.png` — кадр шага, `docs/shots/anim-walk.png` —
шесть фаз походки, `docs/shots/clock-anim.png` — вращение часиков,
`docs/shots/crouch.png` — присед на `Shift`, `docs/shots/jump.png` — поза
в прыжке; `docs/shots/characters.png` — лист персонажей для выбора скина.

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
| `SNOWFALL_AUTOSTART=play` | сразу игра, без интро и меню |
| `SNOWFALL_AUTOSTART=menu` | сразу главное меню |
| `SNOWFALL_AUTOSTART=intro` | сразу интро разработчика |

## Управление

| Действие | Клавиши |
|---|---|
| Движение | WASD / стрелки; A/D — боком |
| Присед | Shift (удерживать) |
| Прыжок, двойной прыжок | Space |
| Поговорить с жителем | E (рядом с NPC) |
| Диалог: далее / закрыть | E или Space / Esc |
| Пропустить катсцену | Space / Enter / Esc / клик |
| Камера | автоматически встаёт за спину, когда персонаж стоит |
| Зум | колесо мыши |
| Меню: выбор пункта | W/S или стрелки |
| Меню: подтвердить / закрыть окно | Enter / Space |
| Меню: выйти из игры | Esc |
| Пауза | Esc |
| Из паузы в меню | Q |
| Рестарт после победы | Enter (следующий уровень или финальная заставка → меню) |
| Начать уровень заново | F2 |
| Вернуться на точку старта | F3 |
| Отладочный оверлей | F1 |
| Полный экран | F11 |

## Тюнинг

Ощущение прыжка настраивается в `content/tuning/platformer.yaml` — гравитация,
скорости (`run_speed`, `crouch_speed`), coyote-time, буфер, сила двойного
прыжка, камера, биндинги.
В запущенной игре файл перечитывается на лету (раз в 0.5 с).

Кампания описана манифестом `content/levels/campaign.json`: список
`{id, file}` в порядке прохождения (сейчас четыре уровня: `yard.json`,
`bakery_roofs.json`, `post_route.json`, `clocktower.json`). Каждый файл
уровня — список боксов `pos/size/color/grid`, позиций минутных часиков в
поле `snowflakes` (`pos/value`; три часика = три минуты), декоративных
`props` (модель, позиция, высота, поворот), поле `objective` и список
`tasks`: `collect` (`amount`), `talk` (`npc`) или `reach` (`pos`, `radius`);
`required: false` помечает необязательную задачу. Загрузчик проверяет
уникальность `id`, безопасность имён файлов, совпадение `id` манифеста и
уровня, лимиты `amount` и наличие хотя бы одной обязательной задачи.
`graybox.json` остаётся отдельным полигоном для тестов загрузчика.
Формат версионирован (`version: 1`), ошибки валидации сообщают точный путь до поля.
Сюжетные заставки (реплики, камера, длительность планов) — в
`content/story/story.json`; при ошибке загрузки катсцена пропускается, игра
продолжает работать. Плашка диалога и субтитры — `snowfall/core/ui/story.py`.

Модель персонажа выбирается там же, в тюнинге: `player.model` (сейчас
`content/models/characters/character-k.bam`), плюс `height`, `yaw`, `accessories`
и `animation` (процедурная походка; `false` — откат к простому bob/lean).
Листы для выбора скина — `docs/shots/characters.png` и `characters-back.png`.

## Тесты и проверки

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe tools\ui_check.py
```

## Инструменты разработки

```powershell
# без окна: 240 кадров, сразу в игре
.\.venv\Scripts\python.exe tools\run_headless.py

# числа «ощущения»: высота прыжка, скорость бега, время приземления
.\.venv\Scripts\python.exe tools\feel_probe.py

# прыжок по реальному пути меню → игра (регрессия ввода)
.\.venv\Scripts\python.exe tools\jump_check.py

# победа: пройти все 4 уровня кампании, собрать 12 минут и увидеть «Полночь»
.\.venv\Scripts\python.exe tools\win_check.py

# контентная проверка UI: оверлеи не наслаиваются, камера финала не сломана
.\.venv\Scripts\python.exe tools\ui_check.py

# скриншот сцены (offscreen), обзор уровня и кадр шага
.\.venv\Scripts\python.exe tools\screenshot.py m1
.\.venv\Scripts\python.exe tools\screenshot.py m1-wide --wide
.\.venv\Scripts\python.exe tools\screenshot.py m2 --walk
.\.venv\Scripts\python.exe tools\screenshot.py jump --jump
.\.venv\Scripts\python.exe tools\screenshot.py win --win --level 3

# кадры уровней кампании: 0 — двор, 1 — крыши, 2 — почта, 3 — башня
.\.venv\Scripts\python.exe tools\screenshot.py roofs --level 1
.\.venv\Scripts\python.exe tools\screenshot.py post --level 2
.\.venv\Scripts\python.exe tools\screenshot.py tower --level 3

# меню, интро, сюжетные заставки, диалог и модальные окна
.\.venv\Scripts\python.exe tools\screenshot.py menu --menu
.\.venv\Scripts\python.exe tools\screenshot.py menu-1 --menu --shot 1
.\.venv\Scripts\python.exe tools\screenshot.py intro --intro
.\.venv\Scripts\python.exe tools\screenshot.py intro-title --intro --intro-title
.\.venv\Scripts\python.exe tools\screenshot.py opening --opening --shot 0
.\.venv\Scripts\python.exe tools\screenshot.py ending --ending --shot 1
.\.venv\Scripts\python.exe tools\screenshot.py dialogue --dialogue --npc 0
.\.venv\Scripts\python.exe tools\screenshot.py controls --controls
.\.venv\Scripts\python.exe tools\screenshot.py pause --pause

# контактный лист походки (6 фаз), вращение часиков, листы персонажей и герой
.\.venv\Scripts\python.exe tools\anim_sheet.py
.\.venv\Scripts\python.exe tools\clock_sheet.py
.\.venv\Scripts\python.exe tools\character_sheet.py
.\.venv\Scripts\python.exe tools\hero_shot.py
```

## Структура

```
snowfall/            пакет игры
├─ core/             движковые подсистемы (не знают про геймплей)
│  └─ ui/            тема, брендинг, HUD
└─ modes/platformer/ геймплей платформера и меню
content/             данные: тюнинг, уровни, сюжет, модели, шрифты, UI, звук
assets/              third_party (CC0), source, export, build
tools/               скрипты сборки, загрузки ассетов, проверок
docs/                концепция, архитектура, ADR, SETUP, скриншоты
tests/               unit + headless
```

Правило зависимостей: `modes → core → panda3d`, обратных импортов нет.
Ядро не содержит кода платформера: режим подключается через `GameMode`
и регистрируется в `snowfall/game.py`.
