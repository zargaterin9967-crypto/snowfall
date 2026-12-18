"""Билборды со спином и общие мягкие спрайты.

Модель центрируется по своим габаритам и оборачивается в два узла:

- ``root`` всегда развёрнут к камере (billboard);
- ``spin`` вращается вокруг оси, направленной в камеру, — иконка крутится
  в плоскости экрана, а не «съедается» билбордом.

Оба узла имеют начало в геометрическом центре модели, поэтому вращение и
пульсация не смещают иконку в сторону.

``soft_dot_texture`` — один маленький круглый спрайт для снега и звёзд:
квадратные точки Panda3D на ночном небе выглядят как артефакты, а
текстурированные point-спрайты и квады дают мягкие круглые снежинки.
"""

from __future__ import annotations

import math

from panda3d.core import NodePath, PNMImage, Texture

__all__ = ["wrap_billboard_spin", "soft_dot_texture"]

_SOFT_DOT: Texture | None = None


def wrap_billboard_spin(
    model: NodePath,
    cam: NodePath,
    name: str = "sprite",
) -> tuple[NodePath, NodePath]:
    """Центрировать модель и вернуть (billboard-root, spin-node)."""
    low, high = model.get_tight_bounds()
    center = (low + high) * 0.5
    root = NodePath(name)
    root.set_billboard_axis(cam, 0.0)
    spin = NodePath(f"{name}-spin")
    spin.reparent_to(root)
    model.set_pos(model.get_pos() - center)
    model.reparent_to(spin)
    return root, spin


def soft_dot_texture(size: int = 64, name: str = "soft-dot") -> Texture:
    """Белый круг с плавным краем и прозрачным фоном (кэш на процесс)."""
    global _SOFT_DOT
    if _SOFT_DOT is not None:
        return _SOFT_DOT

    image = PNMImage(size, size, 4)
    center = (size - 1) * 0.5
    for y in range(size):
        dy = (y - center) / center
        for x in range(size):
            dx = (x - center) / center
            distance = min(1.0, math.hypot(dx, dy))
            # Мягкая сердцевина и гладкий ноль на самой кромке: без
            # квадратного ореола и без резкого обрыва альфы.
            alpha = max(0.0, 1.0 - distance * distance) ** 1.7
            image.set_xel_a(x, y, 1.0, 1.0, 1.0, alpha)

    texture = Texture(name)
    texture.load(image)
    texture.set_format(Texture.F_rgba)
    texture.set_wrap_u(Texture.WM_clamp)
    texture.set_wrap_v(Texture.WM_clamp)
    texture.set_minfilter(Texture.FT_linear)
    texture.set_magfilter(Texture.FT_linear)
    _SOFT_DOT = texture
    return texture
