"""Сюжетные данные: загрузка катсцен из JSON.

Модуль намеренно не зависит от Panda3D: его можно проверять обычными
модульными тестами, а состояние катсцены лишь использует готовые шоты.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

__all__ = ["StoryError", "CutsceneShot", "load_cutscene"]


class StoryError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class CutsceneShot:
    eye: tuple[float, float, float]
    target: tuple[float, float, float]
    duration: float
    speaker: str
    text: str


def _point(raw: Any, where: str) -> tuple[float, float, float]:
    if not isinstance(raw, (list, tuple)) or len(raw) != 3:
        raise StoryError(f"{where}: ожидались три координаты")
    try:
        return (float(raw[0]), float(raw[1]), float(raw[2]))
    except (TypeError, ValueError) as exc:
        raise StoryError(f"{where}: {exc}") from None


def load_cutscene(path: Path, key: str) -> tuple[CutsceneShot, ...]:
    if not path.exists():
        raise StoryError(f"нет файла сюжета: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise StoryError(f"{path}: невалидный JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise StoryError(f"{path}: ожидался объект верхнего уровня")
    version = int(data.get("version", 1))
    if version != 1:
        raise StoryError(f"{path}: неподдерживаемая версия сюжета {version}")

    raw_shots = data.get(key)
    if not isinstance(raw_shots, list) or not raw_shots:
        raise StoryError(f"{path}: нет катсцены {key!r}")

    shots: list[CutsceneShot] = []
    for index, raw in enumerate(raw_shots):
        where = f"{path}: {key}[{index}]"
        if not isinstance(raw, dict):
            raise StoryError(f"{where}: ожидался объект")
        duration = float(raw.get("duration", 0.0))
        if duration <= 0.0:
            raise StoryError(f"{where}.duration: должно быть > 0")
        text = str(raw.get("text", "")).strip()
        if not text:
            raise StoryError(f"{where}.text: пустая подпись")
        shots.append(
            CutsceneShot(
                eye=_point(raw.get("eye"), f"{where}.eye"),
                target=_point(raw.get("target"), f"{where}.target"),
                duration=duration,
                speaker=str(raw.get("speaker", "")).strip(),
                text=text,
            )
        )
    return tuple(shots)
