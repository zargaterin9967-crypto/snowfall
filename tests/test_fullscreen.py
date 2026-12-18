"""Тесты переключения полного экрана по F11."""

from __future__ import annotations

from types import SimpleNamespace

from snowfall.core.app.bootstrap import SnowfallApp, fullscreen_properties
from snowfall.core.settings.config import AppConfig, WindowConfig


class _FakeWindow:
    def __init__(self) -> None:
        self.requests = []

    def requestProperties(self, properties) -> None:  # noqa: N802
        self.requests.append(properties)


class _FakePipe:
    def get_display_width(self) -> int:
        return 1920

    def get_display_height(self) -> int:
        return 1080


def _fake_app(*, headless: bool = False, fullscreen: bool = False) -> SimpleNamespace:
    return SimpleNamespace(
        app_config=AppConfig(
            window=WindowConfig(width=1280, height=720, headless=headless, fullscreen=fullscreen)
        ),
        win=_FakeWindow(),
        pipe=_FakePipe(),
        _fullscreen=fullscreen,
    )


def test_fullscreen_properties_toggle_between_display_and_window() -> None:
    full = fullscreen_properties(
        True, windowed_size=(1280, 720), display_size=(1920, 1080)
    )
    assert full.getFullscreen() is True
    assert (full.getXSize(), full.getYSize()) == (1920, 1080)

    windowed = fullscreen_properties(False, windowed_size=(1280, 720))
    assert windowed.getFullscreen() is False
    assert (windowed.getXSize(), windowed.getYSize()) == (1280, 720)


def test_fullscreen_properties_without_display_size_still_fullscreen() -> None:
    properties = fullscreen_properties(True, windowed_size=(1280, 720))
    assert properties.getFullscreen() is True
    assert properties.hasSize() is False


def test_toggle_fullscreen_requests_display_then_restores_window() -> None:
    app = _fake_app()

    assert SnowfallApp.toggle_fullscreen(app) is True
    first = app.win.requests[-1]
    assert first.getFullscreen() is True
    assert (first.getXSize(), first.getYSize()) == (1920, 1080)

    assert SnowfallApp.toggle_fullscreen(app) is False
    second = app.win.requests[-1]
    assert second.getFullscreen() is False
    assert (second.getXSize(), second.getYSize()) == (1280, 720)


def test_toggle_fullscreen_is_noop_in_headless() -> None:
    app = _fake_app(headless=True)

    assert SnowfallApp.toggle_fullscreen(app) is False
    assert app.win.requests == []
