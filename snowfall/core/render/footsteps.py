"""Снежная пыль из-под ног: маленький пул сфер с затуханием.

Дёшево (14 сфер на всю игру), без партикл-системы и текстур. Живёт в
пространстве render, поэтому не наследует поворот персонажа.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from panda3d.core import NodePath, TransparencyAttrib

from snowfall.core.math.vec3 import Vec3
from snowfall.core.render.graybox import make_sphere

__all__ = ["SnowPuffs"]

_TTL = 0.38
_START = 0.055
_GROW = 0.13


@dataclass(slots=True)
class _Puff:
    node: NodePath
    pos: Vec3
    vel: Vec3
    life: float
    active: bool = False


class SnowPuffs:
    def __init__(self, loader: Any, render: NodePath, capacity: int = 14) -> None:
        self._puffs: list[_Puff] = []
        self._next = 0.0
        for index in range(capacity):
            node = make_sphere(loader, 1.0, "snow", f"snow-puff-{index}")
            node.set_transparency(TransparencyAttrib.MAlpha)
            node.set_light_off(1)
            node.set_depth_write(False)
            node.set_bin("transparent", 45)
            node.hide()
            node.reparent_to(render)
            self._puffs.append(_Puff(node=node, pos=Vec3(), vel=Vec3(), life=0.0))

    def burst(self, position: Vec3, side: float = 0.0) -> None:
        puff = self._puffs[int(self._next) % len(self._puffs)]
        self._next += 1.0
        puff.pos = position
        puff.vel = Vec3(
            side * 0.35 + math.sin(self._next * 2.1) * 0.15,
            math.cos(self._next * 1.7) * 0.15,
            0.55,
        )
        puff.life = 0.0
        puff.active = True
        puff.node.set_pos(position.x, position.y, position.z)
        puff.node.set_scale(_START)
        puff.node.set_color_scale(1.0, 1.0, 1.0, 0.85)
        puff.node.show()

    def update(self, dt: float) -> None:
        for puff in self._puffs:
            if not puff.active:
                continue
            puff.life += dt
            if puff.life >= _TTL:
                puff.active = False
                puff.node.hide()
                continue
            puff.pos = Vec3(
                puff.pos.x + puff.vel.x * dt,
                puff.pos.y + puff.vel.y * dt,
                puff.pos.z + puff.vel.z * dt,
            )
            puff.vel = Vec3(puff.vel.x, puff.vel.y, puff.vel.z - 1.2 * dt)
            t = puff.life / _TTL
            scale = _START + _GROW * t
            puff.node.set_pos(puff.pos.x, puff.pos.y, puff.pos.z)
            puff.node.set_scale(scale)
            puff.node.set_color_scale(1.0, 1.0, 1.0, 0.85 * (1.0 - t))

    def destroy(self) -> None:
        for puff in self._puffs:
            puff.node.remove_node()
        self._puffs.clear()
