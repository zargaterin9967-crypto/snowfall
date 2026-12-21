"""Тесты диалоговой камеры: боковой двухфигурный план, объезд стен, въезд."""

from __future__ import annotations

import math

import pytest

from snowfall.core.camera.dialogue import DialogueCamera
from snowfall.core.math.vec3 import Vec3

DT = 1.0 / 60.0


def _converge(
    camera: DialogueCamera,
    player: Vec3,
    npc: Vec3,
    *,
    facing: float = 0.0,
    steps: int = 90,
):
    camera.update(1.0, player, npc, facing=facing)
    shot = camera.update(1.0, player, npc, facing=facing)
    for _ in range(steps):
        shot = camera.update(DT, player, npc, facing=facing)
    return shot


def _bearing_from_view(shot, point: Vec3) -> float:
    base = math.degrees(
        math.atan2(shot.look.x - shot.eye.x, shot.look.y - shot.eye.y)
    )
    raw = math.degrees(math.atan2(point.x - shot.eye.x, point.y - shot.eye.y))
    return (raw - base + 180.0) % 360.0 - 180.0


def test_dialogue_camera_shows_two_faces_from_the_side() -> None:
    player = Vec3(0.0, 0.0, 0.0)
    npc = Vec3(0.0, 1.8, 0.0)
    camera = DialogueCamera(None)
    camera.begin(
        player,
        npc,
        facing=0.0,
        from_eye=Vec3(1.0, -7.0, 2.3),
        from_look=Vec3(0.0, 0.0, 1.0),
    )
    shot = _converge(camera, player, npc)

    # Камера сбоку от линии «Тик — житель», а не за спиной Тика.
    to_eye = Vec3(shot.eye.x - player.x, shot.eye.y - player.y, 0.0)
    toward_npc = Vec3(npc.x - player.x, npc.y - player.y, 0.0)
    length = math.hypot(to_eye.x, to_eye.y)
    axis = math.hypot(toward_npc.x, toward_npc.y)
    along = abs(to_eye.dot(toward_npc)) / (length * axis)
    assert along < 0.25, "камера не должна смотреть в спину Тику"
    # Боковой ракурс: до обоих персонажей примерно одинаковое расстояние.
    assert shot.eye.distance_to(player) == pytest.approx(
        shot.eye.distance_to(npc), abs=0.2
    )
    # Житель не «гигантский» на переднем плане.
    assert shot.eye.distance_to(npc) > 2.6
    # Взгляд направлен между персонажами, оба в кадре.
    assert shot.look.x == pytest.approx(0.0, abs=1e-6)
    assert shot.look.y == pytest.approx(0.9, abs=1e-6)
    half_hfov = 44.0  # FOV 88° по горизонтали для 16:9
    assert abs(_bearing_from_view(shot, player)) < half_hfov
    assert abs(_bearing_from_view(shot, npc)) < half_hfov
    # Тик развёрнут к жителю: его лицо обращено в сторону камеры-сбоку,
    # а не затылок объективу.
    player_forward = Vec3(0.0, 1.0, 0.0)
    to_camera = Vec3(shot.eye.x - player.x, shot.eye.y - player.y, 0.0)
    cos_face = abs(player_forward.dot(to_camera)) / math.hypot(
        to_camera.x, to_camera.y
    )
    assert cos_face < 0.35


def test_dialogue_camera_picks_free_side_when_other_is_blocked() -> None:
    player = Vec3(0.0, 0.0, 0.0)
    npc = Vec3(0.0, 1.8, 0.0)

    def obstruction(anchor: Vec3, eye: Vec3) -> float | None:
        # Слева-сбоку стена, справа свободно.
        if eye.x < -0.5:
            return 0.1
        return None

    camera = DialogueCamera(None, obstruction=obstruction)
    camera.begin(
        player,
        npc,
        from_eye=Vec3(-3.0, 0.9, 1.7),
        from_look=Vec3(0.0, 0.9, 1.1),
    )
    shot = _converge(camera, player, npc)

    assert obstruction(shot.look, shot.eye) is None
    assert shot.eye.x > 2.0
    assert shot.eye.distance_to(shot.look) > 2.5


def test_dialogue_camera_blends_in_and_deactivates() -> None:
    player = Vec3(0.0, 0.0, 0.0)
    npc = Vec3(1.0, 0.0, 0.0)
    camera = DialogueCamera(None)
    start = Vec3(0.0, -7.0, 2.0)
    camera.begin(
        player,
        npc,
        from_eye=start,
        from_look=Vec3(0.0, 0.0, 1.0),
    )
    assert camera.active

    first = camera.update(DT, player, npc)
    assert 0.0 < first.eye.distance_to(start) < 1.5
    final = _converge(camera, player, npc)
    assert final.eye.distance_to(start) > 2.0
    assert final.eye.distance_to(npc) > 2.0

    camera.end()
    assert not camera.active


def test_dialogue_camera_handles_overlapping_characters() -> None:
    same = Vec3(2.0, 3.0, 0.0)
    camera = DialogueCamera(None)
    camera.begin(same, same, facing=180.0)
    shot = camera.update(DT, same, same, facing=180.0)
    assert shot.eye.distance_to(same) > 2.0
    assert shot.look.z > 0.5
