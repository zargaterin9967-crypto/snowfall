"""Звуковые эффекты: обёртка над ``loader.loadSfx`` с безопасным фолбэком.

Если аудио-менеджера нет (headless, нет устройства) или файл не найден,
игра просто играет без звука — никаких исключений в игровом цикле.
"""

from __future__ import annotations

import logging
import random
from contextlib import suppress
from pathlib import Path
from typing import Any

from panda3d.core import Filename

__all__ = ["Sfx"]

_LOG = logging.getLogger(__name__)


class Sfx:
    def __init__(self, base: Any, directory: Path) -> None:
        self._sounds: dict[str, list[Any]] = {}
        self._next: dict[str, int] = {}
        if not getattr(base, "sfxManagerList", None):
            return

        mapping: dict[str, list[Path]] = {
            "step": [directory / f"step-{index}.ogg" for index in range(5)],
            "collect": [directory / "collect.ogg"],
            "win": [directory / "win.ogg"],
        }
        for name, paths in mapping.items():
            loaded: list[Any] = []
            for path in paths:
                if not path.exists():
                    continue
                try:
                    sound = base.loader.loadSfx(
                        Filename.from_os_specific(str(path))
                    )
                except Exception:  # noqa: BLE001 - звук не должен ломать игру
                    _LOG.warning("не загрузился звук %s", path.name)
                    continue
                if sound is not None:
                    loaded.append(sound)
            if loaded:
                self._sounds[name] = loaded

    @property
    def enabled(self) -> bool:
        return bool(self._sounds)

    def play(
        self,
        name: str,
        *,
        volume: float = 0.5,
        rate: float = 1.0,
        jitter: float = 0.0,
    ) -> None:
        sounds = self._sounds.get(name)
        if not sounds:
            return
        index = self._next.get(name, 0)
        self._next[name] = index + 1
        sound = sounds[index % len(sounds)]
        if jitter:
            rate *= random.uniform(1.0 - jitter, 1.0 + jitter)
        try:
            sound.setVolume(volume)
            sound.setPlayRate(rate)
            sound.stop()
            sound.play()
        except Exception:  # noqa: BLE001
            _LOG.debug("не удалось проиграть звук %s", name)

    def stop_all(self) -> None:
        for sounds in self._sounds.values():
            for sound in sounds:
                with suppress(Exception):
                    sound.stop()
