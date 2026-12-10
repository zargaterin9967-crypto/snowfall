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
| `kenney_holiday_kit` | Kenney | GLB/FBX/OBJ, 99 моделей | ёлки, подарки, снеговики, дома, сани, камины | декорации уровней, коллект |
| `kenney_platformer_kit` | Kenney | GLB/FBX/OBJ, ~150 моделей | блоки, платформы, персонаж, враги, чекпоинты | геометрия уровней, враги |
| `kenney_blocky_characters` | Kenney | GLB/FBX, 27 анимаций | блочный персонаж с анимациями | прототип Тика / NPC |

## 2D-спрайты

| Пак | Автор | Что внутри | Роль |
|---|---|---|---|
| `kenney_ui_pack` | Kenney | панели, кнопки, рамки, иконки | HUD, меню |
| `kenney_particle_pack` | Kenney | снег, искры, дым, вспышки | снегопад, VFX коллекта |
| `kenney_input_prompts` | Kenney | иконки клавиш и геймпада | подсказки управления |

## Аудио

| Пак | Автор | Что внутри | Роль |
|---|---|---|---|
| `kenney_music_jingles` | Kenney | короткие джинглы | коллект, финиш уровня |
| `kenney_impact_sounds` | Kenney | удары, шаги, хруст | шаги по снегу, приземление |
| `kenney_ui_audio` | Kenney | клики, переходы | интерфейс |

## Как это попадает в игру

1. **3D:** `tools/build_models.py` конвертирует выбранные GLB в BAM через
   `gltf2bam --textures copy --legacy-materials` и складывает в `content/models/`
   (`characters/`, `props/`, `Textures/`). Эти файлы лежат в git, поэтому игра
   запускается без скачивания `assets/third_party/`.
2. В рантайме модель грузится через `core/render/models.py`: масштаб к целевой
   высоте или габариту, центр по X/Y, ступни на z=0; поворот задаётся в контенте
   (модели Kenney смотрят в -Y, персонажу нужен `yaw: 180`).
3. **2D:** PNG → атласы (`TexturePool` / `egg-texture-cards` или прямая загрузка).
4. **Аудио:** выбранные `.ogg` копируются в `content/audio/` (в git), грузятся
   через `core/audio/sfx.py`; при отсутствии аудио-устройства игра идёт без звука.
5. Все пути к ассетам собираются в одном модуле-каталоге, чтобы замена пака
   не требовала правок по всему проекту.

## Что уже используется

| Ассет | Роль |
|---|---|
| `character-k` (Blocky Characters) | текущий скин героя; альтернативы — `character-a…r` |
| `snowflake-a/b/c` (Holiday Kit) | снежинки-собирашки: билборд к камере, вращение в плоскости экрана, пульсация, покачивание |
| `tree-snow-a/b/c`, `tree-decorated-snow` | ёлки уровня и цель |
| `present-a/b-*`, `sled`, `reindeer`, `lantern`, `cabin-fence`, `rocks-*`, `snow-*` | декор «Серого двора» |
| `footstep_snow_000…004` (Impact Sounds) | шаги по снегу → `content/audio/step-*.ogg` |
| `click2` (UI Audio) | сбор снежинки → `content/audio/collect.ogg` |
| `jingles_NES00` (Music Jingles) | джингл победы → `content/audio/win.ogg` |

Контактные листы персонажей: `docs/shots/characters.png` (спереди) и
`characters-back.png` (сзади); генератор — `tools/character_sheet.py`.

## Не скачалось

**Quaternius Platformer Kit** (112 моделей, CC0) — Google Drive отдал папку без файлов
(квота «too many downloads»). Не блокирует M0: у Kenney есть персонаж, враги и платформы.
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
