"""Визуальная тема интерфейса: стеклянные панели, снежинка и оверлеи.

Все 2D-ассеты, кроме кнопок Kenney, генерируются процедурно. Поэтому меню
не зависит от внешних картинок и одинаково выглядит на любой машине.
"""

from __future__ import annotations

import math
import random
from functools import lru_cache
from pathlib import Path
from typing import Any

from direct.gui.OnscreenImage import OnscreenImage
from direct.gui.OnscreenText import OnscreenText
from panda3d.core import (
    Filename,
    LColor,
    NodePath,
    PNMImage,
    TextNode,
    Texture,
    TransparencyAttrib,
)

from snowfall.core.render.materials import srgb_to_linear

__all__ = [
    "UI_BACK",
    "UI_BIN",
    "UI_OVERLAY",
    "INK",
    "FROST",
    "ICE",
    "WARM",
    "GOLD",
    "muted",
    "load_texture",
    "solid_texture",
    "panel_texture",
    "hud_panel_texture",
    "hud_pill_texture",
    "dialogue_backdrop_texture",
    "keycap_texture",
    "button_texture",
    "button_textures",
    "snowflake_texture",
    "clock_icon_texture",
    "vignette_texture",
    "bottom_fade_texture",
    "make_image",
    "make_text",
    "fullscreen_scale",
    "FadeOverlay",
]

# Панель и оверлеи живут в fixed-бине; значения задают порядок отрисовки.
UI_BACK = 2
UI_BIN = 10
UI_OVERLAY = 100

# Палитра в sRGB. Для 2D-текстур переводим в линейное пространство, как и
# материалы сцены: окно настроено на sRGB-фреймбуфер.
INK = (0.015, 0.030, 0.065)
FROST = (0.80, 0.92, 1.00)
ICE = (0.38, 0.76, 1.00)
WARM = (1.00, 0.65, 0.30)
GOLD = (1.00, 0.82, 0.36)


def muted(value: float = 0.55) -> tuple[float, float, float]:
    """Холодный серо-голубой для второстепенного текста."""
    return (FROST[0] * value, FROST[1] * value, FROST[2] * value)


def _linear(rgb: tuple[float, float, float]) -> tuple[float, float, float]:
    return (srgb_to_linear(rgb[0]), srgb_to_linear(rgb[1]), srgb_to_linear(rgb[2]))


def load_texture(loader: Any, path: Path | str, name: str | None = None) -> Texture:
    texture = loader.load_texture(Filename.from_os_specific(str(path)))
    if texture is None:
        raise OSError(f"не загрузилась текстура: {path}")
    if name:
        texture.set_name(name)
    texture.set_wrap_u(Texture.WM_clamp)
    texture.set_wrap_v(Texture.WM_clamp)
    texture.set_minfilter(Texture.FT_linear)
    texture.set_magfilter(Texture.FT_linear)
    return texture


def _finish(image: PNMImage, name: str) -> Texture:
    texture = Texture(name)
    texture.load(image)
    texture.set_format(Texture.F_rgba)
    texture.set_wrap_u(Texture.WM_clamp)
    texture.set_wrap_v(Texture.WM_clamp)
    texture.set_minfilter(Texture.FT_linear)
    texture.set_magfilter(Texture.FT_linear)
    return texture


@lru_cache(maxsize=16)
def solid_texture(name: str = "solid") -> Texture:
    image = PNMImage(1, 1, 4)
    image.set_xel_a(0, 0, 1.0, 1.0, 1.0, 1.0)
    return _finish(image, name)


def _rounded_distance(
    x: float, y: float, width: int, height: int, radius: float
) -> float:
    """Signed distance до скруглённого прямоугольника (в пикселях)."""
    half_w = width * 0.5
    half_h = height * 0.5
    dx = abs(x - half_w) - (half_w - radius)
    dy = abs(y - half_h) - (half_h - radius)
    outside = math.hypot(max(dx, 0.0), max(dy, 0.0))
    inside = min(max(dx, dy), 0.0)
    return outside + inside - radius


