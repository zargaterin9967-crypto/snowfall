"""Серые боксы и простые визуалы: серый бокс уровня, персонаж, снежинка."""

from __future__ import annotations

from typing import Any

from panda3d.core import (
    CardMaker,
    LColor,
    Material,
    NodePath,
    PNMImage,
    Texture,
    TextureStage,
    TransparencyAttrib,
)

from snowfall.core.math.vec3 import Vec3
from snowfall.core.render.materials import (
    color,
    emissive_material,
    flat_material,
    grid_texture,
    srgb_to_linear,
)

__all__ = [
    "make_box",
    "make_sphere",
    "make_player_visual",
    "make_hero_accessories",
    "make_hero_hat",
    "make_hero_scarf",
    "make_snowflake",
    "make_blob_shadow",
    "make_glow",
]

_BOX_MODEL = "models/box"
_SPHERE_MODEL = "models/misc/sphere"


def make_box(
    loader: Any,
    size: Vec3,
    color_name: str,
    name: str = "box",
    *,
    grid: bool = False,
) -> NodePath:
    """Бокс с центром в локальном нуле. Модель models/box занимает 0..1."""
    model = loader.load_model(_BOX_MODEL)
    model.set_scale(size.x, size.y, size.z)
    model.set_pos(-size.x * 0.5, -size.y * 0.5, -size.z * 0.5)
    root = NodePath(name)
    model.reparent_to(root)
    # У стандартных моделей Panda3D есть своя текстура — для плоского стиля она лишняя.
    root.set_texture_off(1)
    if grid:
        # Отдельная стадия: иначе встроенная текстура модели перебивает нашу.
        stage = TextureStage("grid")
        stage.set_sort(1)
        root.set_texture(stage, grid_texture())
        root.set_tex_scale(stage, max(size.x, 0.5) / 2.0, max(size.y, 0.5) / 2.0)
    root.set_material(flat_material(color(color_name), f"{name}-mat"))
    return root


def make_sphere(
    loader: Any,
    radius: float,
    color_name: str,
    name: str = "sphere",
    *,
    emissive: bool = False,
) -> NodePath:
    model = loader.load_model(_SPHERE_MODEL)
    model.set_scale(radius)
    root = NodePath(name)
    model.reparent_to(root)
    root.set_texture_off(1)
    if emissive:
        root.set_material(emissive_material(color(color_name), f"{name}-mat"))
    else:
        root.set_material(flat_material(color(color_name), f"{name}-mat"))
    return root


def make_player_visual(loader: Any) -> NodePath:
    """Снеговик Тик. Локальный ноль — центр капсулы, +Y — вперёд."""
    root = NodePath("player-visual")
    body = make_sphere(loader, 0.52, "snow", "tick-body")
    body.set_pos(0, 0, -0.38)
    body.reparent_to(root)
    head = make_sphere(loader, 0.34, "snow", "tick-head")
    head.set_pos(0, 0, 0.46)
    head.reparent_to(root)
    nose = make_box(loader, Vec3(0.09, 0.24, 0.09), "gold", "tick-nose")
    nose.set_pos(0, 0.29, 0.48)
    nose.reparent_to(root)
    hat = make_box(loader, Vec3(0.44, 0.44, 0.12), "candy", "tick-hat")
    hat.set_pos(0, 0, 0.79)
    hat.reparent_to(root)
    pom = make_sphere(loader, 0.1, "candy", "tick-pom")
    pom.set_pos(0, 0, 0.88)
    pom.reparent_to(root)
    scarf = make_box(loader, Vec3(0.62, 0.62, 0.11), "pine", "tick-scarf")
    scarf.set_pos(0, 0, 0.24)
    scarf.reparent_to(root)
    return root


def make_snowflake(loader: Any, radius: float = 0.2) -> NodePath:
    root = NodePath("snowflake")
    core = make_sphere(loader, radius, "frost", "flake-core", emissive=True)
    core.reparent_to(root)
    # Три тонких «луча» в горизонтальной плоскости — шесть концов звезды.
    for index in range(3):
        arm = make_box(loader, Vec3(1.25, 0.09, 0.05), "frost", f"flake-arm-{index}")
        arm.set_material(emissive_material(color("frost"), "flake-arm-mat"))
        arm.reparent_to(root)
        arm.set_h(60.0 * index)
    return root


