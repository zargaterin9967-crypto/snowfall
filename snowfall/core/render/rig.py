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
# Езда на санях: ноги вытянуты вперёд и неподвижны, руки держат вожжи.
_SEAT_LEG = -80.0  # градусов: бёдра подняты вперёд
_SEAT_ARM = -50.0  # руки вперёд к вожжам
_SEAT_ARM_SPREAD = 9.0
_SEAT_TORSO = 4.0  # лёгкий наклон корпуса вперёд
_SEAT_BOB = -0.06  # торс чуть опускается на сиденье
# Лазание по настенной лестнице: руки тянутся вверх к перекладинам,
# ноги попеременно подшагивают, корпус прижат к стене.
_CLIMB_ARM = -112.0
_CLIMB_ARM_SWING = 20.0
_CLIMB_LEG = -26.0
_CLIMB_LEG_SWING = 18.0
_CLIMB_TORSO = 6.0
_CLIMB_SPREAD = 6.0

# Живые жесты для NPC: подъём правой руки, болтовня руками, наклон головы.
_WAVE_ROLL = 112.0  # градусов: рука поднята вверх-в сторону
_WAVE_SWING = 24.0  # градусов: мах кистью/предплечьем
_WAVE_TILT = 4.0
_TALK_ARM = -28.0  # руки чуть вперёд, как в разговоре
_TALK_SPREAD = 16.0
_TALK_NOD = 5.0
_WAVE_CLOCK = 10.5  # радиан в секунду
_TALK_CLOCK = 9.0
_ACTIVITY_CLOCK = 7.5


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
        self._head_p = 0.0
        self._head_r = 0.0
        self._bob = 0.0
        self._leg_scale = 1.0
        self._wave_clock = 0.0
        self._talk_clock = 0.0
        self._activity_clock = 0.0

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
        *,
        wave: float = 0.0,
        talk: float = 0.0,
        activity: float = 0.0,
        activity_style: str = "",
        look: float = 0.0,
        look_pitch: float = 0.0,
        tilt: float = 0.0,
        seated: float = 0.0,
        climbing: float = 0.0,
        climb_speed: float = 0.0,
    ) -> None:
        """Продвинуть фазу и плавно подвести суставы к целевой позе.

        ``wave`` (0..1) поднимает и машет правой рукой, ``talk`` (0..1) —
        жесты разговора, ``activity`` (0..1) с ``activity_style``
        (``knead``/``tinker``/``sort``) — уютное занятие жителя,
        ``look``/``look_pitch``/``tilt`` добавляют поворот и наклон головы
        в градусах. Всё это необязательные добавки поверх ходьбы/idle,
        поэтому игрок и NPC используют один и тот же риг.
        """
        speed = _clamp(speed_frac, 0.0, 1.5)
        wave_amount = _clamp(wave, 0.0, 1.0)
        talk_amount = _clamp(talk, 0.0, 1.0)
        activity_amount = _clamp(activity, 0.0, 1.0)
        climb_amount = _clamp(climbing, 0.0, 1.0)
        if wave_amount > 0.01:
            self._wave_clock += dt * _WAVE_CLOCK
        if talk_amount > 0.01:
            self._talk_clock += dt * _TALK_CLOCK
        if activity_amount > 0.01:
            self._activity_clock += dt * _ACTIVITY_CLOCK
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
        if climb_amount > 0.01 and abs(climb_speed) > 0.05:
            direction = 1.0 if climb_speed > 0.0 else -1.0
            self.phase += dt * (5.0 + 5.0 * min(1.0, abs(climb_speed))) * direction
        targets = self._with_crouch(targets, crouch)
        targets = self._with_expression(
            targets,
            wave=wave_amount,
            talk=talk_amount,
            activity=activity_amount,
            activity_style=activity_style,
            look=look,
            look_pitch=look_pitch,
            tilt=tilt,
        )
        targets = self._with_seated(targets, seated)
        targets = self._with_climbing(targets, climb_amount)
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
        wave: float = 0.0,
        talk: float = 0.0,
        activity: float = 0.0,
        activity_style: str = "",
        look: float = 0.0,
        look_pitch: float = 0.0,
        tilt: float = 0.0,
        seated: float = 0.0,
        climbing: float = 0.0,
        climb_speed: float = 0.0,
    ) -> None:
        """Мгновенно поставить позу — для скриншотов и контактных листов."""
        del climb_speed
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
        targets = self._with_crouch(targets, crouch)
        targets = self._with_expression(
            targets,
            wave=_clamp(wave, 0.0, 1.0),
            talk=_clamp(talk, 0.0, 1.0),
            activity=_clamp(activity, 0.0, 1.0),
            activity_style=activity_style,
            look=look,
            look_pitch=look_pitch,
            tilt=tilt,
        )
        targets = self._with_seated(targets, seated)
        targets = self._with_climbing(targets, _clamp(climbing, 0.0, 1.0))
        self._apply(targets, 1.0)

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
            "head_p": 0.0,
            "head_r": 0.0,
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
            "head_p": 0.0,
            "head_r": 0.0,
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
            "head_p": 0.0,
            "head_r": 0.0,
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

    def _with_seated(self, targets: dict[str, float], amount: float) -> dict[str, float]:
        """Поза ездока: ноги вперёд и зафиксированы, руки на вожжах."""
        seat = _clamp(amount, 0.0, 1.0)
        if seat <= 1e-4:
            return targets
        result = dict(targets)
        result["leg_l"] = result["leg_l"] * (1.0 - seat) + _SEAT_LEG * seat
        result["leg_r"] = result["leg_r"] * (1.0 - seat) + _SEAT_LEG * seat
        result["arm_l"] = result["arm_l"] * (1.0 - seat) + _SEAT_ARM * seat
        result["arm_r"] = result["arm_r"] * (1.0 - seat) + _SEAT_ARM * seat
        result["arm_lr"] = result.get("arm_lr", 0.0) * (1.0 - seat) - _SEAT_ARM_SPREAD * seat
        result["arm_rr"] = result.get("arm_rr", 0.0) * (1.0 - seat) + _SEAT_ARM_SPREAD * seat
        result["torso_p"] = result["torso_p"] * (1.0 - seat) + _SEAT_TORSO * seat
        result["torso_h"] *= 1.0 - seat
        result["torso_r"] *= 1.0 - seat
        result["head_h"] *= 1.0 - seat
        result["head_r"] *= 1.0 - seat
        result["bob"] = result["bob"] * (1.0 - seat) + _SEAT_BOB * seat
        return result

    def _with_climbing(self, targets: dict[str, float], amount: float) -> dict[str, float]:
        """Поза на лестнице: руки вверх, ноги и корпус попеременно перехватывают."""
        climb = _clamp(amount, 0.0, 1.0)
        if climb <= 1e-4:
            return targets
        swing = math.sin(self.phase)
        result = dict(targets)
        result["leg_l"] = result["leg_l"] * (1.0 - climb) + (
            _CLIMB_LEG - _CLIMB_LEG_SWING * swing
        ) * climb
        result["leg_r"] = result["leg_r"] * (1.0 - climb) + (
            _CLIMB_LEG + _CLIMB_LEG_SWING * swing
        ) * climb
        result["arm_l"] = result["arm_l"] * (1.0 - climb) + (
            _CLIMB_ARM + _CLIMB_ARM_SWING * swing
        ) * climb
        result["arm_r"] = result["arm_r"] * (1.0 - climb) + (
            _CLIMB_ARM - _CLIMB_ARM_SWING * swing
        ) * climb
        result["arm_lr"] = result.get("arm_lr", 0.0) * (1.0 - climb) - _CLIMB_SPREAD * climb
        result["arm_rr"] = result.get("arm_rr", 0.0) * (1.0 - climb) + _CLIMB_SPREAD * climb
        result["torso_p"] = result["torso_p"] * (1.0 - climb) + _CLIMB_TORSO * climb
        result["torso_h"] *= 1.0 - climb
        result["torso_r"] *= 1.0 - climb
        result["head_h"] *= 1.0 - climb
        result["head_r"] *= 1.0 - climb
        result["bob"] *= 1.0 - climb
        result["leg_scale"] = result.get("leg_scale", 1.0) * (1.0 - climb) + climb
        return result

    def _with_expression(
        self,
        targets: dict[str, float],
        *,
        wave: float,
        talk: float,
        activity: float,
        activity_style: str,
        look: float,
        look_pitch: float,
        tilt: float,
    ) -> dict[str, float]:
        """Добавить жесты поверх базовой позы, не ломая шаг и присед."""
        result = dict(targets)
        if wave > 1e-4:
            swing = math.sin(self._wave_clock)
            # Правая рука поднимается вверх-в сторону и машет.
            result["arm_rr"] += (_WAVE_ROLL + _WAVE_SWING * swing) * wave
            result["arm_r"] += -18.0 * wave
            result["head_r"] += _WAVE_TILT * wave
            result["torso_r"] += 2.5 * wave * math.sin(self._wave_clock * 0.5)
        if talk > 1e-4:
            left = math.sin(self._talk_clock)
            right = math.sin(self._talk_clock + 2.0)
            result["arm_l"] += (_TALK_ARM + 8.0 * left) * talk
            result["arm_r"] += (_TALK_ARM - 2.0 + 8.0 * right) * talk
            result["arm_lr"] += -_TALK_SPREAD * talk
            result["arm_rr"] += _TALK_SPREAD * talk
            result["head_p"] += _TALK_NOD * math.sin(self._talk_clock * 0.85) * talk
            result["torso_p"] += 1.8 * math.sin(self._talk_clock * 0.6) * talk
        if activity > 1e-4 and activity_style:
            self._add_activity(result, activity, activity_style)
        result["head_h"] += look
        result["head_p"] += look_pitch
        result["head_r"] += tilt
        return result

    def _add_activity(
        self,
        result: dict[str, float],
        amount: float,
        style: str,
    ) -> None:
        """Уютные занятия жителей: месить тесто, возиться с механизмом, сортировать почту."""
        clock = self._activity_clock
        if style == "knead":
            push = 0.5 + 0.5 * math.sin(clock)
            result["arm_l"] += (-48.0 - 12.0 * push) * amount
            result["arm_r"] += (-48.0 - 12.0 * (1.0 - push)) * amount
            result["arm_lr"] += -12.0 * amount
            result["arm_rr"] += 12.0 * amount
            result["torso_p"] += (7.0 + 2.0 * math.sin(clock * 2.0)) * amount
            result["head_p"] += 6.0 * amount
            result["bob"] -= 0.012 * amount * (0.5 + 0.5 * math.sin(clock * 2.0))
        elif style == "tinker":
            result["arm_r"] += (-64.0 + 9.0 * math.sin(clock * 2.0)) * amount
            result["arm_l"] += (-36.0 + 5.0 * math.cos(clock * 1.5)) * amount
            result["arm_rr"] += (14.0 + 8.0 * math.sin(clock)) * amount
            result["arm_lr"] += -8.0 * amount
            result["torso_p"] += 11.0 * amount
            result["torso_h"] += 5.0 * math.sin(clock) * amount
            result["head_p"] += 12.0 * amount
            result["head_h"] += 6.0 * math.sin(clock * 1.3) * amount
            result["head_r"] += 4.0 * math.sin(clock * 1.7) * amount
        elif style == "sort":
            shift = math.sin(clock)
            result["arm_l"] += (-42.0 - 8.0 * shift) * amount
            result["arm_r"] += (-42.0 + 8.0 * shift) * amount
            result["arm_lr"] += (-14.0 + 6.0 * shift) * amount
            result["arm_rr"] += (14.0 + 6.0 * shift) * amount
            result["torso_h"] += 6.0 * math.sin(clock * 0.7) * amount
            result["head_h"] += 9.0 * math.sin(clock * 0.7) * amount
            result["head_p"] += 5.0 * amount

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
        self._head_p += (targets.get("head_p", 0.0) - self._head_p) * k
        self._head_r += (targets.get("head_r", 0.0) - self._head_r) * k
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
        self.head.set_p(self._head_rest.y + self._head_p)
        self.head.set_r(self._head_rest.z + self._head_r)