@lru_cache(maxsize=4)
def panel_texture(
    width: int = 512,
    height: int = 768,
    *,
    radius: int = 38,
    border: int = 2,
    name: str = "glass-panel",
) -> Texture:
    """Тёмное «морозное стекло» с подсветкой по краю."""
    image = PNMImage(width, height, 4)
    top = _linear((0.075, 0.140, 0.220))
    bottom = _linear((0.012, 0.026, 0.060))
    edge = _linear((0.46, 0.78, 0.96))
    inner = _linear((0.12, 0.32, 0.50))
    rng = random.Random(91)

    for y in range(height):
        t = y / max(height - 1, 1)
        base = (
            bottom[0] + (top[0] - bottom[0]) * t,
            bottom[1] + (top[1] - bottom[1]) * t,
            bottom[2] + (top[2] - bottom[2]) * t,
        )
        for x in range(width):
            distance = _rounded_distance(x + 0.5, y + 0.5, width, height, radius)
            coverage = max(0.0, min(1.0, 0.5 - distance))
            if coverage <= 0.0:
                image.set_xel_a(x, y, 0.0, 0.0, 0.0, 0.0)
                continue

            # Легкая неоднородность делает стекло живым, но не шумным.
            grain = rng.uniform(-0.006, 0.006)
            red = max(0.0, base[0] + grain)
            green = max(0.0, base[1] + grain)
            blue = max(0.0, base[2] + grain)

            # Тонкая светлая кромка внутри панели.
            rim = max(0.0, 1.0 - abs(distance + border + 1.0) / 2.4)
            red += edge[0] * rim * 0.20
            green += edge[1] * rim * 0.20
            blue += edge[2] * rim * 0.20

            # Мягкий верхний блик.
            sheen = max(0.0, (t - 0.74) / 0.26) ** 2
            red += inner[0] * sheen * 0.15
            green += inner[1] * sheen * 0.15
            blue += inner[2] * sheen * 0.15

            image.set_xel_a(x, y, red, green, blue, 0.96 * coverage)
    return _finish(image, name)


@lru_cache(maxsize=3)
def button_texture(
    variant: str = "normal",
    width: int = 480,
    height: int = 100,
    *,
    radius: int = 32,
    name: str | None = None,
) -> Texture:
    """Стеклянная кнопка в стиле меню: морозный градиент, кант и блик.

    Варианты ``normal``, ``hover`` и ``pressed`` отличаются яркостью стекла,
    силой канта и верхним бликом. Текстура рассчитана через SDF скруглённого
    прямоугольника, поэтому края остаются гладкими при любом размере кнопки.
    """
    palettes: dict[str, dict[str, Any]] = {
        "normal": {
            "top": (0.135, 0.255, 0.410),
            "bottom": (0.045, 0.105, 0.200),
            "edge": (0.58, 0.84, 1.00),
            "edge_a": 0.58,
            "sheen": (0.42, 0.68, 0.96),
            "sheen_a": 0.12,
            "alpha": 0.90,
        },
        "hover": {
            "top": (0.400, 0.690, 0.940),
            "bottom": (0.145, 0.405, 0.680),
            "edge": (0.92, 0.985, 1.00),
            "edge_a": 0.95,
            "sheen": (0.88, 0.97, 1.00),
            "sheen_a": 0.22,
            "alpha": 0.98,
        },
        "pressed": {
            "top": (0.110, 0.225, 0.380),
            "bottom": (0.045, 0.110, 0.210),
            "edge": (0.58, 0.82, 1.00),
            "edge_a": 0.52,
            "sheen": (0.35, 0.55, 0.78),
            "sheen_a": 0.08,
            "alpha": 0.94,
        },
    }
    palette = palettes.get(variant, palettes["normal"])
    image = PNMImage(width, height, 4)
    top = _linear(palette["top"])
    bottom = _linear(palette["bottom"])
    edge = _linear(palette["edge"])
    sheen = _linear(palette["sheen"])
    edge_alpha = float(palette["edge_a"])
    sheen_alpha = float(palette["sheen_a"])
    base_alpha = float(palette["alpha"])

    for y in range(height):
        # y=0 — верх изображения; 1 — верх кнопки.
        t = 1.0 - y / max(height - 1, 1)
        base = (
            bottom[0] + (top[0] - bottom[0]) * t,
            bottom[1] + (top[1] - bottom[1]) * t,
            bottom[2] + (top[2] - bottom[2]) * t,
        )
        # Верхний глянцевый блик, тающий к середине.
        gloss = max(0.0, (t - 0.52) / 0.48) ** 1.8
        highlight_band = max(0.0, 1.0 - abs(t - 0.88) / 0.10) ** 2 * 0.45
        for x in range(width):
            distance = _rounded_distance(
                x + 0.5, y + 0.5, width, height, float(radius)
            )
            coverage = max(0.0, min(1.0, 0.5 - distance))
            if coverage <= 0.0:
                image.set_xel_a(x, y, 0.0, 0.0, 0.0, 0.0)
                continue

            # Мягкий внутренний кант по периметру скругления.
            rim = max(0.0, 1.0 - abs(distance + 1.6) / 2.1)
            rim_soft = max(0.0, 1.0 - max(-distance - 2.0, 0.0) / 8.0) ** 2
            glow = min(1.0, rim * 0.95 + rim_soft * 0.22)

            red = base[0]
            green = base[1]
            blue = base[2]
            # Верхнее стеклянное сияние и лёгкий блик-полоска.
            sheen_mix = sheen_alpha * (gloss * 0.72 + highlight_band)
            red += sheen[0] * sheen_mix
            green += sheen[1] * sheen_mix
            blue += sheen[2] * sheen_mix
            # Светящийся морозный кант.
            red += edge[0] * glow * edge_alpha * 0.55
            green += edge[1] * glow * edge_alpha * 0.55
            blue += edge[2] * glow * edge_alpha * 0.55
            # Нижняя фаска чуть темнее, чтобы кнопка «лежала» на панели.
            lower = max(0.0, (0.22 - t) / 0.22)
            red *= 1.0 - 0.16 * lower
            green *= 1.0 - 0.16 * lower
            blue *= 1.0 - 0.13 * lower

            image.set_xel_a(
                x,
                y,
                max(0.0, min(1.0, red)),
                max(0.0, min(1.0, green)),
                max(0.0, min(1.0, blue)),
                base_alpha * coverage,
            )
    return _finish(image, name or f"button-{variant}")


