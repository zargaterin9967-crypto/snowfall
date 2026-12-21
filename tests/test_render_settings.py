"""Тесты настроек рендера: MSAA без полигонального сглаживания OpenGL."""

from __future__ import annotations

from types import SimpleNamespace

from panda3d.core import AntialiasAttrib

from snowfall.core.app import bootstrap
from snowfall.core.app.bootstrap import SnowfallApp, apply_prc
from snowfall.core.settings.config import AppConfig, WindowConfig


class _FakeRender:
    def __init__(self) -> None:
        self.antialias: list[int] = []

    def attach_new_node(self, node: object) -> object:
        return SimpleNamespace(set_hpr=lambda *args: None)

    def set_light(self, node: object) -> None:
        pass

    def set_fog(self, fog: object) -> None:
        pass

    def set_antialias(self, mode: int) -> None:
        self.antialias.append(mode)

    def set_shader_auto(self) -> None:
        pass


def test_prc_requests_srgb_and_multisampling(monkeypatch) -> None:
    calls: list[tuple[str, str]] = []
    monkeypatch.setattr(
        bootstrap,
        "load_prc_file_data",
        lambda name, data: calls.append((name, data)),
    )

    apply_prc(
        AppConfig(window=WindowConfig(width=1280, height=720, headless=False))
    )

    assert len(calls) == 1
    data = calls[0][1]
    assert "framebuffer-srgb true" in data
    assert "framebuffer-multisample true" in data
    assert "multisamples 4" in data


def test_environment_uses_multisample_antialias_not_auto() -> None:
    # MAuto в OpenGL включает сглаживание рёбер полигонов и оставляет
    # светлые диагональные швы на стенах и моделях — нужен только MSAA.
    render = _FakeRender()
    app = SimpleNamespace(render=render)

    SnowfallApp._setup_environment(app)

    assert render.antialias == [AntialiasAttrib.MMultisample]
