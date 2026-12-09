"""Чистая математика. Намеренно не зависит от Panda3D: этот модуль должен
работать и тестироваться без графического контекста."""

from __future__ import annotations

import math
from dataclasses import dataclass

__all__ = ["Vec3", "ZERO"]


@dataclass(frozen=True, slots=True)
class Vec3:
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0

    # --- арифметика ---------------------------------------------------------

    def __add__(self, other: Vec3) -> Vec3:
        return Vec3(self.x + other.x, self.y + other.y, self.z + other.z)

    def __sub__(self, other: Vec3) -> Vec3:
        return Vec3(self.x - other.x, self.y - other.y, self.z - other.z)

    def __mul__(self, scalar: float) -> Vec3:
        return Vec3(self.x * scalar, self.y * scalar, self.z * scalar)

    def __rmul__(self, scalar: float) -> Vec3:
        return self * scalar

    def __truediv__(self, scalar: float) -> Vec3:
        if scalar == 0.0:
            raise ZeroDivisionError("Vec3 / 0")
        return Vec3(self.x / scalar, self.y / scalar, self.z / scalar)

    def __neg__(self) -> Vec3:
        return Vec3(-self.x, -self.y, -self.z)

    # --- свойства -----------------------------------------------------------

    @property
    def length(self) -> float:
        return math.sqrt(self.x * self.x + self.y * self.y + self.z * self.z)

    @property
    def length_squared(self) -> float:
        return self.x * self.x + self.y * self.y + self.z * self.z

    @property
    def is_zero(self) -> bool:
        return self.x == 0.0 and self.y == 0.0 and self.z == 0.0

    # --- операции -----------------------------------------------------------

    def dot(self, other: Vec3) -> float:
        return self.x * other.x + self.y * other.y + self.z * other.z

    def normalized(self) -> Vec3:
        length = self.length
        if length < 1e-9:
            return ZERO
        return self / length

    def with_z(self, z: float) -> Vec3:
        return Vec3(self.x, self.y, z)

    def clamp_length(self, max_length: float) -> Vec3:
        length = self.length
        if length <= max_length or length < 1e-9:
            return self
        return self * (max_length / length)

    def lerp(self, other: Vec3, t: float) -> Vec3:
        return Vec3(
            self.x + (other.x - self.x) * t,
            self.y + (other.y - self.y) * t,
            self.z + (other.z - self.z) * t,
        )

    def distance_to(self, other: Vec3) -> float:
        return (self - other).length

    def as_tuple(self) -> tuple[float, float, float]:
        return (self.x, self.y, self.z)

    # --- конструкторы -------------------------------------------------------

    @classmethod
    def from_tuple(cls, values: object) -> Vec3:
        if not isinstance(values, (list, tuple)) or len(values) != 3:
            raise ValueError(f"ожидался список из 3 чисел, получено: {values!r}")
        try:
            x, y, z = (float(v) for v in values)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"в векторе не числа: {values!r}") from exc
        return cls(x, y, z)


ZERO = Vec3()
