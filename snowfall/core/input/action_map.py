"""Карта действий: геймплей спрашивает «нажато ли действие», а не «какая клавиша».

Клавиатура/геймпад — деталь реализации. Благодаря этому движок ввода можно
заменить или подключить реплей, не трогая ни одной строки геймплея.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

__all__ = ["ActionMap"]


class ActionMap:
    def __init__(self, bindings: Mapping[str, Sequence[str]]) -> None:
        self._bindings: dict[str, tuple[str, ...]] = {
            action: tuple(keys) for action, keys in bindings.items()
        }
        key_actions: dict[str, list[str]] = {}
        for action, keys in self._bindings.items():
            for key in keys:
                key_actions.setdefault(key, []).append(action)
        self._key_actions: dict[str, tuple[str, ...]] = {
            key: tuple(actions) for key, actions in key_actions.items()
        }
        self._down: set[str] = set()
        self._pressed: set[str] = set()
        self._enabled = True
        self._base: Any | None = None

    # --- состояние ----------------------------------------------------------

    @property
    def bindings(self) -> dict[str, tuple[str, ...]]:
        return dict(self._bindings)

    @property
    def enabled(self) -> bool:
        return self._enabled

    def is_down(self, action: str) -> bool:
        return self._enabled and action in self._down

    def take_pressed(self, action: str) -> bool:
        """True один раз на нажатие. Сбрасывается при чтении."""
        if not self._enabled or action not in self._pressed:
            return False
        self._pressed.discard(action)
        return True

    def axis(self, negative: str, positive: str) -> float:
        return float(self.is_down(positive)) - float(self.is_down(negative))

    # --- мутация состояния (вызывается хуками Panda3D и тестами) -----------

    def press(self, key: str) -> None:
        if not self._enabled:
            return
        actions = self._key_actions.get(key)
        if not actions:
            return
        self._down.update(actions)
        self._pressed.update(actions)

    def release(self, key: str) -> None:
        for action in self._key_actions.get(key, ()):
            self._down.discard(action)

    def clear(self) -> None:
        self._down.clear()
        self._pressed.clear()

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        if not enabled:
            self.clear()

    # --- подключение к Panda3D ---------------------------------------------

    def attach(self, base: Any) -> None:
        if self._base is not None:
            raise RuntimeError("ActionMap уже подключён")
        self._base = base
        for key in self._key_actions:
            base.accept(key, self.press, [key])
            base.accept(f"{key}-up", self.release, [key])

    def detach(self) -> None:
        if self._base is None:
            return
        for key in self._key_actions:
            self._base.ignore(key)
            self._base.ignore(f"{key}-up")
        self._base = None
        self.clear()
