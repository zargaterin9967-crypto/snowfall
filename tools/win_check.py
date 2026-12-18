"""Проверка победы: собрать все часики-минуты и увидеть экран «ПОЛНОЧЬ».

Запуск:
    .venv\\Scripts\\python.exe tools\\win_check.py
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


def main() -> int:
    app = SnowfallApp(load_config(), build_registry())
    play = app.services.machine.current
    if play is None or play.level is None or play.player is None:
        print("FAIL: игра не запустилась")
        return 1

    flakes = play.level.spec.snowflakes
    if not flakes:
        print("FAIL: на уровне нет часиков-минут")
        return 1

    for flake in flakes:
        play.player.body.teleport(flake.pos)
        play.player.prev = flake.pos
        play.player.curr = flake.pos
        for _ in range(3):
            app.taskMgr.step()

    if not play._won:
        print(f"FAIL: победы нет, собрано {play.level.collected}/{play.level.total}")
        app.destroy()
        return 1
    if play.level.collected != play.level.total:
        print(f"FAIL: собрано {play.level.collected}/{play.level.total}")
        app.destroy()
        return 1
    if len(play._win_texts) < 2:
        print("FAIL: экран победы не создан")
        app.destroy()
        return 1

    print(f"OK: level completed {play.level.collected}/{play.level.total}")
    app.destroy()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
