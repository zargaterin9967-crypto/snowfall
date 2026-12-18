"""Кинематографичные субтитры и диалоговая плашка.

Один класс обслуживает две задачи:
- катсцена: чёрные полосы, нижняя плашка и подсказка «пропустить»;
- разговор с NPC: та же плашка без полос и отдельная строка-приглашение.

Все элементы лежат в fixed-бинах ниже ``UI_OVERLAY``, чтобы затемнение
перехода могло перекрыть их целиком.
"""

from __future__ import annotations

from typing import Any

from direct.gui.OnscreenImage import OnscreenImage
from direct.gui.OnscreenText import OnscreenText

from snowfall.core.app.services import Services
from snowfall.core.ui import theme

__all__ = ["StoryOverlay"]

_BAR_BIN = theme.UI_OVERLAY - 30
_PANEL_BIN = theme.UI_OVERLAY - 29
_TEXT_BIN = theme.UI_OVERLAY - 28
_HINT_BIN = theme.UI_OVERLAY - 27
_PROMPT_BIN = theme.UI_OVERLAY - 26


class StoryOverlay:
    def __init__(self, services: Services, *, cinematic: bool = False) -> None:
        self.services = services
        self.cinematic = cinematic
        self._nodes: list[Any] = []
        self._main: list[Any] = []
        self._visible = False
        self._has_caption = False
        self._hint_text = ""
        self._prompt_text: str | None = None

        aspect = services.base.aspect2d
        full = theme.fullscreen_scale(services.base)
        font = services.font
        bold = services.font_bold

        if cinematic:
            for index, y in enumerate((0.915, -0.915)):
                bar = self._image(
                    aspect,
                    pos=(0.0, y),
                    scale=(full[0], 0.086),
                    color=(0.004, 0.010, 0.026, 0.97),
                    name=f"story-bar-{index}",
                    bin_number=_BAR_BIN,
                )
                self._main.append(bar)
            panel_y = -0.665
            panel_half = 0.140
            line_y = panel_y + panel_half
            speaker_y = -0.565
            body_y = -0.655
            hint_y = -0.925
        else:
            panel_y = -0.735
            panel_half = 0.145
            line_y = panel_y + panel_half
            speaker_y = -0.632
            body_y = -0.722
            hint_y = -0.930

        panel = self._image(
            aspect,
            pos=(0.0, panel_y),
            scale=(full[0], panel_half),
            color=(0.020, 0.042, 0.085, 0.84),
            name="story-panel",
            bin_number=_PANEL_BIN,
        )
        self._main.append(panel)
        divider = self._image(
            aspect,
            pos=(0.0, line_y),
            scale=(full[0], 0.0018),
            color=(*theme.ICE, 0.42),
            name="story-divider",
            bin_number=_PANEL_BIN,
        )
        self._main.append(divider)

        self._speaker = theme.make_text(
            aspect,
            bold,
            "",
            pos=(0.0, speaker_y),
            scale=0.036,
            color=(*theme.GOLD, 0.96),
            shadow=(0.004, 0.010, 0.025, 0.95),
            name="story-speaker",
            bin_number=_TEXT_BIN,
        )
        self._body = theme.make_text(
            aspect,
            font,
            "",
            pos=(0.0, body_y),
            scale=0.050 if cinematic else 0.046,
            color=(*theme.FROST, 0.98),
            shadow=(0.004, 0.012, 0.03, 0.95),
            name="story-body",
            bin_number=_TEXT_BIN,
        )
        self._hint = theme.make_text(
            aspect,
            font,
            "",
            pos=(0.0, hint_y),
            scale=0.028,
            color=(*theme.muted(0.72), 0.92),
            shadow=(0.003, 0.008, 0.02, 0.9),
            name="story-hint",
            bin_number=_HINT_BIN,
        )
        self._main.extend((self._speaker, self._body, self._hint))
        self._nodes.extend((self._speaker, self._body, self._hint))

        self._prompt: OnscreenText | None = None
        if not cinematic:
            self._prompt = theme.make_text(
                aspect,
                bold,
                "",
                pos=(0.0, -0.925),
                scale=0.036,
                color=(*theme.FROST, 0.96),
                shadow=(0.005, 0.012, 0.03, 0.95),
                name="story-prompt",
                bin_number=_PROMPT_BIN,
            )
            self._prompt.hide()
            self._nodes.append(self._prompt)

        self._apply()

    def _image(
        self,
        parent: Any,
        *,
        pos: tuple[float, float],
        scale: tuple[float, float],
        color: tuple[float, float, float, float],
        name: str,
        bin_number: int,
    ) -> OnscreenImage:
        image = theme.make_image(
            parent,
            theme.solid_texture(),
            pos=pos,
            scale=scale,
            color=color,
            name=name,
            bin_number=bin_number,
        )
        self._nodes.append(image)
        return image

    # --- содержимое ---------------------------------------------------------

    def set_caption(self, speaker: str, text: str) -> None:
        speaker = speaker.strip()
        self._speaker.setText(speaker)
        self._body.setText(text)
        self._has_caption = bool(text.strip())
        self._apply()

    def set_hint(self, text: str) -> None:
        self._hint_text = text.strip()
        self._hint.setText(self._hint_text)
        self._apply()

    def set_prompt(self, text: str | None) -> None:
        self._prompt_text = text.strip() if text else None
        if self._prompt is None:
            return
        self._prompt.setText(self._prompt_text or "")
        self._apply()

    def show(self) -> None:
        self._visible = True
        self._apply()

    def hide(self) -> None:
        self._visible = False
        self._apply()

    def _apply(self) -> None:
        caption_visible = self._visible and self._has_caption
        for node in self._main:
            if node is self._hint:
                node.show() if caption_visible and self._hint_text else node.hide()
            else:
                node.show() if caption_visible else node.hide()
        if self._prompt is not None:
            prompt_visible = (
                not self.cinematic
                and not self._visible
                and self._prompt_text is not None
            )
            self._prompt.show() if prompt_visible else self._prompt.hide()

    def destroy(self) -> None:
        # _nodes хранит все виджеты, включая тексты: иначе они остаются
        # висеть поверх следующей сцены или меню после смены состояния.
        for node in self._nodes:
            node.destroy()
        self._nodes.clear()
        self._main.clear()
        self._prompt = None
