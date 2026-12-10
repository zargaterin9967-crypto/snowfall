"""Контактный лист персонажей Kenney: рендер всех моделей пака в одну картинку.

Заодно конвертирует GLB → BAM (кэш в assets/build/characters), чтобы игра
грузила быстрый формат.

Запуск:
    .venv\\Scripts\\python.exe tools\\character_sheet.py
    .venv\\Scripts\\python.exe tools\\character_sheet.py --back
"""

from __future__ import annotations

import math
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

os.environ.setdefault("SNOWFALL_HEADLESS", "1")

from panda3d.core import (  # noqa: E402
    AmbientLight,
    DirectionalLight,
    Filename,
    LColor,
    LPoint3,
    load_prc_file_data,
)

PACK = ROOT / "assets" / "third_party" / "kenney_blocky_characters"
SRC = PACK / "Models" / "GLB format"
BUILD = ROOT / "assets" / "build" / "characters"

COLUMNS = 6
SPACING_X = 2.2
SPACING_Z = 2.6
TARGET_HEIGHT = 1.8

BACK = "--back" in sys.argv


def convert_all() -> list[Path]:
    BUILD.mkdir(parents=True, exist_ok=True)
    tool = ROOT / ".venv" / "Scripts" / "gltf2bam.exe"
    result: list[Path] = []
    for source in sorted(SRC.glob("*.glb")):
        target = BUILD / (source.stem + ".bam")
        if not target.exists() or target.stat().st_mtime < source.stat().st_mtime:
            subprocess.run(
                [
                    str(tool),
                    str(source),
                    str(target),
                    "--textures",
                    "copy",
                    "--legacy-materials",
                ],
                check=True,
            )
        result.append(target)
    return result


def main() -> int:
    models = convert_all()
    if not models:
        print("нет моделей для листа", file=sys.stderr)
        return 1

    load_prc_file_data("", "window-type offscreen\nwin-size 1600 900\n")
    from direct.showbase.ShowBase import ShowBase

    from snowfall.core.app.bootstrap import load_font

    app = ShowBase()
    app.set_background_color(0.09, 0.12, 0.19)

    ambient = AmbientLight("ambient")
    ambient.set_color(LColor(0.55, 0.60, 0.72, 1.0))
    app.render.set_light(app.render.attach_new_node(ambient))

    sun = DirectionalLight("sun")
    sun.set_color(LColor(0.85, 0.83, 0.78, 1.0))
    sun_node = app.render.attach_new_node(sun)
    sun_node.set_hpr(200.0, -55.0, 0.0)
    app.render.set_light(sun_node)

    font = load_font(app.loader)

    placed: list[tuple[str, float, float]] = []
    for index, path in enumerate(models):
        column = index % COLUMNS
        row = index // COLUMNS
        x = (column - (COLUMNS - 1) / 2.0) * SPACING_X
        z = (2 - row) * SPACING_Z

        model = app.loader.load_model(Filename.from_os_specific(str(path)))
        model.reparent_to(app.render)
        if BACK:
            model.set_h(180.0)
        low = model.get_tight_bounds()[0]
        high = model.get_tight_bounds()[1]
        height = max(high.z - low.z, 1e-3)
        scale = TARGET_HEIGHT / height
        model.set_scale(scale)
        model.set_pos(x, 0.0, z - low.z * scale)

        placed.append((path.stem.split("-")[-1].upper(), x, z))

    app.camera.set_pos(0.0, -19.0, 3.4)
    app.camera.look_at(LPoint3(0.0, 0.0, 2.6))
    app.camLens.set_fov(48.0)

    # Подписи кладём в aspect2d по проекции 3D-точки — тогда они точно под моделями.
    from direct.gui.OnscreenText import OnscreenText

    tan_half = math.tan(math.radians(app.camLens.get_vfov() * 0.5))
    aspect = app.get_aspect_ratio()
    for letter, x, z in placed:
        point = app.camera.get_relative_point(app.render, LPoint3(x, 0.0, z - 0.55))
        depth = point.y
        if depth <= 1e-3:
            continue
        sx = point.x / (depth * tan_half * aspect) * aspect
        sy = point.z / (depth * tan_half)
        OnscreenText(
            text=letter,
            font=font,
            pos=(sx, sy),
            scale=0.055,
            fg=(0.98, 0.99, 1.0, 1.0),
            shadow=(0.02, 0.04, 0.08, 0.9),
            align=1,
        )

    for _ in range(3):
        app.taskMgr.step()

    target = ROOT / "docs" / "shots" / ("characters-back.png" if BACK else "characters.png")
    target.parent.mkdir(parents=True, exist_ok=True)
    app.win.save_screenshot(Filename.from_os_specific(str(target)))
    print(target)
    app.destroy()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
