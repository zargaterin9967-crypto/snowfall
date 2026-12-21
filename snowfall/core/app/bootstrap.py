"""Создание окна и сборка приложения.

Здесь и только здесь живут prc-настройки и вызовы ShowBase. Наружу отдаётся
готовый объект с Services и запущенным циклом.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Any

from direct.showbase.ShowBase import ShowBase
from panda3d.core import (
    AmbientLight,
    AntialiasAttrib,
    DirectionalLight,
    Fog,
    LColor,
    WindowProperties,
    load_prc_file_data,
)

from snowfall.core.app.mode import ModeRegistry
from snowfall.core.app.services import Services
from snowfall.core.app.states import StateMachine
from snowfall.core.camera.fov import REFERENCE_ASPECT, apply_lens_fov
from snowfall.core.debug.overlay import DebugOverlay
from snowfall.core.events.bus import EventBus
from snowfall.core.input.action_map import ActionMap
from snowfall.core.loop.game_loop import GameLoop
from snowfall.core.physics.world import PhysicsWorld
from snowfall.core.settings.config import AppConfig
from snowfall.core.tuning.store import TuningStore

__all__ = [
    "SnowfallApp",
    "apply_prc",
    "enable_dpi_awareness",
    "fullscreen_properties",
    "load_font",
]

_LOG = logging.getLogger(__name__)

_FONT_CANDIDATES = (
    "PT_Sans-Web-Regular.ttf",
    "segoeui.ttf",
    "arial.ttf",
    "tahoma.ttf",
)
_FONT_BOLD_CANDIDATES = (
    "PT_Sans-Web-Bold.ttf",
    "seguisb.ttf",
    "segoeuib.ttf",
    "arialbd.ttf",
)


def apply_prc(config: AppConfig) -> None:
    window = config.window
    load_prc_file_data(
        "snowfall",
        f"""
