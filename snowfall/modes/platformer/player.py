"""Адаптер персонажа: чистая логика движения → Bullet → визуал.

Физическое тело — невидимая капсула; снаружи — модель Kenney с процедурной
походкой по суставам, наклоном на скорости, снежной пылью и приседанием
на приземлении.
"""

from __future__ import annotations

import logging
import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from panda3d.core import NodePath

from snowfall.core.app.services import Services
from snowfall.core.events.bus import Footstep, Jumped, Landed
from snowfall.core.math.vec3 import Vec3
from snowfall.core.physics.character import CharacterBody
from snowfall.core.render.footsteps import SnowPuffs
from snowfall.core.render.graybox import (
    make_blob_shadow,
    make_hero_hat,
    make_hero_scarf,
    make_player_visual,
)
from snowfall.core.render.models import ModelError, load_model
from snowfall.core.render.rig import BlockyRig
from snowfall.core.render.snowman import SnowmanRig
from snowfall.core.settings.config import PROJECT_ROOT
from snowfall.modes.platformer.movement import (
    MoveCommand,
    MoveConfig,
    MoveState,
    step,
)

__all__ = ["PlayerSkin", "Player"]

_LOG = logging.getLogger(__name__)

# Присед: риг укорачивает ноги и опускает корпус. Капсула не меняется,
# поэтому это визуальный режим, а не проход под низкими препятствиями.
_CROUCH_FALLBACK_DROP = 0.12
_CROUCH_BLEND = 12.0
_SEAT_BLEND = 12.0
_CLIMB_BLEND = 14.0
_CLIMB_ANIM_SPEED = 2.4
# Имена скин-слотов, которые собираются процедурным снеговиком Тиком.
_SNOWMAN_MODELS = frozenset({"snowman", "snowman-tick", "builtin:snowman", ""})


@dataclass(frozen=True, slots=True)
class PlayerSkin:
    model: str = "content/models/characters/character-k.bam"
    height: float = 1.85
    yaw: float = 180.0
    bob_height: float = 0.04
    lean_degrees: float = 7.0
    accessories: bool = True
    animation: bool = True

    @classmethod
    def from_mapping(cls, data: Mapping[str, Any] | None) -> PlayerSkin:
        values = data or {}
        default = cls()
        return cls(
            model=str(values.get("model", default.model)),
            height=float(values.get("height", default.height)),
            yaw=float(values.get("yaw", default.yaw)),
            bob_height=float(values.get("bob_height", default.bob_height)),
            lean_degrees=float(values.get("lean_degrees", default.lean_degrees)),
            accessories=bool(values.get("accessories", default.accessories)),
            animation=bool(values.get("animation", default.animation)),
        )


