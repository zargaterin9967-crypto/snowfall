"""Тесты переключения полного экрана по F11."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from panda3d.core import PerspectiveLens

from snowfall.core.app.bootstrap import (
    SnowfallApp,
    enable_dpi_awareness,
    fullscreen_properties,
)
from snowfall.core.camera.fov import REFERENCE_ASPECT, horizontal_fov, vertical_fov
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


def test_enable_dpi_awareness_is_noop_outside_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    import snowfall.core.app.bootstrap as bootstrap

    monkeypatch.setattr(bootstrap.sys, "platform", "linux")
    assert enable_dpi_awareness() is False


def test_fov_keeps_vertical_angle_on_ultrawide() -> None:
    reference_vfov = vertical_fov(72.0)
    assert reference_vfov == pytest.approx(44.4577, abs=1e-3)
    # На 21:9 горизонтальный обзор шире, а вертикальный — тот же.
    wide_hfov = horizontal_fov(reference_vfov, 21.0 / 9.0)
    assert wide_hfov > 80.0
    assert vertical_fov(wide_hfov, 21.0 / 9.0) == pytest.approx(reference_vfov)

    lens = PerspectiveLens()
    app = SimpleNamespace(
        camLens=lens,
        _base_fov=72.0,
        getAspectRatio=lambda: 21.0 / 9.0,
    )
    SnowfallApp.set_camera_fov(app, 72.0)
    assert lens.getHfov() == pytest.approx(wide_hfov)
    assert lens.getVfov() == pytest.approx(reference_vfov)

    # После смены соотношения сторон (F11) вертикаль не должна «прыгать».
    app.getAspectRatio = lambda: REFERENCE_ASPECT
    SnowfallApp._apply_camera_fov(app)
    assert lens.getHfov() == pytest.approx(72.0)
    assert lens.getVfov() == pytest.approx(reference_vfov)
