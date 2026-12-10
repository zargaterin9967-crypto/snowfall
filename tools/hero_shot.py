"""Быстрый «разворот» героя: спереди, в профиль и со спины.

Нужен, чтобы подгонять шапку/шарф и проверять модель без запуска игры.

Запуск:
    .venv\\Scripts\\python.exe tools\\hero_shot.py
"""

from __future__ import annotations

import os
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

from snowfall.core.app.bootstrap import load_font  # noqa: E402
from snowfall.core.math.vec3 import Vec3  # noqa: E402
from snowfall.core.render import graybox  # noqa: E402
from snowfall.core.render.models import load_model  # noqa: E402

CHARACTER = ROOT / "content" / "models" / "characters" / "character-k.bam"
HEIGHT = 1.85


def main() -> int:
    load_prc_file_data("", "window-type offscreen\nwin-size 1280 760\n")
    from direct.showbase.ShowBase import ShowBase

    app = ShowBase()
    app.set_background_color(0.05, 0.07, 0.12)

    ambient = AmbientLight("ambient")
    ambient.set_color(LColor(0.55, 0.60, 0.72, 1.0))
    app.render.set_light(app.render.attach_new_node(ambient))

    sun = DirectionalLight("sun")
    sun.set_color(LColor(0.90, 0.88, 0.82, 1.0))
    sun_node = app.render.attach_new_node(sun)
    sun_node.set_hpr(200.0, -55.0, 0.0)
    app.render.set_light(sun_node)

    ground = graybox.make_box(app.loader, Vec3(12, 8, 0.6), "snow", "ground")
    ground.set_pos(0, 0, -0.3)
    ground.reparent_to(app.render)

    font = load_font(app.loader)
    from direct.gui.OnscreenText import OnscreenText
    from panda3d.core import TextNode

    poses = [(0.0, "спереди"), (180.0, "сзади"), (270.0, "профиль")]
    for index, (heading, label) in enumerate(poses):
        x = (index - 1) * 1.9
        model = load_model(app.loader, CHARACTER, target_height=HEIGHT)
        model.set_pos(x, 0, 0)
        model.set_h(heading)
        graybox.make_hero_accessories(app.loader, HEIGHT).reparent_to(model)
        model.reparent_to(app.render)
        OnscreenText(
            text=label,
            font=font,
            pos=(-0.42 + index * 0.42, -0.72),
            scale=0.06,
            fg=(0.95, 0.97, 1.0, 1.0),
            align=TextNode.ACenter,
        )

    app.camera.set_pos(0.0, -6.2, 1.7)
    app.camera.look_at(LPoint3(0.0, 0.0, 1.0))
    app.camLens.set_fov(42.0)

    for _ in range(4):
        app.taskMgr.step()

    target = ROOT / "docs" / "shots" / "hero.png"
    target.parent.mkdir(parents=True, exist_ok=True)
    app.win.save_screenshot(Filename.from_os_specific(str(target)))
    print(target)
    app.destroy()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