@lru_cache(maxsize=2)
def button_textures(selected: bool = False) -> tuple[Texture, Texture, Texture, Texture]:
    """Порядок DirectButton: normal, pressed, hover, disabled."""
    ready = button_texture("hover" if selected else "normal")
    pressed = button_texture("pressed")
    hover = button_texture("hover")
    return (
        ready,
        pressed,
        hover,
        button_texture("hover" if selected else "normal"),
    )


@lru_cache(maxsize=2)
def hud_panel_texture(
    width: int = 512,
    height: int = 96,
    name: str = "hud-panel",
) -> Texture:
    """Узкая «капсула» матового стекла для HUD: тонкий светлый кант и блик."""
    image = PNMImage(width, height, 4)
    radius = height * 0.42
    top = _linear((0.115, 0.190, 0.310))
    bottom = _linear((0.018, 0.038, 0.085))
    edge = _linear((0.54, 0.86, 1.0))
    sheen = _linear((0.28, 0.50, 0.78))

    for y in range(height):
        t = 1.0 - y / max(height - 1, 1)  # 1 — верх панели
        for x in range(width):
            distance = _rounded_distance(x + 0.5, y + 0.5, width, height, radius)
            coverage = max(0.0, min(1.0, 0.5 - distance))
            if coverage <= 0.0:
                image.set_xel_a(x, y, 0.0, 0.0, 0.0, 0.0)
                continue
            red = bottom[0] + (top[0] - bottom[0]) * t
            green = bottom[1] + (top[1] - bottom[1]) * t
            blue = bottom[2] + (top[2] - bottom[2]) * t
            # Тонкий светящийся кант по внутреннему краю.
            rim = max(0.0, 1.0 - abs(distance + 1.8) / 2.0)
            red += edge[0] * rim * 0.28
            green += edge[1] * rim * 0.28
            blue += edge[2] * rim * 0.28
            # Лёгкий верхний блик.
            highlight = max(0.0, (t - 0.70) / 0.30) ** 2
            red += sheen[0] * highlight * 0.12
            green += sheen[1] * highlight * 0.12
            blue += sheen[2] * highlight * 0.12
            image.set_xel_a(
                x,
                y,
                red,
                green,
                blue,
                (0.78 + 0.12 * t) * coverage,
            )
    return _finish(image, name)


