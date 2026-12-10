"""Контактный лист походки: шесть фаз шага одного персонажа.

Запуск:
    .venv\\Scripts\\python.exe tools\\anim_sheet.py

Результат: docs/shots/anim-walk.png
"""

from __future__ import annotations

import math
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SNOWFALL_HEADLESS", "1")

from direct.gui.OnscreenText import OnscreenText  # noqa: E402
from panda3d.core import (  # noqa: E402
    AmbientLight,
    DirectionalLight,
    Filename,
    LColor,
    LPoint3,
    TextNode,
    load_prc_file_data,
)

load_prc_file_data(
    "",
    "window-type offscreen\n"
    "win-size 1280 520\n"
    "framebuffer-srgb true\n"
    "audio-library-name null\n",
)

from direct.showbase.ShowBase import ShowBase  # noqa: E402

from snowfall.core.app.bootstrap import load_font  # noqa: E402
from snowfall.core.math.vec3 import Vec3  # noqa: E402
from snowfall.core.render.graybox import (  # noqa: E402
    make_blob_shadow,
    make_box,
    make_hero_hat,
    make_hero_scarf,
)
from snowfall.core.render.models import load_model  # noqa: E402
from snowfall.core.render.rig import BlockyRig  # noqa: E402

HEIGHT = 1.85
MODEL = ROOT / "content/models/characters/character-k.bam"
PHASES = (0.0, math.pi / 3.0, 2.0 * math.pi / 3.0, math.pi, 4.0 * math.pi / 3.0, 5.0 * math.pi / 3.0)


def main() -> int:
    app = ShowBase()
    app.set_background_color(0.02, 0.035, 0.07)

    ambient = AmbientLight("ambient")
    ambient.set_color(LColor(0.38, 0.43, 0.54, 1.0))
    app.render.set_light(app.render.attach_new_node(ambient))

    sun = DirectionalLight("sun")
    sun.set_color(LColor(0.58, 0.56, 0.50, 1.0))
    sun_node = app.render.attach_new_node(sun)
    sun_node.set_hpr(195.0, -60.0, 0.0)
    app.render.set_light(sun_node)

    fill = DirectionalLight("fill")
    fill.set_color(LColor(0.30, 0.36, 0.50, 1.0))
    fill_node = app.render.attach_new_node(fill)
    fill_node.set_hpr(15.0, -20.0, 0.0)
    app.render.set_light(fill_node)

    floor = make_box(app.loader, Vec3(14.0, 5.0, 0.2), "snow", "sheet-floor")
    floor.set_z(-0.1)
    floor.reparent_to(app.render)

    base = load_model(app.loader, MODEL, target_height=HEIGHT)
    base.reparent_to(app.render)
    rig = BlockyRig.create(base)
    if rig is None:
        raise SystemExit("в модели нет суставов — нечего анимировать")
    hat = make_hero_hat(app.loader, HEIGHT)
    hat.reparent_to(base)
    hat.wrt_reparent_to(rig.head)
    scarf = make_hero_scarf(app.loader, HEIGHT)
    scarf.reparent_to(base)
    scarf.wrt_reparent_to(rig.torso)

    spacing = 1.02
    font = load_font(app.loader)
    labels: list[OnscreenText] = []
    for index, phase in enumerate(PHASES):
        x = (index - (len(PHASES) - 1) / 2.0) * spacing
        copy = base.copy_to(app.render)
        copy.set_pos(x, 0.0, 0.0)
        copy.set_h(24.0)  # чуть в 3/4, чтобы шаг читался в глубину
        copy_rig = BlockyRig.create(copy)
        if copy_rig is not None:
            copy_rig.pose(phase=phase, speed_frac=1.0, grounded=True)
        shadow = make_blob_shadow(app.loader, radius=0.34)
        shadow.set_pos(x, 0.0, 0.02)
        shadow.reparent_to(app.render)
        labels.append(
            OnscreenText(
                text=f"{math.degrees(phase):.0f}°",
                font=font,
                pos=(x / 1.54, -0.92),
                scale=0.05,
                fg=(0.08, 0.12, 0.20, 1.0),
                align=TextNode.ACenter,
                mayChange=False,
            )
        )

    OnscreenText(
        text="Процедурная походка: шесть фаз шага",
        font=font,
        pos=(0.0, 0.92),
        scale=0.05,
        fg=(0.94, 0.97, 1.0, 1.0),
        shadow=(0.01, 0.03, 0.06, 0.8),
        align=TextNode.ACenter,
        mayChange=False,
    )
    base.remove_node()

    app.camera.set_pos(0.0, -11.0, 1.05)
    app.camera.look_at(LPoint3(0.0, 0.0, 1.05))
    app.camLens.set_fov(38.0)

    for _ in range(3):
        app.taskMgr.step()

    target = ROOT / "docs" / "shots" / "anim-walk.png"
    target.parent.mkdir(parents=True, exist_ok=True)
    app.win.save_screenshot(Filename.from_os_specific(str(target)))
    print(target)
    app.destroy()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
