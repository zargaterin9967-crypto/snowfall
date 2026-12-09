"""Адаптер персонажа: чистая логика движения → Bullet → визуал.

Физическое тело невидимо; визуал интерполируется между двумя последними
тиками, чтобы картинка была плавной при любой частоте кадров.
"""

from __future__ import annotations

from panda3d.core import NodePath

from snowfall.core.app.services import Services
from snowfall.core.math.vec3 import Vec3
from snowfall.core.physics.character import CharacterBody
from snowfall.core.render.graybox import make_player_visual
from snowfall.modes.platformer.movement import (
    MoveCommand,
    MoveConfig,
    MoveState,
    step,
)

__all__ = ["Player"]


class Player:
    def __init__(self, services: Services, spawn: Vec3, config: MoveConfig) -> None:
        self.services = services
        self.config = config
        self.body = CharacterBody(services.physics, spawn)
        self.visual: NodePath = make_player_visual(services.loader)
        self.visual.reparent_to(services.render)

        self.state = MoveState()
        self.prev = spawn
        self.curr = spawn
        self._facing = 0.0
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
        self._sync_visual(spawn)

    def destroy(self) -> None:
        self.body.destroy()
        self.visual.remove_node()

    def _sync_visual(self, position: Vec3) -> None:
        self.visual.set_pos(position.x, position.y, position.z)
