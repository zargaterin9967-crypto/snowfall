# Сторонние ассеты

Все паки ниже распространяются по лицензии **CC0 1.0 Universal (Public Domain)** —
можно использовать в личных и коммерческих проектах, изменять, распространять
без указания авторства. Указание авторства всё равно приятно и полезно.

Скачивание: `python tools/fetch_assets.py` (идемпотентно).
Архивы: `assets/_downloads/`, распакованное: `assets/third_party/`
(обе папки в `.gitignore`; результат конвертации — `content/models/` — в git).

## 3D-модели

| Пак | Автор | Файлы | Что внутри | Роль в игре |
|---|---|---|---|---|
| `kenney_holiday_kit` | Kenney | GLB/FBX/OBJ, 99 моделей | ёлки, подарки, снеговики, дома, сани, камины | декорации уровней, коллект, диорама меню |
| `kenney_platformer_kit` | Kenney | GLB/FBX/OBJ, ~150 моделей | блоки, платформы, персонаж, враги, двери | геометрия уровней, двери изб (Holiday Kit их не содержит) |
| `kenney_blocky_characters` | Kenney | GLB/FBX, 27 анимаций | блочный персонаж с анимациями | прототип Тика / NPC |

## 2D-спрайты

| Пак | Автор | Что внутри | Роль |
|---|---|---|---|
| `kenney_ui_pack` | Kenney | панели, кнопки, рамки, иконки | резерв: CC0-иконки/текстуры в `content/ui/kenney/`; кнопки меню теперь процедурные |
| `kenney_particle_pack` | Kenney | снег, искры, дым, вспышки | снегопад, VFX коллекта |
| `kenney_input_prompts` | Kenney | иконки клавиш и геймпада | подсказки управления |

## Аудио

| Пак | Автор | Что внутри | Роль |
|---|---|---|---|
| `kenney_music_jingles` | Kenney | короткие джинглы | коллект, финиш уровня |
| `kenney_impact_sounds` | Kenney | удары, шаги, хруст | шаги по снегу, приземление |
| `kenney_ui_audio` | Kenney | клики, переходы | интерфейс |

## Шрифты и UI-ассеты

| Ассет | Автор / лицензия | Где лежит | Роль |
|---|---|---|---|
| PT Sans Regular | ParaType, SIL OFL 1.1 | `content/fonts/PT_Sans-Web-Regular.ttf` | основной текст, HUD, тело меню |
| PT Sans Bold | ParaType, SIL OFL 1.1 | `content/fonts/PT_Sans-Web-Bold.ttf` | заголовки, кнопки, титры |
| UI Pack 2.0 | Kenney, CC0 1.0 | `content/ui/kenney/` | иконки и резервные 2D-текстуры (кнопки normal/hover/pressed теперь рисуются процедурно) |
| Панель, стеклянные кнопки, стеклянный HUD, иконка часов, снежинка-логотип, виньетка, затемнения | проект, процедурная генерация | `snowfall/core/ui/theme.py` | меню, интро, HUD, пауза, победа |

Лицензии лежат рядом с файлами: `content/fonts/OFL.txt` и
`content/ui/kenney/LICENSE.txt`. Для запуска игры скачивать UI Pack или шрифты
не нужно — всё в репозитории.

## Как это попадает в игру

1. **3D:** `tools/build_models.py` конвертирует выбранные GLB в BAM через
   `gltf2bam --textures copy --legacy-materials` и раскладывает по папкам
   `content/models/`: `characters/` (18 моделей), `props/` (32 модели Holiday
   Kit) и `platformer/` (1 дверь `door-rotate` со своей `Textures/colormap.png`,
   потому что у Platformer Kit отдельный атлас). Эти файлы лежат в git, поэтому
   игра запускается без скачивания `assets/third_party/`.
2. В рантайме модель грузится через `core/render/models.py`: масштаб к целевой
   высоте или габариту, центр по X/Y, ступни на z=0; поворот задаётся в контенте
   (модели Kenney смотрят в -Y, персонажу нужен `yaw: 180`).
