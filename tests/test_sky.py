"""Тесты неба: бесшовная текстура и кеширование.

Раньше волны авроры не были кратны периоду текстуры, и на стыке U=0/U=1
через всё небо проходил резкий вертикальный шов.
"""

from __future__ import annotations

from panda3d.core import PNMImage

from snowfall.core.render import sky


def test_sky_texture_has_no_vertical_seam() -> None:
    width, height = 96, 48
    texture = sky._sky_texture(width, height, seed=7)
    image = PNMImage()
    texture.store(image)
    assert (image.get_x_size(), image.get_y_size()) == (width, height)

    def column_diff(x0: int, x1: int) -> float:
        total = 0.0
        for y in range(height):
            r0, g0, b0 = image.get_xel(x0, y)
            r1, g1, b1 = image.get_xel(x1, y)
            total += abs(r0 - r1) + abs(g0 - g1) + abs(b0 - b1)
        return total / (height * 3)

    seam = column_diff(width - 1, 0)
    # Соседние столбцы внутри текстуры меняются плавно; шов не должен
    # быть заметно резче самого резкого обычного перехода.
    regular = max(column_diff(x, x + 1) for x in range(width - 1))
    assert seam <= regular * 1.25 + 1e-4


def test_sky_texture_is_cached() -> None:
    first = sky._sky_texture(64, 32, seed=11)
    second = sky._sky_texture(64, 32, seed=11)
    assert first is second
