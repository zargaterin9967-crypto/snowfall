"""Стеклянный HUD: часы истории, возвращённые минуты и подсказка.

Верхний левый угол занимает компактная «капсула» из того же матового
стекла, что меню и модалки: иконка часов, текущее время на башне,
счётчик минут и двенадцать золотых сегментов-делений. Всё лежит в
fixed-бинах ниже ``theme.UI_OVERLAY``, поэтому катсцены, пауза и экран
победы перекрывают HUD целиком, а не спорят с ним за пиксели.
"""

from __future__ import annotations

from typing import Any

from direct.gui.OnscreenImage import OnscreenImage
from panda3d.core import NodePath, TextNode

from snowfall.core.ui import theme

__all__ = ["Hud"]

_PANEL_WIDTH = 1.18
_PANEL_HEIGHT = 0.225
_MARGIN = 0.055
_UPDATE_INTERVAL = 0.08
_EMPTY_SEGMENT = (0.42, 0.62, 0.86, 0.20)
_FILLED_SEGMENT = (*theme.GOLD, 0.96)


class Hud:
    def __init__(
        self,
        base: Any,
        font: Any | None = None,
        font_bold: Any | None = None,
    ) -> None:
        self._base = base
        self._font = font
        self._font_bold = font_bold if font_bold is not None else font
        self._root = NodePath("hud")
        self._root.reparent_to(base.aspect2d)
        self._nodes: list[Any] = []
        self._segments: list[OnscreenImage] = []
        self._segment_count = 0
        self._timer = 0.0
        self._last_key: tuple[Any, ...] | None = None
        self._visible = True

        aspect = self._aspect()
        left = -aspect + _MARGIN
        top = 1.0 - _MARGIN
        cx = left + _PANEL_WIDTH * 0.5
        cz = top - _PANEL_HEIGHT * 0.5
        self._cx = cx
        self._cz = cz
        self._seg_left = cx + 0.010
        self._seg_right = cx + 0.515
        self._seg_y = cz + 0.006

        panel = theme.make_image(
            self._root,
            theme.hud_panel_texture(),
            pos=(cx, cz),
            scale=(_PANEL_WIDTH * 0.5, _PANEL_HEIGHT * 0.5),
            name="hud-panel",
            bin_number=theme.UI_BIN,
        )
        icon = theme.make_image(
            self._root,
            theme.clock_icon_texture(),
            pos=(cx - 0.495, cz + 0.008),
            scale=(0.073, 0.073),
            color=(1.0, 1.0, 1.0, 0.98),
            name="hud-clock-icon",
            bin_number=theme.UI_BIN + 1,
        )
        self._time = theme.make_text(
            self._root,
            self._font_bold,
            "--:--",
            pos=(cx - 0.400, cz + 0.004),
            scale=0.058,
            color=(*theme.FROST, 1.0),
            shadow=(0.004, 0.010, 0.026, 0.95),
            align=TextNode.ALeft,
            name="hud-time",
            bin_number=theme.UI_BIN + 2,
            may_change=True,
        )
        divider = theme.make_image(
            self._root,
            theme.solid_texture(),
            pos=(cx - 0.190, cz + 0.010),
            scale=(0.0016, 0.052),
            color=(*theme.ICE, 0.34),
            name="hud-divider",
            bin_number=theme.UI_BIN + 1,
        )
        label = theme.make_text(
            self._root,
            self._font,
            "МИНУТЫ",
            pos=(cx - 0.160, cz + 0.058),
            scale=0.0225,
            color=(*theme.muted(0.82), 0.94),
            shadow=(0.003, 0.008, 0.02, 0.9),
            align=TextNode.ALeft,
            name="hud-minutes-label",
            bin_number=theme.UI_BIN + 2,
        )
        self._counter = theme.make_text(
            self._root,
            self._font_bold,
            "0 / 12",
            pos=(cx - 0.160, cz - 0.022),
            scale=0.051,
            color=(*theme.GOLD, 1.0),
            shadow=(0.004, 0.010, 0.026, 0.95),
            align=TextNode.ALeft,
            name="hud-counter",
            bin_number=theme.UI_BIN + 2,
            may_change=True,
        )
        self._hint = theme.make_text(
            self._root,
            self._font,
            "",
            pos=(cx - 0.400, cz - 0.074),
            scale=0.023,
            color=(*theme.muted(0.78), 0.94),
            shadow=(0.003, 0.008, 0.02, 0.92),
            align=TextNode.ALeft,
            name="hud-hint",
            bin_number=theme.UI_BIN + 2,
            may_change=True,
        )
        # Совместимость с инструментами проверки видимости HUD.
        self._text = self._counter
        self._nodes = [
            panel,
            icon,
            self._time,
            divider,
            label,
            self._counter,
            self._hint,
        ]

    # --- геометрия -----------------------------------------------------------

    def _aspect(self) -> float:
        try:
            return max(1.0, float(self._base.get_aspect_ratio()))
        except (AttributeError, TypeError, ValueError):
            return 16.0 / 9.0

    def _build_segments(self, total: int) -> None:
        for segment in self._segments:
            segment.remove_node()
        self._segments.clear()
        self._segment_count = max(0, total)
        if self._segment_count <= 0:
            return
        gap = 0.007
        count = self._segment_count
        span = self._seg_right - self._seg_left
        width = max(0.008, (span - gap * (count - 1)) / count)
        half_height = 0.027
        for index in range(count):
            x = self._seg_left + width * 0.5 + index * (width + gap)
            segment = theme.make_image(
                self._root,
                theme.hud_pill_texture(),
                pos=(x, self._seg_y),
                scale=(width * 0.5, half_height),
                color=_EMPTY_SEGMENT,
                name=f"hud-segment-{index}",
                bin_number=theme.UI_BIN + 1,
            )
            self._segments.append(segment)

    # --- обновление ----------------------------------------------------------

    def update(
        self,
        dt: float,
        *,
        snowflakes: int,
        total: int,
        fps: float,
        hint: str = "",
        elapsed: float | None = None,
        clock: str | None = None,
    ) -> None:
        del fps
        self._timer += dt
        key = (clock, snowflakes, total, hint, elapsed if clock is None else None)
        if key == self._last_key and self._timer < _UPDATE_INTERVAL:
            return
        self._timer = 0.0
        self._last_key = key

        if total != self._segment_count:
            self._build_segments(total)
        for index, segment in enumerate(self._segments):
            filled = index < snowflakes
            segment.set_color(
                _FILLED_SEGMENT if filled else _EMPTY_SEGMENT
            )

        if clock is not None:
            self._time.setText(clock)
        elif elapsed is not None:
            minutes = int(elapsed) // 60
            seconds = int(elapsed) % 60
            self._time.setText(f"{minutes:02d}:{seconds:02d}")
        else:
            self._time.setText("--:--")
        self._counter.setText(f"{snowflakes} / {total}")
        self._hint.setText(hint)
        if hint:
            self._hint.show()
        else:
            self._hint.hide()

    def set_visible(self, visible: bool) -> None:
        self._visible = visible
        for node in self._nodes:
            node.show() if visible else node.hide()
        for segment in self._segments:
            segment.show() if visible else segment.hide()
        # Подсказка могла быть скрыта, пока HUD выключен: не показываем
        # пустую строку после возврата.
        if visible and self._last_key is not None and not self._last_key[3]:
            self._hint.hide()

    def destroy(self) -> None:
        for segment in self._segments:
            if not segment.is_empty():
                segment.remove_node()
        self._segments.clear()
        for node in self._nodes:
            if hasattr(node, "destroy"):
                node.destroy()
            elif not node.is_empty():
                node.remove_node()
        self._nodes.clear()
        if not self._root.is_empty():
            self._root.remove_node()