@lru_cache(maxsize=2)
def dialogue_backdrop_texture(
    width: int = 32,
    height: int = 256,
    name: str = "dialogue-backdrop",
) -> Texture:
    """Нижний кинематографичный градиент под реплики диалога.

    Полностью прозрачен сверху и плавно сгущается в тёмно-синюю ночь книзу:
    текст читается даже на ярком снегу, но кадр не перекрыт коробкой-плашкой.
    """
    image = PNMImage(width, height, 4)
    top = _linear((0.016, 0.040, 0.090))
    bottom = _linear((0.006, 0.016, 0.044))
    for y in range(height):
        t = y / max(height - 1, 1)
        # Быстрый, но мягкий набор плотности в нижней трети: к строке с
        # именем фон уже почти непрозрачный, поэтому текст читается на
        # любом ярком фоне, а верх кадра остаётся открытым.
        ramp = min(1.0, max(0.0, (t - 0.06) / 0.46))
        eased = ramp * ramp * (3.0 - 2.0 * ramp)
        alpha = 0.95 * eased
        mix = min(1.0, max(0.0, (t - 0.50) / 0.50))
        red = top[0] + (bottom[0] - top[0]) * mix
        green = top[1] + (bottom[1] - top[1]) * mix
        blue = top[2] + (bottom[2] - top[2]) * mix
        for x in range(width):
            image.set_xel_a(x, y, red, green, blue, alpha)
    return _finish(image, name)


@lru_cache(maxsize=2)
def keycap_texture(
    width: int = 72,
    height: int = 72,
    name: str = "keycap",
) -> Texture:
    """Светлая «клавиша» с голубым кантом для подсказок управления."""
    image = PNMImage(width, height, 4)
    radius = height * 0.30
    top = _linear((0.985, 0.995, 1.0))
    bottom = _linear((0.760, 0.860, 0.955))
    edge = _linear((0.44, 0.66, 0.88))
    for y in range(height):
        t = 1.0 - y / max(height - 1, 1)
        for x in range(width):
            distance = _rounded_distance(
                x + 0.5, y + 0.5, width, height, radius
            )
            coverage = max(0.0, min(1.0, 0.5 - distance))
            if coverage <= 0.0:
                image.set_xel_a(x, y, 0.0, 0.0, 0.0, 0.0)
                continue
            red = bottom[0] + (top[0] - bottom[0]) * t
            green = bottom[1] + (top[1] - bottom[1]) * t
            blue = bottom[2] + (top[2] - bottom[2]) * t
            rim = max(0.0, 1.0 - abs(distance + 1.8) / 2.0)
            red += edge[0] * rim * 0.34
            green += edge[1] * rim * 0.34
            blue += edge[2] * rim * 0.34
            # Нижняя грань клавиши чуть темнее — читается как объём.
            shade = max(0.0, (0.22 - t) / 0.22)
            red *= 1.0 - 0.14 * shade
            green *= 1.0 - 0.10 * shade
            blue *= 1.0 - 0.06 * shade
            image.set_xel_a(x, y, red, green, blue, 0.97 * coverage)
    return _finish(image, name)


@lru_cache(maxsize=2)
def hud_pill_texture(
    width: int = 64,
    height: int = 32,
    name: str = "hud-pill",
) -> Texture:
    """Белая капсула-пилюля с прозрачным фоном: тонируется цветом сегмента."""
    image = PNMImage(width, height, 4)
    radius = height * 0.5 - 1.0
    for y in range(height):
        shade = 0.80 + 0.20 * (1.0 - y / max(height - 1, 1))
        for x in range(width):
            distance = _rounded_distance(x + 0.5, y + 0.5, width, height, radius)
            coverage = max(0.0, min(1.0, 0.5 - distance))
            if coverage <= 0.0:
                image.set_xel_a(x, y, 0.0, 0.0, 0.0, 0.0)
                continue
            image.set_xel_a(x, y, shade, shade, shade, coverage)
    return _finish(image, name)


