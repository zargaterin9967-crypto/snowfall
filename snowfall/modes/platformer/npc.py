"""Живое поведение жителей деревни: прогулки, паузы, приветствие и разговор.

``NpcBrain`` не знает про Panda3D: на вход — время, позиция игрока и признак
диалога, на выход — поза (координаты, курс и веса жестов). Это позволяет
проверять поведение тестами без окна и переиспользовать его для любого
персонажа. Маршрут задаётся точками на земле вокруг дома: первая точка —
«якорь» жителя, дальше он неспешно обходит остальные и возвращается.
"""

from __future__ import annotations

import math
import random
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

__all__ = ["NpcConfig", "NpcPose", "NpcBrain"]

_IDLE = "idle"
_WALK = "walk"
_GREET = "greet"
_TALK = "talk"


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _angle_delta(target: float, current: float) -> float:
    """Кратчайший поворот от current к target в градусах: [-180, 180)."""
    return ((target - current + 180.0) % 360.0) - 180.0


def _number(values: Mapping[str, Any], key: str, default: float) -> float:
    try:
        return float(values.get(key, default))
    except (TypeError, ValueError):
        return default


@dataclass(frozen=True, slots=True)
class NpcConfig:
    """Параметры поведения жителей (секция ``npcs`` в platformer.yaml)."""

    walk_speed: float = 1.25
    walk_anim_speed: float = 0.55
    turn_speed: float = 220.0
    arrive_radius: float = 0.12
    pause_min: float = 2.4
    pause_max: float = 5.4
    greet_radius: float = 3.1
    greet_release_radius: float = 4.2
    notice_radius: float = 5.4
    greet_duration: float = 1.6
    greet_cooldown: float = 2.8
    activity_chance: float = 0.6
    activity_min: float = 1.8
    activity_max: float = 3.0
    activity_interval_min: float = 4.5
    activity_interval_max: float = 8.5
    look_max: float = 55.0

    @classmethod
    def from_mapping(cls, data: Mapping[str, Any] | None) -> NpcConfig:
        values = data or {}
        default = cls()

        def get(key: str, fallback: float) -> float:
            return _number(values, key, fallback)

        pause_min = max(0.0, get("pause_min", default.pause_min))
        pause_max = max(pause_min, get("pause_max", default.pause_max))
        activity_min = max(0.0, get("activity_min", default.activity_min))
        activity_max = max(activity_min, get("activity_max", default.activity_max))
        interval_min = max(0.0, get("activity_interval_min", default.activity_interval_min))
        interval_max = max(
            interval_min, get("activity_interval_max", default.activity_interval_max)
        )
        greet_radius = max(0.1, get("greet_radius", default.greet_radius))
        return cls(
            walk_speed=max(0.0, get("walk_speed", default.walk_speed)),
            walk_anim_speed=_clamp(
                get("walk_anim_speed", default.walk_anim_speed), 0.05, 1.5
            ),
            turn_speed=max(10.0, get("turn_speed", default.turn_speed)),
            arrive_radius=max(0.02, get("arrive_radius", default.arrive_radius)),
            pause_min=pause_min,
            pause_max=pause_max,
            greet_radius=greet_radius,
            greet_release_radius=max(
                greet_radius,
                get("greet_release_radius", default.greet_release_radius),
            ),
            notice_radius=max(
                greet_radius,
                get("notice_radius", default.notice_radius),
            ),
            greet_duration=max(0.0, get("greet_duration", default.greet_duration)),
            greet_cooldown=max(0.0, get("greet_cooldown", default.greet_cooldown)),
            activity_chance=_clamp(
                get("activity_chance", default.activity_chance), 0.0, 1.0
            ),
            activity_min=activity_min,
            activity_max=activity_max,
            activity_interval_min=interval_min,
            activity_interval_max=interval_max,
            look_max=_clamp(get("look_max", default.look_max), 0.0, 89.0),
        )


