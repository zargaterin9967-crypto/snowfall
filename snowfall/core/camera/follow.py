"""Орбитальная камера с пружинным сглаживанием.

Panda3D: yaw = 0 — камера за спиной, персонаж смотрит в +Y.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from panda3d.core import LPoint3

from snowfall.core.math.vec3 import Vec3

__all__ = ["CameraConfig", "FollowCamera"]


@dataclass(frozen=True, slots=True)
class CameraConfig:
    distance: float = 7.5
    min_distance: float = 3.0
    max_distance: float = 14.0
    height: float = 1.1
    pitch: float = 16.0
    min_pitch: float = -8.0
    max_pitch: float = 70.0
    stiffness: float = 9.0
    look_height: float = 0.8
    floor_margin: float = 0.45
    zoom_step: float = 0.8
    orbit_speed: float = 110.0

    @classmethod
    def from_mapping(cls, data: Mapping[str, Any] | None) -> CameraConfig:
        if not data:
            return cls()
        default = cls()
        return cls(
            distance=float(data.get("distance", default.distance)),
            min_distance=float(data.get("min_distance", default.min_distance)),
            max_distance=float(data.get("max_distance", default.max_distance)),
            height=float(data.get("height", default.height)),
            pitch=float(data.get("pitch", default.pitch)),
            stiffness=float(data.get("stiffness", default.stiffness)),
            look_height=float(data.get("look_height", default.look_height)),
            orbit_speed=float(data.get("orbit_speed", default.orbit_speed)),
        )


class FollowCamera:
    def __init__(self, camera: Any, config: CameraConfig | None = None) -> None:
        self.camera = camera
        self.config = config or CameraConfig()
        self.yaw = 0.0
        self.pitch = self.config.pitch
        self.distance = self.config.distance
        self._eye: Vec3 | None = None

    # --- управление ---------------------------------------------------------

    @property
    def yaw_radians(self) -> float:
        return math.radians(self.yaw)

    def orbit(self, delta_yaw: float, delta_pitch: float) -> None:
        self.yaw = (self.yaw + delta_yaw) % 360.0
        self.pitch = max(
            self.config.min_pitch, min(self.config.max_pitch, self.pitch + delta_pitch)
        )

    def zoom(self, steps: float) -> None:
        self.distance = max(
            self.config.min_distance,
            min(self.config.max_distance, self.distance + steps * self.config.zoom_step),
        )

    # --- позиционирование ---------------------------------------------------

    def desired_eye(self, target: Vec3) -> Vec3:
        yaw = self.yaw_radians
        pitch = math.radians(self.pitch)
        horizontal = self.distance * math.cos(pitch)
        # Вектор «назад» относительно направления взгляда камеры.
        back = Vec3(math.sin(yaw), -math.cos(yaw), 0.0)
        return target + back * horizontal + Vec3(
            0.0, 0.0, self.config.height + self.distance * math.sin(pitch)
        )

    def snap(self, target: Vec3) -> None:
        self._eye = self.desired_eye(target)
        self._apply(target)

    def update(self, target: Vec3, dt: float) -> None:
        desired = self.desired_eye(target)
        if self._eye is None:
            self._eye = desired
        else:
            t = 1.0 - math.exp(-self.config.stiffness * max(dt, 0.0))
            self._eye = self._eye.lerp(desired, min(t, 1.0))
        self._apply(target)

    def _apply(self, target: Vec3) -> None:
        assert self._eye is not None
        eye = self._eye
        if eye.z < self.config.floor_margin:
            eye = Vec3(eye.x, eye.y, self.config.floor_margin)
            self._eye = eye
        self.camera.set_pos(eye.x, eye.y, eye.z)
        self.camera.look_at(LPoint3(target.x, target.y, target.z + self.config.look_height))
