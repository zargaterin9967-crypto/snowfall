"""Тесты диалога с жителем: карточка, подсказки, прогресс и камера."""

from __future__ import annotations

import math

import pytest

from snowfall.core.app.bootstrap import SnowfallApp
from snowfall.core.camera.dialogue import DIALOGUE_FACE_CHEAT
from snowfall.core.math.vec3 import Vec3
from snowfall.core.settings.config import AppConfig, WindowConfig
from snowfall.game import build_registry


@pytest.fixture(scope="module")
def play_app():
    config = AppConfig(
        window=WindowConfig(width=320, height=180, headless=True),
        debug=False,
        autostart="play",
    )
    app = SnowfallApp(config, build_registry())
    try:
        yield app
    finally:
        app.destroy()


def test_dialogue_card_progress_hints_and_camera(play_app: SnowfallApp) -> None:
    app = play_app
    play = app.services.machine.current
    assert play.name == "play"
    for _ in range(4):
        app.taskMgr.step()

    npc = play.level.village.npcs[1]  # Гриша, механик
    play.player.respawn(Vec3(npc.pos.x, npc.pos.y - 1.6, npc.pos.z))
    play.camera.yaw = 0.0
    play.camera.snap(play.player.position)
    play._start_dialogue(npc)
    for _ in range(60):
        app.taskMgr.step()

    overlay = play.story
    assert play._dialogue_npc is npc
    assert play.dialogue_camera is not None and play.dialogue_camera.active
    assert overlay._body.getText() == npc.lines[0]
    assert overlay._speaker.getText() == npc.name.upper()
    assert overlay._role is not None and overlay._role.getText() == npc.role.upper()
    assert not overlay._role.isHidden()
    assert overlay._progress.getText() == "1 / 3"
    assert not overlay._progress.is_hidden()
    assert overlay._advance_label is not None
    assert overlay._advance_label.getText() == "далее"
    assert overlay._close_label is not None
    assert overlay._close_label.getText() == "закрыть"
    assert len(overlay._key_caps) == 3
    assert all(not cap.isHidden() for cap in overlay._key_caps)
    assert all(not text.isHidden() for text in overlay._key_texts)
    assert "E / Space" in overlay._hint_text and "Esc" in overlay._hint_text
    assert app.camera.get_pos().length() > 1.0

    # Боковой план: камера сбоку от пары, оба развёрнуты к ней в три четверти.
    cam = app.camera.get_pos()
    player_pos = play.player.position
    to_cam = (cam.x - player_pos.x, cam.y - player_pos.y)
    to_npc = (npc.pos.x - player_pos.x, npc.pos.y - player_pos.y)
    cam_len = math.hypot(*to_cam)
    npc_len = math.hypot(*to_npc)
    assert cam_len > 2.0
    along = abs(to_cam[0] * to_npc[0] + to_cam[1] * to_npc[1]) / (
        cam_len * npc_len
    )
    assert along < 0.3
    side = play.dialogue_camera.side
    face = math.degrees(math.atan2(-to_npc[0], to_npc[1])) + side * DIALOGUE_FACE_CHEAT
    diff = ((play.player.visual_facing - face + 180.0) % 360.0) - 180.0
    assert abs(diff) < 15.0
    npc_face = (
        math.degrees(math.atan2(to_npc[0], -to_npc[1])) - side * DIALOGUE_FACE_CHEAT
    )
    npc_diff = ((npc.root.get_h() - npc_face + 180.0) % 360.0) - 180.0
    assert abs(npc_diff) < 15.0

    play._advance_dialogue()
    assert overlay._body.getText() == npc.lines[1]
    assert overlay._progress.getText() == "2 / 3"
    play._advance_dialogue()
    assert overlay._body.getText() == npc.lines[2]
    assert overlay._progress.getText() == "3 / 3"
    assert overlay._advance_label.getText() == "завершить"

    play._advance_dialogue()
    assert play._dialogue_npc is None
    assert play.dialogue_camera is not None and not play.dialogue_camera.active
    assert overlay._body.is_hidden()
    assert overlay._progress.is_hidden()
    assert all(cap.isHidden() for cap in overlay._key_caps)
    assert overlay._advance_label.isHidden()
    # После диалога игровая камера возвращена за спину Тика.
    assert play.camera is not None and play.camera._eye is not None
    eye = play.camera._eye
    cam = app.camera.get_pos()
    assert math.dist((cam.x, cam.y, cam.z), eye.as_tuple()) == pytest.approx(0.0, abs=1e-3)
