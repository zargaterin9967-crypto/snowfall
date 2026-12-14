"""Процедурная анимация блочного персонажа Kenney.

Модели Kenney Blocky Characters — не скиннинг, а иерархия узлов с пивотами
в суставах: ``leg-left/right`` (бедро), ``arm-left/right`` (плечо),
``torso`` и ``head``. Анимации из GLB не переживают ``gltf2bam`` (у модели
нет скина), поэтому походка, дыхание и поза в воздухе собираются кодом:
углы суставов + покачивание торса.

Модуль не знает про геймплей: на вход — доля скорости, признак земли и
вертикальная скорость. Все углы в градусах, смещения — в метрах.
"""

from __future__ import annotations

import math

from panda3d.core import NodePath

__all__ = ["BlockyRig"]

_JOINTS = ("torso", "head", "leg-left", "leg-right", "arm-left", "arm-right")

# Амплитуды. Подобраны под рост 1.85 м; меняются здесь, а не в игровом коде.
_LEG_SWING = 36.0  # градусов на полной скорости
_ARM_SWING = 0.78  # доля от шага ноги
_ARM_SPREAD = 7.0  # руки чуть в стороны, чтобы не сливались с курткой
_WALK_BOB = 0.020  # метров, торс проседает на «контакте»
_WALK_SWAY = 4.0  # градусов, скрутка торса вокруг вертикали
_WALK_ROLL = 2.2  # градусов, наклон торса в сторону шага
_HEAD_SWAY = 2.5
_IDLE_BOB = 0.006
_AIR_ARM = -34.0  # руки вперёд-вверх в прыжке
_CROUCH_LEG = 0.0  # дополнительный наклон бёдер не нужен: ноги укорачиваются
_CROUCH_LEAN = 12.0  # корпус наклоняется вперёд, к направлению движения
_CROUCH_ARM = -10.0  # руки чуть вперёд для баланса
_CROUCH_BOB = 0.03  # дополнительное проседание торса
_CROUCH_LEG_SCALE = 0.30  # насколько укорачиваются ноги в приседе
_SMOOTHING = 14.0


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