@lru_cache(maxsize=2)
def clock_icon_texture(size: int = 128, name: str = "clock-icon") -> Texture:
    """Круглая иконка часов: золотой обод, светлый циферблат, стрелки 23:48."""
    image = PNMImage(size, size, 4)
    center = (size - 1) * 0.5
    outer = size * 0.46
    ring_width = size * 0.085
    face_radius = outer - ring_width + size * 0.004
    gold_bright = _linear((1.0, 0.90, 0.48))
    gold_mid = _linear((0.94, 0.70, 0.18))
    gold_dark = _linear((0.62, 0.38, 0.06))
    cream_bright = _linear((0.99, 0.97, 0.90))
    cream_shadow = _linear((0.68, 0.79, 0.93))
    coal = _linear((0.10, 0.14, 0.22))

    def over(
        base: tuple[float, float, float, float],
        rgb: tuple[float, float, float],
        alpha: float,
    ) -> tuple[float, float, float, float]:
        if alpha <= 0.0:
            return base
        br, bg, bb, ba = base
        out_a = alpha + ba * (1.0 - alpha)
        if out_a <= 1e-6:
            return (0.0, 0.0, 0.0, 0.0)
        k = ba * (1.0 - alpha)
        return (
            (rgb[0] * alpha + br * k) / out_a,
            (rgb[1] * alpha + bg * k) / out_a,
            (rgb[2] * alpha + bb * k) / out_a,
            out_a,
        )

    for y in range(size):
        for x in range(size):
            dx = x + 0.5 - (center + 0.5)
            dy = y + 0.5 - (center + 0.5)
            r = math.hypot(dx, dy)
            if r > outer + 1.5:
                image.set_xel_a(x, y, 0.0, 0.0, 0.0, 0.0)
                continue
            # Свет сверху-слева: им подсвечиваем металл и бумагу.
            light = max(0.0, min(1.0, 0.55 - 0.45 * (dx + dy) / outer))
            color: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)

            # Золотой обод с тёмной фаской у внешнего края.
            ring_r = outer - ring_width * 0.5
            ring_dist = abs(r - ring_r) - ring_width * 0.5
            ring_alpha = max(0.0, min(1.0, 0.5 - ring_dist))
            if ring_alpha > 0.0:
                if r > outer - size * 0.016:
                    gold = tuple(
                        gold_dark[i] + (gold_mid[i] - gold_dark[i]) * light
                        for i in range(3)
                    )
                else:
                    bounce = max(0.0, 1.0 - abs(light - 0.82) / 0.18)
                    gold = tuple(
                        gold_mid[i] + (gold_bright[i] - gold_mid[i]) * (light * 0.75 + bounce * 0.20)
                        for i in range(3)
                    )
                color = over(color, gold, ring_alpha)

            # Светлое поле циферблата.
            face_alpha = max(0.0, min(1.0, 0.5 - (r - face_radius)))
            if face_alpha > 0.0:
                paper = tuple(
                    cream_shadow[i] + (cream_bright[i] - cream_shadow[i]) * (0.35 + 0.65 * light)
                    for i in range(3)
                )
                color = over(color, paper, face_alpha)
                # Тонкая внутренняя окружность-тень под ободом.
                inner_rim = max(0.0, 1.0 - abs(r - (face_radius - size * 0.018)) / (size * 0.014))
                if inner_rim > 0.0:
                    color = over(color, cream_shadow, inner_rim * 0.35)

            # 12 меток.
            tick_half = size * 0.012
            for index in range(12):
                major = index % 3 == 0
                angle = math.radians(index * 30.0)
                sx = math.sin(angle)
                sy = -math.cos(angle)
                inner = face_radius * (0.70 if major else 0.75)
                outer_tick = face_radius * 0.88
                half = tick_half * (1.35 if major else 0.85)
                dist = _distance_to_segment(
                    x + 0.5 - (center + 0.5),
                    y + 0.5 - (center + 0.5),
                    sx * inner,
                    sy * inner,
                    sx * outer_tick,
                    sy * outer_tick,
                )
                alpha = max(0.0, min(1.0, half + 0.5 - dist))
                if alpha > 0.0:
                    color = over(color, coal, alpha)

            # Стрелки: 23:48 — часовая почти на 12, минутная на 10.
            for angle_deg, length_frac, width_px in (
                (354.0, 0.46, size * 0.030),
                (288.0, 0.68, size * 0.020),
            ):
                angle = math.radians(angle_deg)
                sx = math.sin(angle)
                sy = -math.cos(angle)
                tip = face_radius * length_frac
                # Небольшой хвостик против часовой стрелки.
                tail = -face_radius * 0.10
                dist = _distance_to_segment(
                    dx,
                    dy,
                    sx * tail,
                    sy * tail,
                    sx * tip,
                    sy * tip,
                )
                alpha = max(0.0, min(1.0, width_px * 0.5 + 0.5 - dist))
                if alpha > 0.0:
                    color = over(color, coal, alpha)

            # Секундная — тонкая красная.
            angle = math.radians(24.0)
            sx = math.sin(angle)
            sy = -math.cos(angle)
            dist = _distance_to_segment(
                dx,
                dy,
                -sx * face_radius * 0.14,
                -sy * face_radius * 0.14,
                sx * face_radius * 0.78,
                sy * face_radius * 0.78,
            )
            alpha = max(0.0, min(1.0, size * 0.010 + 0.5 - dist))
            if alpha > 0.0:
                color = over(color, _linear((0.90, 0.16, 0.20)), alpha)

            # Золотая ось.
            pin_radius = size * 0.055
            pin_alpha = max(0.0, min(1.0, 0.5 - (r - pin_radius)))
            if pin_alpha > 0.0:
                pin = tuple(
                    gold_mid[i] + (gold_bright[i] - gold_mid[i]) * light
                    for i in range(3)
                )
                color = over(color, pin, pin_alpha)

            image.set_xel_a(x, y, *color)

    texture = _finish(image, name)
    texture.set_minfilter(Texture.FT_linear_mipmap_linear)
    return texture


