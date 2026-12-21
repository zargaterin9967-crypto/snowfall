"""Камера диалога с жителем: боковой двухфигурный план с лицами.

В обычной игре камера стоит за спиной Тика. Для разговора этого мало:
житель либо прячется за героем, либо оказывается вплотную к объективу и
закрывает пол-экрана. На время диалога камера отъезжает вбок от линии
«Тик — житель» и смотрит на середину пары. Оба персонажа разворачиваются
друг к другу, поэтому в кадре видны два лица в профиль / три четверти, как
в постановочной сцене, а не спина героя.

Луч от середины пары до глаза проверяется тем же ``obstruction``, что и у
игровой камеры, поэтому кадр не уходит внутрь домов. Если чистый боковой
ракурс занят стеной, перебираются диагональные варианты. Вход в план
плавный, выход — мгновенный возврат к игровой камере (его делает
``PlayState``).
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from panda3d.core import LPoint3

from snowfall.core.math.vec3 import Vec3

__all__ = ["DialogueShot", "DialogueCamera", "DIALOGUE_FACE_CHEAT"]

_WALL_MARGIN = 0.30
_FLOOR_MARGIN = 0.35
_BLEND_RATE = 9.0

# Насколько развернуть Тика и жителя в сторону камеры во время разговора.
# У блоки-персонажей лицо нарисовано на передней грани: при чистом профиле
# (90°) оно превращается в ребро. Лёгкий «чит» на 36° к камере показывает
# оба лица в три четверти, как в постановке AAA-диалогов.
DIALOGUE_FACE_CHEAT = 36.0

# Дистанция и ракурс подобраны под рост героя ~1.8 м и FOV 88° (16:9):
# оба персонажа целиком в кадре, над нижней плашкой, лица читаются.
_BASE_DISTANCE = 2.4
_SEPARATION_SCALE = 0.62
_SIDE_HEIGHT = 1.72
_LOOK_HEIGHT = 1.16
# Диагональные запасные ракурсы: доля смещения вдоль оси пары.
_DIAGONAL_OFFSETS = (0.55, -0.55)


@dataclass(frozen=True, slots=True)
class DialogueShot:
    eye: Vec3
    look: Vec3


def _heading_vector(heading: float) -> Vec3:
    """Единичный вектор взгляда по игровому курсу (0° — в +Y)."""
    angle = math.radians(heading)
    return Vec3(-math.sin(angle), math.cos(angle), 0.0)


class DialogueCamera:
    def __init__(
        self,
        camera: Any,
        *,
        obstruction: Callable[[Vec3, Vec3], float | None] | None = None,
        blend_rate: float = _BLEND_RATE,
    ) -> None:
        self.camera = camera
        self._obstruction = obstruction
        self._blend_rate = max(0.1, float(blend_rate))
        self._active = False
        self._eye: Vec3 | None = None
        self._look: Vec3 | None = None
        self._side = 1.0

    @property
    def active(self) -> bool:
        return self._active

    @property
    def side(self) -> float:
        """С какой стороны от линии пары стоит камера: +1 или -1.

        Знак нужен персонажам, чтобы отвернуться к объективу на
        ``DIALOGUE_FACE_CHEAT`` градусов и показать лица.
        """
        return self._side

    # --- жизненный цикл -----------------------------------------------------

    def begin(
        self,
        player: Vec3,
        npc: Vec3,
        *,
        facing: float = 0.0,
        from_eye: Vec3 | None = None,
        from_look: Vec3 | None = None,
    ) -> None:
        """Начать план от текущего положения камеры (плавный въезд)."""
        self._active = True
        if from_eye is None and self.camera is not None:
            eye = self.camera.get_pos()
            forward = self.camera.get_quat().get_forward()
            from_eye = Vec3(float(eye.x), float(eye.y), float(eye.z))
            if from_look is None:
                from_look = from_eye + Vec3(
                    float(forward.x), float(forward.y), float(forward.z)
                ) * 4.0
        if from_eye is not None:
            self._eye = from_eye
        if from_look is not None:
            self._look = from_look
        if self._eye is None or self._look is None:
            desired = self._desired(player, npc, facing=facing)
            self._eye = desired.eye
            self._look = desired.look

    def end(self) -> None:
        self._active = False
        self._eye = None
        self._look = None
        self._side = 1.0

    # --- обновление ---------------------------------------------------------

    def update(
        self,
        dt: float,
        player: Vec3,
        npc: Vec3,
        *,
        facing: float = 0.0,
    ) -> DialogueShot:
        desired = self._desired(player, npc, facing=facing)
        if self._eye is None or self._look is None:
            self._eye = desired.eye
            self._look = desired.look
        else:
            t = 1.0 - math.exp(-self._blend_rate * max(0.0, float(dt)))
            t = min(1.0, max(0.0, t))
            self._eye = self._eye.lerp(desired.eye, t)
            self._look = self._look.lerp(desired.look, t)
        shot = DialogueShot(self._eye, self._look)
        self._apply(shot)
        return shot

    def _apply(self, shot: DialogueShot) -> None:
        if self.camera is None:
            return
        self.camera.set_pos(shot.eye.x, shot.eye.y, shot.eye.z)
        self.camera.look_at(LPoint3(shot.look.x, shot.look.y, shot.look.z))

    # --- расчёт плана -------------------------------------------------------

    def _desired(self, player: Vec3, npc: Vec3, *, facing: float) -> DialogueShot:
        dx = npc.x - player.x
        dy = npc.y - player.y
        separation = math.hypot(dx, dy)
        if separation >= 0.08:
            u = Vec3(dx / separation, dy / separation, 0.0)
        else:
            u = _heading_vector(facing)
        side = Vec3(-u.y, u.x, 0.0)
        base_z = max(player.z, npc.z)
        look = Vec3(
            (player.x + npc.x) * 0.5,
            (player.y + npc.y) * 0.5,
            base_z + _LOOK_HEIGHT,
        )
        distance = _BASE_DISTANCE + _SEPARATION_SCALE * separation
        eye_z = base_z + _SIDE_HEIGHT

        # Сторона, с которой сейчас стоит камера: меньше лишнего движения.
        current_eye = self._eye
        sign = 1.0
        if current_eye is not None:
            dot = side.dot(Vec3(current_eye.x - look.x, current_eye.y - look.y, 0.0))
            sign = -1.0 if dot < -0.05 else 1.0

        candidates: list[tuple[Vec3, float]] = []
        # Чистый боковой план: оба персонажа в профиль, лица друг к другу.
        for turn in (sign, -sign):
            candidates.append(
                (
                    Vec3(
                        look.x + side.x * distance * turn,
                        look.y + side.y * distance * turn,
                        eye_z,
                    ),
                    turn,
                )
            )
        # Если сбоку стена — полубоковой ракурс ближе к спине Тика или к жителю.
        for turn in (sign, -sign):
            for diagonal in _DIAGONAL_OFFSETS:
                eye_x = look.x + side.x * distance * turn - u.x * diagonal * separation
                eye_y = look.y + side.y * distance * turn - u.y * diagonal * separation
                candidates.append((Vec3(eye_x, eye_y, eye_z), turn))

        best_eye: Vec3 | None = None
        best_fraction = -1.0
        best_turn = sign
        for eye, turn in candidates:
            fraction = self._clear_fraction(look, eye)
            if fraction >= 0.999:
                best_eye = eye
                best_fraction = 1.0
                best_turn = turn
                break
            if fraction > best_fraction:
                best_fraction = fraction
                best_eye = eye
                best_turn = turn

        assert best_eye is not None
        self._side = best_turn
        if best_fraction < 0.999:
            span = look.distance_to(best_eye)
            safe = 0.0
            if span > 1e-4:
                safe = max(
                    0.05,
                    min(1.0, best_fraction - _WALL_MARGIN / span),
                )
            best_eye = look.lerp(best_eye, safe)
            if best_eye.z < base_z + _FLOOR_MARGIN:
                best_eye = best_eye.with_z(base_z + _FLOOR_MARGIN)
        return DialogueShot(best_eye, look)

    def _clear_fraction(self, anchor: Vec3, eye: Vec3) -> float:
        if self._obstruction is None:
            return 1.0
        fraction = self._obstruction(anchor, eye)
        if fraction is None:
            return 1.0
        return max(0.0, min(1.0, float(fraction)))
