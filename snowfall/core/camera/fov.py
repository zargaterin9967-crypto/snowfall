"""FOV камеры с привязкой к вертикали, а не к ширине экрана.

В тюнинге ``camera.fov`` задан как горизонтальный обзор для эталонного
окна 16:9. Раньше при F11 на широком/ультрашироком мониторе Panda3D сохранял
горизонтальный FOV, а вертикальный пересчитывал вниз — герой становился
огромным. Теперь при любом aspect ratio фиксируется вертикальный FOV эталона
16:9, а горизонтальный расширяется на широких экранах (и сужается на узких),
поэтому масштаб героя и композиция по высоте не меняются.
"""

from __future__ import annotations

import math
from typing import Any

__all__ = [
    "REFERENCE_ASPECT",
    "vertical_fov",
    "horizontal_fov",
    "apply_lens_fov",
    "apply_base_fov",
]

REFERENCE_ASPECT = 16.0 / 9.0


def vertical_fov(horizontal_fov: float, aspect: float = REFERENCE_ASPECT) -> float:
    """Вертикальный FOV для горизонтального ``horizontal_fov`` при ``aspect``."""
    aspect = max(float(aspect), 1e-4)
    half = math.radians(float(horizontal_fov) * 0.5)
    return math.degrees(2.0 * math.atan(math.tan(half) / aspect))


def horizontal_fov(vertical_fov: float, aspect: float) -> float:
    """Горизонтальный FOV, дающий заданный вертикальный на экране ``aspect``."""
    aspect = max(float(aspect), 1e-4)
    half = math.radians(float(vertical_fov) * 0.5)
    return math.degrees(2.0 * math.atan(math.tan(half) * aspect))


def apply_lens_fov(lens: Any, base_fov: float, aspect: float) -> tuple[float, float]:
    """Выставляет линзе вертикальный FOV эталона 16:9 и вернуть (hfov, vfov)."""
    target_vfov = vertical_fov(base_fov, REFERENCE_ASPECT)
    target_hfov = horizontal_fov(target_vfov, aspect)
    lens.set_fov(target_hfov, target_vfov)
    return target_hfov, target_vfov


def apply_base_fov(base: Any, base_fov: float) -> None:
    """Применить FOV к ``base``: через его метод, иначе напрямую к ``camLens``."""
    setter = getattr(base, "set_camera_fov", None)
    if callable(setter):
        setter(base_fov)
        return
    lens = getattr(base, "camLens", None)
    if lens is None:
        return
    getter = getattr(base, "getAspectRatio", None)
    aspect = float(getter()) if callable(getter) else REFERENCE_ASPECT
    if aspect <= 0.0:
        aspect = REFERENCE_ASPECT
    apply_lens_fov(lens, base_fov, aspect)
