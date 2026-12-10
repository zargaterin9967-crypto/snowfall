"""Минимальный HUD: счётчик снежинок и FPS."""

from __future__ import annotations

from typing import Any

from direct.gui.OnscreenText import OnscreenText
from panda3d.core import TextNode

__all__ = ["Hud"]


class Hud:
    def __init__(self, base: Any, font: Any | None = None) -> None:
        self._text = OnscreenText(
            text="",
            font=font,
            pos=(-1.3, 0.83),
            scale=0.05,
            fg=(0.97, 0.98, 1.0, 1.0),
            shadow=(0.02, 0.05, 0.1, 0.8),
            align=TextNode.ALeft,
            mayChange=True,
        )
        self._timer = 0.0

    def update(
        self,
        dt: float,
        *,
        snowflakes: int,
        total: int,
        fps: float,
        hint: str = "",
        elapsed: float | None = None,
    ) -> None:
        self._timer += dt
        if self._timer < 0.1:
            return
        self._timer = 0.0
        line = f"Снежинки: {snowflakes}/{total}    {fps:4.0f} FPS"
        if elapsed is not None:
            minutes = int(elapsed) // 60
            seconds = int(elapsed) % 60
            line = f"Время {minutes:02d}:{seconds:02d}    " + line
        if hint:
            line += f"\n{hint}"
        self._text.setText(line)

    def destroy(self) -> None:
        self._text.destroy()