class BlockyRig:
    """Привод суставов блочной модели. Создаётся через :meth:`create`."""

    def __init__(self, model: NodePath, joints: dict[str, NodePath], unit: float) -> None:
        self.model = model
        self.head = joints["head"]
        self.torso = joints["torso"]
        self._legs = (joints["leg-left"], joints["leg-right"])
        self._arms = (joints["arm-left"], joints["arm-right"])
        self._unit = unit if unit > 1e-6 else 1.0
        self._torso_rest = self.torso.get_pos()
        self._head_rest = self.head.get_hpr()
        self._leg_rest = tuple((leg.get_z(), leg.get_scale()) for leg in self._legs)

        self.phase = 0.0
        self._leg_l = 0.0
        self._leg_r = 0.0
        self._arm_l = 0.0
        self._arm_r = 0.0
        self._arm_lr = 0.0
        self._arm_rr = 0.0
        self._torso_p = 0.0
        self._torso_h = 0.0
        self._torso_r = 0.0
        self._head_h = 0.0
        self._bob = 0.0
        self._leg_scale = 1.0

    # --- сборка -------------------------------------------------------------

    @classmethod
    def create(cls, model: NodePath) -> BlockyRig | None:
        """Найти суставы в загруженной модели; None — модель без рига."""
        joints: dict[str, NodePath] = {}
        for name in _JOINTS:
            node = model.find(f"**/{name}")
            if node.is_empty():
                return None
            joints[name] = node
        # Сколько метров в одной локальной единице узла torso.
        unit = joints["torso"].get_scale(model).x
        return cls(model, joints, unit)

    # --- публичный API ------------------------------------------------------

    def update(
        self,
        dt: float,
        speed_frac: float,
        grounded: bool,
        vertical_speed: float = 0.0,
        crouch: float = 0.0,
    ) -> None:
        """Продвинуть фазу и плавно подвести суставы к целевой позе."""
        speed = _clamp(speed_frac, 0.0, 1.5)
        if grounded and speed > 0.05:
            self.phase += dt * (5.0 + 15.0 * speed)
            targets = self._walk_targets(speed)
        else:
            self.phase += dt * 1.4
            targets = (
                self._idle_targets()
                if grounded
                else self._air_targets(vertical_speed)
            )
        targets = self._with_crouch(targets, crouch)
        k = 1.0 - math.exp(-_SMOOTHING * dt)
        self._apply(targets, k)

    def pose(
        self,
        *,
        phase: float,
        speed_frac: float,
        grounded: bool,
        vertical_speed: float = 0.0,
        crouch: float = 0.0,
    ) -> None:
        """Мгновенно поставить позу — для скриншотов и контактных листов."""
        self.phase = phase
        speed = _clamp(speed_frac, 0.0, 1.5)
        if grounded and speed > 0.05:
            targets = self._walk_targets(speed)
        else:
            targets = (
                self._idle_targets()
                if grounded
                else self._air_targets(vertical_speed)
            )
        self._apply(self._with_crouch(targets, crouch), 1.0)

    # --- целевые позы -------------------------------------------------------

    def _walk_targets(self, speed: float) -> dict[str, float]:
        swing = math.sin(self.phase)
        leg = _LEG_SWING * speed * swing
        bob = -_WALK_BOB * speed * abs(swing)
        return {
            "leg_l": leg,
            "leg_r": -leg,
            "arm_l": -leg * _ARM_SWING,
            "arm_r": leg * _ARM_SWING,
            "arm_lr": -_ARM_SPREAD * speed,
            "arm_rr": _ARM_SPREAD * speed,
            "torso_p": -2.0 * speed,
            "torso_h": -_WALK_SWAY * speed * swing,
            "torso_r": _WALK_ROLL * speed * swing,
            "head_h": _HEAD_SWAY * speed * swing,
            "bob": bob,
        }

    def _idle_targets(self) -> dict[str, float]:
        breath = math.sin(self.phase * 1.2)
        sway = math.sin(self.phase * 0.55)
        return {
            "leg_l": 0.0,
            "leg_r": 0.0,
            "arm_l": 1.8 * breath,
            "arm_r": -1.8 * breath,
            "arm_lr": 0.0,
            "arm_rr": 0.0,
            "torso_p": 0.8 * breath,
            "torso_h": 1.2 * sway,
            "torso_r": 0.0,
            "head_h": 3.0 * sway,
            "bob": _IDLE_BOB * breath,
        }

    def _air_targets(self, vertical_speed: float) -> dict[str, float]:
        up = _clamp(vertical_speed / 9.6, -1.0, 1.0)
        return {
            "leg_l": -16.0 - 9.0 * up,
            "leg_r": 21.0 - 4.0 * up,
            "arm_l": _AIR_ARM - 16.0 * up,
            "arm_r": _AIR_ARM - 16.0 * up,
            "arm_lr": -12.0,
            "arm_rr": 12.0,
            "torso_p": -5.0,
            "torso_h": 0.0,
            "torso_r": 0.0,
            "head_h": 0.0,
            "bob": 0.0,
        }

    def _with_crouch(self, targets: dict[str, float], amount: float) -> dict[str, float]:
        """Добавить к базовой позе присед, не ломая цикл шага."""
        crouch = _clamp(amount, 0.0, 1.0)
        if crouch <= 1e-4:
            return targets
        result = dict(targets)
        result["leg_l"] += _CROUCH_LEG * crouch
        result["leg_r"] += _CROUCH_LEG * crouch
        result["arm_l"] += _CROUCH_ARM * crouch
        result["arm_r"] += _CROUCH_ARM * crouch
        result["torso_p"] += _CROUCH_LEAN * crouch
        result["bob"] -= _CROUCH_BOB * crouch
        result["leg_scale"] = 1.0 - _CROUCH_LEG_SCALE * crouch
        return result

    # --- применение ---------------------------------------------------------

    def _apply(self, targets: dict[str, float], k: float) -> None:
        self._leg_l += (targets["leg_l"] - self._leg_l) * k
        self._leg_r += (targets["leg_r"] - self._leg_r) * k
        self._arm_l += (targets["arm_l"] - self._arm_l) * k
        self._arm_r += (targets["arm_r"] - self._arm_r) * k
        self._arm_lr += (targets["arm_lr"] - self._arm_lr) * k
        self._arm_rr += (targets["arm_rr"] - self._arm_rr) * k
        self._torso_p += (targets["torso_p"] - self._torso_p) * k
        self._torso_h += (targets["torso_h"] - self._torso_h) * k
        self._torso_r += (targets["torso_r"] - self._torso_r) * k
        self._head_h += (targets["head_h"] - self._head_h) * k
        self._bob += (targets["bob"] - self._bob) * k
        leg_scale_target = targets.get("leg_scale", 1.0)
        self._leg_scale += (leg_scale_target - self._leg_scale) * k

        for leg, (rest_z, rest_scale) in zip(self._legs, self._leg_rest, strict=True):
            leg.set_z(rest_z * self._leg_scale)
            leg.set_scale(
                rest_scale.x,
                rest_scale.y,
                rest_scale.z * self._leg_scale,
            )

        self._legs[0].set_p(self._leg_l)
        self._legs[1].set_p(self._leg_r)
        self._arms[0].set_p(self._arm_l)
        self._arms[1].set_p(self._arm_r)
        self._arms[0].set_r(self._arm_lr)
        self._arms[1].set_r(self._arm_rr)

        hip_drop = self._leg_rest[0][0] * (1.0 - self._leg_scale)
        self.torso.set_pos(
            self._torso_rest.x,
            self._torso_rest.y,
            self._torso_rest.z + self._bob / self._unit - hip_drop,
        )
        self.torso.set_p(self._torso_p)
        self.torso.set_h(self._torso_h)
        self.torso.set_r(self._torso_r)
        self.head.set_h(self._head_rest.x + self._head_h)
