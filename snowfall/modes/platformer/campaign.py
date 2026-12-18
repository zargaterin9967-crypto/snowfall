"""Сюжетная кампания: порядок уровней из ``content/levels/campaign.json``.

Модуль не зависит от Panda3D: читает манифест, проверяет ссылки и сразу
загружает спецификации уровней, чтобы ошибка в данных ловилась при старте
игры, а не посреди прохождения.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from snowfall.modes.platformer.level import LevelError, LevelSpec, load_level

__all__ = ["CampaignError", "CampaignLevel", "Campaign", "load_campaign"]

SUPPORTED_VERSION = 1


class CampaignError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class CampaignLevel:
    id: str
    path: Path
    spec: LevelSpec


@dataclass(frozen=True, slots=True)
class Campaign:
    levels: tuple[CampaignLevel, ...]
    version: int = SUPPORTED_VERSION

    def __len__(self) -> int:
        return len(self.levels)

    @property
    def total_minutes(self) -> int:
        return sum(entry.spec.total_minutes for entry in self.levels)


def _safe_filename(raw: Any, where: str) -> str:
    if not isinstance(raw, str) or not raw.strip():
        raise CampaignError(f"{where}: пустое имя файла уровня")
    name = raw.strip()
    if "/" in name or "\\" in name or ".." in name:
        raise CampaignError(f"{where}: недопустимый путь {name!r}")
    return name


def load_campaign(path: Path) -> Campaign:
    if not path.exists():
        raise CampaignError(f"нет файла кампании: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise CampaignError(f"{path}: невалидный JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise CampaignError(f"{path}: ожидался объект верхнего уровня")

    version = int(data.get("version", SUPPORTED_VERSION))
    if version != SUPPORTED_VERSION:
        raise CampaignError(
            f"{path}: версия кампании {version}, поддерживается {SUPPORTED_VERSION}"
        )
    raw_levels = data.get("levels")
    if not isinstance(raw_levels, list) or not raw_levels:
        raise CampaignError(f"{path}: нужен непустой список levels")

    levels: list[CampaignLevel] = []
    seen_ids: set[str] = set()
    for index, raw in enumerate(raw_levels):
        where = f"{path}: levels[{index}]"
        if not isinstance(raw, dict):
            raise CampaignError(f"{where}: ожидался объект")
        level_id = str(raw.get("id", "")).strip()
        if not level_id:
            raise CampaignError(f"{where}.id: пустой идентификатор уровня")
        if level_id in seen_ids:
            raise CampaignError(f"{where}.id: уровень {level_id!r} уже в кампании")
        seen_ids.add(level_id)

        filename = _safe_filename(raw.get("file"), f"{where}.file")
        level_path = path.parent / filename
        try:
            spec = load_level(level_path)
        except LevelError as exc:
            raise CampaignError(f"{where}: {exc}") from exc
        if spec.id and spec.id != level_id:
            raise CampaignError(
                f"{where}.id: {level_id!r} не совпадает с id уровня {spec.id!r}"
            )
        levels.append(CampaignLevel(id=level_id, path=level_path, spec=spec))

    return Campaign(levels=tuple(levels), version=version)
