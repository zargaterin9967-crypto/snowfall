"""Уровень: загрузка из JSON, сборка коллайдеров и визуала, часики-минуты."""

from __future__ import annotations

import json
import logging
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from panda3d.core import LColor, NodePath, PointLight
from panda3d.core import Vec3 as PandaVec3

from snowfall.core.app.services import Services
from snowfall.core.math.vec3 import Vec3
from snowfall.core.render.graybox import (
    make_blob_shadow,
    make_box,
    make_clock_pickup,
    make_glow,
)
from snowfall.core.render.models import ModelError, load_model
from snowfall.modes.platformer.village import Npc, Village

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
_CLOCK_RADIUS = 0.38
_CLOCK_BOB = 0.09
_CLOCK_SWAY = 0.025
_CLOCK_SPIN = 34.0  # градусов в секунду: часики не мелькают, а показывают лицо
_CLOCK_PULSE = 0.04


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
class _ClockPickup:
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
        self._lights: list[NodePath] = []
        self._clocks: list[_ClockPickup] = []
        self._time = 0.0
        self.village: Village | None = None

    @property
    def spawn(self) -> Vec3:
        return self.spec.spawn

    @property
    def total(self) -> int:
        return len(self._clocks)

    @property
    def clock_text(self) -> str:
        """Сюжетные часы: 23:48 + число возвращённых минут."""
        total = 23 * 60 + 48 + self.collected
        return f"{(total // 60) % 24:02d}:{total % 60:02d}"

    def nearest_npc(self, player_pos: Vec3) -> Npc | None:
        if self.village is None:
            return None
        return self.village.nearest_npc(player_pos)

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
        # Деревня добавляет дома, жителей и башню часов поверх рельефа.
        self.village = Village(self.services).build()

        for index, pickup in enumerate(self.spec.snowflakes):
            node, spin = self._make_clock(index)
            node.set_pos(pickup.pos.x, pickup.pos.y, pickup.pos.z)
            node.reparent_to(self.services.render)
            self._clocks.append(
                _ClockPickup(
                    node=node,
                    spin=spin,
                    pos=pickup.pos,
                    value=pickup.value,
                    phase=index * 0.8,
                )
            )
        return self

    def _make_clock(self, index: int) -> tuple[NodePath, NodePath]:
        """Коллектабель-«минута»: карманные часы с золотым ободом.

        Старые иконки-снежинки выглядели как блёклые пиксельные спрайты;
        процедурные часы из тех же примитивов читаются как часть мира.
        """
        root = NodePath(f"minute-clock-{index}")
        spin = NodePath("minute-clock-spin")
        spin.reparent_to(root)
        clock = make_clock_pickup(self.services.loader, radius=_CLOCK_RADIUS)
        clock.reparent_to(spin)
        # Тёплый ореол — как от огонька на башне, а не холодный «снежный».
        glow = make_glow(
            self.services.base.cam,
            size=0.62,
            tint=(1.0, 0.80, 0.40),
            name=f"minute-clock-glow-{index}",
        )
        glow.reparent_to(root)
        return root, spin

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

            # Мягкая контактная тень: без неё низкие пропсы «висят» над снегом.
            radius = 0.5
            bounds = node.get_tight_bounds()
            if bounds is not None:
                low, high = bounds
                radius = max(high.x - low.x, high.y - low.y) * 0.45
            shadow = make_blob_shadow(self.services.loader, max(0.28, min(radius, 1.5)))
            shadow.set_pos(prop.pos.x, prop.pos.y, prop.pos.z + 0.012)
            shadow.reparent_to(self.services.render)
            self._visuals.append(shadow)

            if prop.model == "lantern":
                light = PointLight(f"lantern-light-{len(self._visuals)}")
                light.set_color(LColor(1.0, 0.58, 0.22, 1.0))
                light.set_attenuation(PandaVec3(1.0, 0.10, 0.025))
                light.set_max_distance(8.0)
                light_node = self.services.render.attach_new_node(light)
                light_node.set_pos(prop.pos.x, prop.pos.y, prop.pos.z + 1.12)
                self.services.render.set_light(light_node)
                self._lights.append(light_node)

                glow = make_glow(
                    self.services.base.cam,
                    size=1.15,
                    tint=(1.0, 0.58, 0.20),
                    name=f"lantern-glow-{len(self._visuals)}",
                )
                glow.set_pos(prop.pos.x, prop.pos.y, prop.pos.z + 1.12)
                glow.reparent_to(self.services.render)
                self._visuals.append(glow)

    def fixed_update(self, player_position: Vec3) -> list[_ClockPickup]:
        picked: list[_ClockPickup] = []
        for clock in self._clocks:
            if clock.taken:
                continue
            if clock.pos.distance_to(player_position) <= PICKUP_RADIUS:
                clock.taken = True
                clock.node.hide()
                self.collected += 1
                picked.append(clock)
        return picked

    def frame_update(self, dt: float) -> None:
        self._time += dt
        if self.village is not None:
            self.village.frame_update(dt)
        for clock in self._clocks:
            if clock.taken:
                continue
            bob = math.sin(self._time * 2.4 + clock.phase) * _CLOCK_BOB
            sway_x = math.sin(self._time * 1.1 + clock.phase) * _CLOCK_SWAY
            sway_y = math.cos(self._time * 0.9 + clock.phase * 1.3) * _CLOCK_SWAY
            clock.node.set_pos(
                clock.pos.x + sway_x,
                clock.pos.y + sway_y,
                clock.pos.z + bob,
            )
            # Вращение вокруг вертикали: видны то лицо, то золотой обод.
            clock.spin.set_h((self._time * _CLOCK_SPIN + clock.phase * 45.0) % 360.0)
            pulse = 1.0 + _CLOCK_PULSE * math.sin(self._time * 3.0 + clock.phase)
            clock.spin.set_scale(pulse)

    def destroy(self) -> None:
        if self.village is not None:
            self.village.destroy()
            self.village = None
        for visual in self._visuals:
            visual.remove_node()
        self._visuals.clear()
        for light in self._lights:
            self.services.render.clear_light(light)
            light.remove_node()
        self._lights.clear()
        for clock in self._clocks:
            clock.node.remove_node()
        self._clocks.clear()
        self.services.physics.remove_all()
