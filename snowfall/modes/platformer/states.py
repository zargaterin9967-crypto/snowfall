"""Состояния платформера: меню, игра, пауза."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from snowfall.core.app.services import Services
from snowfall.core.app.states import AppState
from snowfall.core.audio.sfx import Sfx
from snowfall.core.camera.follow import CameraConfig, FollowCamera
from snowfall.core.camera.fov import apply_base_fov
from snowfall.core.events.bus import (
    Footstep,
    Jumped,
    Landed,
    LevelRestarted,
    SnowflakeCollected,
)
from snowfall.core.math.vec3 import Vec3
from snowfall.core.render.sky import follow_sky, make_sky
from snowfall.core.render.snow import Snowfall
from snowfall.core.ui import theme
from snowfall.core.ui.hud import Hud
from snowfall.core.ui.story import StoryOverlay
from snowfall.modes.platformer.cutscene import StoryCutsceneState
from snowfall.modes.platformer.level import Level, load_level
from snowfall.modes.platformer.menu import MainMenuState
from snowfall.modes.platformer.movement import MoveCommand, MoveConfig
from snowfall.modes.platformer.player import Player, PlayerSkin
from snowfall.modes.platformer.village import Npc

__all__ = ["MainMenuState", "PlayState", "PauseState"]

_FALL_LIMIT_Z = -12.0
_HINT = (
    "WASD — движение · Space — прыжок ×2 · Shift — присед · "
    "E — диалог · Esc — пауза"
)


class PlayState(AppState):
    name = "play"

    def __init__(
        self,
        services: Services,
        level_path: Path | None = None,
        *,
        story_intro: bool = False,
    ) -> None:
        super().__init__(services)
        self.level_path = level_path or (
            services.config.content_dir / "levels" / "graybox.json"
        )
        self.level: Level | None = None
        self.player: Player | None = None
        self.camera: FollowCamera | None = None
        self.hud: Hud | None = None
        self.story: StoryOverlay | None = None
        self.sky: object | None = None
        self.snow: Snowfall | None = None
        self.sfx: Sfx | None = None
        self.elapsed = 0.0
        self._won = False
        self._win_texts: list[Any] = []
        self._story_intro = story_intro
        self._dialogue_npc: Npc | None = None
        self._dialogue_line = 0
        self._nearby_npc: Npc | None = None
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
        apply_base_fov(self.base, camera_config.fov)

        self.level = Level(self.services, load_level(self.level_path)).build()
        self.player = Player(self.services, self.level.spawn, move_config, skin)
        self.camera = FollowCamera(
            self.base.camera,
            camera_config,
            obstruction=self.services.physics.ray_fraction,
        )
        self.camera.snap(self.player.position)
        self._snap_player_to_camera()
        self.hud = Hud(
            self.base,
            self.services.font,
            self.services.font_bold,
        )
        self.story = StoryOverlay(self.services, cinematic=False)
        self.sky = make_sky(self.services.loader, self.base.camera)
        self.snow = Snowfall().attach(self.services.render)
        self.sfx = Sfx(self.base, self.services.config.content_dir / "audio")
        self._dialogue_npc = None
        self._dialogue_line = 0
        self._nearby_npc = None
        self.services.events.subscribe(Footstep, self._on_footstep)
        self.services.events.subscribe(Jumped, self._on_jumped)
        self.services.events.subscribe(Landed, self._on_landed)

        self.services.actions.set_enabled(True)
        self.base.accept("escape", self._pause)
        self.base.accept("wheel_up", self._zoom_in)
        self.base.accept("wheel_down", self._zoom_out)
        self.base.accept("f2", self._restart)
        self.base.accept("f3", self._teleport_to_spawn)

        if self._story_intro:
            self._story_intro = False
            self.services.machine.push(
                StoryCutsceneState(self.services, play=self, kind="opening")
            )

    def pause(self) -> None:
        self.base.ignore("escape")
        if self._won:
            self.base.ignore("enter")
            self._set_win_visible(False)
        self.services.actions.set_enabled(False)
        if self.hud is not None:
            self.hud.set_visible(False)
        if self.story is not None:
            self.story.set_prompt(None)
            self.story.hide()

    def resume(self) -> None:
        self.services.actions.clear()
        self.services.actions.set_enabled(not self._won)
        self.base.accept("escape", self._pause)
        if self._won:
            self.base.accept("enter", self._ending)
            self._set_win_visible(True)
        if self.hud is not None:
            # На экране победы HUD скрыт: после паузы не показываем его поверх
            # модальной плашки.
            self.hud.set_visible(not self._won)
        # Катсцена или пауза могли увести камеру — возвращаем её на место.
        if self.camera is not None and self.player is not None:
            self.camera.snap(self.player.position)
            self._snap_player_to_camera()

    def exit(self) -> None:
        for event in ("escape", "wheel_up", "wheel_down", "f2", "f3", "enter"):
            self.base.ignore(event)
        for text in self._win_texts:
            text.destroy()
        self._win_texts.clear()
        self._dialogue_npc = None
        self._nearby_npc = None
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
        if self.story is not None:
            self.story.destroy()
            self.story = None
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
        actions = self.services.actions

        if self._dialogue_npc is not None:
            # В диалоге Тик стоит, а мир и физика продолжают тикать.
            advance = actions.take_pressed("interact") or actions.take_pressed("jump")
            self.player.tick(dt, MoveCommand())
            self.services.physics.step(dt)
            self.player.after_physics()
            if advance:
                self._advance_dialogue()
            return

        interact_pressed = actions.take_pressed("interact")
        self.player.tick(dt, self._command())
        self.services.physics.step(dt)
        self.player.after_physics()

        for clock in self.level.fixed_update(self.player.position):
            self.services.events.publish(
                SnowflakeCollected(amount=clock.value, position=clock.pos)
            )
            self.player.puffs.burst(clock.pos)
            if self.sfx is not None:
                self.sfx.play("collect", volume=0.42, rate=1.25, jitter=0.05)

        if interact_pressed and self.player.grounded:
            npc = self.level.nearest_npc(self.player.position)
            if npc is not None:
                self._start_dialogue(npc)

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

        self._update_camera(dt)
        view_yaw = (
            self.camera.yaw
            if self.camera is not None and self.camera.config.front_view
            else None
        )
        self.player.frame_update(dt, alpha, view_yaw=view_yaw)
        if self.sky is not None:
            follow_sky(self.sky, self.base.camera)  # type: ignore[arg-type]
        self.level.frame_update(dt)
        if self.snow is not None:
            self.snow.update(dt, self.player.position)

        if self._dialogue_npc is not None:
            hint = "E / Space — далее     Esc — закрыть"
            self._nearby_npc = None
        elif self._won:
            hint = ""
            self._nearby_npc = None
        else:
            hint = _HINT
            self._nearby_npc = (
                self.level.nearest_npc(self.player.position)
                if self.player.grounded
                else None
            )

        if self.story is not None:
            if self._nearby_npc is not None and self._dialogue_npc is None:
                self.story.set_prompt(
                    f"E — поговорить: {self._nearby_npc.name} · {self._nearby_npc.role}"
                )
            else:
                self.story.set_prompt(None)

        if self.hud is not None:
            # В диалоге и на экране победы HUD уступает место плашке.
            hud_visible = self._dialogue_npc is None and not self._won
            self.hud.set_visible(hud_visible)
            self.hud.update(
                dt,
                snowflakes=self.level.collected,
                total=self.level.total,
                fps=self.services.fps,
                hint=hint,
                elapsed=self.elapsed,
                clock=self.level.clock_text,
            )
        self._update_overlay()

    def _win(self) -> None:
        if self._won:
            return
        if self._dialogue_npc is not None:
            self._close_dialogue()
        self._won = True
        self._nearby_npc = None
        minutes = int(self.elapsed) // 60
        seconds = int(self.elapsed) % 60
        total = self.level.total if self.level is not None else 0
        if self.hud is not None:
            self.hud.set_visible(False)
        if self.story is not None:
            self.story.set_prompt(None)
            self.story.hide()
        base = self.base
        aspect = base.aspect2d
        dim = theme.FadeOverlay(
            base,
            color=(0.0, 0.01, 0.025),
            alpha=0.56,
            bin_number=theme.UI_OVERLAY - 20,
        )
        panel = theme.make_image(
            aspect,
            theme.panel_texture(),
            pos=(0.0, 0.02),
            scale=(0.62, 0.42),
            name="win-panel",
            bin_number=theme.UI_OVERLAY - 19,
        )
        logo = theme.make_image(
            aspect,
            theme.snowflake_texture(),
            pos=(0.0, 0.33),
            scale=(0.055, 0.055),
            color=(0.78, 0.95, 1.0, 0.9),
            name="win-logo",
            bin_number=theme.UI_OVERLAY - 18,
        )
        self._win_texts = [
            dim,
            panel,
            logo,
            theme.make_text(
                aspect,
                self.services.font_bold,
                "ПОЛНОЧЬ",
                pos=(0.0, 0.20),
                scale=0.105,
                color=(*theme.FROST, 1.0),
                shadow=(0.006, 0.016, 0.035, 0.95),
                name="win-title",
                bin_number=theme.UI_OVERLAY - 17,
            ),
            theme.make_text(
                aspect,
                self.services.font,
                f"Все {total} минут возвращены за {minutes:02d}:{seconds:02d}",
                pos=(0.0, 0.025),
                scale=0.052,
                color=(*theme.FROST, 0.92),
                shadow=(0.004, 0.012, 0.03, 0.9),
                name="win-stats",
                bin_number=theme.UI_OVERLAY - 17,
            ),
            theme.make_text(
                aspect,
                self.services.font,
                "Enter — финал     Esc — пауза",
                pos=(0.0, -0.18),
                scale=0.040,
                color=(*theme.muted(0.70), 0.92),
                shadow=(0.004, 0.012, 0.03, 0.9),
                name="win-hint",
                bin_number=theme.UI_OVERLAY - 17,
            ),
        ]
        self.base.accept("enter", self._ending)
        self.services.actions.set_enabled(False)
        if self.sfx is not None:
            self.sfx.play("win", volume=0.5)

    def _set_win_visible(self, visible: bool) -> None:
        for item in self._win_texts:
            if visible:
                item.show()
            else:
                item.hide()

    # --- диалоги с жителями ------------------------------------------------

    def _start_dialogue(self, npc: Npc) -> None:
        if self._dialogue_npc is not None or self.story is None:
            return
        self._dialogue_npc = npc
        self._dialogue_line = 0
        self._nearby_npc = None
        if self.hud is not None:
            self.hud.set_visible(False)
        self.story.set_prompt(None)
        self.story.set_caption(f"{npc.name} · {npc.role}", npc.lines[0])
        self.story.show()

    def _advance_dialogue(self) -> None:
        npc = self._dialogue_npc
        if npc is None or self.story is None:
            return
        self._dialogue_line += 1
        if self._dialogue_line >= len(npc.lines):
            self._close_dialogue()
            return
        self.story.set_caption(
            f"{npc.name} · {npc.role}",
            npc.lines[self._dialogue_line],
        )

    def _close_dialogue(self) -> None:
        self._dialogue_npc = None
        self._dialogue_line = 0
        if self.story is not None:
            self.story.hide()
            self.story.set_prompt(None)
        if self.hud is not None and not self._won:
            self.hud.set_visible(True)

    def _ending(self) -> None:
        if not self._won:
            return
        self.services.machine.push(
            StoryCutsceneState(self.services, play=self, kind="ending")
        )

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

        # Пока игрок движется (в том числе боком), камера держит выбранное
        # направление, чтобы A/D не закручивали взгляд. Когда он уже стоит,
        # она плавно встаёт за спину.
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
        if self._dialogue_npc is not None:
            self._close_dialogue()
            return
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
            self.camera.pitch = self.camera.config.pitch
            self.camera.snap(self.player.position)
            self._snap_player_to_camera()

    def _snap_player_to_camera(self) -> None:
        """В front-view сразу развернуть Тика лицом к камере без спина-разворота."""
        if self.camera is None or self.player is None:
            return
        if self.camera.config.front_view:
            self.player.snap_visual_facing(self.camera.yaw + 180.0)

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
        self._nodes: list[Any] = []

    def enter(self) -> None:
        base = self.base
        aspect = base.aspect2d
        dim = theme.FadeOverlay(
            base,
            color=(0.0, 0.01, 0.025),
            alpha=0.70,
            bin_number=theme.UI_OVERLAY - 20,
        )
        panel = theme.make_image(
            aspect,
            theme.panel_texture(),
            pos=(0.0, 0.0),
            scale=(0.66, 0.40),
            name="pause-panel",
            bin_number=theme.UI_OVERLAY - 19,
        )
        logo = theme.make_image(
            aspect,
            theme.snowflake_texture(),
            pos=(0.0, 0.27),
            scale=(0.045, 0.045),
            color=(0.78, 0.95, 1.0, 0.9),
            name="pause-logo",
            bin_number=theme.UI_OVERLAY - 18,
        )
        self._nodes = [
            dim,
            panel,
            logo,
            theme.make_text(
                aspect,
                self.services.font_bold,
                "ПАУЗА",
                pos=(0.0, 0.13),
                scale=0.115,
                color=(*theme.FROST, 1.0),
                shadow=(0.006, 0.016, 0.035, 0.95),
                name="pause-title",
                bin_number=theme.UI_OVERLAY - 17,
            ),
            theme.make_text(
                aspect,
                self.services.font,
                "Esc — продолжить\nQ — в главное меню",
                pos=(0.0, -0.09),
                scale=0.052,
                color=(*theme.FROST, 0.92),
                shadow=(0.004, 0.012, 0.03, 0.9),
                name="pause-hint",
                bin_number=theme.UI_OVERLAY - 17,
            ),
        ]
        self.base.accept("escape", self._resume)
        self.base.accept("q", self._to_menu)

    def exit(self) -> None:
        for node in self._nodes:
            node.destroy()
        self._nodes.clear()
        self.base.ignore("escape")
        self.base.ignore("q")

    def _resume(self) -> None:
        self.services.machine.pop()

    def _to_menu(self) -> None:
        self.services.machine.replace(MainMenuState(self.services))
