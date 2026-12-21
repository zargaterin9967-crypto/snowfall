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
    "TaskSpec",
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
class TaskSpec:
    """Задача уровня: собрать минуты, поговорить с жителем или дойти до места."""

    id: str
    kind: str  # "collect" | "talk" | "reach"
    label: str
    amount: int = 1
    npc: str = ""
    pos: Vec3 | None = None
    radius: float = 1.8
    required: bool = True


@dataclass(frozen=True, slots=True)
class LevelSpec:
    name: str
    spawn: Vec3
    boxes: tuple[BoxSpec, ...]
    snowflakes: tuple[SnowflakeSpec, ...] = ()
    props: tuple[PropSpec, ...] = ()
    version: int = SUPPORTED_VERSION
    id: str = ""
    objective: str = ""
    tasks: tuple[TaskSpec, ...] = ()

    @property
    def total_minutes(self) -> int:
        return sum(snowflake.value for snowflake in self.snowflakes)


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
        value = int(raw_flake.get("value", 1))
        if value <= 0:
            raise LevelError(f"{where}.value: должно быть > 0")
        snowflakes.append(
            SnowflakeSpec(
                pos=_vec3(raw_flake.get("pos"), f"{where}.pos"),
                value=value,
            )
        )

    if not boxes:
        raise LevelError(f"{path}: уровень без геометрии")

    level_id = str(data.get("id", "")).strip()
    if level_id and any(ch.isspace() for ch in level_id):
        raise LevelError(f"{path}: id уровня не должен содержать пробелы")
    objective = str(data.get("objective", "")).strip()
    total_minutes = sum(flake.value for flake in snowflakes)

    raw_tasks = data.get("tasks", [])
    if not isinstance(raw_tasks, list):
        raise LevelError(f"{path}: tasks должно быть списком")
    tasks: list[TaskSpec] = []
    seen_task_ids: set[str] = set()
    for index, raw_task in enumerate(raw_tasks):
        where = f"{path}: tasks[{index}]"
        if not isinstance(raw_task, dict):
            raise LevelError(f"{where}: ожидался объект")
        task_id = str(raw_task.get("id", "")).strip()
        if not task_id:
            raise LevelError(f"{where}.id: пустой идентификатор задачи")
        if task_id in seen_task_ids:
            raise LevelError(f"{where}.id: задача {task_id!r} уже есть")
        seen_task_ids.add(task_id)
        kind = str(raw_task.get("kind", "")).strip()
        if kind not in ("collect", "talk", "reach"):
            raise LevelError(
                f"{where}.kind: неизвестный тип {kind!r}; "
                "доступны collect, talk, reach"
            )
        label = str(raw_task.get("label", "")).strip()
        if not label:
            raise LevelError(f"{where}.label: пустая подпись задачи")
        required = bool(raw_task.get("required", True))
        if kind == "collect":
            try:
                amount = int(raw_task.get("amount", 0))
            except (TypeError, ValueError) as exc:
                raise LevelError(f"{where}.amount: {exc}") from None
            if amount <= 0:
                raise LevelError(f"{where}.amount: должно быть > 0")
            if amount > total_minutes:
                raise LevelError(
                    f"{where}.amount: {amount} больше всех минут уровня "
                    f"({total_minutes})"
                )
            tasks.append(
                TaskSpec(
                    id=task_id,
                    kind=kind,
                    label=label,
                    amount=amount,
                    required=required,
                )
            )
        elif kind == "talk":
            npc = str(raw_task.get("npc", "")).strip()
            if not npc:
                raise LevelError(f"{where}.npc: не указан житель")
            tasks.append(
                TaskSpec(
                    id=task_id,
                    kind=kind,
                    label=label,
                    npc=npc,
                    required=required,
                )
            )
        else:
            if "pos" not in raw_task:
                raise LevelError(f"{where}.pos: не указана точка задачи reach")
            radius = float(raw_task.get("radius", 1.8))
            if radius <= 0.0:
                raise LevelError(f"{where}.radius: должно быть > 0")
            tasks.append(
                TaskSpec(
                    id=task_id,
                    kind=kind,
                    label=label,
                    pos=_vec3(raw_task.get("pos"), f"{where}.pos"),
                    radius=radius,
                    required=required,
                )
            )
    if tasks and not any(task.required for task in tasks):
        raise LevelError(f"{path}: нужна хотя бы одна обязательная задача")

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
        id=level_id,
        objective=objective,
        tasks=tuple(tasks),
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
    def __init__(
        self,
        services: Services,
        spec: LevelSpec,
        *,
        story_minutes: int = 0,
    ) -> None:
        self.services = services
        self.spec = spec
        # Сколько минут уже возвращено на башню в предыдущих уровнях.
        self._story_minutes = max(0, int(story_minutes))
        # Сумма value собранных часиков-минут (в кампании на уровне 3 минуты).
        self.collected = 0
        self._talked: set[str] = set()
        self._reached: set[str] = set()
        self._task_done: dict[str, bool] = {
            task.id: False for task in self.spec.tasks
        }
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
        """Сколько минут (а не штук часиков) на уровне."""
        return self.spec.total_minutes

    @property
    def clock_text(self) -> str:
        """Сюжетные часы: 23:48 + минуты прошлых уровней и текущего."""
        total = 23 * 60 + 48 + self._story_minutes + self.collected
        return f"{(total // 60) % 24:02d}:{total % 60:02d}"

    @property
    def complete(self) -> bool:
        if not self.spec.tasks:
            return self.total > 0 and self.collected >= self.total
        return all(
            self._task_done.get(task.id, False)
            for task in self.spec.tasks
            if task.required
        )

    def task_rows(self) -> tuple[tuple[str, bool, bool], ...]:
        """(подпись, выполнено, обязательна) для карточки задач HUD."""
        if not self.spec.tasks:
            return (
                (
                    f"Собрать все минуты ({self.collected}/{self.total})",
                    self.total > 0 and self.collected >= self.total,
                    True,
                ),
            )
        return tuple(
            (
                task.label,
                self._task_done.get(task.id, False),
                task.required,
            )
            for task in self.spec.tasks
        )

    def mark_talked(self, npc_key: str) -> None:
        if not npc_key:
            return
        self._talked.add(npc_key)
        for task in self.spec.tasks:
            if task.kind == "talk" and task.npc == npc_key:
                self._task_done[task.id] = True

    def _refresh_tasks(self, player_position: Vec3) -> None:
        for task in self.spec.tasks:
            if task.kind == "collect":
                done = self.collected >= task.amount
            elif task.kind == "talk":
                done = task.npc in self._talked
            else:
                done = task.id in self._reached
                if (
                    not done
                    and task.pos is not None
                    and player_position.distance_to(task.pos) <= task.radius
                ):
                    self._reached.add(task.id)
                    done = True
            self._task_done[task.id] = done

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
        self._refresh_tasks(self.spec.spawn)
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
                self.collected += clock.value
                picked.append(clock)
        self._refresh_tasks(player_position)
        return picked

    def frame_update(
        self,
        dt: float,
        player_position: Vec3 | None = None,
        dialogue_npc: Npc | None = None,
        dialogue_side: float = 0.0,
    ) -> None:
        self._time += dt
        if self.village is not None:
            self.village.frame_update(
                dt,
                player_position,
                dialogue_npc,
                dialogue_side=dialogue_side,
            )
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
