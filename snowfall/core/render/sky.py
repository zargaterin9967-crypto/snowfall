"""Ночное небо: градиент, звёзды, луна и лёгкая аврора.

Градиент, аврора и луна рисуются в процедурной текстуре на UV-сфере;
волны авроры периодичны по U, поэтому шва на стыке текстуры нет. Звёзды —
отдельные мягкие квады поверх сферы: квадратные точки на растянутой
экваториальной текстуре выглядели как битые пиксели. Сфера следует за
камерой только по позиции, не по повороту, поэтому звёзды остаются в мире,
а не «приклеены» к экрану.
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
    TransparencyAttrib,
)

from snowfall.core.render.materials import srgb_to_linear
from snowfall.core.render.sprites import soft_dot_texture

__all__ = ["follow_sky", "make_sky"]

_TEXTURE_SIZE = (1024, 512)

# Процедурная текстура зависит только от (ширина, высота, seed): генерируем
# её один раз на процесс и переиспользуем во всех состояниях, иначе каждый
# переход меню ↔ игра платил бы за полный повторный рендер.
_TEXTURE_CACHE: dict[tuple[int, int, int], Texture] = {}


def _mix(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - edge0) / max(edge1 - edge0, 1e-6)))
    return t * t * (3.0 - 2.0 * t)


def _sky_texture(
    width: int = _TEXTURE_SIZE[0],
    height: int = _TEXTURE_SIZE[1],
    seed: int = 7,
) -> Texture:
    """Градиент + аврора + луна. Значения хранятся в линейном пространстве.

    Волны авроры и градиент зависят только от одного измерения, поэтому
    считаются на столбец/строку, а не на каждый пиксель; готовый Texture
    кладётся в кэш — переходы между экранами генерацию не повторяют.
    """
    key = (width, height, seed)
    cached = _TEXTURE_CACHE.get(key)
    if cached is not None:
        return cached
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

    # Столбцы: центр волны и вес полосы не зависят от строки — один раз
    # на пиксель столбца вместо каждого пикселя.
    # u = x / width (а не /(width-1)): последний столбец — это уже
    # следующий период текстуры. Все волны кратны tau, иначе на стыке
    # u=0/u=1 остаётся жёсткий вертикальный шов.
    inv_width = 1.0 / max(width, 1)
    centers: list[list[float]] = []
    weights: list[list[float]] = []
    inv_thickness2: list[float] = []
    for base, amplitude, thickness, shift in aurora:
        column_centers: list[float] = []
        column_weights: list[float] = []
        for x in range(width):
            u = x * inv_width
            wave = math.sin(
                math.tau * u * 2.0 + shift + math.sin(math.tau * u) * 1.4
            )
            column_centers.append(base + 0.08 * wave)
            column_weights.append(
                amplitude * (0.55 + 0.45 * math.sin(math.tau * u * 3.0 + shift))
            )
        centers.append(column_centers)
        weights.append(column_weights)
        inv_thickness2.append(1.0 / (thickness * thickness))
    c0, c1, c2 = centers
    w0, w1, w2 = weights
    h0, h1, h2 = inv_thickness2

    inv_height = 1.0 / max(height - 1, 1)
    for y in range(height):
        t = y * inv_height  # 0 — зенит, 1 — горизонт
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

        # Мягкая аврора: зелёно-бирюзовые ленты, не перебивающие звёзды.
        # Тёплое свечение у линии горизонта — одна величина на строку.
        # Хвосты полос за 5 сигм (< 1e-11) пропускаем: на 8 бит их не видно.
        horizon = math.exp(-((t - 0.985) ** 2) / 0.0015)
        base_red = srgb_to_linear(red) + horizon * 0.10
        base_green = srgb_to_linear(green) + horizon * 0.045
        base_blue = srgb_to_linear(blue) + horizon * 0.018

        for x in range(width):
            d0 = t - c0[x]
            p0 = d0 * d0 * h0
            total = 0.0 if p0 > 25.0 else math.exp(-p0) * w0[x]
            d1 = t - c1[x]
            p1 = d1 * d1 * h1
            total += 0.0 if p1 > 25.0 else math.exp(-p1) * w1[x]
            d2 = t - c2[x]
            p2 = d2 * d2 * h2
            total += 0.0 if p2 > 25.0 else math.exp(-p2) * w2[x]
            image.set_xel(
                x,
                y,
                base_red + total * 0.08,
                base_green + total * 0.90,
                base_blue + total * 0.62,
            )

    # Луна: тёплый диск с мягким ореолом.
    moon_x = int(width * 0.72)
    moon_y = int(height * 0.20)
    moon_radius = max(7, int(width * 0.040))
    glow_radius = moon_radius * 10
    glow2 = float(glow_radius * glow_radius)
    for y in range(max(0, moon_y - glow_radius), min(height, moon_y + glow_radius)):
        dy2 = (y - moon_y) ** 2
        for x in range(max(0, moon_x - glow_radius), min(width, moon_x + glow_radius)):
            dx = x - moon_x
            dist2 = dx * dx + dy2
            if dist2 > glow2:
                continue
            dist = math.sqrt(dist2)
            glow = (1.0 - dist / glow_radius) ** 3 * 0.46
            if dist <= moon_radius:
                value = 1.45
                image.set_xel(x, y, value, value * 0.86, value * 0.64)
            else:
                r, g, b = image.get_xel(x, y)
                image.set_xel(x, y, r + glow, g + glow * 0.82, b + glow * 0.52)

    texture = Texture("sky")
    texture.load(image)
    texture.set_wrap_u(Texture.WM_repeat)
    texture.set_wrap_v(Texture.WM_clamp)
    texture.set_minfilter(Texture.FT_linear)
    texture.set_magfilter(Texture.FT_linear)
    _TEXTURE_CACHE[key] = texture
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


def _star_field(count: int = 190, radius: float = 0.94, seed: int = 19) -> NodePath:
    """Круглые звёзды-квады с мягким краем, а не квадратные точки."""
    rng = random.Random(seed)
    vdata = GeomVertexData("stars", GeomVertexFormat.get_v3c4t2(), Geom.UH_static)
    vdata.set_num_rows(count * 4)
    vertex = GeomVertexWriter(vdata, "vertex")
    color_writer = GeomVertexWriter(vdata, "color")
    texcoord = GeomVertexWriter(vdata, "texcoord")

    triangles = GeomTriangles(Geom.UH_static)
    for index in range(count):
        z = rng.uniform(0.045, 1.0)
        theta = rng.uniform(0.0, math.tau)
        ring = math.sqrt(max(0.0, 1.0 - z * z))
        normal = (math.cos(theta) * ring, math.sin(theta) * ring, z)
        # Касательные к сфере: маленький квад, всегда повёрнутый к центру.
        right = (normal[1], -normal[0], 0.0)
        right_len = math.hypot(right[0], right[1])
        if right_len < 1e-5:
            right = (1.0, 0.0, 0.0)
        else:
            right = (right[0] / right_len, right[1] / right_len, 0.0)
        up = (
            normal[1] * right[2] - normal[2] * right[1],
            normal[2] * right[0] - normal[0] * right[2],
            normal[0] * right[1] - normal[1] * right[0],
        )

        brightness = rng.uniform(0.34, 0.98)
        # Яркие звёзды чуть крупнее, но все остаются маленькими.
        half = radius * (0.0035 + 0.0045 * brightness * brightness)
        corners = (
            (-1.0, -1.0),
            (1.0, -1.0),
            (1.0, 1.0),
            (-1.0, 1.0),
        )
        base = index * 4
        for sx, sy in corners:
            px = normal[0] * radius + (right[0] * sx + up[0] * sy) * half
            py = normal[1] * radius + (right[1] * sx + up[1] * sy) * half
            pz = normal[2] * radius + (right[2] * sx + up[2] * sy) * half
            vertex.add_data3(px, py, pz)
            color_writer.add_data4(
                brightness * 0.88,
                brightness * 0.94,
                brightness,
                1.0,
            )
            texcoord.add_data2((sx + 1.0) * 0.5, (sy + 1.0) * 0.5)
        triangles.add_vertices(base, base + 1, base + 2)
        triangles.add_vertices(base, base + 2, base + 3)

    geom = Geom(vdata)
    geom.add_primitive(triangles)
    geom_node = GeomNode("sky-stars")
    geom_node.add_geom(geom)
    node = NodePath(geom_node)
    stage = TextureStage("star-dot")
    stage.set_sort(2)
    node.set_texture(stage, soft_dot_texture())
    node.set_transparency(TransparencyAttrib.MAlpha)
    node.set_light_off(1)
    node.set_material_off(1)
    node.set_fog_off(1)
    node.set_depth_test(False)
    node.set_depth_write(False)
    node.set_two_sided(True)
    node.set_bin("background", 1)
    return node


def follow_sky(sky: NodePath, camera: NodePath) -> None:
    """Держать купол неба в точке камеры, не наследуя её поворот."""
    if sky.is_empty() or camera.is_empty():
        return
    parent = sky.get_parent()
    if parent.is_empty():
        return
    sky.set_pos(camera.get_pos(parent))


def make_sky(loader: Any, camera: NodePath, *, scale: float = 60.0) -> NodePath:
    """Большая UV-сфера вокруг камеры; она всегда остаётся фоном.

    ``loader`` оставлен в сигнатуре для совместимости с остальным рендером,
    но геометрия строится процедурно: у дефолтной сферы Panda3D нет UV.
    """
    del loader
    root = NodePath("sky")
    sphere = _sky_sphere()
    sphere.reparent_to(root)
    stars = _star_field()
    stars.reparent_to(root)
    root.set_scale(scale)
    root.set_two_sided(True)

    # Текстура неба только на сфере: у звёзд свой спрайт-«точка», и
    # родительская текстура не должна перебивать его.
    stage = TextureStage("sky")
    stage.set_sort(1)
    sphere.set_texture(stage, _sky_texture())

    root.set_light_off(1)
    root.set_material_off(1)
    root.set_fog_off(1)
    root.set_depth_test(False)
    root.set_depth_write(False)
    root.set_bin("background", 0)
    parent = camera.get_parent()
    if parent.is_empty():
        parent = camera
    root.reparent_to(parent)
    follow_sky(root, camera)
    return root
