"""Перспективная камера от третьего лица (вид со спины по умолчанию).

Panda3D: yaw = 0 — камера смотрит в +Y, герой развёрнут в ту же
сторону, и мы видим его спину. Камера стоит на уровне глаз, без
верхнего изометрического обзора, плавно следует за игроком и сама
доворачивается за спину, когда игрок остановился. Движение остаётся
относительно камеры: W — вглубь кадра, A/D — боком.

Опция ``front_view`` (данные, ``content/tuning/platformer.yaml``)
разворачивает модель героя лицом к камере — вид спереди.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from panda3d.core import LPoint3

from snowfall.core.math.vec3 import Vec3

__all__ = ["CameraConfig", "FollowCamera"]

_CAMERA_WALL_MARGIN = 0.30


@dataclass(frozen=True, slots=True)
class CameraConfig:
    distance: float = 7.0
    min_distance: float = 3.4
    max_distance: float = 9.2
    height: float = 0.35
    pitch: float = 4.0
    stiffness: float = 9.0
    look_height: float = 0.88
    floor_margin: float = 0.35
    zoom_step: float = 0.7
    shoulder_offset: float = 0.0
    fov: float = 88.0
    follow_stiffness: float = 8.0
    align_delay: float = 0.35
    front_view: bool = False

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
            shoulder_offset=float(
                data.get("shoulder_offset", default.shoulder_offset)
            ),
            fov=float(data.get("fov", default.fov)),
            follow_stiffness=float(
                data.get("follow_stiffness", default.follow_stiffness)
            ),
            align_delay=float(data.get("align_delay", default.align_delay)),
            front_view=bool(data.get("front_view", default.front_view)),
        )


class FollowCamera:
    def __init__(
        self,
        camera: Any,
        config: CameraConfig | None = None,
        *,
        obstruction: Callable[[Vec3, Vec3], float | None] | None = None,
    ) -> None:
        self.camera = camera
        self.config = config or CameraConfig()
        self._obstruction = obstruction
        self.yaw = 0.0
        self.pitch = self.config.pitch
        self.distance = self.config.distance
        self._eye: Vec3 | None = None

    # --- управление ---------------------------------------------------------

    @property
    def yaw_radians(self) -> float:
        return math.radians(self.yaw)

    def follow(self, heading: float, dt: float) -> None:
        """Плавно доворачивает камеру за спину персонажа.

        ``heading`` — угол H движения: 0° смотрит в +Y; камера с тем же
        yaw смотрит туда же и остаётся позади героя (в ``front_view`` —
        перед лицом, поскольку модель развёрнута к камере). Угол идёт по
        кратчайшей дуге, чтобы на переходе через 0/360° не было рывка.
        """
        target = heading % 360.0
        delta = ((target - self.yaw + 180.0) % 360.0) - 180.0
        if abs(delta) < 0.25:
            self.yaw = target
            return
        t = 1.0 - math.exp(-self.config.follow_stiffness * max(dt, 0.0))
        self.yaw = (self.yaw + delta * min(t, 1.0)) % 360.0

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
        right = Vec3(math.cos(yaw), math.sin(yaw), 0.0)
        return (
            target
            + back * horizontal
            + right * self.config.shoulder_offset
            + Vec3(
                0.0, 0.0, self.config.height + self.distance * math.sin(pitch)
            )
        )

    def _clear_eye(self, target: Vec3, eye: Vec3) -> Vec3:
        """Не пускать камеру внутрь домов и рельефа.

        Луч идёт от точки взгляда у героя к желаемому глазу. Если на пути
        стена, камера останавливается чуть перед ней; иначе при увеличенных
        домах и большом FOV кадр заполняется изнанкой стены (артефакт).
        """
        if self._obstruction is None:
            return eye
        anchor = Vec3(
            target.x, target.y, target.z + self.config.look_height
        )
        span = anchor.distance_to(eye)
        if span <= 1e-4:
            return eye
        fraction = self._obstruction(anchor, eye)
        if fraction is None:
            return eye
        safe = max(0.05, min(1.0, fraction - _CAMERA_WALL_MARGIN / span))
        return anchor.lerp(eye, safe)

    def snap(self, target: Vec3) -> None:
        eye = self._clear_eye(target, self.desired_eye(target))
        self._eye = eye
        self._apply(target)

    def update(self, target: Vec3, dt: float) -> None:
        desired = self._clear_eye(target, self.desired_eye(target))
        if self._eye is None:
            self._eye = desired
        else:
            t = 1.0 - math.exp(-self.config.stiffness * max(dt, 0.0))
            self._eye = self._eye.lerp(desired, min(t, 1.0))
        self._apply(target)

    def _apply(self, target: Vec3) -> None:
        assert self._eye is not None
        eye = self._clear_eye(target, self._eye)
        if eye.z < self.config.floor_margin:
            eye = Vec3(eye.x, eye.y, self.config.floor_margin)
        self.camera.set_pos(eye.x, eye.y, eye.z)
        # Сдвигаем точку взгляда чуть вбок вместе с плечом, чтобы герой
        # оставался левее центра кадра, а не перекрывал направление бега.
        yaw = self.yaw_radians
        right = Vec3(math.cos(yaw), math.sin(yaw), 0.0)
        look = target + right * (self.config.shoulder_offset * 0.78)
        self.camera.look_at(
            LPoint3(look.x, look.y, look.z + self.config.look_height)
        )
