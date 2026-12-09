"""Композиционный корень: единственное место, где собираются конкретные режимы.

Ядро не знает про платформер — здесь мы его регистрируем.
"""

from __future__ import annotations

import logging
import sys

from snowfall.core.app.bootstrap import SnowfallApp
from snowfall.core.app.mode import ModeRegistry
from snowfall.core.settings.config import load_config
from snowfall.modes.platformer.mode import PlatformerMode

__all__ = ["build_registry", "main"]


def build_registry() -> ModeRegistry:
    registry = ModeRegistry()
    registry.register(PlatformerMode())
    return registry


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)-7s %(name)s: %(message)s",
    )
    config = load_config()
    registry = build_registry()
    try:
        app = SnowfallApp(config, registry)
    except KeyError as exc:
        print(f"[snowfall] {exc}", file=sys.stderr)
        return 1
    app.run()
    return 0
