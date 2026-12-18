"""Обёртка над BulletWorld: статические тела и запросы.

Маски коллизий:
- актёры (персонаж) получают группу ACTOR_GROUP;
- геометрия уровня остаётся в группе по умолчанию (all_on);
- запросы «земля под ногами» идут с маской WORLD_QUERY_MASK, которая
  исключает группу актёров. Иначе луч попадает в собственную капсулу.
"""

from __future__ import annotations

from typing import Any

from panda3d.bullet import BulletBoxShape, BulletRigidBodyNode, BulletWorld
from panda3d.core import BitMask32, LPoint3, LVector3

from snowfall.core.math.vec3 import Vec3

__all__ = ["ACTOR_GROUP", "WORLD_QUERY_MASK", "PhysicsWorld"]

ACTOR_GROUP = BitMask32.bit(0)
WORLD_QUERY_MASK = BitMask32.all_on() & ~BitMask32.bit(0)


class PhysicsWorld:
    def __init__(self, render: Any, gravity: float = -24.0) -> None:
        self.render = render
        self.world = BulletWorld()
        self.world.set_gravity(LVector3(0.0, 0.0, gravity))
        self._statics: list[tuple[BulletRigidBodyNode, Any]] = []
        self._counter = 0

    # --- симуляция ----------------------------------------------------------

    def step(self, dt: float) -> None:
        self.world.do_physics(dt, 1, dt)

    # --- геометрия ----------------------------------------------------------

    def add_static_box(self, center: Vec3, size: Vec3, name: str = "static") -> Any:
        self._counter += 1
        body = BulletRigidBodyNode(f"{name}-{self._counter}")
        body.add_shape(
            BulletBoxShape(LVector3(size.x * 0.5, size.y * 0.5, size.z * 0.5))
        )
        body.set_mass(0.0)
        node = self.render.attach_new_node(body)
        node.set_pos(center.x, center.y, center.z)
        self.world.attach_rigid_body(body)
        self._statics.append((body, node))
        return node

    # --- запросы ------------------------------------------------------------

    def probe_ground(self, point: Vec3, distance: float = 0.3) -> float | None:
        """Расстояние до твёрдой поверхности под точкой или None."""
        start = LPoint3(point.x, point.y, point.z + 0.05)
        end = LPoint3(point.x, point.y, point.z - distance)
        hit = self.world.ray_test_closest(start, end, WORLD_QUERY_MASK)
        if not hit.has_hit():
            return None
        return point.z + 0.05 - hit.get_hit_pos().z

    def ray_fraction(self, start: Vec3, end: Vec3) -> float | None:
        """Доля отрезка start→end до первой статической преграды (0..1).

        Луч не видит актёров (маска ``WORLD_QUERY_MASK``), поэтому камера
        ловит только стены, крыши и рельеф, но не самого героя.
        """
        hit = self.world.ray_test_closest(
            LPoint3(start.x, start.y, start.z),
            LPoint3(end.x, end.y, end.z),
            WORLD_QUERY_MASK,
        )
        if not hit.has_hit():
            return None
        return float(hit.get_hit_fraction())

    @property
    def static_count(self) -> int:
        return len(self._statics)

    # --- очистка ------------------------------------------------------------

    def remove_all(self) -> None:
        for body, node in self._statics:
            self.world.remove_rigid_body(body)
            node.remove_node()
        self._statics.clear()
