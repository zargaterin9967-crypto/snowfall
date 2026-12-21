"""Мини-игра «Сани»: Тик катится по петле двора и собирает огоньки.

Чистая логика без Panda3D: замкнутая кривая Катмулла — Рома, боковое
смещение от A/D, сбор золотых огоньков и финиш по времени. ``PlayState``
только переносит сюда физическое тело героя, двигает проп-сани и рисует
маркеры огоньков, поэтому правила легко проверить тестами.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from snowfall.core.math.vec3 import Vec3

__all__ = ["SledPickup", "SledRun", "SLED_DURATION", "route_points"]

SLED_DURATION = 13.0
MAX_OFFSET = 1.15
STEER_SPEED = 2.7
PICKUP_RADIUS = 0.78
_CURVE_SAMPLES = 26

# Замкнутая петля по площади двора (x, y) от саней по часовой стрелке:
# огибает фонари, сугробы, ёлку и дома с запасом на боковое руление.
_ROUTE: tuple[tuple[float, float], ...] = (
    (-3.2, -18.4),
    (-5.0, -15.0),
    (-3.9, -10.2),
    (-3.9, -6.5),
    (-0.8, -4.6),
    (2.8, -4.8),
    (5.0, -6.8),
    (5.4, -10.2),
    (3.8, -13.5),
    (0.6, -15.8),
    (-1.2, -18.2),
)

# (доля пути, боковое смещение от оси петли): огоньки то слева, то справа.
_PICKUP_LAYOUT: tuple[tuple[float, float], ...] = (
    (0.085, -0.82),
    (0.195, 0.78),
    (0.305, -0.68),
    (0.420, 0.86),
    (0.535, -0.82),
    (0.650, 0.70),
    (0.765, -0.74),
    (0.885, 0.84),
)


@dataclass(slots=True)
class SledPickup:
    pos: Vec3
    offset: float
    collected: bool = False


def _build_track() -> tuple[tuple[float, float], ...]:
    points: list[tuple[float, float]] = []
    count = len(_ROUTE)
    for index in range(count):
        p0 = _ROUTE[(index - 1) % count]
        p1 = _ROUTE[index]
        p2 = _ROUTE[(index + 1) % count]
        p3 = _ROUTE[(index + 2) % count]
        for sample in range(_CURVE_SAMPLES):
            t = sample / _CURVE_SAMPLES
            t2 = t * t
            t3 = t2 * t
            x = 0.5 * (
                2.0 * p1[0]
                + (-p0[0] + p2[0]) * t
                + (2.0 * p0[0] - 5.0 * p1[0] + 4.0 * p2[0] - p3[0]) * t2
                + (-p0[0] + 3.0 * p1[0] - 3.0 * p2[0] + p3[0]) * t3
            )
            y = 0.5 * (
                2.0 * p1[1]
                + (-p0[1] + p2[1]) * t
                + (2.0 * p0[1] - 5.0 * p1[1] + 4.0 * p2[1] - p3[1]) * t2
                + (-p0[1] + 3.0 * p1[1] - 3.0 * p2[1] + p3[1]) * t3
            )
            points.append((x, y))
    return tuple(points)


_TRACK = _build_track()
_CUMULATIVE: list[float] = [0.0]
for _index in range(1, len(_TRACK) + 1):
    _ax, _ay = _TRACK[_index - 1]
    _bx, _by = _TRACK[_index % len(_TRACK)]
    _CUMULATIVE.append(_CUMULATIVE[-1] + math.hypot(_bx - _ax, _by - _ay))
TRACK_LENGTH = _CUMULATIVE[-1]


def route_points() -> tuple[tuple[float, float], ...]:
    """Точки осевой линии петли (для отладки и тестов)."""
    return _TRACK


def _sample(fraction: float) -> tuple[float, float, float, float]:
    """Точка и единичный касательный вектор осевой линии в доле [0..1)."""
    distance = (fraction % 1.0) * TRACK_LENGTH
    low = 0
    high = len(_TRACK)
    while low + 1 < high:
        mid = (low + high) // 2
        if _CUMULATIVE[mid] <= distance:
            low = mid
        else:
            high = mid
    ax, ay = _TRACK[low]
    bx, by = _TRACK[(low + 1) % len(_TRACK)]
    segment = max(1e-6, _CUMULATIVE[low + 1] - _CUMULATIVE[low])
    blend = (distance - _CUMULATIVE[low]) / segment
    x = ax + (bx - ax) * blend
    y = ay + (by - ay) * blend
    length = max(1e-6, math.hypot(bx - ax, by - ay))
    return x, y, (bx - ax) / length, (by - ay) / length


def _point_at(fraction: float, offset: float) -> tuple[Vec3, float]:
    """Точка со смещением по нормали и курс (H) в градусах Panda3D."""
    x, y, tx, ty = _sample(fraction)
    nx, ny = -ty, tx
    px = x + nx * offset
    py = y + ny * offset
    heading = math.degrees(math.atan2(-tx, ty))
    return Vec3(px, py, 0.0), heading


class SledRun:
    """Один заезд: прогресс по петле, боковое руление и огоньки."""

    def __init__(self, duration: float = SLED_DURATION) -> None:
        self.duration = max(1.0, float(duration))
        self.time = 0.0
        self.progress = 0.0
        self.offset = 0.0
        self.steer = 0.0
        self.finished = False
        self.pickups: list[SledPickup] = []
        for fraction, offset in _PICKUP_LAYOUT:
            pos, _heading = _point_at(fraction, offset)
            self.pickups.append(SledPickup(pos=pos, offset=offset))
        self._update_pose()

    @property
    def collected(self) -> int:
        return sum(1 for pickup in self.pickups if pickup.collected)

    @property
    def total(self) -> int:
        return len(self.pickups)

    @property
    def speed(self) -> float:
        return TRACK_LENGTH / self.duration

    def _update_pose(self) -> None:
        pos, heading = _point_at(self.progress, self.offset)
        self.pos = pos
        self.heading = heading
        _x, _y, tx, ty = _sample(self.progress)
        self.tangent = (tx, ty)

    @property
    def velocity(self) -> Vec3:
        tx, ty = self.tangent
        speed = self.speed
        return Vec3(tx * speed, ty * speed, 0.0)

    def update(self, dt: float, steer: float = 0.0) -> list[int]:
        """Шаг заезда; вернуть индексы огоньков, собранных на этом шаге."""
        if self.finished:
            return []
        step = max(0.0, float(dt))
        self.time += step
        self.steer = max(-1.0, min(1.0, float(steer)))
        self.offset = max(
            -MAX_OFFSET,
            min(MAX_OFFSET, self.offset + self.steer * STEER_SPEED * step),
        )
        self.progress = min(1.0, self.progress + step / self.duration)
        self._update_pose()
        collected_now: list[int] = []
        for index, pickup in enumerate(self.pickups):
            if pickup.collected:
                continue
            dx = pickup.pos.x - self.pos.x
            dy = pickup.pos.y - self.pos.y
            if dx * dx + dy * dy <= PICKUP_RADIUS * PICKUP_RADIUS:
                pickup.collected = True
                collected_now.append(index)
        if self.progress >= 1.0:
            self.finished = True
        return collected_now
