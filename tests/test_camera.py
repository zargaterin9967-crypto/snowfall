"""Тесты камеры: доворот за спину и кратчайшая дуга."""

from __future__ import annotations

import pytest

from snowfall.core.camera.follow import CameraConfig, FollowCamera
from snowfall.core.math.vec3 import Vec3

DT = 1.0 / 60.0


def test_camera_starts_behind_the_player() -> None:
    camera = FollowCamera(None)
    eye = camera.desired_eye(Vec3(0.0, 0.0, 0.0))

    assert eye.x == pytest.approx(0.0)
    assert eye.y < -1.0
    assert eye.z > 0.0


def test_follow_converges_to_heading_and_uses_short_arc() -> None:
    camera = FollowCamera(None, CameraConfig(follow_stiffness=12.0))
    camera.yaw = 350.0

    camera.follow(10.0, DT)

    # Из 350° в 10° камера идёт через 360°, а не разворачивается назад.
    assert camera.yaw > 350.0

    for _ in range(180):
        camera.follow(10.0, DT)
    assert camera.yaw == pytest.approx(10.0, abs=0.5)
