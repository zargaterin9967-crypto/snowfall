"""Состояния приложения и стек состояний.

Пауза — это push(PauseState), а не флаг: игра под ней замирает,
но продолжает рисоваться.
"""

from __future__ import annotations

from snowfall.core.app.services import Services

__all__ = ["AppState", "StateMachine"]


class AppState:
    name: str = "state"

    def __init__(self, services: Services) -> None:
        self.services = services
        self.base = services.base

    def enter(self) -> None:
        """Состояние стало верхним и активным."""

    def exit(self) -> None:
        """Состояние снимается со стека навсегда."""

    def pause(self) -> None:
        """Сверху положили другое состояние."""

    def resume(self) -> None:
        """Верхнее состояние сняли, мы снова активны."""

    def fixed_update(self, dt: float) -> None:
        """Тик симуляции (1/60)."""

    def frame_update(self, dt: float, alpha: float) -> None:
        """Кадр рендера. alpha — доля незавершённого тика."""


class StateMachine:
    def __init__(self, services: Services) -> None:
        self.services = services
        self._stack: list[AppState] = []

    @property
    def stack(self) -> tuple[AppState, ...]:
        return tuple(self._stack)

    @property
    def current(self) -> AppState | None:
        return self._stack[-1] if self._stack else None

    def push(self, state: AppState) -> None:
        if self._stack:
            self._stack[-1].pause()
        self._stack.append(state)
        state.enter()

    def pop(self) -> AppState | None:
        if not self._stack:
            return None
        state = self._stack.pop()
        state.exit()
        if self._stack:
            self._stack[-1].resume()
        return state

    def replace(self, state: AppState) -> None:
        while self._stack:
            self._stack.pop().exit()
        self.push(state)

    def clear(self) -> None:
        while self._stack:
            self._stack.pop().exit()

    def fixed_update(self, dt: float) -> None:
        if self._stack:
            self._stack[-1].fixed_update(dt)

    def frame_update(self, dt: float, alpha: float) -> None:
        if self._stack:
            self._stack[-1].frame_update(dt, alpha)
