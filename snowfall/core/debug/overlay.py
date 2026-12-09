"""Отладочный оверлей: FPS, позиция, скорость, состояние прыжка."""

from __future__ import annotations

from typing import Any

from direct.gui.OnscreenText import OnscreenText
from panda3d.core import TextNode

__all__ = ["DebugOverlay"]


class DebugOverlay:
    def __init__(self, base: Any, font: Any | None = None) -> None:
        self._text = OnscreenText(
            text="",
            font=font,
            pos=(-1.3, 0.95),
            scale=0.042,
            fg=(0.86, 0.95, 1.0, 1.0),
            shadow=(0.02, 0.04, 0.08, 0.85),
            align=TextNode.ALeft,
            mayChange=True,
        )
        self._text.hide()
        self._visible = False

    @property
    def visible(self) -> bool:
        return self._visible

    def toggle(self) -> bool:
        self._visible = not self._visible
        if self._visible:
            self._text.show()
        else:
            self._text.hide()
        return self._visible

    def set_lines(self, lines: list[str]) -> None:
        if self._visible:
            self._text.setText("\n".join(lines))

    def destroy(self) -> None:
        self._text.destroy()