class Player:
    def __init__(
        self,
        services: Services,
        spawn: Vec3,
        config: MoveConfig,
        skin: PlayerSkin | None = None,
    ) -> None:
        self.services = services
        self.config = config
        self.skin = skin or PlayerSkin()
        self.is_snowman = self.skin.model.strip().lower() in _SNOWMAN_MODELS
        self.body = CharacterBody(services.physics, spawn)

        self.visual = NodePath("player")
        self.visual.reparent_to(services.render)
        self.pivot = NodePath("player-pivot")
        self.pivot.reparent_to(self.visual)

        self.model = self._build_model(services, self.skin, self.body.half_height)
        self.model.reparent_to(self.pivot)
        self.rig = (
            BlockyRig.create(self.model)
            if self.skin.animation and not self.is_snowman
            else None
        )
        self.snowman = (
            SnowmanRig.create(self.model)
            if self.skin.animation and self.is_snowman
            else None
        )
        self._attach_accessories(services)

        self.shadow = make_blob_shadow(services.loader)
        self.shadow.reparent_to(services.render)
        self.puffs = SnowPuffs(services.loader, services.render)

        self.state = MoveState()
        self.prev = spawn
        self.curr = spawn
        self._facing = 0.0
        self._visual_facing = 0.0
        self._walk_phase = 0.0
        self._last_step = 0
        self._was_grounded = True
        self._prev_vz = 0.0
        self._squash = 0.0
        self._crouch = 0.0
        self._seated = False
        self._seat = 0.0
        self._climbing = False
        self._climb = 0.0
        self._sync_visual(spawn)

    # --- доступ для состояний/отладки --------------------------------------

    @property
    def position(self) -> Vec3:
        return self.curr

    @property
    def velocity(self) -> Vec3:
        return self.state.velocity

    @property
    def grounded(self) -> bool:
        return self.state.grounded

    @property
    def crouching(self) -> bool:
        return self.state.crouching

    @property
    def seated(self) -> bool:
        """Едет на санях: ноги вытянуты вперёд и не шагают."""
        return self._seated

    def set_seated(self, seated: bool) -> None:
        self._seated = bool(seated)

    @property
    def climbing(self) -> bool:
        """Висит на настенной лестнице: физика ведёт по полотну вручную."""
        return self._climbing

    def set_climbing(self, climbing: bool) -> None:
        self._climbing = bool(climbing)

    @property
    def facing(self) -> float:
        """Сглаженное направление движения (H, градусы) для автодоворота камеры."""
        return self._facing

    @property
    def visual_facing(self) -> float:
        """Куда сейчас развёрнута модель: во front-view — лицом к камере."""
        return self._visual_facing

    def snap_visual_facing(self, heading: float) -> None:
        """Мгновенно развернуть модель (старт, респавн, возврат из катсцены)."""
        self._visual_facing = heading % 360.0
        self.visual.set_h(self._visual_facing)

    # --- цикл ---------------------------------------------------------------

    def tick(self, dt: float, command: MoveCommand) -> None:
        grounded = self.body.on_ground()
        jumps_before = self.state.jumps_used
        step(self.state, self.config, command, dt, grounded)
        if self.state.jumps_used > jumps_before:
            self.services.events.publish(Jumped(double=self.state.jumps_used > 1))
        self.body.set_velocity(self.state.velocity)

    def after_physics(self) -> None:
        self.prev = self.curr
        self.curr = self.body.position

    def place_climbing(
        self,
        position: Vec3,
        facing: float,
        vertical_speed: float,
    ) -> None:
        """Поставить капсулу на линию лестницы (без Bullet-коллизий)."""
        self.prev = self.curr
        self.curr = position
        self.body.teleport(position)
        self.state.velocity = Vec3(0.0, 0.0, vertical_speed)
        self.state.grounded = False
        self.state.crouching = False
        self.state.jumps_used = 0
        self.state.coyote = 0.0
        self.state.buffer = 0.0
        self.state.lockout = 0.0
        self.state.jumped_this_tick = False
        self.state.facing = facing
        self._prev_vz = vertical_speed

    def end_climb(
        self,
        position: Vec3,
        *,
        velocity: Vec3 | None = None,
        grounded: bool = True,
    ) -> None:
        """Сойти с лестницы: вернуть капсулу в мир с нужной скоростью."""
        self.set_climbing(False)
        self.body.teleport(position)
        self.prev = self.curr
        self.curr = position
        launch = velocity or Vec3()
        self.state.velocity = launch
        self.state.grounded = grounded
        self.state.crouching = False
        self.state.jumps_used = 0 if grounded else 1
        self.state.coyote = self.config.coyote_time if grounded else 0.0
        self.state.buffer = 0.0
        self.state.lockout = 0.0
        self.state.jumped_this_tick = False
        self._was_grounded = grounded
        self._prev_vz = launch.z

    def frame_update(
        self,
        dt: float,
        alpha: float,
        *,
        view_yaw: float | None = None,
        face_heading: float | None = None,
    ) -> None:
        a = min(max(alpha, 0.0), 1.0)
        self._sync_visual(self.prev.lerp(self.curr, a))
        self._animate(dt, view_yaw=view_yaw, face_heading=face_heading)
        self.puffs.update(dt)
        self._update_shadow()

    # --- анимация -----------------------------------------------------------

    def _animate(
        self,
        dt: float,
        *,
        view_yaw: float | None = None,
        face_heading: float | None = None,
    ) -> None:
        velocity = self.state.velocity
        speed = math.hypot(velocity.x, velocity.y)
        run_speed = max(self.config.run_speed, 1e-6)
        speed_frac = min(1.0, speed / run_speed)
        grounded = self.state.grounded

        landed = grounded and not self._was_grounded and self._prev_vz < -4.0
        fall_speed = -self._prev_vz
        self._was_grounded = grounded
        self._prev_vz = velocity.z
        if landed:
            self._squash = 1.0
            self.services.events.publish(Landed(fall_speed=fall_speed))

        target_crouch = 1.0 if self.state.crouching else 0.0
        self._crouch += (target_crouch - self._crouch) * min(1.0, _CROUCH_BLEND * dt)
        target_seat = 1.0 if self._seated else 0.0
        self._seat += (target_seat - self._seat) * min(1.0, _SEAT_BLEND * dt)
        target_climb = 1.0 if self._climbing else 0.0
        self._climb += (target_climb - self._climb) * min(1.0, _CLIMB_BLEND * dt)
        speed_frac *= (1.0 - self._seat) * (1.0 - self._climb)

        if self.rig is not None:
            self.rig.update(
                dt,
                speed_frac,
                grounded,
                velocity.z,
                crouch=self._crouch,
                seated=self._seat,
                climbing=self._climb,
                climb_speed=velocity.z / _CLIMB_ANIM_SPEED,
            )
            target_bob = 0.0
            if grounded and speed_frac > 0.15:
                step = int(self.rig.phase / math.pi)
                if step != self._last_step:
                    self._last_step = step
                    self._spawn_footstep(step)
        elif self.snowman is not None:
            # Снеговик сам катится-переваливается: риг двигает корпус, ветки,
            # голову и шапку, а шаги отмечаем по фазе перевалки.
            self.snowman.update(
                dt,
                speed_frac,
                grounded,
                velocity.z,
                crouch=self._crouch,
            )
            target_bob = 0.0
            if grounded and speed_frac > 0.15:
                step = int(self.snowman.phase / math.pi)
                if step != self._last_step:
                    self._last_step = step
                    self._spawn_footstep(step)
        else:
            if grounded and speed_frac > 0.05:
                self._walk_phase += dt * (6.0 + 8.0 * speed_frac)
            else:
                self._walk_phase += dt * 2.0
            target_bob = (
                abs(math.sin(self._walk_phase)) * self.skin.bob_height * speed_frac
                if grounded
                else 0.0
            )

        if self.rig is None:
            target_bob -= _CROUCH_FALLBACK_DROP * self._crouch
        lean = -self.skin.lean_degrees * speed_frac
        if not grounded:
            lean *= 0.4

        # Плавно, чтобы не дёргалось на смене скорости.
        current = self.pivot.get_pos()
        k = min(1.0, 14.0 * dt)
        self.pivot.set_pos(current.x, current.y, current.z + (target_bob - current.z) * k)

        current_p = self.pivot.get_p()
        self.pivot.set_p(current_p + (lean - current_p) * k)

        # Приземление: короткое приседание, чтобы удар читался.
        if self._squash > 0.0:
            self._squash = max(0.0, self._squash - dt * 5.5)
        squash = self._squash
        self.pivot.set_scale(
            1.0 + 0.07 * squash,
            1.0 + 0.07 * squash,
            1.0 - 0.13 * squash,
        )

        turn = min(1.0, 18.0 * dt)
        delta = ((self.state.facing - self._facing + 180.0) % 360.0) - 180.0
        self._facing = (self._facing + delta * turn) % 360.0

        # Вид со спины: модель смотрит туда, куда движется персонаж.
        # В front-view (view_yaw задан) — всегда лицом к камере: движение
        # остаётся обычным (W — вглубь кадра, A/D — боком), а игрок видит
        # лицо Тика. В диалоге (face_heading) Тик поворачивается к жителю,
        # чтобы боковая камера показала его лицо, а не затылок.
        if face_heading is not None:
            target_visual = face_heading % 360.0
        elif view_yaw is None:
            target_visual = self._facing
        else:
            target_visual = (view_yaw + 180.0) % 360.0
        vdelta = ((target_visual - self._visual_facing + 180.0) % 360.0) - 180.0
        self._visual_facing = (self._visual_facing + vdelta * turn) % 360.0
        self.visual.set_h(self._visual_facing)

    def _attach_accessories(self, services: Services) -> None:
        """Шапка едет за головой, шарф — за торсом, вместе с анимацией."""
        if self.is_snowman or not self.skin.accessories or self.rig is None:
            return
        hat = make_hero_hat(services.loader, self.skin.height)
        hat.reparent_to(self.model)
        hat.wrt_reparent_to(self.rig.head)
        scarf = make_hero_scarf(services.loader, self.skin.height)
        scarf.reparent_to(self.model)
        scarf.wrt_reparent_to(self.rig.torso)

    def _spawn_footstep(self, step: int) -> None:
        left = step % 2 == 0
        angle = math.radians(self._visual_facing)
        side = 0.13 if left else -0.13
        feet = self.visual.get_pos()
        self.puffs.burst(
            Vec3(
                feet.x + side * math.cos(angle),
                feet.y + side * math.sin(angle),
                feet.z + 0.04,
            ),
            0.25 if left else -0.25,
        )
        self.services.events.publish(Footstep(side=0 if left else 1))

    # --- сервис -------------------------------------------------------------

    def respawn(self, spawn: Vec3) -> None:
        self.body.teleport(spawn)
        self.prev = spawn
        self.curr = spawn
        self.state = MoveState()
        self._facing = 0.0
        self._walk_phase = 0.0
        self._last_step = 0
        self._was_grounded = False
        self._prev_vz = 0.0
        self._squash = 0.0
        self._crouch = 0.0
        self._seated = False
        self._seat = 0.0
        self._climbing = False
        self._climb = 0.0
        self.pivot.set_pos(0.0, 0.0, 0.0)
        self.pivot.set_p(0.0)
        self.pivot.set_scale(1.0)
        if self.rig is not None:
            self.rig.phase = 0.0
            self.rig.pose(phase=0.0, speed_frac=0.0, grounded=True)
        if self.snowman is not None:
            self.snowman.reset()
        self._sync_visual(spawn)

    def destroy(self) -> None:
        self.body.destroy()
        self.shadow.remove_node()
        self.puffs.destroy()
        self.visual.remove_node()

    def _sync_visual(self, position: Vec3) -> None:
        feet = position - Vec3(0.0, 0.0, self.body.half_height)
        self.visual.set_pos(feet.x, feet.y, feet.z)

    def _update_shadow(self) -> None:
        distance = self.body.ground_distance()
        if distance is None or distance > 5.0:
            self.shadow.hide()
            return
        feet = self.curr - Vec3(0.0, 0.0, self.body.half_height)
        self.shadow.set_pos(feet.x, feet.y, feet.z - distance + 0.02)
        self.shadow.show()

    # --- сборка визуала -----------------------------------------------------

    @staticmethod
    def _build_model(services: Services, skin: PlayerSkin, half_height: float) -> NodePath:
        model_name = skin.model.strip().lower()
        if model_name in _SNOWMAN_MODELS:
            return make_player_visual(services.loader)
        path = PROJECT_ROOT / skin.model
        try:
            model = load_model(services.loader, path, target_height=skin.height)
            model.set_h(skin.yaw)
            return model
        except ModelError as exc:
            _LOG.warning("%s — использую снеговика Тика", exc)
            return make_player_visual(services.loader)
