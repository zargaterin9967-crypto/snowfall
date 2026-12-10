"""Числовая проверка «ощущения» прыжка без окна.

Запуск:
    .venv\\Scripts\\python.exe tools\\feel_probe.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

os.environ.setdefault("SNOWFALL_HEADLESS", "1")
os.environ.setdefault("SNOWFALL_AUTOSTART", "play")
os.environ.setdefault("SNOWFALL_FRAMES", "0")

from snowfall.core.app.bootstrap import SnowfallApp  # noqa: E402
from snowfall.core.settings.config import load_config  # noqa: E402
from snowfall.game import build_registry  # noqa: E402

TICK = 1.0 / 60.0


def main() -> int:
    app = SnowfallApp(load_config(), build_registry())
    play = app.services.machine.current
    assert play is not None and play.name == "play", "ожидалось состояние игры"
    player = play.player
    actions = app.services.actions

    def ticks(count: int) -> None:
        for _ in range(count):
            app.taskMgr.step()

    ticks(30)
    print(f"приземление: z={player.position.z:.3f} grounded={player.grounded} "
          f"vel={player.velocity.z:.3f}")

    start = player.position
    apex = start.z
    actions.press("space")
    for _ in range(70):
        app.taskMgr.step()
        apex = max(apex, player.position.z)
    actions.release("space")
    print(f"прыжок: высота={apex - start.z:.3f} м (цель ~1.9)")

    ticks(40)
    forward = player.position.z
    print(f"после приземления: z={forward:.3f} grounded={player.grounded}")

    # бег 1 секунда
    start = player.position
    actions.press("w")
    ticks(60)
    actions.release("w")
    end = player.position
    distance = ((end.x - start.x) ** 2 + (end.y - start.y) ** 2) ** 0.5
    print(f"бег: {distance:.2f} м за 1 с (run_speed=7.0)")

    # присед 1 секунда: Shift через ActionMap
    start = player.position
    actions.press("shift")
    actions.press("w")
    ticks(60)
    actions.release("shift")
    actions.release("w")
    end = player.position
    distance = ((end.x - start.x) ** 2 + (end.y - start.y) ** 2) ** 0.5
    print(f"присед: {distance:.2f} м за 1 с (crouch_speed=3.2)")

    print(f"снежинки: {play.level.collected}/{play.level.total}")
    print(f"тел в мире: {app.services.physics.static_count}")

    app.destroy()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
