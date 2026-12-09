"""Уровень: загрузка из JSON, сборка коллайдеров и визуала, снежинки."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from panda3d.core import NodePath

from snowfall.core.app.services import Services
from snowfall.core.math.vec3 import Vec3
from snowfall.core.render.graybox import make_box, make_snowflake

__all__ = [
    "LevelError",
    "BoxSpec",
    "SnowflakeSpec",
    "LevelSpec",
    "load_level",
    "Level",
]

SUPPORTED_VERSION = 1
PICKUP_RADIUS = 0.85


class LevelError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class BoxSpec:
    pos: Vec3
    size: Vec3
    color: str = "snow"
    grid: bool = False


@dataclass(frozen=True, slots=True)
class SnowflakeSpec:
    pos: Vec3
    value: int = 1


@dataclass(frozen=True, slots=True)
class LevelSpec:
    name: str
    spawn: Vec3
    boxes: tuple[BoxSpec, ...]
    snowflakes: tuple[SnowflakeSpec, ...] = ()
    version: int = SUPPORTED_VERSION


# --- загрузка ---------------------------------------------------------------


def _vec3(raw: Any, where: str) -> Vec3:
    try:
        return Vec3.from_tuple(raw)
    except ValueError as exc:
        raise LevelError(f"{where}: {exc}") from None


def load_level(path: Path) -> LevelSpec:
    if not path.exists():
        raise LevelError(f"нет файла уровня: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise LevelError(f"{path}: невалидный JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise LevelError(f"{path}: ожидался объект верхнего уровня")

    version = int(data.get("version", SUPPORTED_VERSION))
    if version != SUPPORTED_VERSION:
        raise LevelError(
            f"{path}: версия уровня {version}, поддерживается {SUPPORTED_VERSION}"
        )

    name = str(data.get("name") or path.stem)
    spawn = _vec3(data.get("spawn"), f"{path}: spawn")

    boxes: list[BoxSpec] = []
    for index, raw_box in enumerate(data.get("boxes", [])):
        where = f"{path}: boxes[{index}]"
        if not isinstance(raw_box, dict):
            raise LevelError(f"{where}: ожидался объект")
        size = _vec3(raw_box.get("size"), f"{where}.size")
        if min(size.as_tuple()) <= 0.0:
            raise LevelError(f"{where}.size: все измерения должны быть > 0")
        boxes.append(
            BoxSpec(
                pos=_vec3(raw_box.get("pos"), f"{where}.pos"),
                size=size,
                color=str(raw_box.get("color", "snow")),
                grid=bool(raw_box.get("grid", False)),
            )
        )

    snowflakes: list[SnowflakeSpec] = []
    for index, raw_flake in enumerate(data.get("snowflakes", [])):
        where = f"{path}: snowflakes[{index}]"
        if not isinstance(raw_flake, dict):
            raise LevelError(f"{where}: ожидался объект")
        snowflakes.append(
            SnowflakeSpec(
                pos=_vec3(raw_flake.get("pos"), f"{where}.pos"),
                value=int(raw_flake.get("value", 1)),
            )
        )

    if not boxes:
        raise LevelError(f"{path}: уровень без геометрии")

    return LevelSpec(
        name=name,
        spawn=spawn,
        boxes=tuple(boxes),
        snowflakes=tuple(snowflakes),
        version=version,
    )


# --- уровень ----------------------------------------------------------------


@dataclass(slots=True)
class _Flake:
    node: NodePath
    pos: Vec3
    value: int
    taken: bool = False


class Level:
    def __init__(self, services: Services, spec: LevelSpec) -> None:
        self.services = services
        self.spec = spec
        self.collected = 0
        self._visuals: list[NodePath] = []
        self._flakes: list[_Flake] = []

    @property
    def spawn(self) -> Vec3:
        return self.spec.spawn

    @property
    def total(self) -> int:
        return len(self._flakes)

    def build(self) -> Level:
        for index, box in enumerate(self.spec.boxes):
            visual = make_box(
                self.services.loader,
                box.size,
                box.color,
                f"level-box-{index}",
                grid=box.grid,
            )
            visual.set_pos(box.pos.x, box.pos.y, box.pos.z)
            visual.reparent_to(self.services.render)
            self._visuals.append(visual)
            self.services.physics.add_static_box(box.pos, box.size, "level")

        for flake in self.spec.snowflakes:
            node = make_snowflake(self.services.loader)
            node.set_pos(flake.pos.x, flake.pos.y, flake.pos.z)
            node.reparent_to(self.services.render)
            self._flakes.append(
                _Flake(node=node, pos=flake.pos, value=flake.value)
            )
        return self

    def fixed_update(self, player_position: Vec3) -> list[_Flake]:
        picked: list[_Flake] = []
        for flake in self._flakes:
            if flake.taken:
                continue
            if flake.pos.distance_to(player_position) <= PICKUP_RADIUS:
                flake.taken = True
                flake.node.hide()
                self.collected += 1
                picked.append(flake)
        return picked

    def frame_update(self, dt: float) -> None:
        spin = 90.0 * dt
        for flake in self._flakes:
            if not flake.taken:
                flake.node.set_h(flake.node.get_h() + spin)

    def destroy(self) -> None:
        for visual in self._visuals:
            visual.remove_node()
        self._visuals.clear()
        for flake in self._flakes:
            flake.node.remove_node()
        self._flakes.clear()
        self.services.physics.remove_all()
