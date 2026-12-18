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
    # Широкий, но не рыбий глаз: после увеличения домов прежние 72° казались
    # тесными, герой занимал слишком много высоты кадра.
    assert 82.0 <= camera.config.fov <= 96.0
    assert camera.config.distance >= 6.4


def test_front_view_can_be_enabled_from_tuning() -> None:
    config = CameraConfig.from_mapping({"front_view": True})
    assert config.front_view is True
    assert CameraConfig().front_view is False


def test_camera_pulls_in_before_a_wall() -> None:
    wall_fraction = 0.42
    camera = FollowCamera(
        None,
        CameraConfig(),
        obstruction=lambda _anchor, _eye: wall_fraction,
    )
    target = Vec3(0.0, 0.0, 0.0)
    free_eye = camera.desired_eye(target)
    anchor = Vec3(target.x, target.y, target.z + camera.config.look_height)

    camera.snap = lambda target: None  # type: ignore[method-assign]
    clamped = camera._clear_eye(target, free_eye)
    assert clamped.distance_to(anchor) < free_eye.distance_to(anchor)
    assert clamped.distance_to(anchor) > 0.0


def test_follow_converges_to_heading_and_uses_short_arc() -> None:
    camera = FollowCamera(None, CameraConfig(follow_stiffness=12.0))
    camera.yaw = 350.0

    camera.follow(10.0, DT)

    # Из 350° в 10° камера идёт через 360°, а не разворачивается назад.
    assert camera.yaw > 350.0

    for _ in range(180):
        camera.follow(10.0, DT)
    assert camera.yaw == pytest.approx(10.0, abs=0.5)
