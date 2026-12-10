"""Скриншот сцены без открытия окна — для проверки вида после правок.

Запуск:
    .venv\\Scripts\\python.exe tools\\screenshot.py [имя]
"""

from __future__ import annotations

import math
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

os.environ.setdefault("SNOWFALL_HEADLESS", "1")
os.environ.setdefault("SNOWFALL_AUTOSTART", "play")
os.environ.setdefault("SNOWFALL_FRAMES", "0")

from panda3d.core import Filename  # noqa: E402

from snowfall.core.app.bootstrap import SnowfallApp  # noqa: E402
from snowfall.core.settings.config import load_config  # noqa: E402
from snowfall.game import build_registry  # noqa: E402


def main() -> int:
    name = sys.argv[1] if len(sys.argv) > 1 else "m0"
    wide = "--wide" in sys.argv
    app = SnowfallApp(load_config(), build_registry())
    for _ in range(45):
        app.taskMgr.step()

    play = app.services.machine.current
    if wide:
        play.camera.distance = 24.0
        play.camera.pitch = 38.0
        play.camera.snap(play.player.position)
        app.taskMgr.step()
    elif "--crouch" in sys.argv:
        # Проверка shift + WASD через настоящий ActionMap.
        play.services.actions.press("shift")
        play.services.actions.press("w")
        for _ in range(45):
            app.taskMgr.step()
        rig = getattr(play.player, "rig", None)
        if rig is not None:
            rig.pose(phase=math.pi * 0.5, speed_frac=0.45, grounded=True, crouch=1.0)
        play.camera.yaw = 90.0
        play.camera.distance = 5.0
        play.camera.pitch = 10.0
        play.camera.snap(play.player.position)
        app.graphicsEngine.render_frame()
    elif "--walk" in sys.argv:
        # Зафиксировать середину шага для кадра (иначе персонаж стоит в idle).
        rig = getattr(play.player, "rig", None)
        if rig is not None:
            rig.pose(phase=math.pi * 0.5, speed_frac=1.0, grounded=True)
            app.graphicsEngine.render_frame()
    elif "--jump" in sys.argv:
        rig = getattr(play.player, "rig", None)
        if rig is not None:
            rig.pose(phase=0.0, speed_frac=1.0, grounded=False, vertical_speed=6.0)
            app.graphicsEngine.render_frame()
    elif "--win" in sys.argv:
        # Экран победы для документации: добираем счётчик и показываем плашку.
        play.level.collected = play.level.total
        play.elapsed = 83.0
        play._win()
        for _ in range(12):
            app.taskMgr.step()

    target = ROOT / "docs" / "shots" / f"{name}.png"
    target.parent.mkdir(parents=True, exist_ok=True)
    app.win.save_screenshot(Filename.from_os_specific(str(target)))
    print(target)
    app.destroy()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
