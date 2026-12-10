"""Снегопад: один GeomPoints и дешёвая анимация в Python.

Такие частицы не требуют PTF-файлов и внешних ассетов: точки рисуются
квадратиками, чего для снега достаточно. Контейнер следует за игроком,
поэтому снег есть всегда и везде.
"""

from __future__ import annotations

import math
import random
from typing import Any

from panda3d.core import (
    Geom,
    GeomNode,
    GeomPoints,
    GeomVertexData,
    GeomVertexFormat,
    GeomVertexWriter,
    NodePath,
    TransparencyAttrib,
)

from snowfall.core.math.vec3 import Vec3

__all__ = ["Snowfall"]


class Snowfall:
    def __init__(
        self,
        *,
        count: int = 900,
        radius: float = 20.0,
        height: float = 15.0,
        fall_speed: float = 2.6,
        wind: tuple[float, float] = (0.7, 0.25),
        thickness: float = 3.0,
        seed: int = 2024,
    ) -> None:
        self.count = count
        self.radius = radius
        self.height = height
        self.fall_speed = fall_speed
        self.wind = Vec3(wind[0], wind[1], 0.0)
        self._rng = random.Random(seed)
        self._phase = [self._rng.uniform(0.0, math.tau) for _ in range(count)]
        self._time = 0.0

        self._positions: list[list[float]] = [
            [
                self._rng.uniform(-radius, radius),
                self._rng.uniform(-radius, radius),
                self._rng.uniform(0.0, height),
            ]
            for _ in range(count)
        ]

        self._vdata = GeomVertexData("snow", GeomVertexFormat.get_v3(), Geom.UH_dynamic)
        self._vdata.set_num_rows(count)
        self._writer = GeomVertexWriter(self._vdata, "vertex")
        self._flush_vertices()

        points = GeomPoints(Geom.UH_dynamic)
        points.add_next_vertices(count)
        geom = Geom(self._vdata)
        geom.add_primitive(points)
        geom_node = GeomNode("snow")
        geom_node.add_geom(geom)

        self.node = NodePath(geom_node)
        self.node.set_texture_off(1)
        self.node.set_light_off(1)
        self.node.set_material_off(1)
        self.node.set_color(0.94, 0.97, 1.0, 0.85)
        self.node.set_transparency(TransparencyAttrib.MAlpha)
        self.node.set_render_mode_thickness(thickness, True)
        self.node.set_bin("transparent", 30)
        self.node.set_depth_write(False)
        self.node.set_fog_off(1)

    def attach(self, render: Any) -> Snowfall:
        self.node.reparent_to(render)
        return self

    def update(self, dt: float, center: Vec3) -> None:
        self._time += dt
        radius = self.radius
        height = self.height
        wind_x = self.wind.x * dt
        wind_y = self.wind.y * dt
        fall = self.fall_speed * dt

        for index, point in enumerate(self._positions):
            point[2] -= fall * (0.7 + 0.6 * (index % 7) / 6.0)
            point[0] += wind_x + math.sin(self._time * 1.7 + self._phase[index]) * 0.35 * dt
            point[1] += wind_y

            if point[2] < 0.0:
                point[2] += height
                point[0] = self._rng.uniform(-radius, radius)
                point[1] = self._rng.uniform(-radius, radius)
            if point[0] < -radius:
                point[0] += radius * 2.0
            elif point[0] > radius:
                point[0] -= radius * 2.0
            if point[1] < -radius:
                point[1] += radius * 2.0
            elif point[1] > radius:
                point[1] -= radius * 2.0

        self._flush_vertices()
        self.node.set_pos(center.x, center.y, center.z - height * 0.5)

    def _flush_vertices(self) -> None:
        writer = self._writer
        writer.set_row(0)
        for x, y, z in self._positions:
            writer.add_data3(x, y, z)

    def destroy(self) -> None:
        self.node.remove_node()
