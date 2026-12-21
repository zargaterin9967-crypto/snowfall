"""Конфигурация приложения: TOML + переменные окружения.

Окружение перекрывает файл — так headless-тесты и отладочные запуски
не требуют правки конфига.
"""

from __future__ import annotations

import os
import sys
import tomllib
from dataclasses import dataclass, field, replace
from pathlib import Path

__all__ = ["PROJECT_ROOT", "WindowConfig", "AppConfig", "load_config"]

# В собранном PyInstaller-бинарнике ресурсы распакованы в sys._MEIPASS.
_FROZEN = bool(getattr(sys, "frozen", False))
PROJECT_ROOT = (
    Path(sys._MEIPASS).resolve()  # type: ignore[attr-defined]
    if _FROZEN and hasattr(sys, "_MEIPASS")
    else Path(__file__).resolve().parents[3]
)


@dataclass(frozen=True, slots=True)
class WindowConfig:
    width: int = 1280
    height: int = 720
    title: str = "Снегопад"
    vsync: bool = True
    fullscreen: bool = False
    headless: bool = False


@dataclass(frozen=True, slots=True)
class AppConfig:
    window: WindowConfig = field(default_factory=WindowConfig)
    show_fps: bool = False
    debug: bool = True
    mode: str = "platformer"
    autostart: str = ""
    max_frames: int = 0

    @property
    def content_dir(self) -> Path:
        return PROJECT_ROOT / "content"


def _as_bool(value: object, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def load_config(path: Path | None = None) -> AppConfig:
    if path is None:
        config_path = PROJECT_ROOT / "config.toml"
        # Рядом с .exe тоже можно положить config.toml — он перекроет встроенный.
        if _FROZEN:
            external = Path(sys.executable).resolve().parent / "config.toml"
            if external.exists():
                config_path = external
    else:
        config_path = path
    data: dict = {}
    if config_path.exists():
        with config_path.open("rb") as fh:
            data = tomllib.load(fh)

    win = data.get("window", {}) or {}
    window = WindowConfig(
        width=int(win.get("width", 1280)),
        height=int(win.get("height", 720)),
        title=str(win.get("title", "Снегопад")),
        vsync=_as_bool(win.get("vsync"), True),
        fullscreen=_as_bool(win.get("fullscreen"), False),
        headless=_as_bool(win.get("headless"), False),
    )

    config = AppConfig(
        window=window,
        show_fps=_as_bool(data.get("show_fps"), False),
        debug=_as_bool(data.get("debug"), True),
        mode=str(data.get("mode", "platformer")),
    )
    return _apply_environment(config)


def _apply_environment(config: AppConfig) -> AppConfig:
    headless = _as_bool(os.environ.get("SNOWFALL_HEADLESS"), config.window.headless)
    try:
        max_frames = int(os.environ.get("SNOWFALL_FRAMES", "0") or 0)
    except ValueError:
        max_frames = 0

    return replace(
        config,
        window=replace(config.window, headless=headless),
        mode=os.environ.get("SNOWFALL_MODE", config.mode),
        autostart=os.environ.get("SNOWFALL_AUTOSTART", config.autostart),
        max_frames=max_frames,
    )
