"""Уровень: загрузка из JSON, сборка коллайдеров и визуала, снежинки."""

from __future__ import annotations

import json
import logging
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from panda3d.core import NodePath

from snowfall.core.app.services import Services
from snowfall.core.math.vec3 import Vec3
from snowfall.core.render.graybox import make_box, make_snowflake
from snowfall.core.render.models import ModelError, load_model
from snowfall.core.render.sprites import wrap_billboard_spin

__all__ = [
    "LevelError",
    "BoxSpec",
    "SnowflakeSpec",
    "PropSpec",
    "LevelSpec",
    "load_level",
    "Level",
]

_LOG = logging.getLogger(__name__)

SUPPORTED_VERSION = 1
PICKUP_RADIUS = 0.9
_FLAKE_SIZE = 0.72
_FLAKE_BOB = 0.09
_FLAKE_SWAY = 0.025
_FLAKE_SPIN = 55.0  # градусов в секунду
_FLAKE_PULSE = 0.06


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
class PropSpec:
    model: str
    pos: Vec3
    height: float = 0.0
    scale: float = 1.0
    yaw: float = 0.0


@dataclass(frozen=True, slots=True)
class LevelSpec:
    name: str
    spawn: Vec3
    boxes: tuple[BoxSpec, ...]
    snowflakes: tuple[SnowflakeSpec, ...] = ()
    props: tuple[PropSpec, ...] = ()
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

    props: list[PropSpec] = []
    for index, raw_prop in enumerate(data.get("props", [])):
        where = f"{path}: props[{index}]"
        if not isinstance(raw_prop, dict):
            raise LevelError(f"{where}: ожидался объект")
        model = str(raw_prop.get("model", ""))
        if not model or "/" in model or "\\" in model or ".." in model:
            raise LevelError(f"{where}.model: недопустимое имя модели {model!r}")
        props.append(
            PropSpec(
                model=model,
                pos=_vec3(raw_prop.get("pos"), f"{where}.pos"),
                height=float(raw_prop.get("height", 0.0)),
                scale=float(raw_prop.get("scale", 1.0)),
                yaw=float(raw_prop.get("yaw", 0.0)),
            )
        )

    return LevelSpec(
        name=name,
        spawn=spawn,
        boxes=tuple(boxes),
        snowflakes=tuple(snowflakes),
        props=tuple(props),
        version=version,
    )


# --- уровень ----------------------------------------------------------------


@dataclass(slots=True)
class _Flake:
    node: NodePath
    spin: NodePath
    pos: Vec3
    value: int
    phase: float = 0.0
    taken: bool = False


class Level:
    def __init__(self, services: Services, spec: LevelSpec) -> None:
        self.services = services
        self.spec = spec
        self.collected = 0
        self._visuals: list[NodePath] = []
        self._flakes: list[_Flake] = []
        self._time = 0.0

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

        self._build_props()

        for index, flake in enumerate(self.spec.snowflakes):
            node, spin = self._make_flake(index)
            node.set_pos(flake.pos.x, flake.pos.y, flake.pos.z)
            node.reparent_to(self.services.render)
            self._flakes.append(
                _Flake(
                    node=node,
                    spin=spin,
                    pos=flake.pos,
                    value=flake.value,
                    phase=index * 0.8,
                )
            )
        return self

    def _make_flake(self, index: int) -> tuple[NodePath, NodePath]:
        variants = ("a", "b", "c")
        models_dir = self.services.config.content_dir / "models" / "props"
        path = models_dir / f"snowflake-{variants[index % len(variants)]}.bam"
        try:
            model = load_model(self.services.loader, path, target_extent=_FLAKE_SIZE)
            # Снежинка-иконка светится ровно и всегда развёрнута к камере.
            model.set_light_off(1)
            model.set_two_sided(True)
        except ModelError as exc:
            _LOG.warning("снежинка %s: %s — рисую запасную", path.name, exc)
            model = make_snowflake(self.services.loader)

        # Внешний узел смотрит в камеру, внутренний вращается в её плоскости.
        # Так билборд не «съедает» вращение иконки.
        return wrap_billboard_spin(
            model,
            self.services.base.cam,
            f"snowflake-{index}",
        )

    def _build_props(self) -> None:
        models_dir = self.services.config.content_dir / "models" / "props"
        for prop in self.spec.props:
            path = models_dir / f"{prop.model}.bam"
            try:
                node = load_model(
                    self.services.loader,
                    path,
                    target_height=prop.height or None,
                )
            except ModelError as exc:
                _LOG.warning("проп %s пропущен: %s", prop.model, exc)
                continue
            node.set_scale(prop.scale)
            node.set_h(prop.yaw)
            node.set_pos(prop.pos.x, prop.pos.y, prop.pos.z)
            node.reparent_to(self.services.render)
            self._visuals.append(node)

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
        self._time += dt
        for flake in self._flakes:
            if flake.taken:
                continue
            bob = math.sin(self._time * 2.4 + flake.phase) * _FLAKE_BOB
            sway_x = math.sin(self._time * 1.1 + flake.phase) * _FLAKE_SWAY
            sway_y = math.cos(self._time * 0.9 + flake.phase * 1.3) * _FLAKE_SWAY
            flake.node.set_pos(
                flake.pos.x + sway_x,
                flake.pos.y + sway_y,
                flake.pos.z + bob,
            )
            flake.spin.set_r((self._time * _FLAKE_SPIN + flake.phase * 45.0) % 360.0)
            pulse = 1.0 + _FLAKE_PULSE * math.sin(self._time * 3.0 + flake.phase)
            flake.spin.set_scale(pulse)

    def destroy(self) -> None:
        for visual in self._visuals:
            visual.remove_node()
        self._visuals.clear()
        for flake in self._flakes:
            flake.node.remove_node()
        self._flakes.clear()
        self.services.physics.remove_all()