def _distance_to_segment(
    px: float,
    py: float,
    ax: float,
    ay: float,
    bx: float,
    by: float,
) -> float:
    vx = bx - ax
    vy = by - ay
    length_sq = vx * vx + vy * vy
    if length_sq <= 1e-9:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / length_sq))
    return math.hypot(px - (ax + vx * t), py - (ay + vy * t))


@lru_cache(maxsize=4)
def snowflake_texture(size: int = 256, name: str = "snowflake-mark") -> Texture:
    """Шестилучевая снежинка с мягким свечением — знак игры."""
    image = PNMImage(size, size, 4)
    center = (size - 1) * 0.5
    arm = size * 0.39
    width = max(1.2, size * 0.013)
    color = _linear((0.78, 0.94, 1.0))
    side = _linear((0.40, 0.80, 1.0))

    for y in range(size):
        py = y - center
        for x in range(size):
            px = x - center
            best = 10_000.0
            for index in range(6):
                angle = math.radians(index * 60.0)
                ex = math.cos(angle) * arm
                ey = math.sin(angle) * arm
                best = min(best, _distance_to_segment(px, py, 0.0, 0.0, ex, ey))
                # Боковые веточки на двух уровнях.
                for along in (0.58, 0.80):
                    bx = ex * along
                    by = ey * along
                    for branch in (-1, 1):
                        ba = angle + branch * math.radians(34.0)
                        length = arm * 0.20
                        best = min(
                            best,
                            _distance_to_segment(
                                px,
                                py,
                                bx,
                                by,
                                bx + math.cos(ba) * length,
                                by + math.sin(ba) * length,
                            ),
                        )

            core = math.hypot(px, py)
            line = max(0.0, 1.0 - best / width)
            halo = max(0.0, 1.0 - best / (width * 5.0)) ** 3
            center_dot = max(0.0, 1.0 - core / (size * 0.055))
            alpha = line * 0.96 + halo * 0.20 + center_dot * 0.75
            if alpha <= 0.004:
                image.set_xel_a(x, y, 0.0, 0.0, 0.0, 0.0)
                continue
            mix = min(1.0, halo * 0.8)
            image.set_xel_a(
                x,
                y,
                color[0] + (side[0] - color[0]) * mix,
                color[1] + (side[1] - color[1]) * mix,
                color[2] + (side[2] - color[2]) * mix,
                min(1.0, alpha),
            )
    return _finish(image, name)


@lru_cache(maxsize=4)
def vignette_texture(size: int = 256, name: str = "vignette") -> Texture:
    image = PNMImage(size, size, 4)
    center = (size - 1) * 0.5
    edge = _linear((0.0, 0.015, 0.05))
    for y in range(size):
        dy = (y - center) / center
        for x in range(size):
            dx = (x - center) / center
            distance = min(1.0, math.hypot(dx * 1.0, dy * 0.82))
            alpha = max(0.0, (distance - 0.42) / 0.58) ** 1.7 * 0.72
            image.set_xel_a(x, y, edge[0], edge[1], edge[2], alpha)
    return _finish(image, name)


