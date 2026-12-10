"""Типизированная шина событий.

События — факты в прошедшем времени и только данные (без NodePath).
Подписчик не может через событие менять состояние отправителя.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from snowfall.core.math.vec3 import Vec3

__all__ = [
    "EventBus",
    "Footstep",
    "Jumped",
    "Landed",
    "SnowflakeCollected",
    "TuningReloaded",
    "LevelRestarted",
]

Handler = Callable[[Any], None]


@dataclass(frozen=True, slots=True)
class Footstep:
    """Шаг по снегу: side 0 — левая нога, 1 — правая."""

    side: int = 0


@dataclass(frozen=True, slots=True)
class Jumped:
    double: bool = False


@dataclass(frozen=True, slots=True)
class Landed:
    fall_speed: float = 0.0


@dataclass(frozen=True, slots=True)
class SnowflakeCollected:
    amount: int
    position: Vec3


@dataclass(frozen=True, slots=True)
class TuningReloaded:
    pass


@dataclass(frozen=True, slots=True)
class LevelRestarted:
    reason: str


class EventBus:
    def __init__(self) -> None:
        self._handlers: dict[type, list[Handler]] = defaultdict(list)

    def subscribe(self, event_type: type, handler: Handler) -> None:
        self._handlers[event_type].append(handler)

    def unsubscribe(self, event_type: type, handler: Handler) -> None:
        handlers = self._handlers.get(event_type)
        if handlers and handler in handlers:
            handlers.remove(handler)

    def publish(self, event: object) -> int:
        """Возвращает число вызванных обработчиков."""
        called = 0
        for handler in tuple(self._handlers.get(type(event), ())):
            handler(event)
            called += 1
        return called

    def clear(self) -> None:
        self._handlers.clear()