win-size {window.width} {window.height}
window-title {window.title}
framebuffer-srgb true
framebuffer-multisample true
multisamples 4
sync-video {'true' if window.vsync else 'false'}
fullscreen {'true' if window.fullscreen else 'false'}
show-frame-rate-meter {'true' if config.show_fps else 'false'}
notify-level warning
""",
    )
    if window.headless:
        load_prc_file_data("snowfall", "window-type offscreen\naudio-library-name null")


def fullscreen_properties(
    fullscreen: bool,
    *,
    windowed_size: tuple[int, int],
    display_size: tuple[int, int] = (0, 0),
) -> WindowProperties:
    """Свойства окна для F11: полный экран на весь дисплей или окно из конфига."""
    properties = WindowProperties()
    if fullscreen:
        width, height = display_size
        properties.setFullscreen(True)
        if width > 0 and height > 0:
            properties.setSize(width, height)
    else:
        properties.setFullscreen(False)
        properties.setSize(*windowed_size)
    return properties


def enable_dpi_awareness() -> bool:
    """Windows: отключить DPI-виртуализацию до создания окна.

    Без этого при масштабе дисплея 125–200% Panda3D получает логический размер
    экрана и думает, что полноэкранное окно 1280×720, тогда как реальный
    backbuffer — 1920×1080. Сцена рисуется только в левом нижнем углу, а
    остальное окно заливается фоном. ``PROCESS_PER_MONITOR_DPI_AWARE`` (2)
    выравнивает координаты окна и пиксели кадрового буфера.
    """
    if sys.platform != "win32":
        return False
    try:
        import ctypes
    except ImportError:
        return False
    windll = getattr(ctypes, "windll", None)
    if windll is None:
        return False
    try:
        # 0 (S_OK) — включили; E_ACCESSDENIED — уже включено раньше.
        result = int(windll.shcore.SetProcessDpiAwareness(2)) & 0xFFFFFFFF
        if result in (0, 0x80070005):
            return True
    except (AttributeError, OSError):
        pass
    try:
        return bool(windll.user32.SetProcessDPIAware())
    except (AttributeError, OSError):
        return False


def _panda_path(path: str | Path) -> str:
    """Panda3D на Windows ждёт Unix-путь вида /c/Users/... для FontPool."""
    posix = Path(path).as_posix()
    if len(posix) >= 2 and posix[1] == ":":
        return f"/{posix[0].lower()}{posix[2:]}"
    return posix


def load_font(
    loader: Any,
    *,
    bold: bool = False,
    content_dir: Path | None = None,
) -> Any | None:
    candidates: list[str] = []
    names = _FONT_BOLD_CANDIDATES if bold else _FONT_CANDIDATES
    if content_dir is not None:
        candidates.extend(str(content_dir / "fonts" / name) for name in names)
    candidates.extend(f"C:/Windows/Fonts/{name}" for name in names)
    for path in candidates:
        try:
            font = loader.load_font(_panda_path(path))
        except OSError:
            continue
        if font is not None and font.is_valid():
            return font
    _LOG.warning("не найден TTF-шрифт с кириллицей, будет стандартный")
    return None


class SnowfallApp(ShowBase):
    def __init__(self, config: AppConfig, registry: ModeRegistry) -> None:
        enable_dpi_awareness()
        apply_prc(config)
        super().__init__()
        # Встроенный трекбол ShowBase (mouse2cam → Transform2SG) каждый dataLoop
        # перезаписывает узел камеры своим трансформом. Все наши состояния сами
        # ставят камеру (меню, катсцена, FollowCamera), поэтому трекбол нужно
        # отключить: иначе в катсцене при пропуске, когда _apply_shot перестаёт
        # вызываться на фазе затемнения, камера на несколько кадров сбрасывается
        # в (0, 0, 0) и экран заполняют стены/полосы. MouseWatcher и кнопки
        # DirectGUI остаются активными — disableMouse снимает только mouse2cam.
        self.disableMouse()

        self.app_config = config
        self._fullscreen = bool(config.window.fullscreen)
        self._base_fov = 72.0
        self.set_background_color(0.05, 0.08, 0.14)
        self.set_camera_fov(72.0)
        self.camLens.set_near_far(0.1, 500.0)

        self._setup_environment()

        services = self._build_services(config)
        self.services = services

        machine = StateMachine(services)
        services.machine = machine

        mode = registry.get(config.mode)
        mode.register(services)

        if config.autostart == "play":
            machine.push(mode.create_play_state(services))
        elif config.autostart == "menu":
            machine.push(mode.create_menu_state(services))
        elif config.autostart == "intro":
            machine.push(mode.create_intro_state(services))
        else:
            machine.push(mode.create_initial_state(services))

        self.loop = GameLoop(
            services, machine, max_frames=config.max_frames
        )
        self.loop.start()

        self.accept("f1", self._toggle_overlay)
        self.accept("f11", self.toggle_fullscreen)
        self.accept("aspectRatioChanged", self._apply_camera_fov)

    def set_camera_fov(self, base_fov: float) -> None:
        """Запомнить горизонтальный FOV для 16:9 и применить к текущему экрану.

        Вертикальный FOV фиксируется по эталону 16:9, поэтому F11 на широком
        мониторе расширяет обзор по горизонтали, а не приближает героя.
        """
        self._base_fov = float(base_fov)
        SnowfallApp._apply_camera_fov(self)

    def _apply_camera_fov(self) -> None:
        lens = getattr(self, "camLens", None)
        if lens is None:
            return
        getter = getattr(self, "getAspectRatio", None)
        aspect = float(getter()) if callable(getter) else REFERENCE_ASPECT
        if aspect <= 0.0:
            aspect = REFERENCE_ASPECT
        apply_lens_fov(lens, self._base_fov, aspect)

    def toggle_fullscreen(self) -> bool:
        """F11: переключает полный экран; в offscreen/headless-режиме — no-op."""
        window = self.app_config.window
        if window.headless or self.win is None:
            return self._fullscreen
        self._fullscreen = not self._fullscreen
        display_size = (0, 0)
        if self._fullscreen:
            pipe = getattr(self, "pipe", None)
            if pipe is not None:
                display_size = (pipe.get_display_width(), pipe.get_display_height())
        properties = fullscreen_properties(
            self._fullscreen,
            windowed_size=(window.width, window.height),
            display_size=display_size,
        )
        self.win.requestProperties(properties)
        SnowfallApp._apply_camera_fov(self)
        return self._fullscreen

    # --- сборка -------------------------------------------------------------

    def _setup_environment(self) -> None:
        ambient = AmbientLight("ambient")
        ambient.set_color(LColor(0.18, 0.28, 0.50, 1.0))
        self.render.set_light(self.render.attach_new_node(ambient))

        sun = DirectionalLight("sun")
        sun.set_color(LColor(0.88, 0.74, 0.52, 1.0))
        sun_node = self.render.attach_new_node(sun)
        sun_node.set_hpr(35.0, -55.0, 0.0)
        self.render.set_light(sun_node)

        fill = DirectionalLight("fill")
        fill.set_color(LColor(0.12, 0.26, 0.55, 1.0))
        fill_node = self.render.attach_new_node(fill)
        fill_node.set_hpr(215.0, -25.0, 0.0)
        self.render.set_light(fill_node)

        fog = Fog("fog")
        fog.set_color(0.05, 0.10, 0.20)
        fog.set_exp_density(0.006)
        self.render.set_fog(fog)

        # Только настоящее MSAA. MAuto в OpenGL включает сглаживание рёбер
        # полигонов и рисует светлые линии по диагоналям каждого треугольника —
        # на стенах домов и моделях это выглядело как царапины и z-fighting.
        self.render.set_antialias(AntialiasAttrib.MMultisample)
        self.render.set_shader_auto()

    def _build_services(self, config: AppConfig) -> Services:
        content = config.content_dir
        tuning = TuningStore({"platformer": content / "tuning" / "platformer.yaml"})

        bindings = tuning.get("platformer", "input", default={})
        if not isinstance(bindings, dict) or not bindings:
            raise RuntimeError("в platformer.yaml нет секции input с биндингами")

        actions = ActionMap(bindings)
        actions.attach(self)

        gravity = float(tuning.get("platformer", "gravity", default=24.0))
        services = Services(
            base=self,
            render=self.render,
            loader=self.loader,
            config=config,
            events=EventBus(),
            actions=actions,
            physics=PhysicsWorld(self.render, gravity=-gravity),
            tuning=tuning,
            font=load_font(self.loader, content_dir=content),
            font_bold=load_font(self.loader, bold=True, content_dir=content),
        )
        if config.debug:
            services.overlay = DebugOverlay(self, services.font)
        return services

    def _toggle_overlay(self) -> None:
        overlay = self.services.overlay
        if overlay is not None:
            overlay.toggle()
