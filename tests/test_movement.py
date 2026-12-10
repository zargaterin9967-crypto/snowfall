"""Тесты чистой математики движения. Работают без Panda3D и без окна."""

from __future__ import annotations

import pytest

from snowfall.core.math.vec3 import Vec3
from snowfall.modes.platformer.movement import (
    MoveCommand,
    MoveConfig,
    MoveState,
    heading_degrees,
    step,
)

DT = 1.0 / 60.0


class GroundSim:
    """Мини-мир: плоскость z=0 и персонаж, интегрирующий вертикаль."""

    def __init__(self, config: MoveConfig, start_z: float = 0.0) -> None:
        self.config = config
        self.state = MoveState()
        self.z = start_z
        self.apex = start_z

    def tick(self, command: MoveCommand) -> None:
        grounded = self.z <= 1e-6 and self.state.velocity.z <= 0.0
        step(self.state, self.config, command, DT, grounded)
        self.z += self.state.velocity.z * DT
        if self.z < 0.0:
            self.z = 0.0
        self.apex = max(self.apex, self.z)

    def run(self, frames: int, command_for=None) -> None:
        for index in range(frames):
            command = command_for(index, self.state) if command_for else MoveCommand()
            self.tick(command)


def test_jump_height_is_reasonable() -> None:
    sim = GroundSim(MoveConfig())
    sim.run(120, lambda i, s: MoveCommand(jump_pressed=(i == 0), jump_held=True))
    # v^2 / 2g = 9.6^2 / 48 = 1.92 м, с поправкой на дискретизацию.
    assert 1.5 < sim.apex < 2.3


def test_releasing_jump_early_gives_lower_apex() -> None:
    held = GroundSim(MoveConfig())
    held.run(120, lambda i, s: MoveCommand(jump_pressed=(i == 0), jump_held=True))

    cut = GroundSim(MoveConfig())
    cut.run(120, lambda i, s: MoveCommand(jump_pressed=(i == 0), jump_held=False))

    assert cut.apex < held.apex * 0.8
    assert cut.apex > 0.2


def test_double_jump_is_higher_than_single() -> None:
    single = GroundSim(MoveConfig())
    single.run(150, lambda i, s: MoveCommand(jump_pressed=(i == 0), jump_held=True))

    double = GroundSim(MoveConfig())
    double.run(
        150,
        lambda i, s: MoveCommand(jump_pressed=(i in (0, 22)), jump_held=True),
    )

    assert double.apex > single.apex + 0.5


def test_coyote_time_allows_jump_after_leaving_ledge() -> None:
    config = MoveConfig()
    state = MoveState()
    for _ in range(10):
        step(state, config, MoveCommand(), DT, grounded=True)
    for _ in range(6):  # 0.1 с в воздухе — coyote ещё жив
        step(state, config, MoveCommand(), DT, grounded=False)

    assert state.coyote > 0.0
    step(state, config, MoveCommand(jump_pressed=True, jump_held=True), DT, grounded=False)
    assert state.velocity.z > 5.0
    assert state.jumps_used == 1


def test_falling_off_ledge_consumes_ground_jump() -> None:
    config = MoveConfig()
    state = MoveState()
    for _ in range(10):
        step(state, config, MoveCommand(), DT, grounded=True)
    for _ in range(20):  # coyote истёк
        step(state, config, MoveCommand(), DT, grounded=False)

    assert state.jumps_used == 1

    step(state, config, MoveCommand(jump_pressed=True, jump_held=True), DT, grounded=False)
    assert state.jumps_used == 2  # это был воздушный прыжок

    step(state, config, MoveCommand(jump_pressed=True, jump_held=True), DT, grounded=False)
    assert state.jumps_used == 2  # больше прыжков нет


def test_jump_buffer_triggers_on_landing() -> None:
    config = MoveConfig()
    state = MoveState()
    state.velocity = Vec3(0.0, 0.0, -6.0)
    state.jumps_used = config.max_jumps  # все прыжки уже потрачены

    step(state, config, MoveCommand(jump_pressed=True), DT, grounded=False)
    assert state.buffer > 0.0

    for _ in range(5):
        step(state, config, MoveCommand(), DT, grounded=False)

    step(state, config, MoveCommand(), DT, grounded=True)
    assert state.velocity.z > 0.0


def test_horizontal_speed_reaches_run_speed() -> None:
    config = MoveConfig()
    state = MoveState()
    command = MoveCommand(wish=Vec3(0.0, 1.0, 0.0))
    for _ in range(60):
        step(state, config, command, DT, grounded=True)

    assert state.velocity.y == pytest.approx(config.run_speed, rel=0.05)
    assert state.velocity.x == 0.0


def test_crouch_speed_is_slower_than_run() -> None:
    config = MoveConfig()
    state = MoveState()
    command = MoveCommand(wish=Vec3(0.0, 1.0, 0.0), crouch=True)
    for _ in range(60):
        step(state, config, command, DT, grounded=True)

    assert state.crouching is True
    assert state.velocity.y == pytest.approx(config.crouch_speed, rel=0.05)
    assert state.velocity.y < config.run_speed * 0.6


def test_crouch_is_released_in_air_and_after_landing() -> None:
    config = MoveConfig()
    state = MoveState()
    command = MoveCommand(wish=Vec3(0.0, 1.0, 0.0), crouch=True)

    for _ in range(10):
        step(state, config, command, DT, grounded=True)
    assert state.crouching is True

    step(state, config, command, DT, grounded=False)
    assert state.crouching is False

    step(state, config, command, DT, grounded=True)
    assert state.crouching is True


def test_diagonal_wish_is_normalized() -> None:
    config = MoveConfig()
    state = MoveState()
    command = MoveCommand(wish=Vec3(1.0, 1.0, 0.0))
    for _ in range(60):
        step(state, config, command, DT, grounded=True)

    speed = (state.velocity.x**2 + state.velocity.y**2) ** 0.5
    assert speed == pytest.approx(config.run_speed, rel=0.05)


def test_friction_stops_player() -> None:
    config = MoveConfig()
    state = MoveState(velocity=Vec3(0.0, 6.0, 0.0))
    for _ in range(60):
        step(state, config, MoveCommand(), DT, grounded=True)
    assert abs(state.velocity.y) < 0.01


def test_heading_matches_panda_convention() -> None:
    assert heading_degrees(Vec3(0.0, 1.0, 0.0)) == pytest.approx(0.0)
    assert heading_degrees(Vec3(-1.0, 0.0, 0.0)) == pytest.approx(90.0)
    assert heading_degrees(Vec3(1.0, 0.0, 0.0)) == pytest.approx(-90.0)


def test_gravity_is_capped_at_max_fall_speed() -> None:
    config = MoveConfig()
    state = MoveState()
    for _ in range(600):
        step(state, config, MoveCommand(), DT, grounded=False)
    assert state.velocity.z == pytest.approx(-config.max_fall_speed, rel=0.01)