3. **2D:** кнопки меню и модальных окон генерируются процедурно в
   `theme.button_texture()` / `button_textures()` (normal, hover, pressed);
   готовые CC0-текстуры Kenney UI Pack лежат в `content/ui/kenney/` как
   резерв и для иконок. Панели, стеклянная карточка HUD, иконка часов,
   снежинка-логотип, виньетка и затемнения тоже генерируются `core/ui/theme.py`
   в `PNMImage`, поэтому внешних фонов нет.
4. **Шрифты:** TTF копируются в `content/fonts/`; `bootstrap.load_font`
   конвертирует Windows-путь в `/c/...` для `FontPool` и безопасно откатывается
   на системный шрифт.
5. **Аудио:** выбранные `.ogg` копируются в `content/audio/` (в git), грузятся
   через `core/audio/sfx.py`; при отсутствии аудио-устройства игра идёт без звука.
6. Все пути к ассетам собираются в одном модуле-каталоге, чтобы замена пака
   не требовала правок по всему проекту.

## Что уже используется

| Ассет | Роль |
|---|---|
| `character-k` (Blocky Characters) | текущий скин героя; альтернативы — `character-a…r` |
| `cabin-*`, `lights-*`, `floor-wood-snow` (Holiday Kit), `door-rotate` (Platformer Kit) | модульная изба, окна, крыша, гирлянды, пол и дверь в диораме меню и деревне (избы увеличены в 1.5× по высоте и √1.5 по площади) |
| Кнопки меню и модальных окон | процедурные стеклянные текстуры `theme.button_texture()` / `button_textures()` (normal/hover/pressed) |
| `tree-snow-a/b/c`, `tree-decorated-snow` | ёлки уровня и цель |
| `present-a/b-*`, `sled`, `reindeer`, `lantern`, `cabin-fence`, `rocks-*`, `snow-*` | декор «Снежного двора» |
| `character-e`, `character-c`, `character-f` (Blocky Characters) | жители деревни — Марта, Гриша, Полина |
| `candy-cane-red`, `lantern`, `lights-colored`, `snowman-hat` | украшения деревни, гирлянды и фонари |
| Минутные часики | процедурная геометрия `core/render/graybox.py::make_clock_pickup` (без внешнего файла): золотой обод, ледяной циферблат, метки, стрелки, заводная головка |
| `footstep_snow_000…004` (Impact Sounds) | шаги по снегу → `content/audio/step-*.ogg` |
| `click2` (UI Audio) | сбор часиков → `content/audio/collect.ogg` |
| `jingles_NES00` (Music Jingles) | джингл победы → `content/audio/win.ogg` |

Контактные листы персонажей: `docs/shots/characters.png` (спереди) и
`characters-back.png` (сзади); генератор — `tools/character_sheet.py`.
Габариты всех 51 конвертированной модели после нормализации (18 персонажей +
32 пропса + 1 дверь Platformer Kit) — `docs/model-report.txt` (генерирует
`tools/build_models.py`).
Контактный лист вращения минутных часиков — `docs/shots/clock-anim.png`
(`tools/clock_sheet.py`).

## Не скачалось

**Quaternius Platformer Kit** (112 моделей, CC0) — Google Drive отдал папку без файлов
(квота «too many downloads»). Не блокирует релиз: у Kenney есть персонаж, враги и платформы.
Повторить позже:

```powershell
.\.venv\Scripts\python.exe -m gdown --folder "https://drive.google.com/drive/folders/1NDZn_aGnn0vfFV3M22Y8GPcDjO8BVcLs" -O "assets\_downloads\quaternius_platformer"
```

## Ограничения

- Модели рассчитаны на масштаб «1 юнит ≈ 1 метр», но у паков он разный —
  нужен этап нормализации (проверить габариты при импорте).
- GLB-анимации Kenney (idle/walk/sprint/jump) — node-based, без скина;
  `gltf2bam` их не переносит. Поэтому походка собирается кодом по суставам
  модели (`core/render/rig.py`): `leg-left/right`, `arm-left/right`, `torso`, `head`.
- Стиль Kenney (blocky) и Quaternius (low-poly) смешивать можно, но осторожно:
  единая палитра важнее геометрии.
