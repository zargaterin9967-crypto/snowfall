"""Контактный лист часов-минуты: вращение вокруг вертикали.

Запуск:
    .venv\\Scripts\\python.exe tools/clock_sheet.py

Результат: docs/shots/clock-anim.png
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SNOWFALL_HEADLESS", "1")

from direct.gui.OnscreenText import OnscreenText  # noqa: E402
from panda3d.core import (  # noqa: E402
    AmbientLight,
    AntialiasAttrib,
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
from snowfall.core.render.graybox import make_clock_pickup  # noqa: E402

ANGLES = (0, 30, 60, 90, 120, 150)
SPACING = 0.92
RADIUS = 0.38
CAM_DISTANCE = 9.2
LABEL_SCALE = 1.18


def main() -> int:
    app = ShowBase()
    app.set_background_color(0.02, 0.035, 0.07)
    app.render.set_antialias(AntialiasAttrib.MMultisample)
    app.render.set_shader_auto()

    ambient = AmbientLight("sheet-ambient")
    ambient.set_color(LColor(0.62, 0.68, 0.82, 1.0))
    app.render.set_light(app.render.attach_new_node(ambient))
    key = DirectionalLight("sheet-key")
    key.set_color(LColor(0.78, 0.70, 0.58, 1.0))
    key_node = app.render.attach_new_node(key)
    key_node.set_hpr(-35.0, -35.0, 0.0)
    app.render.set_light(key_node)

    font = load_font(app.loader, content_dir=ROOT / "content")
    center_z = 0.6
    for index, angle in enumerate(ANGLES):
        x = (index - (len(ANGLES) - 1) / 2.0) * SPACING
        clock = make_clock_pickup(app.loader, radius=RADIUS)
        clock.set_pos(x, 0.0, center_z)
        clock.set_h(angle)
        clock.reparent_to(app.render)

        OnscreenText(
            text=f"{angle}°",
            font=font,
            pos=(x / LABEL_SCALE, -0.86),
            scale=0.05,
            fg=(0.62, 0.78, 0.95, 1.0),
            align=TextNode.ACenter,
            mayChange=False,
        )

    OnscreenText(
        text="Часики-минута: вращение вокруг вертикали",
        font=font,
        pos=(0.0, 0.9),
        scale=0.055,
        fg=(0.94, 0.97, 1.0, 1.0),
        shadow=(0.01, 0.03, 0.06, 0.8),
        align=TextNode.ACenter,
        mayChange=False,
    )

    app.camera.set_pos(0.0, -CAM_DISTANCE, center_z)
    app.camera.look_at(LPoint3(0.0, 0.0, center_z))
    app.camLens.set_fov(35.0)

    for _ in range(3):
        app.taskMgr.step()

    target = ROOT / "docs" / "shots" / "clock-anim.png"
    target.parent.mkdir(parents=True, exist_ok=True)
    app.win.save_screenshot(Filename.from_os_specific(str(target)))
    print(target)
    app.destroy()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