def make_hero_scarf(loader: Any, height: float) -> NodePath:
    """Шарф под модель ростом height (ступни на z=0)."""
    root = NodePath("hero-scarf")

    # Кольцо вокруг шеи + свисающий конец спереди (модель смотрит в -Y).
    scarf = make_box(loader, Vec3(0.66, 0.66, 0.16), "santa", "scarf")
    scarf.set_pos(0.0, 0.0, height - 0.54)
    scarf.reparent_to(root)

    tail = make_box(loader, Vec3(0.18, 0.10, 0.42), "santa", "scarf-tail")
    tail.set_pos(0.16, -0.30, height - 0.78)
    tail.set_h(8.0)
    tail.reparent_to(root)

    fringe = make_box(loader, Vec3(0.19, 0.11, 0.06), "snow", "scarf-fringe")
    fringe.set_pos(0.16, -0.30, height - 1.00)
    fringe.reparent_to(root)
    return root


def make_hero_hat(loader: Any, height: float) -> NodePath:
    """Новогодняя шапка под модель ростом height (ступни на z=0)."""
    root = NodePath("hero-hat")

    # Белая опушка, красная тулья, белый помпон.
    brim = make_box(loader, Vec3(0.62, 0.62, 0.10), "snow", "hat-brim")
    brim.set_pos(0.0, 0.0, height - 0.02)
    brim.reparent_to(root)

    crown = make_box(loader, Vec3(0.50, 0.50, 0.22), "santa", "hat-crown")
    crown.set_pos(0.0, 0.0, height + 0.13)
    crown.reparent_to(root)

    top = make_box(loader, Vec3(0.34, 0.34, 0.16), "santa", "hat-top")
    top.set_pos(0.04, 0.0, height + 0.29)
    top.reparent_to(root)

    pom = make_sphere(loader, 0.085, "snow", "hat-pom")
    pom.set_pos(0.06, 0.0, height + 0.40)
    pom.reparent_to(root)
    return root


def make_hero_accessories(loader: Any, height: float) -> NodePath:
    """Новогодние шапка и шарф одним узлом (для инструментов и старого кода)."""
    root = NodePath("hero-accessories")
    make_hero_scarf(loader, height).reparent_to(root)
    make_hero_hat(loader, height).reparent_to(root)
    return root


def make_blob_shadow(loader: Any, radius: float = 0.55) -> NodePath:
    """Мягкое пятно под ногами: дёшево заменяет честные тени."""
    model = loader.load_model(_SPHERE_MODEL)
    root = NodePath("blob-shadow")
    model.reparent_to(root)
    model.set_scale(radius, radius * 0.85, 0.02)

    material = Material("shadow")
    shade = srgb_to_linear(0.02)
    material.set_base_color(LColor(shade, shade * 1.2, shade * 1.8, 0.42))
    material.set_diffuse(LColor(0.0, 0.0, 0.0, 1.0))
    material.set_ambient(LColor(0.0, 0.0, 0.0, 1.0))
    material.set_emission(LColor(0.0, 0.0, 0.0, 1.0))

    root.set_texture_off(1)
    root.set_material(material)
    root.set_transparency(TransparencyAttrib.MAlpha)
    root.set_light_off(1)
    root.set_depth_write(False)
    root.set_bin("transparent", 40)
    return root


_GLOW: Texture | None = None


def _glow_texture(size: int = 96) -> Texture:
    global _GLOW
    if _GLOW is not None:
        return _GLOW
    image = PNMImage(size, size, 4)
    center = (size - 1) * 0.5
    for y in range(size):
        for x in range(size):
            dx = (x - center) / center
            dy = (y - center) / center
            dist = min(1.0, (dx * dx + dy * dy) ** 0.5)
            alpha = (1.0 - dist) ** 2.2 * 0.82
            image.set_xel_a(x, y, 1.0, 1.0, 1.0, alpha)
    texture = Texture("glow")
    texture.load(image)
    texture.set_format(Texture.F_rgba)
    texture.set_wrap_u(Texture.WM_clamp)
    texture.set_wrap_v(Texture.WM_clamp)
    texture.set_minfilter(Texture.FT_linear)
    texture.set_magfilter(Texture.FT_linear)
    _GLOW = texture
    return texture


def make_glow(
    camera: NodePath,
    size: float = 1.0,
    tint: tuple[float, float, float] = (1.0, 0.72, 0.36),
    name: str = "glow",
) -> NodePath:
    """Мягкий ореол-билборд для фонарей, снежинок и будущих огней."""
    cm = CardMaker(name)
    cm.set_frame(-1.0, 1.0, -1.0, 1.0)
    root = NodePath(cm.generate())
    root.set_texture(_glow_texture())
    root.set_transparency(TransparencyAttrib.MAlpha)
    root.set_light_off(1)
    root.set_material_off(1)
    root.set_depth_write(False)
    root.set_two_sided(True)
    root.set_billboard_point_eye(camera, 0.0, False)
    root.set_scale(size)
    root.set_color_scale(LColor(tint[0], tint[1], tint[2], 1.0))
    root.set_bin("transparent", 46)
    return root
