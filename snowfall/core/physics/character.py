"""Кинематический персонаж: Bullet двигает капсулу, логика задаёт скорость.

Важно: ``set_linear_movement`` принимает СКОРОСТЬ (м/с), а не смещение —
проверено эмпирически на Panda3D 1.10.16. Гравитацию контроллера выключаем
и считаем её сами, чтобы полностью управлять прыжком.
"""

from __future__ import annotations

import math
from typing import Any

from panda3d.bullet import BulletCapsuleShape, BulletCharacterControllerNode, ZUp
from panda3d.core import LVector3

from snowfall.core.math.vec3 import Vec3
from snowfall.core.physics.world import ACTOR_GROUP, PhysicsWorld

__all__ = ["CharacterBody"]

_MAX_SLOPE_DEGREES = 50.0
# Контроллер сам ограничивает вертикальную скорость; ставим заведомо много,
# потому что вертикалью управляет движение персонажа.
_CONTROLLER_FALL_SPEED = 100.0
_GROUND_PROBE_DISTANCE = 0.28


class CharacterBody:
    def __init__(
        self,
        physics: PhysicsWorld,
        spawn: Vec3,
        *,
        radius: float = 0.35,
        height: float = 1.1,
        step_height: float = 0.4,
        name: str = "actor",
    ) -> None:
        self.physics = physics
        self.radius = radius
        self.height = height
        self.half_height = radius + height * 0.5

        shape = BulletCapsuleShape(radius, height, ZUp)
        self.controller = BulletCharacterControllerNode(shape, step_height, name)
        self.controller.set_max_slope(math.radians(_MAX_SLOPE_DEGREES))
        self.controller.set_gravity(0.0)
        self.controller.set_fall_speed(_CONTROLLER_FALL_SPEED)
        self.controller.set_use_ghost_sweep_test(True)
        self.controller.set_into_collide_mask(ACTOR_GROUP)

        self.node: Any = physics.render.attach_new_node(self.controller)
        self.node.set_name(f"{name}-body")
        self.node.set_pos(spawn.x, spawn.y, spawn.z)
        self.node.hide()

        physics.world.attach_character(self.controller)

    # --- состояние ----------------------------------------------------------

    @property
    def position(self) -> Vec3:
        pos = self.node.get_pos()
        return Vec3(pos.x, pos.y, pos.z)

    @property
    def feet(self) -> Vec3:
        return self.position - Vec3(0.0, 0.0, self.half_height)

    def on_ground(self) -> bool:
        return self.physics.probe_ground(self.feet, _GROUND_PROBE_DISTANCE) is not None

    def ground_distance(self, distance: float = 6.0) -> float | None:
        """Высота над поверхностью под ногами — для тени и проверок."""
        return self.physics.probe_ground(self.feet, distance)

    # --- движение -----------------------------------------------------------

    def set_velocity(self, velocity: Vec3) -> None:
        self.controller.set_linear_movement(
            LVector3(velocity.x, velocity.y, velocity.z), False
        )

    def teleport(self, position: Vec3) -> None:
        self.node.set_pos(position.x, position.y, position.z)
        self.set_velocity(Vec3())

    def destroy(self) -> None:
        self.physics.world.remove_character(self.controller)
        self.node.remove_node()
