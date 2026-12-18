"""Проверка победы: пройти все уровни кампании, собрать 12 минут и увидеть
экран «ПОЛНОЧЬ» с финальной заставкой.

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


def _teleport(app: SnowfallApp, play, pos) -> None:
    play.player.body.teleport(pos)
    play.player.prev = pos
    play.player.curr = pos
    for _ in range(3):
        app.taskMgr.step()


def _finish_tasks(app: SnowfallApp, play) -> bool:
    """Собрать все минуты и выполнить обязательные задачи (reach/talk)."""
    for flake in play.level.spec.snowflakes:
        _teleport(app, play, flake.pos)
    for task in play.level.spec.tasks:
        if not task.required or play.level.complete:
            continue
        if task.kind == "reach" and task.pos is not None:
            _teleport(app, play, task.pos)
        elif task.kind == "talk":
            play.level.mark_talked(task.npc)
            _teleport(app, play, play.player.position)
    for _ in range(3):
        app.taskMgr.step()
    return play.level.complete


def main() -> int:
    app = SnowfallApp(load_config(), build_registry())
    play = app.services.machine.current
    if play is None or play.level is None or play.player is None:
        print("FAIL: игра не запустилась")
        return 1

    total_levels = play.total_levels
    if total_levels != 4:
        print(f"FAIL: ожидалось 4 уровня кампании, получено {total_levels}")
        app.destroy()
        return 1
    if play.campaign_total_minutes != 12:
        print(f"FAIL: в кампании {play.campaign_total_minutes} минут вместо 12")
        app.destroy()
        return 1

    for expected_index in range(total_levels):
        if play.level_index != expected_index:
            print(
                f"FAIL: ожидался уровень {expected_index + 1}, "
                f"текущий {play.level_index + 1}"
            )
            app.destroy()
            return 1
        if not play.level.spec.snowflakes:
            print("FAIL: на уровне нет часиков-минут")
            app.destroy()
            return 1

        if not _finish_tasks(app, play):
            print(
                f"FAIL: задачи уровня {expected_index + 1} не выполнены "
                f"({play.level.collected}/{play.level.total})"
            )
            app.destroy()
            return 1
        if not play._won:
            print(
                f"FAIL: победы нет на уровне {expected_index + 1}, "
                f"собрано {play.level.collected}/{play.level.total}"
            )
            app.destroy()
            return 1
        if play.level.collected != play.level.total:
            print(
                f"FAIL: собрано {play.level.collected}/{play.level.total} "
                f"на уровне {expected_index + 1}"
            )
            app.destroy()
            return 1
        if len(play._win_texts) < 2:
            print("FAIL: экран победы не создан")
            app.destroy()
            return 1

        print(
            f"OK: level completed {expected_index + 1}/{total_levels} "
            f"({play.level.collected}/{play.level.total})"
        )

        is_final = expected_index == total_levels - 1
        app.messenger.send("enter")
        for _ in range(4):
            app.taskMgr.step()
        if is_final:
            cutscene = app.services.machine.current
            if cutscene is None or cutscene.name != "cutscene":
                print("FAIL: после финала не запустилась катсцена")
                app.destroy()
                return 1
        else:
            next_play = app.services.machine.current
            if next_play is None or next_play.name != "play":
                print("FAIL: после победы не загрузился следующий уровень")
                app.destroy()
                return 1
            play = next_play

    if not app.services.campaign_complete:
        print("FAIL: кампания не отмечена завершённой")
        app.destroy()
        return 1
    if app.services.campaign_minutes != 12:
        print(f"FAIL: возвращено {app.services.campaign_minutes} минут вместо 12")
        app.destroy()
        return 1

    print("OK: campaign completed 12/12")
    app.destroy()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
