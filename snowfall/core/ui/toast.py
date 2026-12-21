"""Всплывающая плашка-уведомление: «Задание выполнено», шутки у подарков.

Живёт в верхней части экрана, не спорит с HUD и диалогом: на время
разговора/победы просто скрывается, а таймер показа продолжает идти.
"""

from __future__ import annotations

from typing import Any

from panda3d.core import NodePath, TextNode

from snowfall.core.ui import theme

__all__ = ["Toast"]


class Toast:
    def __init__(self, base: Any, font: Any | None = None, font_bold: Any | None = None) -> None:
        self._base = base
        self._font = font
        self._font_bold = font_bold if font_bold is not None else font
        self._root = NodePath("toast")
        self._root.reparent_to(base.aspect2d)
        self._nodes: list[Any] = []
        self._panel: Any | None = None
        self._text: Any | None = None
        self._accent: Any | None = None
        self._time = 0.0
        self._duration = 0.0
        self._visible = False

    @property
    def active(self) -> bool:
        return self._time > 0.0

    @property
    def text(self) -> str:
        return self._text.getText() if self._text is not None else ""

    def show(self, text: str, *, duration: float = 2.8) -> None:
        if not text:
            return
        self._clear()
        self._duration = max(0.5, duration)
        self._time = self._duration
        scale = 0.036
        center_y = -0.66
        # Ширина панели по длине строки, но не шире половины экрана.
        width = max(0.56, min(1.56, 0.36 + len(text) * 0.0170))
        inner = width - 0.30
        label = theme.make_text(
            self._root,
            self._font,
            text,
            pos=(0.0, 0.0),
            scale=scale,
            color=(*theme.FROST, 0.98),
            shadow=(0.004, 0.010, 0.026, 0.95),
            align=TextNode.ACenter,
            wordwrap=inner / scale,
            name="toast-text",
            bin_number=theme.UI_BIN + 6,
            may_change=True,
        )
        # После переноса строк измеряем готовый текст и подгоняем плашку.
        text_w = label.textNode.getWidth() * scale
        text_h = label.textNode.getHeight() * scale
        width = max(0.52, min(1.56, max(width, text_w + 0.30)))
        height = max(0.115, text_h + 0.075)
        panel = theme.make_image(
            self._root,
            theme.panel_texture(720, 160, radius=42, name="toast-panel"),
            pos=(0.0, center_y),
            scale=(width * 0.5, height * 0.5),
            name="toast-panel",
            bin_number=theme.UI_BIN + 4,
        )
        accent = theme.make_image(
            self._root,
            theme.hud_pill_texture(),
            pos=(-width * 0.5 + 0.075, center_y),
            scale=(0.010, height * 0.28),
            color=(*theme.GOLD, 0.95),
            name="toast-accent",
            bin_number=theme.UI_BIN + 5,
        )
        label.setTextPos(0.012, center_y + text_h * 0.5 - 0.004)
        self._nodes = [panel, accent, label]
        self._panel = panel
        self._accent = accent
        self._text = label
        self._apply_visible()

    def update(self, dt: float) -> None:
        if self._time <= 0.0:
            return
        self._time = max(0.0, self._time - dt)
        if self._time <= 0.0:
            self._clear()

    def set_visible(self, visible: bool) -> None:
        self._visible = visible
        self._apply_visible()

    def _apply_visible(self) -> None:
        for node in self._nodes:
            if self._visible:
                node.show()
            else:
                node.hide()

    def _clear(self) -> None:
        for node in self._nodes:
            if hasattr(node, "destroy"):
                node.destroy()
            elif not node.is_empty():
                node.remove_node()
        self._nodes = []
        self._panel = None
        self._accent = None
        self._text = None

    def destroy(self) -> None:
        self._clear()
        if not self._root.is_empty():
            self._root.remove_node()
