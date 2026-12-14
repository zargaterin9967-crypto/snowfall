"""Ночное небо: градиент, звёзды, луна и лёгкая аврора.

Текстура рисуется процедурно и натягивается на UV-сферу вокруг камеры.
Сфера не освещается и не пишется в depth-буфер, поэтому она всегда остаётся
фоном сцены.
"""

from __future__ import annotations

import math
import random
from typing import Any

from panda3d.core import (
    Geom,
    GeomNode,
    GeomTriangles,
    GeomVertexData,
    GeomVertexFormat,
    GeomVertexWriter,
    NodePath,
    PNMImage,
    Texture,
    TextureStage,
)

from snowfall.core.render.materials import srgb_to_linear

__all__ = ["make_sky"]

_TEXTURE_SIZE = (1024, 512)


def _mix(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - edge0) / max(edge1 - edge0, 1e-6)))
    return t * t * (3.0 - 2.0 * t)


def _sky_texture(
    width: int = _TEXTURE_SIZE[0],
    height: int = _TEXTURE_SIZE[1],
    stars: int = 340,
    seed: int = 7,
) -> Texture:
    """Градиент + звёзды + луна. Значения хранятся в линейном пространстве."""
    image = PNMImage(width, height)
    rng = random.Random(seed)

    # Полоса авроры: несколько мягких волн в верхней половине неба.
    aurora: list[tuple[float, float, float, float]] = []
    for index in range(3):
        aurora.append(
            (
                0.44 + index * 0.035,  # базовая высота полосы
                rng.uniform(0.16, 0.30),  # амплитуда
                rng.uniform(0.030, 0.060),  # толщина
                rng.uniform(0.0, math.tau),  # сдвиг
            )
        )

    for y in range(height):
        t = y / max(height - 1, 1)  # 0 — зенит, 1 — горизонт
        # Глубокий индиго сверху, синий в середине, тёплый бирюзово-розовый
        # у горизонта. Это даёт цветовой контраст с белым снегом.
        if t < 0.62:
            k = _smoothstep(0.0, 0.62, t)
            red = _mix(0.060, 0.120, k)
            green = _mix(0.130, 0.300, k)
            blue = _mix(0.300, 0.620, k)
        else:
            k = _smoothstep(0.62, 1.0, t)
            red = _mix(0.120, 0.400, k)
            green = _mix(0.300, 0.380, k)
            blue = _mix(0.620, 0.560, k)

        for x in range(width):
            u = x / max(width - 1, 1)
            red_l = srgb_to_linear(red)
            green_l = srgb_to_linear(green)
            blue_l = srgb_to_linear(blue)

            # Мягкая аврора: зелёно-бирюзовые ленты, не перебивающие звёзды.
            for base, amplitude, thickness, shift in aurora:
                wave = math.sin(u * 8.0 + shift + math.sin(u * 3.0) * 1.4)
                band = math.exp(-((t - (base + 0.08 * wave)) ** 2) / (thickness * thickness))
                aurora_strength = band * amplitude * (0.55 + 0.45 * math.sin(u * 21.0 + shift))
                red_l += aurora_strength * 0.08
                green_l += aurora_strength * 0.90
                blue_l += aurora_strength * 0.62

            # Тёплое свечение у линии горизонта, как далёкие огни.
            horizon = math.exp(-((t - 0.985) ** 2) / 0.0015)
            red_l += horizon * 0.10
            green_l += horizon * 0.045
            blue_l += horizon * 0.018

            image.set_xel(x, y, red_l, green_l, blue_l)

    # Луна: тёплый диск с мягким ореолом.
    moon_x = int(width * 0.72)
    moon_y = int(height * 0.20)
    moon_radius = max(7, int(width * 0.040))
    glow_radius = moon_radius * 10
    for y in range(max(0, moon_y - glow_radius), min(height, moon_y + glow_radius)):
        for x in range(max(0, moon_x - glow_radius), min(width, moon_x + glow_radius)):
            dx = x - moon_x
            dy = y - moon_y
            dist = math.hypot(dx, dy)
            if dist > glow_radius:
                continue
            glow = (1.0 - dist / glow_radius) ** 3 * 0.46
            disk = 1.0 if dist <= moon_radius else 0.0
            if disk:
                value = 1.45
                image.set_xel(x, y, value, value * 0.86, value * 0.64)
            else:
                r, g, b = image.get_xel(x, y)
                image.set_xel(x, y, r + glow, g + glow * 0.82, b + glow * 0.52)

    # Звёзды: разные по яркости, часть с крестиком.
    for _ in range(stars):
        x = rng.randrange(width)
        y = rng.randrange(0, int(height * 0.62))
        brightness = srgb_to_linear(rng.uniform(0.55, 1.0))
        if rng.random() < 0.16:
            # Крестик у самых ярких звёзд.
            for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                xx = (x + ox) % width
                yy = max(0, min(height - 1, y + oy))
                image.set_xel(xx, yy, brightness * 0.65, brightness * 0.72, brightness)
        image.set_xel(x, y, brightness, brightness, brightness * 0.96)

    texture = Texture("sky")
    texture.load(image)
    texture.set_wrap_u(Texture.WM_repeat)
    texture.set_wrap_v(Texture.WM_clamp)
    texture.set_minfilter(Texture.FT_linear)
    texture.set_magfilter(Texture.FT_linear)
    return texture


def _sky_sphere(radius: float = 1.0, segments: int = 64, rings: int = 32) -> NodePath:
    """UV-сфера: у models/misc/sphere нет texcoord, поэтому строим свою."""
    rows = (rings + 1) * (segments + 1)
    vdata = GeomVertexData("sky", GeomVertexFormat.get_v3n3t2(), Geom.UH_static)
    vdata.set_num_rows(rows)
    vertex = GeomVertexWriter(vdata, "vertex")
    normal = GeomVertexWriter(vdata, "normal")
    texcoord = GeomVertexWriter(vdata, "texcoord")

    for ring in range(rings + 1):
        phi = -math.pi * 0.5 + math.pi * ring / rings
        cz = math.sin(phi)
        cr = math.cos(phi)
        for seg in range(segments + 1):
            theta = math.tau * seg / segments
            x = cr * math.cos(theta)
            y = cr * math.sin(theta)
            vertex.add_data3(x * radius, y * radius, cz * radius)
            normal.add_data3(x, y, cz)
            texcoord.add_data2(seg / segments, ring / rings)

    triangles = GeomTriangles(Geom.UH_static)
    stride = segments + 1
    for ring in range(rings):
        for seg in range(segments):
            a = ring * stride + seg
            b = a + 1
            c = a + stride
            d = c + 1
            triangles.add_vertices(a, c, b)
            triangles.add_vertices(b, c, d)

    geom = Geom(vdata)
    geom.add_primitive(triangles)
    geom_node = GeomNode("sky-sphere")
    geom_node.add_geom(geom)
    return NodePath(geom_node)


def make_sky(loader: Any, camera: NodePath, *, scale: float = 60.0) -> NodePath:
    """Большая UV-сфера вокруг камеры; она всегда остаётся фоном.

    ``loader`` оставлен в сигнатуре для совместимости с остальным рендером,
    но геометрия строится процедурно: у дефолтной сферы Panda3D нет UV.
    """
    del loader
    root = NodePath("sky")
    sphere = _sky_sphere()
    sphere.reparent_to(root)
    root.set_scale(scale)
    root.set_two_sided(True)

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
