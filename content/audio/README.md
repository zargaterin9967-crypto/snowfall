# Звуки

Короткие эффекты из CC0-паков Kenney (см. `docs/ASSETS.md`):

| Файл | Источник |
|---|---|
| `step-0..4.ogg` | `kenney_impact_sounds` — `footstep_snow_00*.ogg` |
| `collect.ogg` | `kenney_ui_audio` — `click2.ogg` |
| `win.ogg` | `kenney_music_jingles` — `8-Bit jingles/jingles_NES00.ogg` |
| `ambient.wav` | **оригинальная процедурная композиция** (`tools/gen_ambient.py`), без сторонних сэмплов |

`ambient.wav` — 32-секундная зацикленная музыкальная шкатулка в 3/4 с зимним
ветром и бубенцами. Все ноты и шум генерируются математически и складываются
по модулю длительности цикла, поэтому стык петли бесшовный. Пересобрать:
`.\.venv\Scripts\python.exe tools\gen_ambient.py`.

Лицензия CC0 1.0: можно использовать, изменять и распространять без указания
авторства. Файлы лежат в репозитории, поэтому игра не зависит от
`assets/third_party/`.
