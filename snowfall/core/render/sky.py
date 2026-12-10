"""Ночное небо: градиент со звёздами на сфере вокруг камеры.

Дёшево (одна сфера, одна текстура) и сразу задаёт новогоднее настроение.
"""

from __future__ import annotations

import random
from typing import Any

from panda3d.core import NodePath, PNMImage, Texture, TextureStage

from snowfall.core.render.materials import srgb_to_linear

__all__ = ["make_sky"]


def _sky_texture(size: int = 512, stars: int = 260, seed: int = 7) -> Texture:
    image = PNMImage(size, size)

    for y in range(size):
        t = y / max(size - 1, 1)
        # Верх — почти чёрный, к горизонту — синий.
        red = srgb_to_linear(0.018 + 0.085 * t)
        green = srgb_to_linear(0.030 + 0.115 * t)
        blue = srgb_to_linear(0.070 + 0.190 * t)
        for x in range(size):
            image.set_xel(x, y, red, green, blue)

    rng = random.Random(seed)
    for _ in range(stars):
        x = rng.randrange(size)
        y = rng.randrange(0, int(size * 0.55))
        brightness = srgb_to_linear(rng.uniform(0.45, 1.0))
        image.set_xel(x, y, brightness, brightness, brightness * 0.95)

    texture = Texture("sky")
    texture.load(image)
    texture.set_wrap_u(Texture.WM_repeat)
    texture.set_minfilter(Texture.FT_linear)
    texture.set_magfilter(Texture.FT_linear)
    return texture


def make_sky(loader: Any, camera: NodePath, *, scale: float = 60.0) -> NodePath:
    """Сфера вокруг камеры. Возвращает узел, который надо удалить при выходе."""
    root = NodePath("sky")
    model = loader.load_model("models/misc/sphere")
    model.reparent_to(root)
    root.set_scale(scale)
    root.set_two_sided(True)

    # Своя текстура модели (models/misc/sphere) не нужна.
    root.set_texture_off(1)
    stage = TextureStage("sky")
    stage.set_sort(1)
    root.set_texture(stage, _sky_texture())

    root.set_light_off(1)
    root.set_material_off(1)
    root.set_fog_off(1)
    root.set_depth_test(False)
    root.set_depth_write(False)
    root.set_bin("background", 0)
    root.reparent_to(camera)
    return root
