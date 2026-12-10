"""Проверка прыжка «как в игре»: меню → игра → нажатие Space.

Ловит класс багов, где меню или пауза перетирают привязки ActionMap.

Запуск:
    .venv\\Scripts\\python.exe tools\\jump_check.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

os.environ["SNOWFALL_HEADLESS"] = "1"
os.environ["SNOWFALL_AUTOSTART"] = "menu"
os.environ["SNOWFALL_FRAMES"] = "0"

from snowfall.core.settings.config import load_config  # noqa: E402
from snowfall.game import build_registry  # noqa: E402


def main() -> int:
    from snowfall.core.app.bootstrap import SnowfallApp

    app = SnowfallApp(load_config(), build_registry())
    for _ in range(5):
        app.taskMgr.step()

    app.messenger.send("enter")
    for _ in range(10):
        app.taskMgr.step()

    state = app.services.machine.current
    player = getattr(state, "player", None)
    if player is None:
        print("ПРОВАЛ: игра не запустилась из меню")
        return 1

    start_z = player.position.z
    app.messenger.send("space")
    peak = start_z
    for _ in range(45):
        app.taskMgr.step()
        peak = max(peak, player.position.z)
    app.messenger.send("space-up")

    for _ in range(60):
        app.taskMgr.step()

    print(f"start_z={start_z:.3f} peak_z={peak:.3f} land_z={player.position.z:.3f}")
    app.destroy()

    if peak - start_z < 0.5:
        print("FAIL: jump did not fire")
        return 1
    print("OK: jump fired")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