@dataclass(frozen=True, slots=True)
class NpcPose:
    """Текущая поза жителя для визуального узла и рига."""

    x: float
    y: float
    heading: float
    moving: float = 0.0
    wave: float = 0.0
    talk: float = 0.0
    activity: float = 0.0
    activity_style: str = ""
    look: float = 0.0
    look_pitch: float = 0.0
    tilt: float = 0.0


class NpcBrain:
    """Конечный автомат жителя: idle → walk → idle, плюс greet и talk."""

    def __init__(
        self,
        *,
        key: str,
        route: tuple[tuple[float, float], ...] | list[tuple[float, float]],
        heading: float,
        activity_style: str = "",
        config: NpcConfig | None = None,
        seed: int | None = None,
    ) -> None:
        if not route:
            raise ValueError("у жителя должен быть хотя бы один пункт маршрута")
        self.key = key
        self.route = tuple((float(x), float(y)) for x, y in route)
        self.activity_style = activity_style
        self.config = config or NpcConfig()
        if seed is None:
            seed = sum((index + 1) * ord(ch) for index, ch in enumerate(key))
        self._rng = random.Random(seed)

        self.x, self.y = self.route[0]
        self.heading = heading % 360.0
        self.state = _IDLE
        self._waypoint = 0
        self._timer = self._rng.uniform(0.6, 2.4)
        self._cooldown = 0.0
        self._armed = True
        self._greet_elapsed = 0.0
        self._activity_left = 0.0
        self._activity_timer = self._rng.uniform(
            self.config.activity_interval_min,
            self.config.activity_interval_max,
        )
        self._moving = 0.0

    # --- обновление ---------------------------------------------------------

    def update(
        self,
        dt: float,
        *,
        player_xy: tuple[float, float] | None = None,
        dialogue: bool = False,
    ) -> NpcPose:
        dt = max(0.0, float(dt))
        cfg = self.config
        if dt > 0.0 and self._cooldown > 0.0:
            self._cooldown = max(0.0, self._cooldown - dt)

        distance: float | None = None
        player_heading: float | None = None
        if player_xy is not None:
            dx = player_xy[0] - self.x
            dy = player_xy[1] - self.y
            distance = math.hypot(dx, dy)
            if distance > 1e-3:
                player_heading = math.degrees(math.atan2(-dx, dy))

        # Разговор важнее прогулки и приветствия: житель останавливается,
        # поворачивается к Тику и жестикулирует.
        if dialogue:
            if self.state != _TALK:
                self._enter_talk()
            if dt > 0.0 and player_heading is not None:
                self._turn_toward(player_heading, dt, cfg.turn_speed * 1.6)
            return NpcPose(self.x, self.y, self.heading, talk=1.0)
        if self.state == _TALK:
            self._leave_talk()

        if distance is not None and not self._armed and distance >= cfg.greet_release_radius:
            self._armed = True

        if (
            distance is not None
            and self._armed
            and self._cooldown <= 0.0
            and distance <= cfg.greet_radius
            and self.state in (_IDLE, _WALK)
        ):
            self._start_greet()

        if self.state == _GREET:
            self._greet_elapsed += dt
            if dt > 0.0 and player_heading is not None:
                self._turn_toward(player_heading, dt, cfg.turn_speed * 1.5)
            if self._greet_elapsed >= cfg.greet_duration:
                self.state = _IDLE
                self._timer = self._rng.uniform(0.8, 1.6)
                self._cooldown = cfg.greet_cooldown
                self._activity_timer = self._rng.uniform(
                    cfg.activity_interval_min, cfg.activity_interval_max
                )
            else:
                return NpcPose(self.x, self.y, self.heading, wave=1.0)

        if self.state == _IDLE:
            self._moving = 0.0
            # Когда игрок стоит рядом, житель поворачивается к нему, даже если
            # уже поздоровался и не машет повторно.
            if (
                dt > 0.0
                and distance is not None
                and player_heading is not None
                and distance <= cfg.greet_radius * 1.15
            ):
                self._turn_toward(player_heading, dt, cfg.turn_speed * 0.8)
            if dt > 0.0:
                self._timer = max(0.0, self._timer - dt)
                if self._activity_left > 0.0:
                    self._activity_left = max(0.0, self._activity_left - dt)
                else:
                    self._activity_timer -= dt
                    if self._activity_timer <= 0.0:
                        if (
                            self.activity_style
                            and self._timer > 0.4
                            and self._rng.random() < cfg.activity_chance
                        ):
                            self._activity_left = self._rng.uniform(
                                cfg.activity_min, cfg.activity_max
                            )
                            self._timer = max(self._timer, self._activity_left + 0.2)
                        self._activity_timer = self._rng.uniform(
                            cfg.activity_interval_min, cfg.activity_interval_max
                        )
            if self._timer <= 0.0 and self._activity_left <= 0.0 and len(self.route) > 1:
                self._waypoint = (self._waypoint + 1) % len(self.route)
                self.state = _WALK
                self._moving = 0.0

        if self.state == _WALK:
            self._walk(dt)

        look = 0.0
        if distance is not None and player_heading is not None and distance <= cfg.notice_radius:
            look = _clamp(_angle_delta(player_heading, self.heading), -cfg.look_max, cfg.look_max)
        activity = 1.0 if self._activity_left > 0.0 else 0.0
        return NpcPose(
            x=self.x,
            y=self.y,
            heading=self.heading,
            moving=self._moving,
            activity=activity,
            activity_style=self.activity_style if activity > 0.0 else "",
            look=look,
        )

    # --- внутренние переходы ------------------------------------------------

    def _walk(self, dt: float) -> None:
        cfg = self.config
        tx, ty = self.route[self._waypoint]
        dx = tx - self.x
        dy = ty - self.y
        remaining = math.hypot(dx, dy)
        if remaining <= cfg.arrive_radius or remaining < 1e-6:
            self.x, self.y = tx, ty
            self._arrive()
            self._moving = 0.0
            return
        if dt <= 0.0:
            self._moving = 0.0
            return
        target = math.degrees(math.atan2(-dx, dy))
        self._turn_toward(target, dt, cfg.turn_speed)
        diff = abs(_angle_delta(target, self.heading))
        # Сначала неспешно разворачиваемся на месте, затем идём — так
        # житель не «скользит боком».
        if diff >= 70.0:
            self._moving = 0.0
            return
        speed_frac = 0.25 + 0.75 * math.cos(math.radians(diff))
        motion = cfg.walk_speed * speed_frac * dt
        if motion >= remaining:
            self.x, self.y = tx, ty
            self._arrive()
            self._moving = 0.0
            return
        self.x += dx / remaining * motion
        self.y += dy / remaining * motion
        self._moving = speed_frac

    def _arrive(self) -> None:
        cfg = self.config
        self.state = _IDLE
        self._timer = self._rng.uniform(cfg.pause_min, cfg.pause_max)
        self._activity_timer = self._rng.uniform(
            cfg.activity_interval_min, cfg.activity_interval_max
        )

    def _turn_toward(self, target: float, dt: float, rate: float) -> None:
        delta = _angle_delta(target, self.heading)
        step = rate * dt
        if abs(delta) <= step:
            self.heading = target % 360.0
        else:
            self.heading = (self.heading + math.copysign(step, delta)) % 360.0

    def _start_greet(self) -> None:
        self.state = _GREET
        self._greet_elapsed = 0.0
        self._armed = False
        self._activity_left = 0.0
        self._moving = 0.0

    def _enter_talk(self) -> None:
        self.state = _TALK
        self._activity_left = 0.0
        self._moving = 0.0

    def _leave_talk(self) -> None:
        cfg = self.config
        self.state = _IDLE
        self._timer = max(self._timer, 0.9)
        self._cooldown = max(self._cooldown, cfg.greet_cooldown)
        self._armed = False
        self._activity_timer = self._rng.uniform(
            cfg.activity_interval_min, cfg.activity_interval_max
        )
