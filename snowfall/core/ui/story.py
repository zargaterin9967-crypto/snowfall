"""Кинематографичные субтитры и диалоговая сцена.

Один класс обслуживает две задачи:
- катсцена: чёрные полосы, нижняя плашка и подсказка «пропустить»;
- разговор с NPC: нижний кинематографичный градиент без коробки, крупное
  имя с ролью и золотым акцентом, читаемый текст реплики, счётчик реплик
  и подсказки-клавиши (keycaps), плюс строка-приглашение «[E] поговорить».

Все элементы лежат в fixed-бинах ниже ``UI_OVERLAY``, чтобы затемнение
перехода могло перекрыть их целиком.
"""

from __future__ import annotations

from typing import Any

from direct.gui.OnscreenImage import OnscreenImage
from direct.gui.OnscreenText import OnscreenText
from panda3d.core import TextNode

from snowfall.core.app.services import Services
from snowfall.core.ui import theme

__all__ = ["StoryOverlay"]

_BAR_BIN = theme.UI_OVERLAY - 30
_PANEL_BIN = theme.UI_OVERLAY - 29
_DETAIL_BIN = theme.UI_OVERLAY - 28
_PLATE_BIN = theme.UI_OVERLAY - 27
_TEXT_BIN = theme.UI_OVERLAY - 26
_HINT_BIN = theme.UI_OVERLAY - 25
_PROMPT_BIN = theme.UI_OVERLAY - 24

# --- геометрия диалоговой сцены (координаты aspect2d) ----------------------
_MARGIN = 0.14
_NAME_Y = -0.610
_RULE_Y = -0.664
_BODY_Y = -0.730
_HINT_Y = -0.922
_SPEAKER_SCALE = 0.060
_ROLE_SCALE = 0.034
_BODY_SCALE = 0.054
_LABEL_SCALE = 0.036
_PROGRESS_SCALE = 0.034

