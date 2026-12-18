"""Проверка UI-слоёв: катсцены, диалоги, пауза, победа и модалки меню.

Запуск:
    .venv\\Scripts\\python.exe tools\\ui_check.py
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

from snowfall.core.app.bootstrap import SnowfallApp  # noqa: E402
from snowfall.core.settings.config import load_config  # noqa: E402
from snowfall.game import build_registry  # noqa: E402
from snowfall.modes.platformer.cutscene import StoryCutsceneState  # noqa: E402


def _visible(root, predicate) -> list[str]:
    found: list[str] = []

    def walk(node) -> None:
        for child in node.get_children():
            if child.is_hidden():
                continue
            name = child.get_name()
            if name and predicate(name):
                found.append(name)
            walk(child)

    walk(root)
    return found


def _step(app: SnowfallApp, frames: int) -> None:
    for _ in range(frames):
        app.taskMgr.step()


def main() -> int:
    app = SnowfallApp(load_config(), build_registry())
    _step(app, 5)
    play = app.services.machine.current
    if play is None or play.name != "play":
        print("FAIL: игра не запустилась")
        return 1

    # Диалог с жителем: показали — закрыли, текст не должен остаться.
    play._start_dialogue(play.level.village.npcs[0])
    _step(app, 2)
    if not _visible(app.aspect2d, lambda name: name == "story-body"):
        print("FAIL: диалог не показан")
        return 1
    play._close_dialogue()
    _step(app, 2)
    if _visible(app.aspect2d, lambda name: name.startswith("story-")):
        print("FAIL: текст диалога остался после закрытия")
        return 1

    # Вступление: после пропуска не остаётся висящих субтитров.
    app.services.machine.push(
        StoryCutsceneState(app.services, play=play, kind="opening")
    )
    _step(app, 10)
    if not _visible(app.aspect2d, lambda name: name == "story-bar-0"):
        print("FAIL: катсцена не показана")
        return 1
    app.messenger.send("escape")
    _step(app, 60)
    if app.services.machine.current is not play:
        print("FAIL: после вступления не вернулись в игру")
        return 1
    if _visible(app.aspect2d, lambda name: name.startswith("story-")):
        print("FAIL: субтитры катсцены остались поверх игры")
        return 1

    # Победа -> пауза -> возврат: HUD не должен всплывать поверх плашки.
    play.level.collected = play.level.total
    play._win()
    _step(app, 3)
    if not play.hud._text.is_hidden():
        print("FAIL: HUD виден на экране победы")
        return 1
    app.messenger.send("escape")
    _step(app, 3)
    if app.services.machine.current.name != "pause":
        print("FAIL: пауза не открылась на экране победы")
        return 1
    app.messenger.send("escape")
    _step(app, 3)
    if app.services.machine.current is not play:
        print("FAIL: пауза не закрылась")
        return 1
    if not play.hud._text.is_hidden():
        print("FAIL: HUD всплыл поверх победы после паузы")
        return 1
    if _visible(app.aspect2d, lambda name: name == "pause-panel"):
        print("FAIL: панель паузы осталась после возврата")
        return 1

    # Финал: переходим на последний уровень кампании и запускаем концовку.
    from snowfall.modes.platformer.states import PlayState

    final_index = play.total_levels - 1
    app.services.campaign_minutes = play.campaign_total_minutes - play.level.total
    final_play = PlayState(app.services, campaign_index=final_index)
    app.services.machine.replace(final_play)
    _step(app, 4)
    final_play.level.collected = final_play.level.total
    final_play._win()
    _step(app, 3)
    # Финал: камера катсцены должна стоять в мировых координатах шота, а не
    # складываться с последним положением игровой камеры (баг пустого неба).
    app.messenger.send("enter")
    _step(app, 20)
    cutscene = app.services.machine.current
    if cutscene is None or cutscene.name != "cutscene":
        print("FAIL: финальная катсцена не запустилась")
        return 1
    if app.cam.get_pos().length() > 1e-3:
        print(f"FAIL: Camera-узел сдвинут локально: {app.cam.get_pos()}")
        return 1
    shot = cutscene._shots[0]
    eye = app.camera.get_pos(app.render)
    if math.dist(eye, shot.eye) > 0.6:
        print(f"FAIL: камера финала не в шоте: {eye} != {shot.eye}")
        return 1
    app.messenger.send("escape")
    _step(app, 80)
    menu = app.services.machine.current
    if menu is None or menu.name != "menu":
        print("FAIL: после финала не вернулись в меню")
        return 1
    if _visible(app.aspect2d, lambda name: name.startswith("story-")):
        print("FAIL: субтитры финала остались поверх меню")
        return 1
    # Возврат в меню после игры не должен наследовать матрицу игровой камеры.
    expected_eye = menu._backdrop._camera_for_time()[0]
    menu_eye = app.camera.get_pos(app.render)
    if math.dist(menu_eye, expected_eye) > 0.5:
        print(f"FAIL: камера меню после финала сбита: {menu_eye} != {expected_eye}")
        return 1

    # Два модальных окна подряд не должны наслаиваться.
    menu._show_controls()
    _step(app, 2)
    menu._show_about()
    _step(app, 2)
    modals = _visible(app.aspect2d, lambda name: name.startswith("modal-"))
    titles = [name for name in modals if name.endswith("-title")]
    if titles != ["modal-about-title"]:
        print(f"FAIL: модалки наслоились: {modals}")
        return 1
    menu._close_modal()
    _step(app, 2)

    print("OK: UI overlays do not stack")
    app.destroy()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