@lru_cache(maxsize=4)
def bottom_fade_texture(width: int = 64, height: int = 256, name: str = "fade") -> Texture:
    image = PNMImage(width, height, 4)
    color = _linear((0.0, 0.012, 0.035))
    for y in range(height):
        t = y / max(height - 1, 1)
        alpha = max(0.0, (t - 0.12) / 0.88) ** 1.8 * 0.78
        for x in range(width):
            image.set_xel_a(x, y, color[0], color[1], color[2], alpha)
    return _finish(image, name)


def make_image(
    parent: NodePath,
    texture: Texture,
    *,
    pos: tuple[float, float] = (0.0, 0.0),
    scale: tuple[float, float] = (1.0, 1.0),
    color: tuple[float, float, float, float] = (1.0, 1.0, 1.0, 1.0),
    name: str = "ui-image",
    bin_number: int = UI_BIN,
) -> OnscreenImage:
    image = OnscreenImage(
        parent=parent,
        image=texture,
        pos=(pos[0], 0.0, pos[1]),
        scale=(scale[0], 1.0, scale[1]),
        color=color,
    )
    image.set_name(name)
    image.set_transparency(TransparencyAttrib.MAlpha)
    image.set_depth_write(False)
    image.set_depth_test(False)
    image.set_bin("fixed", bin_number)
    return image


def fullscreen_scale(base: Any, *, margin: float = 0.02) -> tuple[float, float]:
    """Размер 2D-картинки, перекрывающей весь экран в координатах aspect2d."""
    aspect = max(1.0, float(base.get_aspect_ratio())) + margin
    return aspect, 1.0 + margin


def make_text(
    parent: NodePath,
    font: Any | None,
    text: str,
    *,
    pos: tuple[float, float],
    scale: float,
    color: tuple[float, float, float, float] = (*FROST, 1.0),
    align: TextNode.Alignment = TextNode.ACenter,
    shadow: tuple[float, float, float, float] = (0.005, 0.012, 0.03, 0.9),
    wordwrap: float | None = None,
    name: str = "ui-text",
    bin_number: int = UI_BIN + 1,
    may_change: bool = False,
) -> OnscreenText:
    node = OnscreenText(
        parent=parent,
        text=text,
        font=font,
        pos=pos,
        scale=scale,
        fg=color,
        shadow=shadow,
        align=align,
        mayChange=may_change,
        wordwrap=wordwrap,
    )
    node.set_name(name)
    node.set_bin("fixed", bin_number)
    return node


def _solid_color(image: PNMImage, color: tuple[float, float, float], alpha: float) -> None:
    for y in range(image.get_y_size()):
        for x in range(image.get_x_size()):
            image.set_xel_a(x, y, color[0], color[1], color[2], alpha)


class FadeOverlay:
    """Полноэкранная затемняющая/осветляющая шторка для переходов."""

    def __init__(
        self,
        base: Any,
        *,
        color: tuple[float, float, float] = (0.0, 0.0, 0.0),
        alpha: float = 1.0,
        bin_number: int = UI_OVERLAY,
    ) -> None:
        image = PNMImage(4, 4, 4)
        linear = _linear(color)
        _solid_color(image, linear, 1.0)
        texture = _finish(image, "fade-solid")
        scale = fullscreen_scale(base)
        self._image = OnscreenImage(
            parent=base.aspect2d,
            image=texture,
            pos=(0.0, 0.0, 0.0),
            scale=(scale[0], 1.0, scale[1]),
            color=(*linear, alpha),
        )
        self._image.set_transparency(TransparencyAttrib.MAlpha)
        self._image.set_depth_write(False)
        self._image.set_depth_test(False)
        self._image.set_bin("fixed", bin_number)
        self._alpha = alpha

    @property
    def alpha(self) -> float:
        return self._alpha

    def set_alpha(self, alpha: float) -> None:
        self._alpha = max(0.0, min(1.0, alpha))
        color = self._image.get_color()
        self._image.set_color(LColor(color.x, color.y, color.z, self._alpha))

    def show(self) -> None:
        self._image.show()

    def hide(self) -> None:
        self._image.hide()

    def destroy(self) -> None:
        self._image.remove_node()
