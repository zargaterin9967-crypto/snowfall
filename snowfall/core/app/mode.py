"""Точка расширения: игровой режим.

Ядро не знает, платформер это или что-то ещё. Новый режим = реализация
этого протокола + регистрация. Никаких ``if mode == ...`` в ядре.
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable

from snowfall.core.app.services import Services
from snowfall.core.app.states import AppState

__all__ = ["GameMode", "ModeRegistry"]


@runtime_checkable
class GameMode(Protocol):
    id: str
    title: str

    def register(self, services: Services) -> None:
        """Однократная регистрация ресурсов и валидация контента."""

    def create_initial_state(self, services: Services) -> AppState:
        """Стартовое состояние: интро или меню при запуске."""

    def create_menu_state(self, services: Services) -> AppState:
        """Главное меню без интро (возврат из паузы)."""

    def create_intro_state(self, services: Services) -> AppState:
        """Интро разработчика (однократный показ при запуске)."""

    def create_play_state(self, services: Services) -> AppState:
        """Сразу игра, минуя меню (для отладки и тестов)."""

    def content_roots(self) -> list[Path]:
        """Папки контента режима."""


class ModeRegistry:
    def __init__(self) -> None:
        self._modes: dict[str, GameMode] = {}

    def register(self, mode: GameMode) -> None:
        if mode.id in self._modes:
            raise ValueError(f"режим уже зарегистрирован: {mode.id}")
        self._modes[mode.id] = mode

    def get(self, mode_id: str) -> GameMode:
        try:
            return self._modes[mode_id]
        except KeyError:
            known = ", ".join(sorted(self._modes)) or "—"
            raise KeyError(f"нет режима {mode_id!r}; доступны: {known}") from None

    def all(self) -> tuple[GameMode, ...]:
        return tuple(self._modes.values())
