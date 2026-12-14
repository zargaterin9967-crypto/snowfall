"""Состояния платформера: меню, игра, пауза."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from direct.gui.DirectGui import DirectFrame
from direct.gui.OnscreenText import OnscreenText

from snowfall.core.app.services import Services
from snowfall.core.app.states import AppState
from snowfall.core.audio.sfx import Sfx
from snowfall.core.camera.follow import CameraConfig, FollowCamera
from snowfall.core.events.bus import (
    Footstep,
    Jumped,
    Landed,
    LevelRestarted,
    SnowflakeCollected,
)
from snowfall.core.math.vec3 import Vec3
from snowfall.core.render.sky import make_sky
from snowfall.core.render.snow import Snowfall
from snowfall.core.ui.hud import Hud
from snowfall.modes.platformer.level import Level, load_level
from snowfall.modes.platformer.movement import MoveCommand, MoveConfig
from snowfall.modes.platformer.player import Player, PlayerSkin

__all__ = ["MainMenuState", "PlayState", "PauseState"]

_FALL_LIMIT_Z = -12.0
_HINT = "WASD — движение, Shift — присед, Space — прыжок (×2), Esc — пауза"


class MainMenuState(AppState):
    name = "menu"

    def __init__(self, services: Services) -> None:
        super().__init__(services)
        self._texts: list[OnscreenText] = []

    def enter(self) -> None:
        font = self.services.font
        self._texts = [
            OnscreenText(
                text="СНЕГОПАД",
                font=font,
                pos=(0.0, 0.40),
                scale=0.22,
                fg=(0.95, 0.97, 1.0, 1.0),
                shadow=(0.05, 0.1, 0.2, 0.7),
            ),
            OnscreenText(
                text="Тик и пропавшие минуты",
                font=font,
                pos=(0.0, 0.26),
                scale=0.07,
                fg=(0.72, 0.84, 1.0, 1.0),
            ),
            OnscreenText(
                text="Enter — играть\nEsc — выход",
                font=font,
                pos=(0.0, -0.05),
                scale=0.06,
                fg=(0.92, 0.93, 0.97, 1.0),
            ),
            OnscreenText(
                text="Собери все снежинки и верни минуты",
                font=font,
                pos=(0.0, -0.45),
                scale=0.04,
                fg=(0.55, 0.62, 0.75, 1.0),
            ),
        ]
        self.base.accept("enter", self._start)
        self.base.accept("escape", self.base.user_exit)

    def exit(self) -> None:
        for text in self._texts:
            text.destroy()
        self._texts.clear()
        # Только свои события: "space" принадлежит ActionMap, его трогать нельзя.
        for key in ("enter", "escape"):
            self.base.ignore(key)

    def frame_update(self, dt: float, alpha: float) -> None:
        # Прыжок — то же действие, что и в игре: отдельная привязка "space"
        # здесь перетёрла бы ActionMap при выходе из меню.
        if self.services.actions.take_pressed("jump"):
            self._start()

    def _start(self) -> None:
        self.services.machine.replace(PlayState(self.services))


class PlayState(AppState):
    name = "play"

    def __init__(self, services: Services, level_path: Path | None = None) -> None:
        super().__init__(services)
        self.level_path = level_path or (
            services.config.content_dir / "levels" / "graybox.json"
        )
        self.level: Level | None = None
        self.player: Player | None = None
        self.camera: FollowCamera | None = None
        self.hud: Hud | None = None
        self.sky: object | None = None
        self.snow: Snowfall | None = None
        self.sfx: Sfx | None = None
        self.elapsed = 0.0
        self._won = False
        self._win_texts: list[Any] = []
        # Сколько секунд игрок стоит без ввода: камера ждёт и затем мягко
        # доворачивается за спину, не мешая движению боком (A/D).
        self._idle_time = 0.0

    # --- жизненный цикл -----------------------------------------------------

    def enter(self) -> None:
        section = self.services.tuning.section("platformer")
        move_config = MoveConfig.from_mapping(section)
        camera_config = CameraConfig.from_mapping(section.get("camera"))
        skin = PlayerSkin.from_mapping(section.get("player"))
        self._idle_time = 0.0

        self.level = Level(self.services, load_level(self.level_path)).build()
        self.player = Player(self.services, self.level.spawn, move_config, skin)
        self.camera = FollowCamera(self.base.camera, camera_config)
        self.camera.snap(self.player.position)
        self.hud = Hud(self.base, self.services.font)
        self.sky = make_sky(self.services.loader, self.base.camera)
        self.snow = Snowfall().attach(self.services.render)
        self.sfx = Sfx(self.base, self.services.config.content_dir / "audio")
        self.services.events.subscribe(Footstep, self._on_footstep)
        self.services.events.subscribe(Jumped, self._on_jumped)
        self.services.events.subscribe(Landed, self._on_landed)

        self.services.actions.set_enabled(True)
        self.base.accept("escape", self._pause)
        self.base.accept("wheel_up", self._zoom_in)
        self.base.accept("wheel_down", self._zoom_out)
        self.base.accept("f2", self._restart)
        self.base.accept("f3", self._teleport_to_spawn)

    def pause(self) -> None:
        self.base.ignore("escape")
        if self._won:
            self.base.ignore("enter")
        self.services.actions.set_enabled(False)

    def resume(self) -> None:
        self.services.actions.clear()
        self.services.actions.set_enabled(not self._won)
        self.base.accept("escape", self._pause)
        if self._won:
            self.base.accept("enter", self._restart)

    def exit(self) -> None:
        for event in ("escape", "wheel_up", "wheel_down", "f2", "f3", "enter"):
            self.base.ignore(event)
        for text in self._win_texts:
            text.destroy()
        self._win_texts.clear()
        self.services.events.unsubscribe(Footstep, self._on_footstep)
        self.services.events.unsubscribe(Jumped, self._on_jumped)
        self.services.events.unsubscribe(Landed, self._on_landed)
        if self.sfx is not None:
            self.sfx.stop_all()
            self.sfx = None
        if self.player is not None:
            self.player.destroy()
            self.player = None
        if self.level is not None:
            self.level.destroy()
            self.level = None
        if self.hud is not None:
            self.hud.destroy()
            self.hud = None
        if self.snow is not None:
            self.snow.destroy()
            self.snow = None
        if self.sky is not None:
            self.sky.remove_node()  # type: ignore[attr-defined]
            self.sky = None

    # --- симуляция ----------------------------------------------------------

    def fixed_update(self, dt: float) -> None:
        if self.player is None or self.level is None:
            return

        self.player.tick(dt, self._command())
        self.services.physics.step(dt)
        self.player.after_physics()

        for flake in self.level.fixed_update(self.player.position):
            self.services.events.publish(
                SnowflakeCollected(amount=flake.value, position=flake.pos)
            )
            self.player.puffs.burst(flake.pos)
            if self.sfx is not None:
                self.sfx.play("collect", volume=0.42, rate=1.25, jitter=0.05)

        if not self._won and self.level.total > 0 and self.level.collected >= self.level.total:
            self._win()

        if self.player.position.z < _FALL_LIMIT_Z:
            self._respawn()
            self.services.events.publish(LevelRestarted(reason="fall"))

    def frame_update(self, dt: float, alpha: float) -> None:
        if self.player is None or self.level is None:
            return

        if not self._won:
            self.elapsed += dt

        self.player.frame_update(dt, alpha)
        self._update_camera(dt)
        self.level.frame_update(dt)
        if self.snow is not None:
            self.snow.update(dt, self.player.position)

        if self.hud is not None:
            self.hud.update(
                dt,
                snowflakes=self.level.collected,
                total=self.level.total,
                fps=self.services.fps,
                hint="" if self._won else _HINT,
                elapsed=self.elapsed,
            )
        self._update_overlay()

    def _win(self) -> None:
        if self._won:
            return
        self._won = True
        minutes = int(self.elapsed) // 60
        seconds = int(self.elapsed) % 60
        font = self.services.font
        panel = DirectFrame(
            frameColor=(0.02, 0.04, 0.08, 0.86),
            frameSize=(-0.70, 0.70, -0.24, 0.38),
            pos=(0.0, 0.0, 0.06),
        )
        self._win_texts = [
            panel,
            OnscreenText(
                text="УРОВЕНЬ ПРОЙДЕН",
                font=font,
                pos=(0.0, 0.24),
                scale=0.14,
                fg=(0.98, 0.99, 1.0, 1.0),
                shadow=(0.03, 0.07, 0.14, 0.85),
            ),
            OnscreenText(
                text=f"Все снежинки собраны за {minutes:02d}:{seconds:02d}",
                font=font,
                pos=(0.0, 0.04),
                scale=0.055,
                fg=(0.74, 0.87, 1.0, 1.0),
            ),
            OnscreenText(
                text="Enter — ещё раз    Esc — пауза",
                font=font,
                pos=(0.0, -0.13),
                scale=0.045,
                fg=(0.92, 0.93, 0.97, 1.0),
            ),
        ]
        self.base.accept("enter", self._restart)
        self.services.actions.set_enabled(False)
        if self.sfx is not None:
            self.sfx.play("win", volume=0.5)

    # --- звук ---------------------------------------------------------------

    def _on_footstep(self, event: Footstep) -> None:
        if self.sfx is not None:
            self.sfx.play("step", volume=0.30, jitter=0.12)

    def _on_jumped(self, event: Jumped) -> None:
        if self.sfx is not None:
            rate = 1.5 if event.double else 1.3
            self.sfx.play("step", volume=0.34, rate=rate, jitter=0.06)

    def _on_landed(self, event: Landed) -> None:
        if self.sfx is not None:
            volume = 0.42 if event.fall_speed < 12.0 else 0.55
            self.sfx.play("step", volume=volume, rate=0.82, jitter=0.05)

    # --- ввод ---------------------------------------------------------------

    def _command(self) -> MoveCommand:
        actions = self.services.actions
        # Движение относительно камеры: A/D — боком, W/S — вперёд/назад.
        yaw = self.camera.yaw_radians if self.camera else 0.0
        forward = Vec3(-math.sin(yaw), math.cos(yaw), 0.0)
        right = Vec3(math.cos(yaw), math.sin(yaw), 0.0)
        wish = (
            forward * actions.axis("back", "forward")
            + right * actions.axis("left", "right")
        )
        return MoveCommand(
            wish=wish,
            jump_pressed=actions.take_pressed("jump"),
            jump_held=actions.is_down("jump"),
            crouch=actions.is_down("crouch"),
        )

    def _update_camera(self, dt: float) -> None:
        if self.camera is None or self.player is None:
            return
        actions = self.services.actions
        has_input = (
            abs(actions.axis("back", "forward")) > 0.01
            or abs(actions.axis("left", "right")) > 0.01
        )
        speed = math.hypot(self.player.velocity.x, self.player.velocity.y)
        if has_input or not self.player.grounded or speed > 0.25:
            self._idle_time = 0.0
        else:
            self._idle_time += dt

        # Ручного вращения камеры нет. Пока игрок движется (в том числе
        # боком), камера держит направление, чтобы A/D не закручивали взгляд.
        # Когда он уже стоит, камера плавно встаёт за спину.
        if self._idle_time >= self.camera.config.align_delay:
            self.camera.follow(self.player.facing, dt)
        self.camera.update(self.player.position, dt)

    def _zoom_in(self) -> None:
        if self.camera:
            self.camera.zoom(-1.0)

    def _zoom_out(self) -> None:
        if self.camera:
            self.camera.zoom(1.0)

    # --- команды отладки ----------------------------------------------------

    def _pause(self) -> None:
        self.services.machine.push(PauseState(self.services))

    def _restart(self) -> None:
        self.services.machine.replace(PlayState(self.services, self.level_path))

    def _teleport_to_spawn(self) -> None:
        self._respawn()

    def _respawn(self) -> None:
        if self.player is None or self.level is None:
            return
        self.player.respawn(self.level.spawn)
        self._idle_time = 0.0
        if self.camera is not None:
            self.camera.yaw = 0.0
            self.camera.snap(self.player.position)

    def _update_overlay(self) -> None:
        overlay = self.services.overlay
        if overlay is None or not overlay.visible or self.player is None:
            return
        position = self.player.position
        velocity = self.player.velocity
        state = self.player.state
        overlay.set_lines(
            [
                f"pos   {position.x:7.2f} {position.y:7.2f} {position.z:7.2f}",
                f"vel   {velocity.x:7.2f} {velocity.y:7.2f} {velocity.z:7.2f}",
                f"grounded={state.grounded}  jumps_used={state.jumps_used}"
                f"  coyote={state.coyote:4.2f}  buffer={state.buffer:4.2f}",
                f"fps={self.services.fps:5.1f}  bodies={self.services.physics.static_count}"
                f"  flakes={self.level.collected}/{self.level.total}"
                if self.level
                else "",
            ]
        )


class PauseState(AppState):
    name = "pause"

    def __init__(self, services: Services) -> None:
        super().__init__(services)
        self._texts: list[OnscreenText] = []

    def enter(self) -> None:
        font = self.services.font
        self._texts = [
            OnscreenText(
                text="ПАУЗА",
                font=font,
                pos=(0.0, 0.28),
                scale=0.16,
                fg=(0.95, 0.97, 1.0, 1.0),
                shadow=(0.04, 0.08, 0.16, 0.7),
            ),
            OnscreenText(
                text="Esc — продолжить\nQ — в главное меню\nF2 — начать заново",
                font=font,
                pos=(0.0, 0.02),
                scale=0.055,
                fg=(0.92, 0.93, 0.97, 1.0),
            ),
        ]
        self.base.accept("escape", self._resume)
        self.base.accept("q", self._to_menu)

    def exit(self) -> None:
        for text in self._texts:
            text.destroy()
        self._texts.clear()
        self.base.ignore("escape")
        self.base.ignore("q")

    def _resume(self) -> None:
        self.services.machine.pop()

    def _to_menu(self) -> None:
        self.services.machine.replace(MainMenuState(self.services))
