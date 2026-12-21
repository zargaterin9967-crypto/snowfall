"""Интро разработчика и главное меню «Снегопада».

Экран меню — это не набор голых OnscreenText, а маленькая сцена: живой
заснеженный двор, стеклянная панель, крупный логотип и кнопки Kenney.
Интро показывается один раз при запуске; его можно пропустить.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from direct.gui import DirectGuiGlobals as DGG
from direct.gui.DirectButton import DirectButton
from direct.gui.OnscreenImage import OnscreenImage
from direct.gui.OnscreenText import OnscreenText
from panda3d.core import TextNode, TransparencyAttrib

from snowfall.core.app.services import Services
from snowfall.core.app.states import AppState
from snowfall.core.audio.sfx import Sfx
from snowfall.core.camera.fov import apply_base_fov
from snowfall.core.ui import theme
from snowfall.core.ui.branding import load_branding
from snowfall.modes.platformer.menu_scene import MenuBackdrop

__all__ = ["DeveloperIntroState", "MainMenuState"]

_BUTTON_WIDTH = 0.62
_BUTTON_HEIGHT = 0.128
_BUTTON_STEP = 0.155


def _style_glass_button(button: DirectButton) -> None:
    """Включить альфа-смешивание для скруглённой процедурной текстуры.

    PGFrame рисует текстуру кнопки без прозрачности, если на узле нет
    ``TransparencyAttrib.MAlpha``: прозрачные углы стекла превращаются в
    чёрные квадраты. Свойство ставится и на сам виджет, и на состояния,
    потому что DirectGUI держит их дочерними NodePath.
    """
    button.set_transparency(TransparencyAttrib.MAlpha)
    for state_node in getattr(button, "stateNodePath", ()):
        state_node.set_transparency(TransparencyAttrib.MAlpha)


class _MenuButton:
    def __init__(
        self,
        state: MainMenuState,
        index: int,
        label: str,
        command: Callable[[], None],
        *,
        pos: tuple[float, float],
        width: float = _BUTTON_WIDTH,
        height: float = _BUTTON_HEIGHT,
        text_scale: float = 0.052,
    ) -> None:
        self.index = index
        self.state = state
        self.button = DirectButton(
            parent=state.services.base.aspect2d,
            text=label,
            text_font=state.services.font_bold,
            text_align=TextNode.ACenter,
            text_scale=text_scale,
            text_pos=(0.0, -0.017),
            text_fg=(*theme.FROST, 0.96),
            text_shadow=(0.005, 0.015, 0.035, 0.92),
            frameSize=(-width * 0.5, width * 0.5, -height * 0.5, height * 0.5),
            frameTexture=state.button_textures,
            frameColor=(1.0, 1.0, 1.0, 1.0),
            relief=DGG.FLAT,
            borderWidth=(0.0, 0.0),
            pressEffect=0,
            pos=(pos[0], 0.0, pos[1]),
            command=command,
        )
        self.button.set_name(f"menu-button-{index}")
        self.button.set_bin("fixed", theme.UI_BIN + 2)
        _style_glass_button(self.button)
        # DirectGUI добавляет свои аргументы к extraArgs; замыкание фиксирует
        # индекс кнопки и не зависит от порядка event-параметров.
        self.button.bind(DGG.ENTER, lambda _event, i=index: state._on_hover(i))

    def set_selected(self, selected: bool) -> None:
        if selected:
            self.button["frameTexture"] = self.state.button_textures_selected
            self.button["frameColor"] = (1.0, 1.0, 1.0, 1.0)
            self.button["text_fg"] = (1.0, 1.0, 1.0, 1.0)
        else:
            self.button["frameTexture"] = self.state.button_textures
            self.button["frameColor"] = (1.0, 1.0, 1.0, 0.94)
            self.button["text_fg"] = (*theme.FROST, 0.90)
        self.button.set_scale(1.028 if selected else 1.0)

    def hide(self) -> None:
        self.button.hide()

    def show(self) -> None:
        self.button.show()

    def destroy(self) -> None:
        self.button.destroy()


class DeveloperIntroState(AppState):
    """Короткая заставка «Snowfall Studio представляет…»."""

    name = "intro"

    _STUDIO_TIME = 2.6
    _TITLE_TIME = 4.0
    _FADE_IN = 0.55
    _FADE_OUT = 0.45

    def __init__(self, services: Services) -> None:
        super().__init__(services)
        self.branding = load_branding(services.config.content_dir / "ui" / "branding.json")
        self._backdrop: MenuBackdrop | None = None
        self._fade: theme.FadeOverlay | None = None
        self._dim: theme.FadeOverlay | None = None
        self._nodes: list[Any] = []
        self._phase = "studio"
        self._phase_time = 0.0
        self._closing = False
        self._close_time = 0.0
        self._done = False

    def enter(self) -> None:
        self.services.actions.set_enabled(True)
        self.services.actions.clear()
        apply_base_fov(self.services.base, 72.0)
        self._backdrop = MenuBackdrop(self.services)
        self._dim = theme.FadeOverlay(
            self.services.base,
            color=(0.0, 0.012, 0.03),
            alpha=0.82,
            bin_number=theme.UI_BACK + 4,
        )
        self._show_studio()
        self._fade = theme.FadeOverlay(self.services.base, alpha=1.0)
        self.services.base.accept("enter", self.skip)
        self.services.base.accept("escape", self.skip)
        self.services.base.accept("mouse1", self.skip)

    def skip(self) -> None:
        if self._done or self._closing:
            return
        self._closing = True
        self._close_time = 0.0

    def _clear_nodes(self) -> None:
        for node in self._nodes:
            if hasattr(node, "destroy"):
                node.destroy()
            else:
                node.remove_node()
        self._nodes.clear()

    def _make_text(
        self,
        text: str,
        pos: tuple[float, float],
        scale: float,
        *,
        bold: bool = False,
        color: tuple[float, float, float, float] = (*theme.FROST, 1.0),
        name: str,
    ) -> OnscreenText:
        node = theme.make_text(
            self.services.base.aspect2d,
            self.services.font_bold if bold else self.services.font,
            text,
            pos=pos,
            scale=scale,
            color=color,
            shadow=(0.010, 0.024, 0.045, 0.98),
            name=name,
        )
        self._nodes.append(node)
        return node

    def _show_studio(self) -> None:
        self._clear_nodes()
        logo = theme.make_image(
            self.services.base.aspect2d,
            self.logo_texture,
            pos=(0.0, 0.32),
            scale=(0.155, 0.155),
            color=(0.72, 0.94, 1.0, 0.98),
            name="studio-logo",
        )
        halo = theme.make_image(
            self.services.base.aspect2d,
            self.logo_texture,
            pos=(0.0, 0.32),
            scale=(0.255, 0.255),
            color=(0.22, 0.62, 1.0, 0.18),
            name="studio-logo-halo",
        )
        self._nodes.extend((halo, logo))
        self._make_text(
            self.branding.developer.upper(),
            (0.0, -0.02),
            0.115,
            bold=True,
            name="studio-name",
        )
        self._make_text(
            self.branding.developer_note.lower(),
            (0.0, -0.15),
            0.045,
            color=(*theme.muted(0.86), 0.96),
            name="studio-note",
        )
        self._make_text(
            "нажмите Space / Enter, чтобы пропустить",
            (0.0, -0.83),
            0.030,
            color=(*theme.muted(0.70), 0.9),
            name="intro-skip",
        )

    def _show_title(self) -> None:
        self._clear_nodes()
        halo = theme.make_image(
            self.services.base.aspect2d,
            self.logo_texture,
            pos=(0.0, 0.47),
            scale=(0.235, 0.235),
            color=(0.24, 0.66, 1.0, 0.20),
            name="title-logo-halo",
        )
        logo = theme.make_image(
            self.services.base.aspect2d,
            self.logo_texture,
            pos=(0.0, 0.47),
            scale=(0.135, 0.135),
            color=(0.72, 0.94, 1.0, 0.98),
            name="title-logo",
        )
        self._nodes.extend((halo, logo))
        self._make_text(
            self.branding.title,
            (0.0, 0.22),
            0.205,
            bold=True,
            name="intro-title",
        )
        self._make_text(
            self.branding.subtitle,
            (0.0, 0.045),
            0.052,
            color=(*theme.FROST, 0.98),
            name="intro-subtitle",
        )
        self._make_text(
            self.branding.tagline,
            (0.0, -0.035),
            0.040,
            color=(*theme.muted(0.86), 0.96),
            name="intro-tagline",
        )
        self._make_text(
            self.branding.developer,
            (0.0, -0.31),
            0.034,
            color=(*theme.muted(0.68), 0.9),
            name="intro-credit",
        )
        self._make_text(
            "Space / Enter — пропустить",
            (0.0, -0.83),
            0.030,
            color=(*theme.muted(0.70), 0.9),
            name="intro-skip",
        )

    @property
    def logo_texture(self) -> Any:
        texture = getattr(self, "_logo_texture", None)
        if texture is None:
            texture = theme.snowflake_texture()
            self._logo_texture = texture
        return texture

    def fixed_update(self, dt: float) -> None:
        if self._done:
            return
        if self._backdrop is not None:
            self._backdrop.fixed_update(dt)

        if self._closing:
            self._close_time += dt
            if self._fade is not None:
                self._fade.set_alpha(min(1.0, self._close_time / 0.35))
            if self._close_time >= 0.35:
                self._done = True
                self._go_menu()
            return

        if self.services.actions.take_pressed("jump"):
            self.skip()
            return

        self._phase_time += dt
        if self._phase == "studio":
            if self._phase_time < self._FADE_IN:
                visible = self._phase_time / self._FADE_IN
            elif self._phase_time < self._STUDIO_TIME:
                visible = 1.0
            else:
                visible = max(0.0, 1.0 - (self._phase_time - self._STUDIO_TIME) / 0.45)
            if self._fade is not None:
                self._fade.set_alpha(1.0 - visible)
            if self._phase_time >= self._STUDIO_TIME + 0.47:
                self._phase = "title"
                self._phase_time = 0.0
                self._show_title()
        elif self._phase == "title":
            if self._phase_time < self._FADE_IN:
                visible = self._phase_time / self._FADE_IN
            elif self._phase_time < self._TITLE_TIME:
                visible = 1.0
            else:
                visible = max(0.0, 1.0 - (self._phase_time - self._TITLE_TIME) / 0.45)
            if self._fade is not None:
                self._fade.set_alpha(1.0 - visible)
            if self._phase_time >= self._TITLE_TIME + 0.48:
                self.skip()

    def _go_menu(self) -> None:
        self.services.machine.replace(MainMenuState(self.services))

    def exit(self) -> None:
        self.services.base.ignore("enter")
        self.services.base.ignore("escape")
        self.services.base.ignore("mouse1")
        self._clear_nodes()
        if self._fade is not None:
            self._fade.destroy()
            self._fade = None
        if self._dim is not None:
            self._dim.destroy()
            self._dim = None
        if self._backdrop is not None:
            self._backdrop.destroy()
            self._backdrop = None
        self.services.actions.clear()


class MainMenuState(AppState):
    """Главное меню с диорамой, озвученным фокусом и справкой."""

    name = "menu"

    def __init__(self, services: Services) -> None:
        super().__init__(services)
        self.branding = load_branding(services.config.content_dir / "ui" / "branding.json")
        self._backdrop: MenuBackdrop | None = None
        self._fade: theme.FadeOverlay | None = None
        self._dim: theme.FadeOverlay | None = None
        self._buttons: list[_MenuButton] = []
        self._nodes: list[Any] = []
        self._modal_nodes: list[Any] = []
        self._modal: str | None = None
        self._selected = 0
        self._time = 0.0
        self._logo_texture: Any | None = None
        self._selector: OnscreenImage | None = None
        self._sfx: Sfx | None = None

    # --- ресурсы ------------------------------------------------------------

    @property
    def logo_texture(self) -> Any:
        if self._logo_texture is None:
            self._logo_texture = theme.snowflake_texture()
        return self._logo_texture

    @property
    def button_textures(self) -> tuple[Any, ...]:
        return theme.button_textures(False)

    @property
    def button_textures_selected(self) -> tuple[Any, ...]:
        return theme.button_textures(True)

    # --- жизненный цикл -----------------------------------------------------

    def enter(self) -> None:
        self.services.actions.set_enabled(True)
        self.services.actions.clear()
        apply_base_fov(self.services.base, 72.0)
        self._backdrop = MenuBackdrop(self.services)
        self._sfx = Sfx(self.services.base, self.services.config.content_dir / "audio")
        self._sfx.play_loop("ambient", volume=0.20)
        self._build_interface()
        self._fade = theme.FadeOverlay(self.services.base, alpha=1.0)
        self.services.base.accept("enter", self._activate)
        self.services.base.accept("escape", self._back)
        self._select(0, focus=False)

    def exit(self) -> None:
        self.services.base.ignore("enter")
        self.services.base.ignore("escape")
        self._close_modal()
        for button in self._buttons:
            button.destroy()
        self._buttons.clear()
        self._destroy_nodes(self._nodes)
        if self._fade is not None:
            self._fade.destroy()
            self._fade = None
        if self._dim is not None:
            self._dim.destroy()
            self._dim = None
        if self._backdrop is not None:
            self._backdrop.destroy()
            self._backdrop = None
        if self._sfx is not None:
            self._sfx.stop_all()
            self._sfx = None
        self.services.actions.clear()

    def _destroy_nodes(self, nodes: list[Any]) -> None:
        for node in nodes:
            if hasattr(node, "destroy"):
                node.destroy()
            elif not node.is_empty():
                node.remove_node()
        nodes.clear()

    # --- интерфейс ----------------------------------------------------------

    def _make_image(
        self,
        texture: Any,
        *,
        pos: tuple[float, float],
        scale: tuple[float, float],
        color: tuple[float, float, float, float] = (1.0, 1.0, 1.0, 1.0),
        name: str,
        bin_number: int = theme.UI_BIN,
    ) -> OnscreenImage:
        image = theme.make_image(
            self.services.base.aspect2d,
            texture,
            pos=pos,
            scale=scale,
            color=color,
            name=name,
            bin_number=bin_number,
        )
        self._nodes.append(image)
        return image

    def _make_text(
        self,
        text: str,
        pos: tuple[float, float],
        scale: float,
        *,
        bold: bool = False,
        color: tuple[float, float, float, float] = (*theme.FROST, 1.0),
        align: TextNode.Alignment = TextNode.ACenter,
        name: str,
        wordwrap: float | None = None,
        bin_number: int = theme.UI_BIN + 1,
        target: list[Any] | None = None,
    ) -> OnscreenText:
        node = theme.make_text(
            self.services.base.aspect2d,
            self.services.font_bold if bold else self.services.font,
            text,
            pos=pos,
            scale=scale,
            color=color,
            align=align,
            shadow=(0.004, 0.012, 0.03, 0.9),
            name=name,
            wordwrap=wordwrap,
            bin_number=bin_number,
        )
        (self._nodes if target is None else target).append(node)
        return node

    def _build_interface(self) -> None:
        full = theme.fullscreen_scale(self.services.base)
        self._make_image(
            theme.vignette_texture(),
            pos=(0.0, 0.0),
            scale=full,
            name="menu-vignette",
            bin_number=theme.UI_BACK,
        )
        self._make_image(
            theme.bottom_fade_texture(),
            pos=(0.0, 0.0),
            scale=full,
            name="menu-bottom-fade",
            bin_number=theme.UI_BACK + 1,
        )
        self._make_image(
            theme.panel_texture(),
            pos=(-0.79, 0.0),
            scale=(0.47, 0.78),
            name="menu-panel",
            bin_number=theme.UI_BACK + 2,
        )

        # Логотип: мягкое свечение + чёткая снежинка.
        self._make_image(
            self.logo_texture,
            pos=(-0.79, 0.635),
            scale=(0.105, 0.105),
            color=(0.20, 0.60, 1.0, 0.16),
            name="menu-logo-halo",
            bin_number=theme.UI_BIN,
        )
        self._make_image(
            self.logo_texture,
            pos=(-0.79, 0.635),
            scale=(0.058, 0.058),
            color=(0.68, 0.92, 1.0, 0.95),
            name="menu-logo",
            bin_number=theme.UI_BIN + 1,
        )
        self._make_text(
            self.branding.title,
            (-0.79, 0.455),
            0.142,
            bold=True,
            name="menu-title",
        )
        self._make_text(
            self.branding.subtitle,
            (-0.79, 0.325),
            0.044,
            color=(*theme.FROST, 0.94),
            name="menu-subtitle",
        )
        self._make_text(
            self.branding.tagline,
            (-0.79, 0.270),
            0.032,
            color=(*theme.muted(0.76), 0.94),
            name="menu-tagline",
        )
        self._make_image(
            theme.solid_texture(),
            pos=(-0.79, 0.225),
            scale=(0.29, 0.002),
            color=(*theme.ICE, 0.46),
            name="menu-divider",
            bin_number=theme.UI_BIN,
        )

        labels = (
            ("ИГРАТЬ", self._start_game),
            ("УПРАВЛЕНИЕ", self._show_controls),
            ("ОБ ИГРЕ", self._show_about),
            ("ВЫХОД", self._quit),
        )
        positions = (0.105, -0.050, -0.205, -0.360)
        for index, ((label, command), y) in enumerate(zip(labels, positions, strict=True)):
            button = _MenuButton(
                self,
                index,
                label,
                command,
                pos=(-0.79, y),
            )
            self._buttons.append(button)

        self._selector = self._make_image(
            self.logo_texture,
            pos=(-1.155, positions[0]),
            scale=(0.026, 0.026),
            color=(0.78, 0.95, 1.0, 0.95),
            name="menu-selector",
            bin_number=theme.UI_BIN + 3,
        )

        self._make_text(
            "W / S или стрелки — выбор   ·   Enter / Space — подтвердить",
            (-0.79, -0.535),
            0.027,
            color=(*theme.muted(0.68), 0.9),
            name="menu-hint",
        )
        self._make_text(
            f"v{self.branding.version}   ·   {self.branding.developer}",
            (-0.79, -0.605),
            0.026,
            color=(*theme.muted(0.54), 0.84),
            name="menu-version",
        )
        self._make_text(
            self.branding.copyright,
            (-0.79, -0.655),
            0.022,
            color=(*theme.muted(0.44), 0.82),
            name="menu-copyright",
        )

    # --- навигация ----------------------------------------------------------

    def _select(self, index: int, *, focus: bool = True) -> None:
        if not self._buttons:
            return
        self._selected = index % len(self._buttons)
        for position, button in enumerate(self._buttons):
            button.set_selected(position == self._selected)
        if self._selector is not None:
            self._selector.set_pos(-1.155, 0.0, self._buttons[self._selected].button.get_pos()[2])
            self._selector.show()
        if focus:
            for position, button in enumerate(self._buttons):
                button.set_selected(position == self._selected)

    def _on_hover(self, index: int) -> None:
        if self._modal is None:
            self._select(index, focus=False)

    def _move(self, direction: int) -> None:
        if not self._buttons or self._modal is not None:
            return
        self._select(self._selected + direction)

    def _activate(self) -> None:
        if self._modal is not None:
            self._close_modal()
            return
        if 0 <= self._selected < len(self._buttons):
            command = (
                self._start_game,
                self._show_controls,
                self._show_about,
                self._quit,
            )[self._selected]
            command()

    def _back(self) -> None:
        if self._modal is not None:
            self._close_modal()
        else:
            self._quit()

    def _quit(self) -> None:
        self.services.base.user_exit()

    def _start_game(self) -> None:
        from snowfall.modes.platformer.states import PlayState

        show_story = (
            not self.services.config.window.headless
            and not self.services.story_intro_seen
        )
        # «ИГРАТЬ» из меню всегда начинает сюжет заново.
        self.services.campaign_minutes = 0
        self.services.campaign_complete = False
        self.services.machine.replace(
            PlayState(self.services, story_intro=show_story)
        )

    # --- модальные окна -----------------------------------------------------

    def _modal_panel(self) -> tuple[OnscreenImage, OnscreenImage]:
        full = theme.fullscreen_scale(self.services.base)
        dim = theme.make_image(
            self.services.base.aspect2d,
            theme.solid_texture(),
            pos=(0.0, 0.0),
            scale=full,
            color=(0.0, 0.0, 0.0, 0.62),
            name="modal-dim",
            bin_number=theme.UI_OVERLAY - 20,
        )
        panel = theme.make_image(
            self.services.base.aspect2d,
            theme.panel_texture(),
            pos=(0.0, 0.0),
            scale=(0.56, 0.67),
            color=(1.0, 1.0, 1.0, 0.98),
            name="modal-panel",
            bin_number=theme.UI_OVERLAY - 19,
        )
        self._modal_nodes.extend((dim, panel))
        return dim, panel

    def _set_menu_visible(self, visible: bool) -> None:
        for node in self._nodes:
            node.show() if visible else node.hide()
        for button in self._buttons:
            button.show() if visible else button.hide()
        if self._selector is not None:
            self._selector.show() if visible else self._selector.hide()

    def _show_modal(self, kind: str, title: str, body: str) -> None:
        self._close_modal()
        self._modal = kind
        self._set_menu_visible(False)
        self._modal_panel()
        self._make_text(
            title,
            (0.0, 0.50),
            0.085,
            bold=True,
            name=f"modal-{kind}-title",
            bin_number=theme.UI_OVERLAY - 18,
            target=self._modal_nodes,
        )
        self._make_text(
            body,
            (-0.48, 0.36),
            0.038,
            color=(*theme.FROST, 0.94),
            align=TextNode.ALeft,
            name=f"modal-{kind}-body",
            wordwrap=24.0,
            bin_number=theme.UI_OVERLAY - 18,
            target=self._modal_nodes,
        )
        close = DirectButton(
            parent=self.services.base.aspect2d,
            text="НАЗАД",
            text_font=self.services.font_bold,
            text_align=TextNode.ACenter,
            text_scale=0.045,
            text_pos=(0.0, -0.014),
            text_fg=(*theme.FROST, 1.0),
            text_shadow=(0.005, 0.015, 0.035, 0.92),
            frameSize=(-0.21, 0.21, -0.046, 0.046),
            frameTexture=self.button_textures,
            frameColor=(1.0, 1.0, 1.0, 1.0),
            relief=DGG.FLAT,
            borderWidth=(0.0, 0.0),
            pressEffect=0,
            pos=(0.0, 0.0, -0.51),
            command=self._close_modal,
        )
        close.set_bin("fixed", theme.UI_OVERLAY - 17)
        _style_glass_button(close)
        self._modal_nodes.append(close)

    def _show_controls(self) -> None:
        body = (
            "WASD / стрелки — движение\n"
            "A / D — боковой шаг\n"
            "Space — прыжок (двойной)\n"
            "Shift — присесть\n"
            "E — поговорить с жителем или\n"
            "     взаимодействовать с объектом\n"
            "Сани: A / D — рулить, Space — бубенцы\n"
            "Колесо мыши — приближение\n"
            "Esc — пауза и выход в меню\n"
            "F11 — полный экран\n"
            "F1 — отладочная информация\n\n"
            "Камера от третьего лица сама встаёт\n"
            "за спиной, когда Тик останавливается."
        )
        self._show_modal("controls", "УПРАВЛЕНИЕ", body)

    def _show_about(self) -> None:
        website = f"\n{self.branding.website}" if self.branding.website else ""
        body = (
            f"{self.branding.title}  ·  версия {self.branding.version}\n\n"
            f"Разработчик: {self.branding.developer}\n"
            f"Движок: {self.branding.engine}\n"
            "Ассеты: Kenney (CC0)\n"
            "Шрифт: PT Sans (OFL)\n"
            "Эмбиент: оригинальная музыкальная шкатулка\n\n"
            "Маленькая зимняя история о Тике,\n"
            "минутных часиках и Новом годе.\n"
            f"{website}"
        )
        self._show_modal("about", "ОБ ИГРЕ", body)

    def _close_modal(self) -> None:
        if self._modal is None:
            return
        self._destroy_nodes(self._modal_nodes)
        self._modal = None
        self._set_menu_visible(True)

    # --- кадр ---------------------------------------------------------------

    def fixed_update(self, dt: float) -> None:
        self._time += dt
        if self._backdrop is not None:
            self._backdrop.fixed_update(dt)
        if self._fade is not None and self._time < 0.8:
            self._fade.set_alpha(max(0.0, 1.0 - self._time / 0.8))
        if self._fade is not None and self._time >= 0.8:
            self._fade.set_alpha(0.0)

        if self.services.actions.take_pressed("forward"):
            self._move(-1)
        if self.services.actions.take_pressed("back"):
            self._move(1)
        if self.services.actions.take_pressed("jump"):
            self._activate()
