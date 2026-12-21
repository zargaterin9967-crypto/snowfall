"""Плоские материалы и палитра. Стиль — low-poly без текстур."""

from __future__ import annotations

import math
import random

from panda3d.core import LColor, Material, PNMImage, Texture

__all__ = [
    "PALETTE",
    "color",
    "srgb_to_linear",
    "flat_material",
    "emissive_material",
    "grid_texture",
]

# Холодный снег + тёплые акценты новогодней сцены.
PALETTE: dict[str, tuple[float, float, float, float]] = {
    "snow": (0.83, 0.91, 1.00, 1.0),
    "ice": (0.38, 0.70, 0.98, 1.0),
    "wood": (0.64, 0.38, 0.19, 1.0),
    "candy": (0.96, 0.16, 0.20, 1.0),
    "santa": (0.82, 0.08, 0.11, 1.0),
    "gold": (1.00, 0.78, 0.14, 1.0),
    "frost": (0.72, 0.94, 1.00, 1.0),
    "pine": (0.06, 0.43, 0.31, 1.0),
    "coal": (0.11, 0.15, 0.23, 1.0),
    "carrot": (1.00, 0.46, 0.08, 1.0),
    "twig": (0.43, 0.26, 0.12, 1.0),
    "rose": (1.00, 0.52, 0.47, 1.0),
}


def srgb_to_linear(channel: float) -> float:
    """Окно рисует в sRGB; материалы и лампы живут в линейном пространстве."""
    if channel <= 0.04045:
        return channel / 12.92
    return ((channel + 0.055) / 1.055) ** 2.4


def color(name: str) -> tuple[float, float, float, float]:
    try:
        red, green, blue, alpha = PALETTE[name]
    except KeyError:
        raise KeyError(f"нет цвета {name!r}; доступны: {', '.join(sorted(PALETTE))}") from None
    return (srgb_to_linear(red), srgb_to_linear(green), srgb_to_linear(blue), alpha)


def flat_material(
    rgba: tuple[float, float, float, float],
    name: str = "flat",
    *,
    shininess: float = 28.0,
) -> Material:
    material = Material(name)
    material.set_base_color(LColor(*rgba))
    material.set_diffuse(LColor(*rgba))
    material.set_ambient(LColor(rgba[0] * 0.55, rgba[1] * 0.55, rgba[2] * 0.55, 1.0))
    material.set_specular(LColor(0.10, 0.11, 0.13, 1.0))
    material.set_shininess(shininess)
    return material


def emissive_material(
    rgba: tuple[float, float, float, float],
    name: str = "emissive",
    *,
    strength: float = 0.9,
) -> Material:
    material = flat_material(rgba, name, shininess=32.0)
    material.set_emission(LColor(rgba[0] * strength, rgba[1] * strength, rgba[2] * strength, 1.0))
    return material


_GRID: Texture | None = None


def grid_texture(size: int = 128, line: float = 0.86) -> Texture:
    """Снежная поверхность: лёгкая голубая рябь, сетка и редкие искры."""
    global _GRID
    if _GRID is not None:
        return _GRID

    image = PNMImage(size, size)
    rng = random.Random(17)
    for y in range(size):
        for x in range(size):
            # Крупная мягкая рябь, чтобы снег не выглядел залитым белым.
            wave = (
                math.sin(x * 0.19 + y * 0.07)
                + math.sin(y * 0.23 - x * 0.11)
                + math.sin((x + y) * 0.08)
            ) / 3.0
            base = 0.955 + wave * 0.018
            image.set_xel(
                x,
                y,
                srgb_to_linear(base * 0.96),
                srgb_to_linear(base * 0.985),
                srgb_to_linear(base),
            )

    # Голубоватые линии сетки: читаются как утоптанный снег, а не как debug-сетка.
    grey = (srgb_to_linear(line), srgb_to_linear(line + 0.06), srgb_to_linear(0.98))
    for offset in (0, 1, size - 2, size - 1):
        for i in range(size):
            image.set_xel(offset, i, *grey)
            image.set_xel(i, offset, *grey)

    # Искры: маленькие холодные точки, ловящие свет.
    for _ in range(max(24, size // 2)):
        x = rng.randrange(size)
        y = rng.randrange(size)
        if x in (0, 1, size - 2, size - 1) or y in (0, 1, size - 2, size - 1):
            continue
        image.set_xel(x, y, 1.0, 1.0, 1.0)

    texture = Texture("grid")
    texture.load(image)
    texture.set_wrap_u(Texture.WM_repeat)
    texture.set_wrap_v(Texture.WM_repeat)
    texture.set_minfilter(Texture.FT_linear_mipmap_linear)
    texture.set_magfilter(Texture.FT_linear)
    _GRID = texture
    return texture
