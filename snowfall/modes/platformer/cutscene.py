"""Сюжетная катсцена: кинематографичная камера, субтитры и пропуск.

Состояние кладётся поверх ``PlayState``: игра под ним замирает, но снег,
дым, жители и часики-минуты продолжают жить. После вступления стек
возвращается к игре, после финала — в главное меню.
"""

from __future__ import annotations

import logging
import math
from typing import Any

from panda3d.core import LPoint3

from snowfall.core.app.services import Services
from snowfall.core.app.states import AppState
from snowfall.core.render.sky import follow_sky
from snowfall.core.ui import theme
from snowfall.core.ui.story import StoryOverlay
from snowfall.modes.platformer.story import CutsceneShot, StoryError, load_cutscene

__all__ = ["StoryCutsceneState"]

_LOG = logging.getLogger(__name__)

_FADE_IN = 0.55
_FADE_OUT = 0.35


def _smoothstep(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


class StoryCutsceneState(AppState):
    name = "cutscene"

    def __init__(self, services: Services, *, play: Any, kind: str) -> None:
        super().__init__(services)
        self.play = play
        self.kind = kind
        self._shots: tuple[CutsceneShot, ...] = ()
        self._index = 0
        self._elapsed = 0.0
        self._time = 0.0
        self._closing = False
        self._close_time = 0.0
        self._done = False
        self._overlay: StoryOverlay | None = None
        self._fade: theme.FadeOverlay | None = None
        self._saved_camera: tuple[Any, Any] | None = None

    # --- жизненный цикл -----------------------------------------------------

    def enter(self) -> None:
        self.services.actions.set_enabled(True)
        self.services.actions.clear()
        if self.kind == "opening":
            self.services.story_intro_seen = True

        path = self.services.config.content_dir / "story" / "story.json"
        try:
            self._shots = load_cutscene(path, self.kind)
        except StoryError as exc:
            _LOG.warning("катсцена %s пропущена: %s", self.kind, exc)
            self._shots = ()

        # base.camera — мировой узел камеры под render (его двигает
        # FollowCamera). base.cam — дочерний Camera-узел с локальным нулём:
        # задавать ему мировые координаты нельзя, иначе кадр катсцены
        # складывается с последним положением игровой камеры.
        camera = self.services.base.camera
        self._saved_camera = (camera.get_pos(), camera.get_hpr())

        self._overlay = StoryOverlay(self.services, cinematic=True)
        self._overlay.set_hint("Space / Enter / Esc / клик — пропустить")
        hud = getattr(self.play, "hud", None)
        if hud is not None:
            hud.set_visible(False)
        self._fade = theme.FadeOverlay(
            self.services.base,
            color=(0.0, 0.01, 0.025),
            alpha=1.0,
            bin_number=theme.UI_OVERLAY,
        )
        self.services.base.accept("enter", self.skip)
        self.services.base.accept("escape", self.skip)
        self.services.base.accept("mouse1", self.skip)

        if self._shots:
            self.show_shot(0)
        else:
            self._closing = True
            self._close_time = 0.0

    def exit(self) -> None:
        self.services.base.ignore("enter")
        self.services.base.ignore("escape")
        self.services.base.ignore("mouse1")
        if self._saved_camera is not None:
            camera = self.services.base.camera
            camera.set_pos(self._saved_camera[0])
            camera.set_hpr(self._saved_camera[1])
            self._saved_camera = None
        if self._overlay is not None:
            self._overlay.destroy()
            self._overlay = None
        if self._fade is not None:
            self._fade.destroy()
            self._fade = None
        if self.kind == "opening":
            hud = getattr(self.play, "hud", None)
            if hud is not None and not getattr(self.play, "_won", False):
                hud.set_visible(True)
        self.services.actions.clear()
        self.services.actions.set_enabled(False)

    # --- управление шотами --------------------------------------------------

    def show_shot(self, index: int, *, immediate: bool = False) -> None:
        if not self._shots:
            return
        self._index = index % len(self._shots)
        self._elapsed = 0.0
        shot = self._shots[self._index]
        if self._overlay is not None:
            self._overlay.set_caption(shot.speaker, shot.text)
            self._overlay.show()
        self._apply_shot(shot, 0.0)
        if immediate:
            self._time = max(self._time, _FADE_IN)
            if self._fade is not None:
                self._fade.set_alpha(0.0)

    def skip(self) -> None:
        if self._done or self._closing:
            return
        self._closing = True
        self._close_time = 0.0

    def _apply_shot(self, shot: CutsceneShot, elapsed: float) -> None:
        duration = max(0.001, shot.duration)
        t = _smoothstep(elapsed / duration)
        # Очень медленный наезд и лёгкое «дыхание», чтобы кадр не был мёртвым.
        push = 0.035 * t
        ex, ey, ez = shot.eye
        tx, ty, tz = shot.target
        eye = (
            ex + (tx - ex) * push + math.sin(self._time * 0.31) * 0.045,
            ey + (ty - ey) * push,
            ez + (tz - ez) * push + math.sin(self._time * 0.23) * 0.030,
        )
        camera = self.services.base.camera
        camera.set_pos(*eye)
        camera.look_at(LPoint3(*shot.target))

    # --- тик и кадр ---------------------------------------------------------

    def fixed_update(self, dt: float) -> None:
        self._time += dt
        if self._closing:
            self._close_time += dt
            if self._fade is not None:
                self._fade.set_alpha(min(1.0, self._close_time / _FADE_OUT))
            if self._close_time >= _FADE_OUT:
                self._finish()
            return

        if self._fade is not None:
            self._fade.set_alpha(max(0.0, 1.0 - self._time / _FADE_IN))

        if self._time > 0.18:
            actions = self.services.actions
            if actions.take_pressed("jump") or actions.take_pressed("interact"):
                self.skip()
                return

        if not self._shots:
            self.skip()
            return

        self._elapsed += dt
        shot = self._shots[self._index]
        if self._elapsed >= shot.duration:
            self._index += 1
            self._elapsed = 0.0
            if self._index >= len(self._shots):
                self.skip()
                return
            shot = self._shots[self._index]
            if self._overlay is not None:
                self._overlay.set_caption(shot.speaker, shot.text)
        self._apply_shot(shot, self._elapsed)

    def frame_update(self, dt: float, alpha: float) -> None:
        if self.play is None:
            return
        # Игра под катсценой стоит, но мир остаётся живым.
        if getattr(self.play, "level", None) is not None:
            self.play.level.frame_update(dt)
        sky = getattr(self.play, "sky", None)
        if sky is not None:
            follow_sky(sky, self.services.base.camera)
        player = getattr(self.play, "player", None)
        snow = getattr(self.play, "snow", None)
        if snow is not None and player is not None:
            snow.update(dt, player.position)

    def _finish(self) -> None:
        if self._done:
            return
        self._done = True
        if self.kind == "ending":
            from snowfall.modes.platformer.menu import MainMenuState

            self.services.machine.replace(MainMenuState(self.services))
        else:
            self.services.machine.pop()
