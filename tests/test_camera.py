"""Тесты камеры от третьего лица: вид со спины, доворот и кратчайшая дуга."""

from __future__ import annotations

import pytest

from snowfall.core.camera.follow import CameraConfig, FollowCamera
from snowfall.core.math.vec3 import Vec3

DT = 1.0 / 60.0


def test_back_view_camera_is_low_and_centered() -> None:
    camera = FollowCamera(None)
    target = Vec3(0.0, 0.0, 1.0)
    eye = camera.desired_eye(target)

    assert camera.config.front_view is False
    assert eye.x == pytest.approx(camera.config.shoulder_offset)
    # Камера позади героя (yaw=0 — взгляд в +Y, «назад» — это -Y).
    assert eye.y < -3.0
    # Вид со спины, но на уровне глаз: почти без верхнего ракурса.
    assert camera.config.pitch <= 8.0
    assert abs(eye.z - (target.z + camera.config.look_height)) < 0.35
    # Широкий, но не рыбий глаз: 62° было тесновато для площади и крыш.
    assert 68.0 <= camera.config.fov <= 78.0


def test_front_view_can_be_enabled_from_tuning() -> None:
    config = CameraConfig.from_mapping({"front_view": True})
    assert config.front_view is True
    assert CameraConfig().front_view is False


def test_follow_converges_to_heading_and_uses_short_arc() -> None:
    camera = FollowCamera(None, CameraConfig(follow_stiffness=12.0))
    camera.yaw = 350.0

    camera.follow(10.0, DT)

    # Из 350° в 10° камера идёт через 360°, а не разворачивается назад.
    assert camera.yaw > 350.0

    for _ in range(180):
        camera.follow(10.0, DT)
    assert camera.yaw == pytest.approx(10.0, abs=0.5)
