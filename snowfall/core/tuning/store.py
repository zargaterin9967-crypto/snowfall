"""Данные тюнинга: YAML + горячая перезагрузка в dev-режиме."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

import yaml

__all__ = ["TuningError", "TuningStore"]


class TuningError(RuntimeError):
    pass


class TuningStore:
    def __init__(self, paths: Mapping[str, Path]) -> None:
        self._paths: dict[str, Path] = dict(paths)
        self._data: dict[str, dict[str, Any]] = {}
        self._mtimes: dict[str, float] = {}
        self.reload()

    @property
    def sections(self) -> tuple[str, ...]:
        return tuple(self._paths)

    def reload(self) -> None:
        for name, path in self._paths.items():
            self._load(name, path)

    def _load(self, name: str, path: Path) -> None:
        if not path.exists():
            raise TuningError(f"нет файла тюнинга: {path}")
        try:
            raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            raise TuningError(f"{path}: невалидный YAML: {exc}") from exc
        if raw is None:
            raw = {}
        if not isinstance(raw, dict):
            raise TuningError(f"{path}: ожидался словарь верхнего уровня")
        self._data[name] = raw
        self._mtimes[name] = path.stat().st_mtime

    def poll(self) -> bool:
        """True, если хотя бы один файл изменился и был перечитан."""
        changed = False
        for name, path in self._paths.items():
            try:
                mtime = path.stat().st_mtime
            except FileNotFoundError:
                continue
            if mtime != self._mtimes.get(name):
                self._load(name, path)
                changed = True
        return changed

    def section(self, name: str) -> dict[str, Any]:
        try:
            return self._data[name]
        except KeyError:
            raise TuningError(f"секция тюнинга не загружена: {name}") from None

    def get(self, name: str, *keys: str, default: Any = None) -> Any:
        node: Any = self.section(name)
        for key in keys:
            if not isinstance(node, dict) or key not in node:
                return default
            node = node[key]
        return node
