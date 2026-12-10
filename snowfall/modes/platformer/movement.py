"""Математика движения персонажа. НИ ОДНОГО импорта Panda3D.

Это сердце «ощущения» игры: coyote-time, jump buffer, переменная высота,
двойной прыжок. Модуль детерминирован и тестируется без движка.

Соглашения: Z вверх, +Y вперёд, единицы — метры и секунды.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from snowfall.core.math.vec3 import ZERO, Vec3

__all__ = ["MoveConfig", "MoveState", "MoveCommand", "step", "heading_degrees"]


@dataclass(frozen=True, slots=True)
class MoveConfig:
    # Вертикаль
    gravity: float = 24.0
    jump_velocity: float = 9.6
    jump_release_gravity: float = 2.3
    fall_gravity_scale: float = 1.3
    max_fall_speed: float = 32.0
    # Горизонталь
    run_speed: float = 7.0
    crouch_speed: float = 3.2
    ground_accel: float = 60.0
    air_accel: float = 24.0
    ground_friction: float = 70.0
    air_friction: float = 2.0
    # Прыжковые «поблажки»
    coyote_time: float = 0.12
    buffer_time: float = 0.15
    jump_lockout: float = 0.08
    max_jumps: int = 2
    second_jump_scale: float = 0.9
    # Прижимание к полу: без него персонаж «висит» на высоте луча-пробы.
    ground_snap_velocity: float = -1.5

    @classmethod
    def from_mapping(cls, data: Mapping[str, Any] | None) -> MoveConfig:
        values = data or {}
        jump = values.get("jump", {}) or {}
        default = cls()
        return cls(
            gravity=float(values.get("gravity", default.gravity)),
            jump_velocity=float(jump.get("velocity", default.jump_velocity)),
            jump_release_gravity=float(
                jump.get("release_gravity", default.jump_release_gravity)
            ),
            fall_gravity_scale=float(jump.get("fall_gravity_scale", default.fall_gravity_scale)),
            max_fall_speed=float(jump.get("max_fall_speed", default.max_fall_speed)),
            run_speed=float(values.get("run_speed", default.run_speed)),
            crouch_speed=float(values.get("crouch_speed", default.crouch_speed)),
            ground_accel=float(values.get("ground_accel", default.ground_accel)),
            air_accel=float(values.get("air_accel", default.air_accel)),
            ground_friction=float(values.get("ground_friction", default.ground_friction)),
            air_friction=float(values.get("air_friction", default.air_friction)),
            coyote_time=float(jump.get("coyote_time", default.coyote_time)),
            buffer_time=float(jump.get("buffer_time", default.buffer_time)),
            jump_lockout=float(jump.get("lockout", default.jump_lockout)),
            max_jumps=int(jump.get("max_jumps", default.max_jumps)),
            second_jump_scale=float(jump.get("second_jump_scale", default.second_jump_scale)),
            ground_snap_velocity=float(
                jump.get("ground_snap_velocity", default.ground_snap_velocity)
            ),
        )


@dataclass(slots=True)
class MoveState:
    velocity: Vec3 = field(default_factory=Vec3)
    grounded: bool = False
    jumps_used: int = 0
    coyote: float = 0.0
    buffer: float = 0.0
    lockout: float = 0.0
    facing: float = 0.0
    jumped_this_tick: bool = False
    crouching: bool = False


@dataclass(frozen=True, slots=True)
class MoveCommand:
    wish: Vec3 = ZERO
    jump_pressed: bool = False
    jump_held: bool = False
    crouch: bool = False


def heading_degrees(direction: Vec3) -> float:
    """Угол H для Panda3D: H=0 смотрит в +Y, положительный — против часовой."""
    return math.degrees(math.atan2(-direction.x, direction.y))


def step(
    state: MoveState,
    config: MoveConfig,
    command: MoveCommand,
    dt: float,
    grounded: bool,
) -> None:
    """Продвигает состояние на один фиксированный тик. Мутирует ``state``."""
    state.jumped_this_tick = False

    # --- 1. Таймеры и статус «на земле» -----------------------------------
    if state.lockout > 0.0:
        # Сразу после прыжка физика ещё может считать нас на земле.
        state.lockout = max(0.0, state.lockout - dt)
    else:
        state.grounded = grounded

    if state.grounded:
        state.coyote = config.coyote_time
        state.jumps_used = 0
    else:
        state.coyote = max(0.0, state.coyote - dt)
        if state.coyote <= 0.0 and state.jumps_used == 0:
            # Сошли с края и не прыгнули: «наземный» прыжок сгорел.
            state.jumps_used = 1

    if command.jump_pressed:
        state.buffer = config.buffer_time
    else:
        state.buffer = max(0.0, state.buffer - dt)

    # --- 2. Горизонталь ----------------------------------------------------
    crouching = command.crouch and state.grounded
    wish = command.wish.with_z(0.0)
    if wish.length > 1.0:
        wish = wish.normalized()

    horizontal = Vec3(state.velocity.x, state.velocity.y, 0.0)
    if wish.length > 1e-4:
        speed = config.crouch_speed if crouching else config.run_speed
        target = wish.normalized() * speed
        accel = config.ground_accel if state.grounded else config.air_accel
        horizontal = _move_towards(horizontal, target, accel * dt)
        state.facing = heading_degrees(wish)
    elif state.grounded:
        horizontal = _move_towards(horizontal, ZERO, config.ground_friction * dt)
    else:
        horizontal = _move_towards(horizontal, ZERO, config.air_friction * dt)

    # --- 3. Прыжок ---------------------------------------------------------
    vertical = state.velocity.z
    if state.buffer > 0.0:
        if state.grounded or state.coyote > 0.0:
            vertical = config.jump_velocity
            state.jumps_used = 1
            state.buffer = 0.0
            state.coyote = 0.0
            state.grounded = False
            state.lockout = config.jump_lockout
            state.jumped_this_tick = True
        elif command.jump_pressed and state.jumps_used < config.max_jumps:
            # Воздушный прыжок — только по свежему нажатию, иначе буфер
            # «съедал» бы двойной прыжок перед приземлением.
            vertical = config.jump_velocity * config.second_jump_scale
            state.jumps_used += 1
            state.buffer = 0.0
            state.jumped_this_tick = True

    # --- 4. Гравитация -----------------------------------------------------
    if not state.jumped_this_tick:
        if vertical > 0.0:
            gravity = config.gravity * (
                1.0 if command.jump_held else config.jump_release_gravity
            )
        elif vertical < 0.0:
            gravity = config.gravity * config.fall_gravity_scale
        else:
            gravity = config.gravity
        vertical = max(vertical - gravity * dt, -config.max_fall_speed)

    if state.grounded and vertical < 0.0:
        # Прижимаем капсулу к поверхности: иначе она висит на высоте пробы.
        vertical = config.ground_snap_velocity

    state.velocity = Vec3(horizontal.x, horizontal.y, vertical)
    # В воздухе присед не держится: после прыжка сразу возвращаемся к обычной позе.
    state.crouching = command.crouch and state.grounded


def _move_towards(current: Vec3, target: Vec3, max_delta: float) -> Vec3:
    if max_delta <= 0.0:
        return current
    delta = target - current
    distance = delta.length
    if distance <= max_delta or distance < 1e-9:
        return target
    return current + delta * (max_delta / distance)
