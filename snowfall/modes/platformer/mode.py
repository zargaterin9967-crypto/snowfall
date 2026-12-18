"""Режим «платформер» — единственный режим M0."""

from __future__ import annotations

from pathlib import Path

from snowfall.core.app.mode import GameMode  # noqa: F401  (документируем контракт)
from snowfall.core.app.services import Services
from snowfall.core.app.states import AppState
from snowfall.core.settings.config import PROJECT_ROOT
from snowfall.core.tuning.store import TuningError

__all__ = ["PlatformerMode"]


class PlatformerMode:
    id = "platformer"
    title = "Снегопад"

    def register(self, services: Services) -> None:
        section = services.tuning.section("platformer")
        if not isinstance(section.get("input"), dict):
            raise TuningError("platformer.yaml: отсутствует секция input")
        if "gravity" not in section or "jump" not in section:
            raise TuningError("platformer.yaml: нужны gravity и jump")

    def create_initial_state(self, services: Services) -> AppState:
        from snowfall.modes.platformer.menu import DeveloperIntroState

        return DeveloperIntroState(services)

    def create_menu_state(self, services: Services) -> AppState:
        from snowfall.modes.platformer.menu import MainMenuState

        return MainMenuState(services)

    def create_intro_state(self, services: Services) -> AppState:
        from snowfall.modes.platformer.menu import DeveloperIntroState

        return DeveloperIntroState(services)

    def create_play_state(self, services: Services) -> AppState:
        from snowfall.modes.platformer.states import PlayState

        return PlayState(services)

    def content_roots(self) -> list[Path]:
        return [PROJECT_ROOT / "content"]
