"""Снеговик Тик — герой игры: процедурная модель и живая анимация.

Модель собрана из тех же примитивов, что и весь low-poly декор: три
снежных кома, угольные глаза и пуговицы, морковка, розовые щёчки, улыбка,
красная шапка с помпоном, шарф и веточки-руки. Локальный ноль — ступни
(низ снежного кома), +Y — лицо: так модель стыкуется с ``Player`` и
``MenuBackdrop`` без дополнительных смещений.

``SnowmanRig`` не знает про физику: на вход — скорость, заземлённость,
вертикальная скорость, присед и жест приветствия; на выход — позы узлов.
"""
from __future__ import annotations

import math
from typing import Any

from panda3d.core import NodePath

from snowfall.core.math.vec3 import Vec3
from snowfall.core.render.graybox import make_box, make_sphere

__all__ = ["make_snowman", "SnowmanRig"]

# Высота модели с шапкой ~2.08; 0.9 даёт ~1.87 — вровень с капсулой 1.8.
_MODEL_SCALE = 0.9


def _limb_box(
    loader: Any,
    size: Vec3,
    pos: tuple[float, float, float],
    name: str,
    color: str = "twig",
) -> NodePath:
    node = make_box(loader, size, color, name)
    node.set_pos(*pos)
    return node


