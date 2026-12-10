"""Плоские материалы и палитра. Стиль — low-poly без текстур."""

from __future__ import annotations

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
    "snow": (0.84, 0.90, 0.97, 1.0),
    "ice": (0.55, 0.76, 0.93, 1.0),
    "wood": (0.52, 0.36, 0.24, 1.0),
    "candy": (0.84, 0.24, 0.26, 1.0),
    "santa": (0.70, 0.14, 0.16, 1.0),
    "gold": (0.98, 0.78, 0.32, 1.0),
    "frost": (0.82, 0.94, 1.0, 1.0),
    "pine": (0.18, 0.38, 0.31, 1.0),
    "coal": (0.17, 0.20, 0.26, 1.0),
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


def grid_texture(size: int = 64, line: float = 0.955) -> Texture:
    """Процедурная сетка: помогает читать масштаб и движение в сером боксе."""
    global _GRID
    if _GRID is not None:
        return _GRID

    image = PNMImage(size, size)
    image.fill(1.0)
    grey = srgb_to_linear(line)
    for offset in (0, 1, size - 2, size - 1):
        for i in range(size):
            image.set_xel(offset, i, grey, grey, grey)
            image.set_xel(i, offset, grey, grey, grey)

    texture = Texture("grid")
    texture.load(image)
    texture.set_wrap_u(Texture.WM_repeat)
    texture.set_wrap_v(Texture.WM_repeat)
    texture.set_minfilter(Texture.FT_linear_mipmap_linear)
    texture.set_magfilter(Texture.FT_linear)
    _GRID = texture
    return texture
