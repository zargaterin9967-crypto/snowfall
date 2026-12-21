"""Состояния платформера: меню, игра, пауза."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from snowfall.core.app.services import Services
from snowfall.core.app.states import AppState
from snowfall.core.audio.sfx import Sfx
from snowfall.core.camera.dialogue import DIALOGUE_FACE_CHEAT, DialogueCamera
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
from snowfall.core.render.graybox import make_glow, make_sphere
from snowfall.core.render.sky import follow_sky, make_sky
from snowfall.core.render.snow import Snowfall
from snowfall.core.ui import theme
from snowfall.core.ui.hud import Hud
from snowfall.core.ui.story import StoryOverlay
from snowfall.core.ui.toast import Toast
from snowfall.modes.platformer.campaign import Campaign, load_campaign
from snowfall.modes.platformer.cutscene import StoryCutsceneState
from snowfall.modes.platformer.level import Interactable, Level, load_level
from snowfall.modes.platformer.menu import MainMenuState
from snowfall.modes.platformer.movement import MoveCommand, MoveConfig
from snowfall.modes.platformer.player import Player, PlayerSkin
from snowfall.modes.platformer.sled import SledRun
from snowfall.modes.platformer.village import Npc, WallLadder

__all__ = ["MainMenuState", "PlayState", "PauseState"]

_FALL_LIMIT_Z = -12.0
_HINT = (
    "WASD — бег · Space — прыжок ×2 · Shift — присед · "
    "E — диалог / объект · Esc — пауза"
)
_RIDE_HINT = "A / D — рулить · Space — бубенцы · Esc — сойти с саней"
_CLIMB_HINT = "W / S — вверх / вниз · Space — спрыгнуть · Esc — пауза"
_CLIMB_SPEED = 2.4
_CLIMB_JUMP_VELOCITY = 6.2
_CLIMB_JUMP_OUTWARD = 3.2
_CLIMB_COOLDOWN = 0.25
_CLIMB_BOTTOM_GRAB = 0.90
_CLIMB_TOP_GRAB = 1.15
_CLIMB_AIR_GRAB = 0.58


class PlayState(AppState):
    name = "play"

    def __init__(
        self,
        services: Services,
        level_path: Path | None = None,
        *,
        story_intro: bool = False,
        campaign_index: int = 0,
    ) -> None:
        super().__init__(services)
        self._level_path_override = level_path
        self.campaign: Campaign | None = None
        self.level_index = max(0, int(campaign_index))
        if level_path is None:
            self.campaign = load_campaign(
                services.config.content_dir / "levels" / "campaign.json"
            )
            self.level_index = min(
                self.level_index, max(0, len(self.campaign.levels) - 1)
            )
            self.level_path = self.campaign.levels[self.level_index].path
        else:
            self.level_path = level_path
        # Минуты, уже возвращённые в прошлых уровнях (с них начинаются часы).
        self._banked_minutes = max(0, int(services.campaign_minutes))
        self.level: Level | None = None
        self.player: Player | None = None
        self.camera: FollowCamera | None = None
        self.dialogue_camera: DialogueCamera | None = None
        self.hud: Hud | None = None
        self.story: StoryOverlay | None = None
        self.toast: Toast | None = None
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
        self._nearby_interactable: Interactable | None = None
        # Мини-игра на санях: заезд по петле двора за огоньками.
        self._sled: SledRun | None = None
        self._sled_dock: Vec3 | None = None
        self._sled_markers: list[tuple[Any, Any]] = []
        self._dialogue_toast: str | None = None
        # Настенная лестница: подъём/спуск по полотну с выходом на крышу.
        self._climbing_ladder: WallLadder | None = None
        self._climb_suppress_up = False
        self._climb_cooldown = 0.0
        # Сколько секунд игрок стоит без ввода: камера ждёт и затем мягко
        # доворачивается за спину, не мешая движению боком (A/D).
        self._idle_time = 0.0

    # --- жизненный цикл -----------------------------------------------------

    @property
    def total_levels(self) -> int:
        return len(self.campaign.levels) if self.campaign is not None else 1

    @property
    def is_final_level(self) -> bool:
        return self.level_index >= self.total_levels - 1

    @property
    def campaign_total_minutes(self) -> int:
        if self.campaign is not None:
            return self.campaign.total_minutes
        return self.level.spec.total_minutes if self.level is not None else 0

    def enter(self) -> None:
        section = self.services.tuning.section("platformer")
        move_config = MoveConfig.from_mapping(section)
        camera_config = CameraConfig.from_mapping(section.get("camera"))
        skin = PlayerSkin.from_mapping(section.get("player"))
        self._idle_time = 0.0
        apply_base_fov(self.base, camera_config.fov)

        if self.campaign is not None:
            spec = self.campaign.levels[self.level_index].spec
        else:
            spec = load_level(self.level_path)
        self.services.campaign_total = self.campaign_total_minutes
        self.level = Level(
            self.services,
            spec,
            story_minutes=self._banked_minutes,
        ).build()
        self.player = Player(self.services, self.level.spawn, move_config, skin)
        self.camera = FollowCamera(
            self.base.camera,
            camera_config,
            obstruction=self.services.physics.ray_fraction,
        )
        self.camera.snap(self.player.position)
        self._snap_player_to_camera()
        self.dialogue_camera = DialogueCamera(
            self.base.camera,
            obstruction=self.services.physics.ray_fraction,
        )
        self.hud = Hud(
            self.base,
            self.services.font,
            self.services.font_bold,
        )
        self.story = StoryOverlay(self.services, cinematic=False)
        self.toast = Toast(
            self.base,
            self.services.font,
            self.services.font_bold,
        )
        self.sky = make_sky(self.services.loader, self.base.camera)
        self.snow = Snowfall().attach(self.services.render)
        self.sfx = Sfx(self.base, self.services.config.content_dir / "audio")
        self.sfx.play_loop("ambient", volume=0.16)
        self._dialogue_npc = None
        self._dialogue_line = 0
        self._nearby_npc = None
        self._nearby_interactable = None
        self._sled = None
        self._sled_dock = None
        self._sled_markers = []
        self._dialogue_toast = None
        self._climbing_ladder = None
        self._climb_suppress_up = False
        self._climb_cooldown = 0.0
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
        if self.toast is not None:
            self.toast.set_visible(False)

    def resume(self) -> None:
        self.services.actions.clear()
        self.services.actions.set_enabled(not self._won)
        self.base.accept("escape", self._pause)
        if self._won:
            self.base.accept("enter", self._advance)
            self._set_win_visible(True)
        if self.hud is not None:
            # На экране победы HUD скрыт: после паузы не показываем его поверх
            # модальной плашки.
            self.hud.set_visible(not self._won)
        if self.toast is not None:
            self.toast.set_visible(
                self._dialogue_npc is None and not self._won and self.toast.active
            )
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
        self._dialogue_toast = None
        self._nearby_npc = None
        self._nearby_interactable = None
        self._climbing_ladder = None
        self._climb_suppress_up = False
        self._climb_cooldown = 0.0
        self._clear_sled_markers()
        self._sled = None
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
        if self.toast is not None:
            self.toast.destroy()
            self.toast = None
        if self.hud is not None:
            self.hud.destroy()
            self.hud = None
        if self.snow is not None:
            self.snow.destroy()
            self.snow = None
        if self.sky is not None:
            self.sky.remove_node()  # type: ignore[attr-defined]
            self.sky = None
        self.dialogue_camera = None

    # --- симуляция ----------------------------------------------------------

    def fixed_update(self, dt: float) -> None:
        if self.player is None or self.level is None:
            return
        actions = self.services.actions
        if self._climb_cooldown > 0.0:
            self._climb_cooldown = max(0.0, self._climb_cooldown - dt)

        if self._dialogue_npc is not None:
            # В диалоге Тик стоит, а мир и физика продолжают тикать.
            advance = actions.take_pressed("interact") or actions.take_pressed("jump")
            self.player.tick(dt, MoveCommand())
            self.services.physics.step(dt)
            self.player.after_physics()
            if advance:
                self._advance_dialogue()
            return

        if self._sled is not None:
            self._fixed_update_sled(dt)
            return

        if self._climbing_ladder is not None:
            self._fixed_update_climb(dt)
            return

        interact_pressed = actions.take_pressed("interact")
        if self._climb_cooldown <= 0.0:
            ladder, from_top = self._ladder_grab()
            if ladder is not None:
                self._begin_climb(ladder, from_top=from_top)
                self._fixed_update_climb(dt)
                return

        self.player.tick(dt, self._command())
        self.services.physics.step(dt)
        self.player.after_physics()
        self._collect_clocks()

        if interact_pressed and self.player.grounded and self._dialogue_npc is None:
            npc = self.level.nearest_npc(self.player.position)
            if npc is not None:
                self._start_dialogue(npc)
            else:
                item = self.level.nearest_interactable(self.player.position)
                if item is not None:
                    self._interact(item)

        if (
            self._dialogue_npc is None
            and self._sled is None
            and self._climbing_ladder is None
            and not self._won
            and self.level.complete
        ):
            self._win()

        if self.player.position.z < _FALL_LIMIT_Z:
            self._respawn()
            self.services.events.publish(LevelRestarted(reason="fall"))

    def frame_update(self, dt: float, alpha: float) -> None:
        if self.player is None or self.level is None:
            return

        if not self._won:
            self.elapsed += dt

        if self.toast is not None and self._dialogue_npc is None and not self._won:
            self.toast.update(dt)

        if (
            self._dialogue_npc is not None
            and self.dialogue_camera is not None
            and self.player is not None
        ):
            self.dialogue_camera.update(
                dt,
                self.player.position,
                self._dialogue_npc.pos,
                facing=self.player.facing,
            )
        elif self._sled is not None:
            # Камера мягко едет за санями, не замечая A/D-руления.
            if self.camera is not None and self.player is not None:
                self.camera.follow(self.player.facing, dt)
                self.camera.update(self.player.position, dt)
        else:
            self._update_camera(dt)
        view_yaw = (
            self.camera.yaw
            if self.camera is not None and self.camera.config.front_view
            else None
        )
        face_heading = None
        dialogue_side = 0.0
        if self._dialogue_npc is not None:
            dx = self._dialogue_npc.pos.x - self.player.position.x
            dy = self._dialogue_npc.pos.y - self.player.position.y
            if math.hypot(dx, dy) > 0.05:
                # Лёгкий доворот к камере, чтобы сбоку были видны лица,
                # а не рёбра блоки-голов.
                dialogue_side = (
                    self.dialogue_camera.side
                    if self.dialogue_camera is not None
                    else 0.0
                )
                face_heading = (
                    math.degrees(math.atan2(-dx, dy))
                    + dialogue_side * DIALOGUE_FACE_CHEAT
                )
        self.player.frame_update(
            dt,
            alpha,
            view_yaw=view_yaw,
            face_heading=face_heading,
        )
        if self.sky is not None:
            follow_sky(self.sky, self.base.camera)  # type: ignore[arg-type]
        self.level.frame_update(
            dt,
            self.player.position,
            self._dialogue_npc,
            dialogue_side,
        )
        if self._sled is not None:
            self._animate_sled_markers()
        if self.snow is not None:
            self.snow.update(dt, self.player.position)

        if self._dialogue_npc is not None:
            hint = "E / Space — далее     Esc — закрыть"
            self._nearby_npc = None
            self._nearby_interactable = None
        elif self._sled is not None:
            hint = _RIDE_HINT
            self._nearby_npc = None
            self._nearby_interactable = None
        elif self._climbing_ladder is not None:
            hint = _CLIMB_HINT
            self._nearby_npc = None
            self._nearby_interactable = None
        elif self._won:
            hint = ""
            self._nearby_npc = None
            self._nearby_interactable = None
        else:
            hint = _HINT
            grounded = self.player.grounded
            self._nearby_npc = (
                self.level.nearest_npc(self.player.position) if grounded else None
            )
            self._nearby_interactable = (
                None
                if self._nearby_npc is not None or not grounded
                else self.level.nearest_interactable(self.player.position)
            )

        if self.story is not None:
            ladder_prompt = (
                self._ladder_prompt()
                if self._dialogue_npc is None
                and self._sled is None
                and self._climbing_ladder is None
                else None
            )
            if self._nearby_npc is not None and self._dialogue_npc is None:
                self.story.set_prompt(
                    f"E — поговорить: {self._nearby_npc.name} · {self._nearby_npc.role}"
                )
            elif (
                self._dialogue_npc is None
                and self._sled is None
                and self._nearby_interactable is not None
            ):
                self.story.set_prompt(
                    f"E — {self._nearby_interactable.label.lower()}"
                )
            elif ladder_prompt is not None:
                self.story.set_prompt(ladder_prompt)
            else:
                self.story.set_prompt(None)

        if self.toast is not None:
            self.toast.set_visible(
                self._dialogue_npc is None and not self._won and self.toast.active
            )
        if self.hud is not None:
            # В диалоге и на экране победы HUD уступает место плашке.
            hud_visible = self._dialogue_npc is None and not self._won
            self.hud.set_visible(hud_visible)
            campaign_total = self.campaign_total_minutes
            self.hud.set_objectives(
                title=self.level.spec.name,
                level_label=(
                    f"УРОВЕНЬ {self.level_index + 1} / {self.total_levels}"
                ),
                objective=self.level.spec.objective,
                tasks=self.level.task_rows(),
            )
            self.hud.update(
                dt,
                snowflakes=min(
                    campaign_total, self._banked_minutes + self.level.collected
                ),
                total=campaign_total,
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
        spec = self.level.spec if self.level is not None else None
        total = self.level.total if self.level is not None else 0
        campaign_total = self.campaign_total_minutes
        is_final = self.is_final_level
        title = "ПОЛНОЧЬ" if is_final else "УРОВЕНЬ ПРОЙДЕН"
        level_name = spec.name if spec is not None else ""
        tasks = self.level.task_rows() if self.level is not None else ()
        done_tasks = sum(1 for _label, done, _required in tasks if done)
        if is_final:
            next_line = "Башня бьёт полночь — Новый год наступает!"
        elif self.campaign is not None:
            next_name = self.campaign.levels[self.level_index + 1].spec.name
            next_line = f"Далее: «{next_name}»"
        else:
            next_line = ""
        if self.hud is not None:
            self.hud.set_visible(False)
        if self.story is not None:
            self.story.set_prompt(None)
            self.story.hide()
        if self.toast is not None:
            self.toast.set_visible(False)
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
            scale=(0.66, 0.47),
            name="win-panel",
            bin_number=theme.UI_OVERLAY - 19,
        )
        logo = theme.make_image(
            aspect,
            theme.snowflake_texture(),
            pos=(0.0, 0.355),
            scale=(0.052, 0.052),
            color=(0.78, 0.95, 1.0, 0.9),
            name="win-logo",
            bin_number=theme.UI_OVERLAY - 18,
        )
        texts: list[Any] = [
            dim,
            panel,
            logo,
            theme.make_text(
                aspect,
                self.services.font_bold,
                title,
                pos=(0.0, 0.225),
                scale=0.100 if is_final else 0.082,
                color=(*theme.FROST, 1.0),
                shadow=(0.006, 0.016, 0.035, 0.95),
                name="win-title",
                bin_number=theme.UI_OVERLAY - 17,
            ),
            theme.make_text(
                aspect,
                self.services.font,
                (
                    f"Все {campaign_total} минут возвращены "
                    f"за {minutes:02d}:{seconds:02d}"
                    if is_final
                    else f"{level_name} · {total} минут · {minutes:02d}:{seconds:02d}"
                ),
                pos=(0.0, 0.050),
                scale=0.047,
                color=(*theme.FROST, 0.92),
                shadow=(0.004, 0.012, 0.03, 0.9),
                name="win-stats",
                bin_number=theme.UI_OVERLAY - 17,
            ),
        ]
        if tasks:
            texts.append(
                theme.make_text(
                    aspect,
                    self.services.font,
                    f"Задачи выполнены: {done_tasks} / {len(tasks)}",
                    pos=(0.0, -0.035),
                    scale=0.045,
                    color=(*theme.GOLD, 0.96),
                    shadow=(0.004, 0.012, 0.03, 0.9),
                    name="win-tasks",
                    bin_number=theme.UI_OVERLAY - 17,
                )
            )
        if next_line:
            texts.append(
                theme.make_text(
                    aspect,
                    self.services.font,
                    next_line,
                    pos=(0.0, -0.115 if tasks else -0.045),
                    scale=0.043,
                    color=(*theme.FROST, 0.90),
                    shadow=(0.004, 0.012, 0.03, 0.9),
                    name="win-next",
                    bin_number=theme.UI_OVERLAY - 17,
                )
            )
        hint = (
            "Enter — финал     Esc — пауза"
            if is_final
            else "Enter — дальше     Esc — пауза"
        )
        texts.append(
            theme.make_text(
                aspect,
                self.services.font,
                hint,
                pos=(0.0, -0.315),
                scale=0.039,
                color=(*theme.muted(0.70), 0.92),
                shadow=(0.004, 0.012, 0.03, 0.9),
                name="win-hint",
                bin_number=theme.UI_OVERLAY - 17,
            )
        )
        self._win_texts = texts
        self.base.accept("enter", self._advance)
        self.services.actions.set_enabled(False)
        if self.sfx is not None:
            self.sfx.play("win", volume=0.5)

    def _set_win_visible(self, visible: bool) -> None:
        for item in self._win_texts:
            if visible:
                item.show()
            else:
                item.hide()

    # --- объекты на карте и мини-игра «Сани» --------------------------------

    def _collect_clocks(self) -> None:
        if self.player is None or self.level is None:
            return
        for clock in self.level.fixed_update(self.player.position):
            self.services.events.publish(
                SnowflakeCollected(amount=clock.value, position=clock.pos)
            )
            self.player.puffs.burst(clock.pos)
            if self.sfx is not None:
                self.sfx.play("collect", volume=0.42, rate=1.25, jitter=0.05)

    def _wish(self) -> Vec3:
        actions = self.services.actions
        yaw = self.camera.yaw_radians if self.camera else 0.0
        forward = Vec3(-math.sin(yaw), math.cos(yaw), 0.0)
        right = Vec3(math.cos(yaw), math.sin(yaw), 0.0)
        return (
            forward * actions.axis("back", "forward")
            + right * actions.axis("left", "right")
        )

    def _ladder_grab(self) -> tuple[WallLadder | None, bool]:
        """Найти лестницу, за которую можно взяться при текущем вводе."""
        if self.player is None or self.level is None:
            return None, False
        player = self.player
        pos = player.position
        half = player.body.half_height
        feet = pos.z - half
        wish = self._wish()
        best: WallLadder | None = None
        best_distance = 1e9
        best_from_top = False
        for ladder in self.level.ladders:
            lx, ly = ladder.climb_xy
            hdist = math.hypot(pos.x - lx, pos.y - ly)
            inward = -(wish.x * ladder.outward.x + wish.y * ladder.outward.y)
            outward = -inward
            at_bottom = (
                abs(feet - ladder.bottom_z) <= 0.50
                and hdist <= _CLIMB_BOTTOM_GRAB
                and inward >= 0.25
            )
            at_top = (
                abs(feet - ladder.top_z) <= 0.45
                and hdist <= _CLIMB_TOP_GRAB
                and outward >= 0.25
            )
            airborne = (
                not player.grounded
                and ladder.bottom_z + 0.20 <= feet <= ladder.top_z - 0.15
                and hdist <= _CLIMB_AIR_GRAB
                and player.velocity.z <= 1.0
            )
            if not (at_bottom or at_top or airborne):
                continue
            if hdist < best_distance:
                best = ladder
                best_distance = hdist
                best_from_top = at_top and not at_bottom
        return best, best_from_top

    def _begin_climb(self, ladder: WallLadder, *, from_top: bool) -> None:
        player = self.player
        if player is None:
            return
        self._climbing_ladder = ladder
        self._climb_suppress_up = bool(from_top)
        player.set_climbing(True)
        half = player.body.half_height
        feet = player.position.z - half
        feet = max(ladder.bottom_z, min(ladder.top_z, feet))
        position = ladder.climb_center(feet, half)
        heading = ladder.heading
        player.state.facing = heading
        player.place_climbing(position, heading, 0.0)
        player.snap_visual_facing(heading)
        self._nearby_npc = None
        self._nearby_interactable = None
        if self.story is not None:
            self.story.set_prompt(None)

    def _leave_ladder(
        self,
        position: Vec3,
        *,
        velocity: Vec3 | None = None,
        grounded: bool = True,
    ) -> None:
        self._climbing_ladder = None
        self._climb_suppress_up = False
        if self.player is not None:
            self.player.end_climb(position, velocity=velocity, grounded=grounded)

    def _fixed_update_climb(self, dt: float) -> None:
        ladder = self._climbing_ladder
        player = self.player
        if ladder is None or player is None or self.level is None:
            return
        actions = self.services.actions
        half = player.body.half_height
        feet = player.position.z - half
        vertical = actions.axis("back", "forward")
        if self._climb_suppress_up:
            # Подошли к лестнице с крыши и всё ещё держим «вперёд»: не
            # выталкиваем себя обратно на крышу, пока клавишу не отпустят.
            if vertical <= 0.0:
                self._climb_suppress_up = False
            else:
                vertical = 0.0
        if actions.take_pressed("jump"):
            center = player.position
            launch = Vec3(
                ladder.outward.x * _CLIMB_JUMP_OUTWARD,
                ladder.outward.y * _CLIMB_JUMP_OUTWARD,
                _CLIMB_JUMP_VELOCITY,
            )
            self._leave_ladder(center, velocity=launch, grounded=False)
            self._climb_cooldown = _CLIMB_COOLDOWN
            return

        climb_speed = _CLIMB_SPEED * vertical
        new_feet = feet + climb_speed * dt
        if new_feet >= ladder.top_z:
            if vertical > 0.0:
                landing = ladder.landing
                self._leave_ladder(
                    Vec3(landing.x, landing.y, landing.z + half),
                    grounded=True,
                )
                return
            new_feet = ladder.top_z
            climb_speed = 0.0
        elif new_feet <= ladder.bottom_z:
            if vertical < 0.0:
                x, y = ladder.climb_xy
                self._leave_ladder(
                    Vec3(x, y, ladder.bottom_z + half),
                    grounded=True,
                )
                return
            new_feet = ladder.bottom_z
            climb_speed = 0.0

        heading = ladder.heading
        player.state.facing = heading
        player.place_climbing(
            ladder.climb_center(new_feet, half),
            heading,
            climb_speed,
        )
        self._collect_clocks()

    def _ladder_prompt(self) -> str | None:
        if self.player is None or self.level is None or not self.player.grounded:
            return None
        pos = self.player.position
        feet = pos.z - self.player.body.half_height
        for ladder in self.level.ladders:
            lx, ly = ladder.climb_xy
            hdist = math.hypot(pos.x - lx, pos.y - ly)
            if abs(feet - ladder.bottom_z) <= 0.50 and hdist <= 1.05:
                return "W — подняться по лестнице"
            if abs(feet - ladder.top_z) <= 0.45 and hdist <= 1.35:
                return "S — спуститься по лестнице"
        return None

    def _notify(self, text: str, *, duration: float = 3.0) -> None:
        if self.toast is None or not text:
            return
        self.toast.set_visible(True)
        self.toast.show(text, duration=duration)

    def _interact(self, item: Interactable) -> None:
        if self.level is None or self.player is None:
            return
        if item.target == "sled":
            self._start_sled(item)
            return
        self.player.puffs.burst(Vec3(item.pos.x, item.pos.y, item.pos.z + 0.75))
        if self.sfx is not None:
            self.sfx.play("collect", volume=0.26, rate=1.5, jitter=0.06)
        labels = self.level.mark_interacted(item.target)
        if labels:
            self._notify("Задание выполнено — " + " · ".join(labels), duration=3.4)
        else:
            self._notify(item.flavor, duration=3.0)

    def _start_sled(self, item: Interactable) -> None:
        if self.player is None or self.level is None or self._sled is not None:
            return
        self._sled = SledRun()
        self._sled_dock = self.level.sled_dock or item.pos
        self._nearby_npc = None
        self._nearby_interactable = None
        if self.story is not None:
            self.story.set_prompt(None)
        self._build_sled_markers()
        self.player.set_seated(True)
        self.player.snap_visual_facing(self._sled.heading)
        if self.sfx is not None:
            self.sfx.play("collect", volume=0.30, rate=1.45, jitter=0.04)

    def _build_sled_markers(self) -> None:
        self._clear_sled_markers()
        run = self._sled
        if run is None:
            return
        for index, pickup in enumerate(run.pickups):
            solid = make_sphere(
                self.services.loader,
                0.16,
                "gold",
                f"sled-light-{index}",
                emissive=True,
            )
            solid.set_pos(pickup.pos.x, pickup.pos.y, 1.05)
            solid.reparent_to(self.services.render)
            glow = make_glow(
                self.base.cam,
                size=0.85,
                tint=(1.0, 0.82, 0.38),
                name=f"sled-light-glow-{index}",
            )
            glow.set_pos(pickup.pos.x, pickup.pos.y, 1.05)
            glow.reparent_to(self.services.render)
            self._sled_markers.append((solid, glow))

    def _clear_sled_markers(self) -> None:
        for solid, glow in self._sled_markers:
            for node in (solid, glow):
                if not node.is_empty():
                    node.remove_node()
        self._sled_markers.clear()

    def _animate_sled_markers(self) -> None:
        run = self._sled
        if run is None:
            return
        for index, (solid, glow) in enumerate(self._sled_markers):
            pickup = run.pickups[index]
            if pickup.collected:
                continue
            bob = math.sin(run.time * 4.0 + index * 0.9) * 0.12
            solid.set_pos(pickup.pos.x, pickup.pos.y, 1.05 + bob)
            solid.set_h(run.time * 120.0)
            glow.set_pos(pickup.pos.x, pickup.pos.y, 1.05 + bob)

    def _fixed_update_sled(self, dt: float) -> None:
        run = self._sled
        player = self.player
        level = self.level
        if run is None or player is None or level is None:
            return
        actions = self.services.actions
        steer = actions.axis("left", "right")
        bell = actions.take_pressed("jump")
        collected = run.update(dt, steer)
        center = Vec3(
            run.pos.x, run.pos.y, player.body.half_height + 0.14
        )
        player.body.teleport(center)
        player.prev = center
        player.curr = center
        player.state.grounded = True
        player.state.crouching = False
        player.state.velocity = run.velocity
        player.state.facing = run.heading
        level.mount_sled(run.pos, run.heading)

        for index in collected:
            pickup = run.pickups[index]
            player.puffs.burst(Vec3(pickup.pos.x, pickup.pos.y, 1.0))
            if self.sfx is not None:
                self.sfx.play("collect", volume=0.34, rate=1.65, jitter=0.04)
            if index < len(self._sled_markers):
                solid, glow = self._sled_markers[index]
                solid.hide()
                glow.hide()
        if bell and self.sfx is not None:
            self.sfx.play("collect", volume=0.22, rate=2.0, jitter=0.06)

        if run.finished:
            self._finish_sled(completed=True)

    def _finish_sled(self, *, completed: bool) -> None:
        run = self._sled
        if run is None or self.player is None or self.level is None:
            return
        dock = self._sled_dock or run.pos
        self._sled = None
        self._clear_sled_markers()
        self.level.park_sled()
        if completed:
            labels = self.level.mark_ridden()
            score = f"Огоньки: {run.collected}/{run.total}"
            if labels:
                text = f"Задание выполнено — {labels[0]} · {score}"
            else:
                text = f"Сани домчали до места! {score}"
            self._notify(text, duration=3.6)
        center = Vec3(
            dock.x, dock.y, dock.z + self.player.body.half_height
        )
        self.player.respawn(center)
        if self.camera is not None:
            self.camera.snap(center)
            self._snap_player_to_camera()
        self._idle_time = 0.0

    # --- диалоги с жителями ------------------------------------------------

    def _start_dialogue(self, npc: Npc) -> None:
        if self._dialogue_npc is not None or self.story is None:
            return
        self._dialogue_npc = npc
        self._dialogue_line = 0
        self._nearby_npc = None
        self._nearby_interactable = None
        if self.level is not None:
            labels = self.level.mark_talked(npc.key)
            if labels:
                # Тост покажем после закрытия диалога, чтобы не спорить с плашкой.
                self._dialogue_toast = "Задание выполнено — " + " · ".join(labels)
        if self.toast is not None:
            self.toast.set_visible(False)
        if self.hud is not None:
            self.hud.set_visible(False)
        self.story.set_prompt(None)
        self._show_dialogue_line()
        self.story.show()
        if self.dialogue_camera is not None and self.player is not None:
            self.dialogue_camera.begin(
                self.player.position,
                npc.pos,
                facing=self.player.facing,
            )

    def _show_dialogue_line(self) -> None:
        npc = self._dialogue_npc
        if npc is None or self.story is None:
            return
        total = len(npc.lines)
        if total <= 0:
            return
        index = max(0, min(self._dialogue_line, total - 1))
        self.story.set_dialogue(
            npc.name,
            npc.role,
            npc.lines[index],
            index=index,
            total=total,
        )

    def _advance_dialogue(self) -> None:
        npc = self._dialogue_npc
        if npc is None or self.story is None:
            return
        self._dialogue_line += 1
        if self._dialogue_line >= len(npc.lines):
            self._close_dialogue()
            return
        self._show_dialogue_line()

    def _close_dialogue(self) -> None:
        self._dialogue_npc = None
        self._dialogue_line = 0
        if self.dialogue_camera is not None:
            self.dialogue_camera.end()
        # После диалогового плана возвращаем игровую камеру за спину Тика.
        if self.camera is not None and self.player is not None:
            self.camera.snap(self.player.position)
            self._snap_player_to_camera()
            self._idle_time = 0.0
        if self.story is not None:
            self.story.hide()
            self.story.set_prompt(None)
        if self.hud is not None and not self._won:
            self.hud.set_visible(True)
        pending = self._dialogue_toast
        self._dialogue_toast = None
        if pending and not self._won:
            self._notify(pending, duration=3.4)

    def _advance(self) -> None:
        """Enter на экране победы: следующий уровень или финальная заставка."""
        if not self._won or self.services.machine.current is not self:
            return
        if self.level is None:
            return
        if self.is_final_level:
            self.services.campaign_minutes = self.campaign_total_minutes
            self.services.campaign_complete = True
            self._ending()
            return
        self.services.campaign_minutes = (
            self._banked_minutes + self.level.collected
        )
        self.services.machine.replace(
            PlayState(
                self.services,
                self._level_path_override,
                campaign_index=self.level_index + 1,
            )
        )

    def _ending(self) -> None:
        if not self._won or self.services.machine.current is not self:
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
        if self._sled is not None:
            self._finish_sled(completed=False)
            return
        self.services.machine.push(PauseState(self.services))

    def _restart(self) -> None:
        if self.campaign is not None:
            self.services.machine.replace(
                PlayState(self.services, campaign_index=self.level_index)
            )
        else:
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