def make_snowman(loader: Any) -> NodePath:
    """Собрать снеговика Тика. Корень — на уровне ступней, лицо смотрит в +Y."""
    root = NodePath("snowman-tick")
    root.set_scale(_MODEL_SCALE)

    body = NodePath("snowman-body-pivot")
    body.reparent_to(root)

    # --- три снежных кома ---
    base = make_sphere(loader, 0.46, "snow", "snowman-base")
    base.set_pos(0.0, 0.0, 0.405)
    base.set_scale(1.0, 0.94, 0.88)
    base.reparent_to(body)

    mid = make_sphere(loader, 0.355, "snow", "snowman-mid")
    mid.set_pos(0.0, 0.0, 0.98)
    mid.set_scale(1.0, 0.95, 0.96)
    mid.reparent_to(body)

    # --- пуговицы-угольки на среднем коме ---
    for index, (z, y) in enumerate(((0.84, 0.300), (0.985, 0.334), (1.125, 0.300))):
        button = make_sphere(loader, 0.042, "coal", f"snowman-button-{index}")
        button.set_pos(0.0, y, z)
        button.reparent_to(body)

    # --- шарф: кольцо на шее и свисающий конец спереди ---
    scarf = make_sphere(loader, 0.33, "santa", "snowman-scarf")
    scarf.set_pos(0.0, 0.0, 1.265)
    scarf.set_scale(1.03, 0.93, 0.30)
    scarf.reparent_to(body)

    tail = _limb_box(
        loader, Vec3(0.14, 0.07, 0.36), (0.13, 0.315, 1.075), "snowman-scarf-tail", "santa"
    )
    tail.set_r(-7.0)
    tail.set_p(-4.0)
    tail.reparent_to(body)
    fringe = _limb_box(
        loader, Vec3(0.15, 0.075, 0.075), (0.155, 0.34, 0.90), "snowman-scarf-fringe", "snow"
    )
    fringe.set_r(-7.0)
    fringe.reparent_to(body)
    stripe = _limb_box(
        loader, Vec3(0.143, 0.072, 0.05), (0.142, 0.33, 1.02), "snowman-scarf-stripe", "snow"
    )
    stripe.set_r(-7.0)
    stripe.reparent_to(body)

    # --- голова ---
    head = NodePath("snowman-head-pivot")
    head.set_pos(0.0, 0.0, 1.47)
    head.reparent_to(body)

    skull = make_sphere(loader, 0.29, "snow", "snowman-head")
    skull.set_scale(1.0, 0.97, 0.98)
    skull.reparent_to(head)

    for side, x in (("l", -0.095), ("r", 0.095)):
        eye = make_sphere(loader, 0.042, "coal", f"snowman-eye-{side}")
        eye.set_pos(x, 0.247, 0.075)
        eye.set_scale(1.0, 0.65, 1.12)
        eye.reparent_to(head)
        glint = make_sphere(loader, 0.013, "frost", f"snowman-eye-glint-{side}")
        glint.set_pos(x + 0.014, 0.279, 0.095)
        glint.reparent_to(head)

    cheek_l = make_sphere(loader, 0.062, "rose", "snowman-cheek-l")
    cheek_l.set_pos(-0.175, 0.205, -0.035)
    cheek_l.set_scale(1.0, 0.35, 0.72)
    cheek_l.reparent_to(head)
    cheek_r = make_sphere(loader, 0.062, "rose", "snowman-cheek-r")
    cheek_r.set_pos(0.175, 0.205, -0.035)
    cheek_r.set_scale(1.0, 0.35, 0.72)
    cheek_r.reparent_to(head)

    nose = make_sphere(loader, 0.085, "carrot", "snowman-nose")
    nose.set_pos(0.0, 0.385, 0.0)
    nose.set_scale(0.78, 2.65, 0.78)
    nose.reparent_to(head)

    # Улыбка из уголёчков: дуга под носом.
    for index in range(5):
        u = (index - 2) / 2.0
        x = u * 0.095
        z = -0.105 - 0.022 * (1.0 - u * u) - 0.035 * (u * u)
        y = 0.262 - 0.09 * (x / 0.29) ** 2
        dot = make_sphere(loader, 0.018, "coal", f"snowman-smile-{index}")
        dot.set_pos(x, y, z)
        dot.reparent_to(head)

    # --- шапка с помпоном ---
    hat = NodePath("snowman-hat-pivot")
    hat.set_pos(0.0, 0.0, 0.185)
    hat.reparent_to(head)

    brim = make_sphere(loader, 0.295, "snow", "snowman-hat-brim")
    brim.set_scale(1.10, 1.06, 0.27)
    brim.set_pos(0.0, 0.0, 0.015)
    brim.reparent_to(hat)

    crown = make_sphere(loader, 0.215, "santa", "snowman-hat-crown")
    crown.set_scale(1.0, 0.96, 0.95)
    crown.set_pos(0.01, 0.0, 0.145)
    crown.reparent_to(hat)

    tip = make_sphere(loader, 0.082, "santa", "snowman-hat-tip")
    tip.set_pos(0.085, 0.0, 0.315)
    tip.reparent_to(hat)

    pom = make_sphere(loader, 0.078, "snow", "snowman-hat-pom")
    pom.set_pos(0.14, 0.0, 0.355)
    pom.reparent_to(hat)

    # --- руки-веточки: поворотные узлы в плечах ---
    arm_left = NodePath("snowman-arm-left")
    arm_left.set_pos(-0.285, 0.0, 1.03)
    arm_left.reparent_to(body)
    left_main = _limb_box(
        loader, Vec3(0.46, 0.055, 0.055), (-0.23, 0.0, -0.015), "snowman-arm-left-main"
    )
    left_main.set_r(8.0)
    left_main.reparent_to(arm_left)
    left_fork = _limb_box(
        loader, Vec3(0.18, 0.048, 0.048), (-0.44, 0.0, 0.055), "snowman-arm-left-fork"
    )
    left_fork.set_r(48.0)
    left_fork.reparent_to(arm_left)
    left_fork2 = _limb_box(
        loader, Vec3(0.13, 0.044, 0.044), (-0.42, 0.02, -0.05), "snowman-arm-left-fork2"
    )
    left_fork2.set_r(-28.0)
    left_fork2.reparent_to(arm_left)

    arm_right = NodePath("snowman-arm-right")
    arm_right.set_pos(0.285, 0.0, 1.03)
    arm_right.reparent_to(body)
    right_main = _limb_box(
        loader, Vec3(0.46, 0.055, 0.055), (0.23, 0.0, -0.015), "snowman-arm-right-main"
    )
    right_main.set_r(-8.0)
    right_main.reparent_to(arm_right)
    right_fork = _limb_box(
        loader, Vec3(0.18, 0.048, 0.048), (0.44, 0.0, 0.055), "snowman-arm-right-fork"
    )
    right_fork.set_r(-48.0)
    right_fork.reparent_to(arm_right)
    right_fork2 = _limb_box(
        loader, Vec3(0.13, 0.044, 0.044), (0.42, 0.02, -0.05), "snowman-arm-right-fork2"
    )
    right_fork2.set_r(28.0)
    right_fork2.reparent_to(arm_right)

    return root


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