# (id, подпись клавиши, ширина капсулы, масштаб текста)
_KEYS = (
    ("advance", "E", 0.068, 0.036),
    ("advance", "Space", 0.164, 0.031),
    ("close", "Esc", 0.102, 0.031),
)
_KEY_HEIGHT = 0.056
_KEY_BOTTOM = _HINT_Y - 0.008
_KEY_CENTER_Y = _KEY_BOTTOM + _KEY_HEIGHT * 0.5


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
        self._progress: OnscreenText | None = None
        self._progress_tick: OnscreenImage | None = None
        self._progress_text = ""
        self._role: OnscreenText | None = None
        self._role_sep: OnscreenImage | None = None
        self._role_active = False
        self._key_caps: list[OnscreenImage] = []
        self._key_texts: list[OnscreenText] = []
        self._key_labels: list[OnscreenText] = []
        self._advance_label: OnscreenText | None = None
        self._close_label: OnscreenText | None = None
        self._prompt_key: OnscreenImage | None = None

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
            panel = self._image(
                aspect,
                pos=(0.0, panel_y),
                scale=(full[0], panel_half),
                color=(0.020, 0.042, 0.085, 0.84),
                name="story-panel",
                bin_number=_PANEL_BIN,
            )
            divider_scale = full[0]
            body_scale = 0.050
            body_wrap: float | None = None
            speaker_align = TextNode.ACenter
            body_align = TextNode.ACenter
            hint_align = TextNode.ACenter
            speaker_pos = (0.0, speaker_y)
            body_pos = (0.0, body_y)
            hint_pos = (0.0, hint_y)
            self._main.append(panel)
            divider = theme.make_image(
                aspect,
                theme.solid_texture(),
                pos=(0.0, line_y),
                scale=(divider_scale, 0.0018),
                color=(*theme.ICE, 0.42),
                name="story-divider",
                bin_number=_PANEL_BIN,
            )
            self._nodes.append(divider)
            self._main.append(divider)
        else:
            # Кинематографичный нижний градиент вместо коробки: сцена и
            # персонажи остаются открытыми, а текст читается на любом фоне.
            visible_aspect = max(1.0, float(services.base.get_aspect_ratio()))
            half_width = max(1.24, visible_aspect * 0.90)
            content_left = -half_width + _MARGIN
            content_right = half_width - _MARGIN

            backdrop = theme.make_image(
                aspect,
                theme.dialogue_backdrop_texture(),
                pos=(0.0, -0.64),
                scale=(visible_aspect + 0.08, 0.36),
                name="story-backdrop",
                bin_number=_PANEL_BIN,
            )
            self._nodes.append(backdrop)
            self._main.append(backdrop)

            # Золотая снежинка + крупное имя + роль мелкими капителями.
            snowflake = theme.make_image(
                aspect,
                theme.snowflake_texture(),
                pos=(content_left + 0.032, _NAME_Y + 0.004),
                scale=(0.036, 0.036),
                color=(*theme.GOLD, 0.98),
                name="story-mark",
                bin_number=_DETAIL_BIN,
            )
            self._nodes.append(snowflake)
            self._main.append(snowflake)

            self._role_sep = theme.make_image(
                aspect,
                theme.solid_texture(),
                pos=(content_left + 0.2, _NAME_Y + 0.004),
                scale=(0.0024, 0.030),
                color=(*theme.ICE, 0.62),
                name="story-role-sep",
                bin_number=_DETAIL_BIN,
            )
            self._nodes.append(self._role_sep)
            self._main.append(self._role_sep)

            self._role = theme.make_text(
                aspect,
                font,
                "",
                pos=(content_left + 0.2, _NAME_Y + 0.004),
                scale=_ROLE_SCALE,
                color=(*theme.FROST, 0.94),
                shadow=(0.004, 0.010, 0.025, 0.90),
                align=TextNode.ALeft,
                may_change=True,
                name="story-role",
                bin_number=_TEXT_BIN,
            )
            self._nodes.append(self._role)
            self._main.append(self._role)

            # Тонкая линия под шапкой: длинная холодная и короткий золотой акцент.
            rule = theme.make_image(
                aspect,
                theme.solid_texture(),
                pos=(0.0, _RULE_Y),
                scale=((content_right - content_left) * 0.5, 0.0011),
                color=(*theme.ICE, 0.22),
                name="story-rule",
                bin_number=_DETAIL_BIN,
            )
            self._nodes.append(rule)
            self._main.append(rule)
            rule_accent = theme.make_image(
                aspect,
                theme.solid_texture(),
                pos=(content_left + 0.26, _RULE_Y),
                scale=(0.26, 0.0024),
                color=(*theme.GOLD, 0.88),
                name="story-rule-accent",
                bin_number=_DETAIL_BIN,
            )
            self._nodes.append(rule_accent)
            self._main.append(rule_accent)

            # Счётчик реплик внизу слева с золотой засечкой.
            self._progress_tick = theme.make_image(
                aspect,
                theme.solid_texture(),
                pos=(content_left + 0.004, _HINT_Y + 0.003),
                scale=(0.0026, 0.019),
                color=(*theme.GOLD, 0.92),
                name="story-progress-tick",
                bin_number=_DETAIL_BIN,
            )
            self._nodes.append(self._progress_tick)
            self._main.append(self._progress_tick)
            self._progress_tick.hide()
            self._progress = theme.make_text(
                aspect,
                font,
                "",
                pos=(content_left + 0.026, _HINT_Y),
                scale=_PROGRESS_SCALE,
                color=(*theme.FROST, 0.80),
                shadow=(0.003, 0.008, 0.02, 0.9),
                align=TextNode.ALeft,
                may_change=True,
                name="story-progress",
                bin_number=_HINT_BIN,
            )
            self._progress.hide()
            self._main.append(self._progress)
            self._nodes.append(self._progress)

            # Подсказки-клавиши: [E] [Space] далее   [Esc] закрыть.
            for key_id, key_text, key_width, key_scale in _KEYS:
                cap = theme.make_image(
                    aspect,
                    theme.keycap_texture(),
                    pos=(content_right, _KEY_CENTER_Y),
                    scale=(key_width * 0.5, _KEY_HEIGHT * 0.5),
                    name=f"story-key-{key_id}",
                    bin_number=_PLATE_BIN,
                )
                cap.hide()
                self._nodes.append(cap)
                self._main.append(cap)
                self._key_caps.append(cap)
                label = theme.make_text(
                    aspect,
                    bold,
                    key_text,
                    pos=(content_right, _KEY_CENTER_Y - 0.011),
                    scale=key_scale,
                    color=(0.030, 0.070, 0.145, 1.0),
                    shadow=(0.0, 0.0, 0.0, 0.0),
                    align=TextNode.ACenter,
                    may_change=True,
                    name=f"story-key-text-{key_id}",
                    bin_number=_TEXT_BIN,
                )
                label.hide()
                self._nodes.append(label)
                self._main.append(label)
                self._key_texts.append(label)
            self._advance_label = theme.make_text(
                aspect,
                font,
                "",
                pos=(content_right, _HINT_Y),
                scale=_LABEL_SCALE,
                color=(*theme.FROST, 0.86),
                shadow=(0.003, 0.008, 0.02, 0.9),
                align=TextNode.ALeft,
                may_change=True,
                name="story-advance-label",
                bin_number=_HINT_BIN,
            )
            self._close_label = theme.make_text(
                aspect,
                font,
                "",
                pos=(content_right, _HINT_Y),
                scale=_LABEL_SCALE,
                color=(*theme.FROST, 0.86),
                shadow=(0.003, 0.008, 0.02, 0.9),
                align=TextNode.ALeft,
                may_change=True,
                name="story-close-label",
                bin_number=_HINT_BIN,
            )
            for label in (self._advance_label, self._close_label):
                label.hide()
                self._nodes.append(label)
                self._main.append(label)
                self._key_labels.append(label)

            body_scale = _BODY_SCALE
            body_wrap = max(20.0, (content_right - content_left) / body_scale)
            speaker_align = TextNode.ALeft
            body_align = TextNode.ALeft
            hint_align = TextNode.ALeft
            speaker_pos = (content_left + 0.076, _NAME_Y)
            body_pos = (content_left, _BODY_Y)
            hint_pos = (0.0, _HINT_Y)

        self._speaker = theme.make_text(
            aspect,
            bold,
            "",
            pos=speaker_pos,
            scale=_SPEAKER_SCALE if not cinematic else 0.036,
            color=(*theme.GOLD, 0.98),
            shadow=(0.005, 0.012, 0.03, 0.95 if not cinematic else 0.95),
            align=speaker_align,
            may_change=True,
            name="story-speaker",
            bin_number=_TEXT_BIN,
        )
        self._body = theme.make_text(
            aspect,
            font,
            "",
            pos=body_pos,
            scale=body_scale,
            color=(*theme.FROST, 0.98),
            shadow=(0.005, 0.014, 0.035, 0.96),
            align=body_align,
            wordwrap=body_wrap,
            may_change=True,
            name="story-body",
            bin_number=_TEXT_BIN,
        )
        self._hint = theme.make_text(
            aspect,
            font,
            "",
            pos=hint_pos,
            scale=0.028,
            color=(*theme.FROST, 0.86),
            shadow=(0.003, 0.008, 0.02, 0.9),
            align=hint_align,
            may_change=True,
            name="story-hint",
            bin_number=_HINT_BIN,
        )
        self._main.extend((self._speaker, self._body, self._hint))
        self._nodes.extend((self._speaker, self._body, self._hint))

        self._prompt: OnscreenText | None = None
        if not cinematic:
            self._prompt_key = theme.make_image(
                aspect,
                theme.keycap_texture(),
                pos=(0.0, -0.925),
                scale=(0.031, 0.029),
                name="story-prompt-key",
                bin_number=_PLATE_BIN,
            )
            prompt_key_text = theme.make_text(
                aspect,
                bold,
                "E",
                pos=(0.0, -0.936),
                scale=0.032,
                color=(0.030, 0.070, 0.145, 1.0),
                shadow=(0.0, 0.0, 0.0, 0.0),
                align=TextNode.ACenter,
                may_change=True,
                name="story-prompt-key-text",
                bin_number=_TEXT_BIN,
            )
            self._prompt_key_text = prompt_key_text
            for node in (self._prompt_key, prompt_key_text):
                node.hide()
                self._nodes.append(node)
            self._prompt = theme.make_text(
                aspect,
                bold,
                "",
                pos=(0.0, -0.926),
                scale=0.036,
                color=(*theme.FROST, 0.96),
                shadow=(0.005, 0.012, 0.03, 0.95),
                align=TextNode.ALeft,
                may_change=True,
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

    @staticmethod
    def _text_width(node: OnscreenText, scale: float, fallback_chars: int) -> float:
        try:
            width = float(node.node().get_width()) * scale
        except Exception:  # pragma: no cover - защита от неожиданного API
            width = 0.0
        if width <= 0.0:
            width = fallback_chars * scale * 0.56
        return width

    def _content_edges(self) -> tuple[float, float]:
        visible_aspect = max(1.0, float(self.services.base.get_aspect_ratio()))
        half_width = max(1.24, visible_aspect * 0.90)
        return -half_width + _MARGIN, half_width - _MARGIN

    # --- раскладка ----------------------------------------------------------

    def _layout_name_row(self, speaker: str, role: str) -> None:
        if self.cinematic or self._role is None or self._role_sep is None:
            self._speaker.setText(speaker)
            return
        left, _right = self._content_edges()
        name = speaker.strip().upper()
        role_text = role.strip().upper()
        self._speaker.setText(name)
        self._speaker.setTextPos(left + 0.076, _NAME_Y)
        name_width = self._text_width(self._speaker, _SPEAKER_SCALE, len(name))
        sep_x = left + 0.076 + name_width + 0.028
        self._role_active = bool(role_text)
        self._role.setText(role_text)
        self._role.setTextPos(sep_x + 0.030, _NAME_Y + 0.004)
        self._role_sep.set_pos(sep_x, 0.0, _NAME_Y + 0.004)
        self._role_sep.set_scale(0.0024, 1.0, 0.030)

    def _layout_hints(self) -> None:
        if self.cinematic or self._advance_label is None or self._close_label is None:
            return
        _left, right = self._content_edges()
        advance_text = self._advance_label.getText()
        close_text = self._close_label.getText()
        w_advance = self._text_width(
            self._advance_label, _LABEL_SCALE, len(advance_text)
        )
        w_close = self._text_width(self._close_label, _LABEL_SCALE, len(close_text))

        gap_key_label = 0.022
        gap_keys = 0.014
        gap_clusters = 0.17
        widths = [spec[2] for spec in _KEYS]
        total = (
            widths[0]
            + gap_keys
            + widths[1]
            + gap_key_label
            + w_advance
            + gap_clusters
            + widths[2]
            + gap_key_label
            + w_close
        )
        x = right - total

        def place_cap(index: int, left_x: float) -> None:
            width = widths[index]
            self._key_caps[index].set_pos(left_x + width * 0.5, 0.0, _KEY_CENTER_Y)
            self._key_caps[index].set_scale(width * 0.5, 1.0, _KEY_HEIGHT * 0.5)
            self._key_texts[index].setTextPos(
                left_x + width * 0.5, _KEY_CENTER_Y - 0.011
            )

        place_cap(0, x)
        x += widths[0] + gap_keys
        place_cap(1, x)
        x += widths[1] + gap_key_label
        self._advance_label.setTextPos(x, _HINT_Y)
        x += w_advance + gap_clusters
        place_cap(2, x)
        x += widths[2] + gap_key_label
        self._close_label.setTextPos(x, _HINT_Y)

    def _layout_prompt(self, text: str) -> None:
        if self._prompt is None or self._prompt_key is None:
            return
        self._prompt.setText(text)
        width_text = self._text_width(self._prompt, 0.036, len(text))
        key_w = 0.062
        gap = 0.024
        total = key_w + gap + width_text
        start = -total * 0.5
        self._prompt_key.set_pos(start + key_w * 0.5, 0.0, -0.925)
        self._prompt_key.set_scale(key_w * 0.5, 1.0, 0.029)
        self._prompt_key_text.setTextPos(start + key_w * 0.5, -0.936)
        self._prompt.setTextPos(start + key_w + gap, -0.928)

    # --- содержимое ---------------------------------------------------------

    def set_caption(self, speaker: str, text: str) -> None:
        self._layout_name_row(speaker, "")
        self._body.setText(text)
        self._has_caption = bool(text.strip())
        self._apply()

    def set_dialogue(
        self,
        name: str,
        role: str,
        text: str,
        *,
        index: int,
        total: int,
    ) -> None:
        """Реплика NPC: имя с профессией, прогресс и подсказка управления."""
        self._layout_name_row(name, role)
        self._body.setText(text)
        self._has_caption = bool(text.strip())
        total = max(1, int(total))
        index = max(0, min(int(index), total - 1))
        self._progress_text = f"{index + 1} / {total}" if total > 1 else ""
        if self._progress is not None:
            self._progress.setText(self._progress_text)
        last = index + 1 >= total
        advance_word = "завершить" if last else "далее"
        self._hint_text = (
            f"E / Space — {advance_word}     Esc — закрыть"
        )
        if self._advance_label is not None:
            self._advance_label.setText(advance_word)
        if self._close_label is not None:
            self._close_label.setText("закрыть")
        self._layout_hints()
        self._apply()

    def set_hint(self, text: str) -> None:
        self._hint_text = text.strip()
        self._hint.setText(self._hint_text)
        self._apply()

    def set_prompt(self, text: str | None) -> None:
        self._prompt_text = text.strip() if text else None
        if self._prompt is None:
            return
        label = self._prompt_text or ""
        if label.startswith("E — "):
            label = label[4:]
        self._layout_prompt(label)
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
                visible = (
                    caption_visible and bool(self._hint_text)
                    if self.cinematic
                    else False
                )
            elif node is self._progress or node is self._progress_tick:
                visible = caption_visible and bool(self._progress_text)
            elif node is self._role or node is self._role_sep:
                visible = caption_visible and self._role_active
            elif node in self._key_caps or node in self._key_texts or node in self._key_labels:
                visible = caption_visible and bool(self._hint_text)
            else:
                visible = caption_visible
            node.show() if visible else node.hide()
        if self._prompt is not None:
            prompt_visible = (
                not self.cinematic
                and not self._visible
                and self._prompt_text is not None
            )
            for node in (self._prompt, self._prompt_key, self._prompt_key_text):
                if node is not None:
                    node.show() if prompt_visible else node.hide()

    def destroy(self) -> None:
        # _nodes хранит все виджеты, включая тексты: иначе они остаются
        # висеть поверх следующей сцены или меню после смены состояния.
        for node in self._nodes:
            node.destroy()
        self._nodes.clear()
        self._main.clear()
        self._key_caps.clear()
        self._key_texts.clear()
        self._key_labels.clear()
        self._prompt = None
        self._prompt_key = None
        self._progress = None
        self._progress_tick = None
        self._role = None
        self._role_sep = None
        self._advance_label = None
        self._close_label = None
