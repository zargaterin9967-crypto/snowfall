"""Адаптер персонажа: чистая логика движения → Bullet → визуал.

Физическое тело — невидимая капсула; снаружи — модель Kenney с простой
процедурной анимацией (покачивание на бегу и наклон вперёд).
"""

from __future__ import annotations

import logging
import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from panda3d.core import NodePath

from snowfall.core.app.services import Services
from snowfall.core.math.vec3 import Vec3
from snowfall.core.physics.character import CharacterBody
from snowfall.core.render.graybox import make_blob_shadow, make_hero_accessories, make_player_visual
from snowfall.core.render.models import ModelError, load_model
from snowfall.core.settings.config import PROJECT_ROOT
from snowfall.modes.platformer.movement import (
    MoveCommand,
    MoveConfig,
    MoveState,
    step,
)

__all__ = ["PlayerSkin", "Player"]

_LOG = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class PlayerSkin:
    model: str = "content/models/characters/character-l.bam"
    height: float = 1.85
    yaw: float = 180.0
    bob_height: float = 0.04
    lean_degrees: float = 7.0
    accessories: bool = True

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
        self.body = CharacterBody(services.physics, spawn)

        self.visual = NodePath("player")
        self.visual.reparent_to(services.render)
        self.pivot = NodePath("player-pivot")
        self.pivot.reparent_to(self.visual)

        self.model = self._build_model(services, self.skin, self.body.half_height)
        self.model.reparent_to(self.pivot)

        self.shadow = make_blob_shadow(services.loader)
        self.shadow.reparent_to(services.render)

        self.state = MoveState()
        self.prev = spawn
        self.curr = spawn
        self._facing = 0.0
        self._walk_phase = 0.0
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

    # --- цикл ---------------------------------------------------------------

    def tick(self, dt: float, command: MoveCommand) -> None:
        grounded = self.body.on_ground()
        step(self.state, self.config, command, dt, grounded)
        self.body.set_velocity(self.state.velocity)

    def after_physics(self) -> None:
        self.prev = self.curr
        self.curr = self.body.position

    def frame_update(self, dt: float, alpha: float) -> None:
        a = min(max(alpha, 0.0), 1.0)
        self._sync_visual(self.prev.lerp(self.curr, a))
        self._animate(dt)
        self._update_shadow()

    # --- анимация -----------------------------------------------------------

    def _animate(self, dt: float) -> None:
        velocity = self.state.velocity
        speed = math.hypot(velocity.x, velocity.y)
        run_speed = max(self.config.run_speed, 1e-6)
        speed_frac = min(1.0, speed / run_speed)

        if self.state.grounded and speed_frac > 0.05:
            self._walk_phase += dt * (6.0 + 8.0 * speed_frac)
        else:
            self._walk_phase += dt * 2.0

        if self.state.grounded:
            bob = abs(math.sin(self._walk_phase)) * self.skin.bob_height * speed_frac
        else:
            bob = 0.0

        lean = -self.skin.lean_degrees * speed_frac
        if not self.state.grounded:
            lean *= 0.4

        # Плавно, чтобы не дёргалось на смене скорости.
        current = self.pivot.get_pos()
        target_z = bob
        k = min(1.0, 14.0 * dt)
        self.pivot.set_pos(current.x, current.y, current.z + (target_z - current.z) * k)

        current_p = self.pivot.get_p()
        self.pivot.set_p(current_p + (lean - current_p) * k)

        delta = ((self.state.facing - self._facing + 180.0) % 360.0) - 180.0
        self._facing += delta * min(1.0, 18.0 * dt)
        self.visual.set_h(self._facing)

    # --- сервис -------------------------------------------------------------

    def respawn(self, spawn: Vec3) -> None:
        self.body.teleport(spawn)
        self.prev = spawn
        self.curr = spawn
        self.state = MoveState()
        self._facing = 0.0
        self._walk_phase = 0.0
        self._sync_visual(spawn)

    def destroy(self) -> None:
        self.body.destroy()
        self.shadow.remove_node()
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
        path = PROJECT_ROOT / skin.model
        try:
            model = load_model(services.loader, path, target_height=skin.height)
            model.set_h(skin.yaw)
            if skin.accessories:
                make_hero_accessories(services.loader, skin.height).reparent_to(model)
            return model
        except ModelError as exc:
            _LOG.warning("%s — использую запасного снеговика", exc)
            fallback = make_player_visual(services.loader)
            fallback.set_scale(0.92)
            # Снеговик нарисован вокруг центра капсулы, а не от ступней.
            fallback.set_z(half_height)
            return fallback