class SnowmanRig:
    """Процедурная анимация снеговика: перевалка, мах ветками, присед, прыжок."""

    def __init__(
        self,
        *,
        body: NodePath,
        head: NodePath,
        hat: NodePath,
        arm_left: NodePath,
        arm_right: NodePath,
    ) -> None:
        self.body = body
        self.head = head
        self.hat = hat
        self.arm_left = arm_left
        self.arm_right = arm_right
        self.phase = 0.0
        self.time = 0.0
        self._speed = 0.0
        self._crouch = 0.0
        self._air = 0.0

    @classmethod
    def create(cls, root: NodePath) -> SnowmanRig | None:
        body = root.find("**/snowman-body-pivot")
        head = root.find("**/snowman-head-pivot")
        hat = root.find("**/snowman-hat-pivot")
        arm_left = root.find("**/snowman-arm-left")
        arm_right = root.find("**/snowman-arm-right")
        if body.is_empty() or head.is_empty() or hat.is_empty():
            return None
        if arm_left.is_empty() or arm_right.is_empty():
            return None
        return cls(
            body=body,
            head=head,
            hat=hat,
            arm_left=arm_left,
            arm_right=arm_right,
        )

    def reset(self) -> None:
        self.phase = 0.0
        self._speed = 0.0
        self._crouch = 0.0
        self._air = 0.0
        self.pose(0.0, 0.0, True)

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
    ) -> None:
        del vertical_speed
        self.time += dt
        smooth = min(1.0, 12.0 * dt)
        self._speed += (_clamp(speed_frac) - self._speed) * smooth
        self._crouch += (_clamp(crouch) - self._crouch) * smooth
        self._air += ((0.0 if grounded else 1.0) - self._air) * min(1.0, 10.0 * dt)
        stride = 3.0 + 11.0 * self._speed
        if grounded:
            self.phase += dt * stride
        else:
            self.phase += dt * stride * 0.25
        self.pose(
            self.phase,
            self._speed,
            self._air < 0.5,
            crouch=self._crouch,
            air=self._air,
            wave=wave,
            talk=talk,
        )

    def pose(
        self,
        phase: float,
        speed_frac: float,
        grounded: bool,
        *,
        crouch: float = 0.0,
        air: float | None = None,
        wave: float = 0.0,
        talk: float = 0.0,
    ) -> None:
        sp = _clamp(speed_frac)
        air_blend = (0.0 if grounded else 1.0) if air is None else _clamp(air)
        cr = _clamp(crouch)
        t = self.time
        swing = math.sin(phase)

        # Корпус: пружинит на шаге, переваливается с боку на бок и дышит.
        walk_bob = abs(swing) * 0.07 * sp * (1.0 - air_blend)
        idle = math.sin(t * 2.1) * 0.012
        body_z = walk_bob + idle - cr * 0.14 - air_blend * 0.02
        self.body.set_pos(0.0, 0.0, body_z)
        waddle = math.sin(phase) * 9.0 * sp * (1.0 - air_blend)
        self.body.set_r(waddle)
        self.body.set_p(-3.0 * sp - cr * 6.0 + math.sin(phase * 2.0) * 2.0 * sp)
        self.body.set_h(swing * 5.0 * sp * (1.0 - air_blend))
        if cr > 0.001 or air_blend > 0.001:
            air_stretch = 1.0 + 0.06 * air_blend
            self.body.set_scale(
                1.0 + 0.10 * cr - 0.02 * air_blend,
                1.0 + 0.10 * cr - 0.02 * air_blend,
                (1.0 - 0.22 * cr) * air_stretch,
            )
        else:
            self.body.set_scale(1.0)

        # Голова: лёгкий кивок в такт шагам, в покое осматривается.
        look = math.sin(t * 0.7) * 5.0 * (1.0 - sp) * (1.0 - air_blend)
        self.head.set_h(look + (math.sin(t * 9.0) * 4.0 * talk))
        self.head.set_r(-waddle * 0.45)
        self.head.set_p(
            math.sin(phase * 2.0) * 3.0 * sp * (1.0 - air_blend)
            + math.sin(t * 1.3) * 1.5
            + talk * 4.0 * math.sin(t * 8.0)
        )

        # Шапка чуть отстаёт от корпуса — помпон покачивается.
        self.hat.set_r(-math.sin(phase - 0.5) * 5.0 * sp - waddle * 0.35)
        self.hat.set_p(math.sin(t * 2.1 + 0.4) * 2.5 + air_blend * 6.0)

        # Ветки-руки: машут в противофазе ногам, в прыжке вскидываются вверх.
        walk_l = swing * 22.0 * sp * (1.0 - air_blend)
        walk_r = -swing * 22.0 * sp * (1.0 - air_blend)
        droop = -9.0 * (1.0 - air_blend) - 3.0 * cr
        lift_air_l = 62.0 * air_blend
        lift_air_r = 62.0 * air_blend
        # Положительный R поднимает левую ветку (-X), отрицательный — правую (+X).
        left_lift = droop + walk_l + lift_air_l
        right_lift = droop + walk_r + lift_air_r
        if wave > 0.001:
            # Правая рука поднята и машет: левая остаётся опущенной.
            right_lift = 72.0 * _clamp(wave) + math.sin(t * 10.0) * 24.0 * _clamp(wave)
            left_lift = -12.0 * _clamp(wave)
        if talk > 0.001:
            left_lift += 26.0 * talk * (0.5 + 0.5 * math.sin(t * 7.3))
            right_lift += 26.0 * talk * (0.5 + 0.5 * math.sin(t * 6.1 + 1.3))
        self.arm_left.set_r(left_lift)
        self.arm_right.set_r(-right_lift)
        self.arm_left.set_p(swing * 10.0 * sp + math.sin(t * 2.3) * 2.0)
        self.arm_right.set_p(swing * 10.0 * sp - math.sin(t * 2.3 + 0.6) * 2.0)
