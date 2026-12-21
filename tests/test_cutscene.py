"""Тесты перехода из сюжетной катсцены в игру.

Встроенный трекбол ShowBase (``mouse2cam``) в каждом ``dataLoop`` пишет свой
трансформ в узел камеры. Пока катсцена показывает кадр, её ``_apply_shot``
перезаписывает камеру, но на фазе затемнения после пропуска он уже не
вызывается — и камера на несколько кадров улетала в (0, 0, 0), заполняя
экран стенами и полосами. Трекбол должен быть отключён на старте.
"""

from __future__ import annotations

import pytest

from snowfall.core.app.bootstrap import SnowfallApp
from snowfall.core.settings.config import AppConfig, WindowConfig
from snowfall.game import build_registry
from snowfall.modes.platformer.cutscene import StoryCutsceneState
from snowfall.modes.platformer.states import PlayState


@pytest.fixture(scope="module")
def headless_app():
    config = AppConfig(
        window=WindowConfig(width=320, height=180, headless=True),
        debug=False,
        autostart="menu",
    )
    app = SnowfallApp(config, build_registry())
    try:
        yield app
    finally:
        app.destroy()


def test_default_mouse_trackball_is_disabled(headless_app: SnowfallApp) -> None:
    # mouse2cam должен быть отсоединён от dataRoot, иначе он перетирает
    # камеру, которую выставляют состояния игры/катсцены/меню.
    assert headless_app.mouse2cam.get_parent().is_empty()


def test_skipping_opening_cutscene_keeps_camera_until_play(
    headless_app: SnowfallApp,
) -> None:
    app = headless_app
    machine = app.services.machine
    for _ in range(3):
        app.taskMgr.step()

    machine.replace(PlayState(app.services, story_intro=True))
    for _ in range(5):
        app.taskMgr.step()
    state = machine.current
    assert isinstance(state, StoryCutsceneState)

    cutscene_eye = tuple(app.camera.get_pos())
    assert sum(abs(v) for v in cutscene_eye) > 1.0
    state.skip()
    for _ in range(3):
        app.taskMgr.step()
    # На затемнении камера остаётся в кадре катсцены, а не в (0, 0, 0).
    assert machine.current is state
    assert tuple(app.camera.get_pos()) == pytest.approx(cutscene_eye, abs=1e-3)

    # После завершения затемнения стек возвращается к игре, камера — за спиной.
    for _ in range(40):
        app.taskMgr.step()
    assert machine.current.name == "play"
    play_eye = app.camera.get_pos()
    assert play_eye.length() > 1.0
