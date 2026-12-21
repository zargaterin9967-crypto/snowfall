"""Живая деревня Снежного двора: избы, жители, часы и гирлянды.

Village — композиция поверх геометрии уровня. Дома и башня добавляют
статические коллайдеры в ``PhysicsWorld``, а визуал собирается из тех же
Kenney-моделей, что и меню. Жители не участвуют в физике: с ними можно
поговорить, когда Тик стоит рядом.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from panda3d.core import (
    LColor,
    LineSegs,
    NodePath,
    PointLight,
    TextNode,
    TransparencyAttrib,
)
from panda3d.core import Vec3 as PandaVec3

from snowfall.core.app.services import Services
from snowfall.core.camera.dialogue import DIALOGUE_FACE_CHEAT
from snowfall.core.math.vec3 import Vec3
from snowfall.core.render.graybox import (
    make_blob_shadow,
    make_box,
    make_glow,
    make_sphere,
)
from snowfall.core.render.materials import (
    color,
    emissive_material,
    flat_material,
)
from snowfall.core.render.models import ModelError, load_model
from snowfall.core.render.rig import BlockyRig
from snowfall.modes.platformer.npc import NpcBrain, NpcConfig, NpcPose

__all__ = ["Village", "WallLadder", "Npc"]

# Дома выросли: площадь ×1.5 (каждая сторона ×√1.5), высота ×1.5.
_HOUSE_AREA_SCALE = 1.5
_HOUSE_HEIGHT_SCALE = 1.5
_HOUSE_SPAN_SCALE = math.sqrt(_HOUSE_AREA_SCALE)
_HOUSE_WIDTH = 5.0 * _HOUSE_SPAN_SCALE
_HOUSE_DEPTH = 4.0 * _HOUSE_SPAN_SCALE
_HOUSE_HEIGHT = 3.0 * _HOUSE_HEIGHT_SCALE
_ROOF_HEIGHT = 0.25 * _HOUSE_HEIGHT_SCALE
_ROOF_OVERHANG = 0.6 * _HOUSE_SPAN_SCALE
_ROOF_TOP = _HOUSE_HEIGHT + _ROOF_HEIGHT
_WALL_OFFSET = 0.06
_WALL_DEPTH = 0.30
_DOOR_MODEL = "door-rotate"
_DOOR_FOLDER = "platformer"
_DOOR_HEIGHT = 2.35
_NPC_HEIGHT = 1.65
# Настенные лестницы: плоскость полотна вынесена чуть за свес крыши, чтобы
# перила не проваливались в снежный скат. Игрок висит на расстоянии радиуса
# капсулы от перекладин.
_LADDER_WIDTH = 0.78
_LADDER_RAIL = 0.10
_LADDER_PLANE_GAP = 0.10
_LADDER_CLEARANCE = 0.42
_LADDER_LANDING_INSET = 1.0
_LADDER_RUNG_STEP = 0.34
_LADDER_TOP_EXTENSION = 0.56

# Где висит лестница у каждой избы: сторона в локальных осях дома
# (+1 / -1 по X) и смещение вдоль боковой стены (локальный Y).
_HOUSE_LADDERS: dict[str, tuple[int, float]] = {
    # Пекарня: южная боковая стена, подальше от крыльца и окна.
    "bakery": (-1, 0.0),
    # Мастерская: южная боковая стена, со стороны двора.
    "workshop": (1, -0.8),
    # Почта: южная боковая стена, вне крыльца и почтового ящика.
    "post": (-1, 0.0),
}


@dataclass(frozen=True, slots=True)
class _HouseLayout:
    key: str
    sign: str
    x: float
    y: float
    yaw: float
    npc_model: str
    npc_name: str
    npc_role: str
    npc_pos: tuple[float, float]
    npc_heading: float
    npc_route: tuple[tuple[float, float], ...]
    npc_activity: str
    lines: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class WallLadder:
    """Настенная уличная лестница: геометрия для физики лазания и подсказок."""

    key: str
    base: Vec3
    outward: Vec3
    width: float
    bottom_z: float
    top_z: float
    landing: Vec3
    mount_offset: float = 0.0

    @property
    def heading(self) -> float:
        """Курс лицом к стене (к лестнице), в градусах Panda3D."""
        return math.degrees(math.atan2(self.outward.x, -self.outward.y))

    @property
    def climb_xy(self) -> tuple[float, float]:
        return (
            self.base.x + self.outward.x * _LADDER_CLEARANCE,
            self.base.y + self.outward.y * _LADDER_CLEARANCE,
        )

    def climb_center(self, feet_z: float, half_height: float) -> Vec3:
        x, y = self.climb_xy
        return Vec3(x, y, feet_z + half_height)


@dataclass(slots=True)
class Npc:
    key: str
    name: str
    role: str
    pos: Vec3
    root: NodePath
    rig: BlockyRig | None
    lines: tuple[str, ...]
    phase: float = 0.0
    brain: NpcBrain | None = None
    shadow: NodePath | None = None


@dataclass(slots=True)
class _Glow:
    node: NodePath
    size: float
    phase: float
    speed: float
    amplitude: float = 0.035


@dataclass(slots=True)
class _Smoke:
    node: NodePath
    base: tuple[float, float, float]
    phase: float
    speed: float
    drift: float


# Три дома вокруг площади и башня часов. NPC стоят на земле рядом с домом,
# чтобы игрок видел приглашение «E — поговорить» ещё до прыжка на крышу.
_HOUSES: tuple[_HouseLayout, ...] = (
    _HouseLayout(
        key="bakery",
        sign="ПЕКАРНЯ",
        x=-9.5,
        y=-9.5,
        yaw=90.0,
        npc_model="character-e",
        npc_name="Марта",
        npc_role="пекарь",
        npc_pos=(-4.5, -9.4),
        npc_heading=-75.0,
        # Маршрут перед пекарней: не задевает столб у крыльца и ледяную площадку.
        npc_route=(
            (-4.5, -9.4),
            (-3.4, -9.8),
            (-3.6, -10.8),
            (-4.6, -10.3),
        ),
        npc_activity="knead",
        lines=(
            "Тик, миленький! Вьюга так закружила двор, что с башни слетели все минуты.",
            "Я нашла одни часики прямо в тесте — холодные, даже печь их не растопила! "
            "Остальные, наверное, разлетелись по крышам.",
            "Верни их на башню до полуночи, и Новый год обязательно наступит!",
        ),
    ),
    _HouseLayout(
        key="workshop",
        sign="МАСТЕРСКАЯ",
        x=9.5,
        y=-2.0,
        yaw=-90.0,
        npc_model="character-c",
        npc_name="Гриша",
        npc_role="механик",
        npc_pos=(6.0, -0.6),
        npc_heading=120.0,
        # Гриша обходит крыльцо мастерской и не заходит на ящики у стены.
        npc_route=(
            (6.0, -0.6),
            (4.9, -0.2),
            (4.4, -1.3),
            (4.8, -1.9),
            (5.5, -1.3),
        ),
        npc_activity="tinker",
        lines=(
            "Часы встали ровно в 23:48. Шестерёнки целы, а вот двенадцати минутных "
            "часиков не хватает.",
            "Каждые такие часики — одна минута. Найдёшь все двенадцать — "
            "стрелки снова пойдут.",
            "На крыши можно забраться по настенным лестницам. Только не свались, часовщик!",
        ),
    ),
    _HouseLayout(
        key="post",
        sign="ПОЧТА",
        x=-7.2,
        y=6.5,
        yaw=90.0,
        npc_model="character-f",
        npc_name="Полина",
        npc_role="почтальон",
        npc_pos=(-5.8, 2.6),
        npc_heading=-135.0,
        # У почты узкий угол между домом и ступенями площади: Полина гуляет
        # по юго-западной стороне, не упираясь в стены.
        npc_route=(
            (-5.8, 2.6),
            (-6.7, 2.1),
            (-6.3, 1.2),
            (-5.0, 1.4),
            (-4.9, 2.4),
        ),
        npc_activity="sort",
        lines=(
            "Последнее письмо Деду Морозу готово, но отправить его можно только "
            "после боя курантов.",
            "Если часы не пробьют полночь, письмо опоздает на целый год. Поторопись!",
            "Загляни на крыши и поднимись по лестнице к башне. Там последние "
            "часики!",
        ),
    ),
)


def _world(
    origin: tuple[float, float],
    yaw: float,
    local_x: float,
    local_y: float,
) -> tuple[float, float]:
    angle = math.radians(yaw)
    cos_a = math.cos(angle)
    sin_a = math.sin(angle)
    return (
        origin[0] + local_x * cos_a - local_y * sin_a,
        origin[1] + local_x * sin_a + local_y * cos_a,
    )


class Village:
    def __init__(self, services: Services) -> None:
        self.services = services
        self.root = NodePath("village")
        self.root.reparent_to(services.render)
        self._lights: list[NodePath] = []
        self._glows: list[_Glow] = []
        self._smoke: list[_Smoke] = []
        self._npcs: list[Npc] = []
        self._ladders: list[WallLadder] = []
        self._time = 0.0
        npc_section = self.services.tuning.section("platformer").get("npcs")
        self._npc_config = NpcConfig.from_mapping(
            npc_section if isinstance(npc_section, dict) else None
        )

    @property
    def npcs(self) -> tuple[Npc, ...]:
        return tuple(self._npcs)

    @property
    def ladders(self) -> tuple[WallLadder, ...]:
        return tuple(self._ladders)

    # --- сборка -------------------------------------------------------------

    def build(self) -> Village:
        for layout in _HOUSES:
            self._build_house(layout)
        self._build_clock_tower()
        self._build_string_lights()
        self._build_npcs()
        self.frame_update(0.0)
        return self

    def _load(
        self,
        parent: NodePath,
        name: str,
        *,
        height: float | None = None,
        pos: tuple[float, float, float] = (0.0, 0.0, 0.0),
        yaw: float = 0.0,
        shadow: bool = False,
        folder: str = "props",
    ) -> NodePath | None:
        path = (
            self.services.config.content_dir
            / "models"
            / folder
            / f"{name}.bam"
        )
        try:
            node = load_model(self.services.loader, path, target_height=height)
        except ModelError:
            return None
        node.set_h(yaw)
        node.set_pos(*pos)
        node.reparent_to(parent)
        if shadow:
            bounds = node.get_tight_bounds()
            radius = 0.45
            if bounds is not None:
                low, high = bounds
                radius = max(0.25, min(1.2, (high.x - low.x) * 0.45))
            blob = make_blob_shadow(self.services.loader, radius)
            blob.set_pos(pos[0], pos[1], pos[2] + 0.015)
            blob.reparent_to(parent)
        return node

    def _box(
        self,
        parent: NodePath,
        size: tuple[float, float, float],
        pos: tuple[float, float, float],
        color_name: str,
        name: str,
        *,
        emissive: float = 0.0,
    ) -> NodePath:
        node = make_box(self.services.loader, Vec3(*size), color_name, name)
        if emissive > 0.0:
            node.set_material(
                emissive_material(
                    color(color_name), f"{name}-mat", strength=emissive
                )
            )
        node.set_pos(*pos)
        node.reparent_to(parent)
        return node

    def _build_wall_ladder(self, ladder: WallLadder) -> None:
        """Собрать уличную лестницу из перекладин, перил и кронштейнов.

        Корень ориентирован локальным +Y наружу от стены; полотно вынесено
        за свес крыши, а кронштейны крепят его к бревенчатой стене.
        """
        root = NodePath(f"ladder-{ladder.key}")
        root.set_pos(ladder.base.x, ladder.base.y, 0.0)
        root.set_h(math.degrees(math.atan2(-ladder.outward.x, ladder.outward.y)))
        root.reparent_to(self.root)

        rail_sep = max(0.34, ladder.width - _LADDER_RAIL)
        rail_bottom = ladder.bottom_z + 0.02
        rail_top = ladder.top_z + _LADDER_TOP_EXTENSION
        rail_height = rail_top - rail_bottom
        for side, name in ((-1.0, "left"), (1.0, "right")):
            rail_x = side * rail_sep * 0.5
            self._box(
                root,
                (_LADDER_RAIL, 0.12, rail_height),
                (rail_x, 0.0, rail_bottom + rail_height * 0.5),
                "coal",
                f"ladder-{ladder.key}-rail-{name}",
            )
            # Снежная шапка на верхушке перил читается даже на фоне крыши.
            self._box(
                root,
                (0.15, 0.16, 0.08),
                (rail_x, 0.0, rail_top + 0.02),
                "snow",
                f"ladder-{ladder.key}-rail-snow-{name}",
            )

        rung_z = ladder.bottom_z + 0.30
        rung_index = 0
        while rung_z <= ladder.top_z - 0.04:
            self._box(
                root,
                (rail_sep + 0.18, 0.09, 0.075),
                (0.0, 0.0, rung_z),
                "snow",
                f"ladder-{ladder.key}-rung-{rung_index}",
            )
            rung_index += 1
            rung_z += _LADDER_RUNG_STEP

        if ladder.mount_offset > 0.0:
            for bracket_index, fraction in enumerate((0.12, 0.50, 0.88)):
                bracket_z = ladder.bottom_z + (ladder.top_z - ladder.bottom_z) * fraction
                for side, name in ((-1.0, "left"), (1.0, "right")):
                    rail_x = side * rail_sep * 0.5
                    self._box(
                        root,
                        (0.10, ladder.mount_offset, 0.10),
                        (rail_x, -ladder.mount_offset * 0.5, bracket_z),
                        "coal",
                        f"ladder-{ladder.key}-bracket-{bracket_index}-{name}",
                    )

    def _add_glow(
        self,
        pos: tuple[float, float, float],
        *,
        size: float,
        tint: tuple[float, float, float],
        name: str,
        parent: NodePath | None = None,
        phase: float = 0.0,
        speed: float = 2.6,
        amplitude: float = 0.035,
    ) -> NodePath:
        glow = make_glow(
            self.services.base.cam,
            size=size,
            tint=tint,
            name=name,
        )
        glow.set_pos(*pos)
        glow.reparent_to(self.root if parent is None else parent)
        self._glows.append(
            _Glow(
                node=glow,
                size=size,
                phase=phase,
                speed=speed,
                amplitude=amplitude,
            )
        )
        return glow

    def _add_light(
        self,
        pos: tuple[float, float, float],
        *,
        tint: tuple[float, float, float],
        name: str,
        max_distance: float = 8.0,
    ) -> None:
        light = PointLight(name)
        light.set_color(LColor(*tint, 1.0))
        light.set_attenuation(PandaVec3(1.0, 0.14, 0.04))
        light.set_max_distance(max_distance)
        node = self.services.render.attach_new_node(light)
        node.set_pos(*pos)
        self.services.render.set_light(node)
        self._lights.append(node)

    def _build_house(self, layout: _HouseLayout) -> None:
        house = NodePath(f"house-{layout.key}")
        house.set_pos(layout.x, layout.y, 0.0)
        house.set_h(layout.yaw)
        house.reparent_to(self.root)

        span = _HOUSE_SPAN_SCALE
        tall = _HOUSE_HEIGHT_SCALE
        half_depth = _HOUSE_DEPTH * 0.5
        wall_y = -half_depth - _WALL_OFFSET
        facade_y = wall_y - _WALL_DEPTH * 0.5

        # Корпус и снежная крыша: коллайдеры повторяют видимую геометрию.
        self.services.physics.add_static_box(
            Vec3(layout.x, layout.y, _HOUSE_HEIGHT * 0.5),
            Vec3(_HOUSE_DEPTH, _HOUSE_WIDTH, _HOUSE_HEIGHT),
            f"house-{layout.key}",
        )
        self.services.physics.add_static_box(
            Vec3(layout.x, layout.y, _HOUSE_HEIGHT + _ROOF_HEIGHT * 0.5),
            Vec3(
                _HOUSE_DEPTH + _ROOF_OVERHANG,
                _HOUSE_WIDTH + _ROOF_OVERHANG,
                _ROOF_HEIGHT,
            ),
            f"roof-{layout.key}",
        )

        ladder_cfg = _HOUSE_LADDERS.get(layout.key)
        if ladder_cfg is not None:
            side, along = ladder_cfg
            wall_x = _HOUSE_WIDTH * 0.5
            mount_offset = _ROOF_OVERHANG * 0.5 + _LADDER_PLANE_GAP
            bx, by = _world(
                (layout.x, layout.y),
                layout.yaw,
                side * (wall_x + mount_offset),
                along,
            )
            yaw_rad = math.radians(layout.yaw)
            outward = Vec3(
                side * math.cos(yaw_rad),
                side * math.sin(yaw_rad),
                0.0,
            )
            lx, ly = _world(
                (layout.x, layout.y),
                layout.yaw,
                side * (wall_x - _LADDER_LANDING_INSET),
                along,
            )
            ladder = WallLadder(
                key=layout.key,
                base=Vec3(bx, by, 0.0),
                outward=outward,
                width=_LADDER_WIDTH,
                bottom_z=0.0,
                top_z=_ROOF_TOP,
                landing=Vec3(lx, ly, _ROOF_TOP),
                mount_offset=mount_offset,
            )
            self._ladders.append(ladder)
            self._build_wall_ladder(ladder)

        self._box(
            house,
            (_HOUSE_WIDTH, _HOUSE_DEPTH, _HOUSE_HEIGHT),
            (0.0, 0.0, _HOUSE_HEIGHT * 0.5),
            "wood",
            f"{layout.key}-body",
        )
        self._box(
            house,
            (_HOUSE_WIDTH + _ROOF_OVERHANG, _HOUSE_DEPTH + _ROOF_OVERHANG, _ROOF_HEIGHT),
            (0.0, 0.0, _HOUSE_HEIGHT + _ROOF_HEIGHT * 0.5),
            "snow",
            f"{layout.key}-roof",
        )
        self._box(
            house,
            (
                _HOUSE_WIDTH + 0.12 * span,
                _HOUSE_DEPTH + 0.12 * span,
                0.16 * tall,
            ),
            (0.0, 0.0, _HOUSE_HEIGHT - 0.02 * tall),
            "coal",
            f"{layout.key}-fascia",
        )

        # Бревенчатый фасад: 5×3 модульных сегментов Kenney, растянутых
        # вместе с домом (площадь ×1.5, высота ×1.5).
        for row in range(3):
            for column in range(5):
                panel = self._load(
                    house,
                    "cabin-wall",
                    pos=((column - 2.0) * span, wall_y, row * tall),
                )
                if panel is not None:
                    panel.set_scale(span, 1.0, tall)

        # Крыльцо, нормальная дверь из Platformer Kit и венок над входом.
        self._box(
            house,
            (2.1 * span, 0.72 * span, 0.12 * tall),
            (0.0, wall_y - 0.32 * span, 0.06 * tall),
            "snow",
            f"{layout.key}-porch",
        )
        self._load(
            house,
            _DOOR_MODEL,
            height=_DOOR_HEIGHT,
            pos=(0.0, facade_y - 0.02, 0.12),
            folder=_DOOR_FOLDER,
        )
        self._load(
            house,
            "cabin-wall-wreath",
            height=0.72,
            pos=(0.0, facade_y - 0.18, 3.08),
        )

        # Тёплые окна с рамами и ореолами.
        for index, x in enumerate((-1.55 * span, 1.55 * span)):
            self._box(
                house,
                (0.86 * span, 0.06, 0.76 * tall),
                (x, facade_y - 0.04, 1.57 * tall),
                "coal",
                f"{layout.key}-window-frame-{index}",
            )
            self._box(
                house,
                (0.68 * span, 0.07, 0.58 * tall),
                (x, facade_y - 0.08, 1.57 * tall),
                "gold",
                f"{layout.key}-window-{index}",
                emissive=1.25,
            )
            self._box(
                house,
                (0.055 * span, 0.05, 0.60 * tall),
                (x, facade_y - 0.13, 1.57 * tall),
                "wood",
                f"{layout.key}-window-bar-v-{index}",
            )
            self._box(
                house,
                (0.70 * span, 0.05, 0.055 * tall),
                (x, facade_y - 0.13, 1.57 * tall),
                "wood",
                f"{layout.key}-window-bar-h-{index}",
            )
            wx, wy = _world(
                (layout.x, layout.y), layout.yaw, x, facade_y - 0.21
            )
            self._add_glow(
                (wx, wy, 1.62 * tall),
                size=1.35,
                tint=(1.0, 0.58, 0.20),
                name=f"{layout.key}-window-glow-{index}",
                phase=0.6 + index * 1.7,
                speed=2.1,
                amplitude=0.04,
            )

        # Праздничная гирлянда вдоль лобового свеса крыши: цветные лампочки
        # на тёмном проводе + мягкие ореолы, чтобы дом читался и в сумерки.
        garland_y = -half_depth - _ROOF_OVERHANG * 0.58
        garland_z = _HOUSE_HEIGHT - 0.16
        bulb_colors = ("santa", "gold", "frost", "pine", "candy")
        bulb_tints = (
            (1.0, 0.36, 0.26),
            (1.0, 0.82, 0.36),
            (0.72, 0.92, 1.0),
            (0.42, 0.95, 0.62),
            (1.0, 0.46, 0.82),
        )
        bulb_count = 11
        span_x = _HOUSE_WIDTH * 0.46
        wire_segs = LineSegs(f"{layout.key}-garland-wire")
        wire_segs.set_color(0.16, 0.22, 0.32, 0.95)
        wire_segs.set_thickness(1.4)
        samples = 24
        for sample in range(samples + 1):
            t = sample / samples
            x = -span_x + 2.0 * span_x * t
            sag = math.sin(math.pi * t) * 0.22 * tall
            point = (x, garland_y, garland_z - sag)
            if sample == 0:
                wire_segs.move_to(*point)
            else:
                wire_segs.draw_to(*point)
        wire = NodePath(wire_segs.create())
        wire.set_light_off(1)
        wire.set_depth_write(False)
        wire.set_bin("transparent", 35)
        wire.reparent_to(house)
        for index in range(bulb_count):
            t = (index + 0.5) / bulb_count
            x = -span_x + 2.0 * span_x * t
            sag = math.sin(math.pi * t) * 0.22 * tall
            color_index = (index + len(layout.key)) % len(bulb_colors)
            bulb = make_sphere(
                self.services.loader,
                0.075,
                bulb_colors[color_index],
                f"{layout.key}-garland-bulb-{index}",
                emissive=True,
            )
            bulb.set_pos(x, garland_y - 0.04, garland_z - sag - 0.04)
            bulb.reparent_to(house)
            self._add_glow(
                (x, garland_y - 0.10, garland_z - sag - 0.05),
                size=0.42,
                tint=bulb_tints[color_index],
                name=f"{layout.key}-garland-glow-{index}",
                parent=house,
                phase=index * 0.6,
                speed=2.4,
                amplitude=0.13,
            )

        # Труба, снежная шапка и дым.
        chimney_x, chimney_y = 1.65 * span, 0.9 * span
        self._box(
            house,
            (0.54 * span, 0.54 * span, 1.34 * tall),
            (chimney_x, chimney_y, 3.82 * tall),
            "wood",
            f"{layout.key}-chimney",
        )
        self._box(
            house,
            (0.72 * span, 0.72 * span, 0.14 * tall),
            (chimney_x, chimney_y, 4.56 * tall),
            "snow",
            f"{layout.key}-chimney-cap",
        )
        for index in range(4):
            puff = make_box(
                self.services.loader,
                Vec3(0.26 * span, 0.22 * span, 0.20 * tall),
                "snow",
                f"{layout.key}-smoke-{index}",
            )
            puff.set_material(flat_material((0.78, 0.86, 0.98, 1.0), "smoke-mat"))
            puff.set_light_off(1)
            puff.set_transparency(TransparencyAttrib.MAlpha)
            puff.set_depth_write(False)
            puff.set_bin("transparent", 42)
            puff.reparent_to(house)
            self._smoke.append(
                _Smoke(
                    node=puff,
                    base=(chimney_x, chimney_y, 4.72 * tall),
                    phase=index / 4.0,
                    speed=0.23 + 0.015 * (index % 2),
                    drift=0.55 if layout.key != "workshop" else -0.45,
                )
            )

        # Тёплый свет у входа.
        lx, ly = _world(
            (layout.x, layout.y), layout.yaw, 0.0, facade_y - 0.8
        )
        self._add_light(
            (lx, ly, 1.7 * tall),
            tint=(1.0, 0.52, 0.20),
            name=f"{layout.key}-warm-light",
            max_distance=10.0,
        )

        # Вывеска-билборд, чтобы дом читался с любой точки площади.
        sx, sy = _world(
            (layout.x, layout.y), layout.yaw, 0.0, facade_y - 0.31
        )
        self._make_sign(layout.sign, (sx, sy, 2.62 * tall), layout.key)

    def _make_sign(
        self,
        text: str,
        pos: tuple[float, float, float],
        key: str,
    ) -> None:
        node = TextNode(f"sign-{key}")
        node.setText(text)
        if self.services.font_bold is not None:
            node.setFont(self.services.font_bold)
        node.setAlign(TextNode.ACenter)
        node.setTextColor(LColor(1.0, 0.86, 0.48, 1.0))
        node.setShadow(0.055, 0.055)
        node.setShadowColor(LColor(0.015, 0.02, 0.045, 0.95))
        sign = self.root.attach_new_node(node)
        sign.set_light_off(1)
        sign.set_billboard_point_eye(self.services.base.cam, 0.0, False)
        sign.set_scale(0.26)
        sign.set_pos(*pos)
        sign.set_bin("transparent", 45)
        sign.set_depth_write(False)

    def _build_clock_tower(self) -> None:
        # Башня стоит на верхней террасе (world z=2.8). Геометрия корпуса и
        # крыши уже есть в JSON; здесь — часы, окна, гирлянда и свет.
        tower = NodePath("clock-tower")
        tower.set_pos(0.0, 15.5, 2.8)
        tower.reparent_to(self.root)

        # Настенная лестница на восточной стене башни: ведёт с террасы (z=2.8)
        # на снежную крышу (z=11.05); минуты висят вдоль полотна.
        tower_mount = 0.4 + _LADDER_PLANE_GAP
        tower_ladder = WallLadder(
            key="clocktower",
            base=Vec3(2.0 + tower_mount, 14.6, 2.8),
            outward=Vec3(1.0, 0.0, 0.0),
            width=_LADDER_WIDTH,
            bottom_z=2.8,
            top_z=11.05,
            landing=Vec3(1.5, 14.6, 11.05),
            mount_offset=tower_mount,
        )
        self._ladders.append(tower_ladder)
        self._build_wall_ladder(tower_ladder)

        for row in range(8):
            for column in range(4):
                self._load(
                    tower,
                    "cabin-wall",
                    pos=(column - 1.5, -2.06, float(row)),
                )

        # Окна на стволе башни.
        for index, z in enumerate((1.9, 3.45)):
            self._box(
                tower,
                (0.70, 0.08, 1.0),
                (0.0, -2.22, z),
                "coal",
                f"tower-window-frame-{index}",
            )
            self._box(
                tower,
                (0.52, 0.09, 0.82),
                (0.0, -2.26, z),
                "gold",
                f"tower-window-{index}",
                emissive=1.15,
            )
            glow = self._add_glow(
                (0.0, -2.6, z),
                size=1.10,
                tint=(1.0, 0.58, 0.20),
                name=f"tower-window-glow-{index}",
                parent=tower,
                phase=index * 1.4,
                speed=2.0,
            )
            del glow

        # Циферблат: золотой обод, светлое поле, метки и стрелки на 23:48.
        self._box(
            tower,
            (2.85, 0.14, 2.85),
            (0.0, -2.20, 5.7),
            "gold",
            "clock-rim",
        )
        face = self._box(
            tower,
            (2.36, 0.15, 2.36),
            (0.0, -2.26, 5.7),
            "frost",
            "clock-face",
        )
        face.set_material(emissive_material(color("frost"), "clock-face-mat", strength=0.55))
        for index in range(12):
            angle = math.radians(index * 30.0)
            radius = 0.95 if index % 3 == 0 else 0.88
            marker_size = (0.14, 0.06, 0.14) if index % 3 == 0 else (0.085, 0.06, 0.085)
            self._box(
                tower,
                marker_size,
                (
                    math.sin(angle) * radius,
                    -2.36,
                    5.7 + math.cos(angle) * radius,
                ),
                "coal",
                f"clock-marker-{index}",
            )

        pivot = NodePath("clock-hands")
        pivot.set_pos(0.0, -2.40, 5.7)
        pivot.reparent_to(tower)
        # 23:48 → часовая 354°, минутная 288°; секундная замерла.
        for name, length, width, color_name, angle in (
            ("hour-hand", 0.62, 0.14, "coal", 354.0),
            ("minute-hand", 0.95, 0.10, "coal", 288.0),
            ("second-hand", 1.12, 0.045, "candy", 0.0),
        ):
            hand_pivot = NodePath(name)
            hand_pivot.set_r(angle)
            hand_pivot.reparent_to(pivot)
            self._box(
                hand_pivot,
                (width, 0.06, length),
                (0.0, 0.0, length * 0.5),
                color_name,
                f"{name}-bar",
            )
        pin = make_sphere(self.services.loader, 0.11, "gold", "clock-pin")
        pin.set_pos(0.0, -2.46, 5.7)
        pin.reparent_to(tower)

        self._add_glow(
            (0.0, -2.85, 5.7),
            size=2.60,
            tint=(1.0, 0.80, 0.42),
            name="clock-glow",
            parent=tower,
            speed=1.3,
            amplitude=0.025,
        )
        self._add_light(
            (0.0, 12.4, 8.6),
            tint=(1.0, 0.78, 0.40),
            name="clock-warm-light",
            max_distance=13.0,
        )

        # Гирлянда под часами.
        for index, x in enumerate((-1.8, -1.2, -0.6, 0.0, 0.6, 1.2, 1.8)):
            self._add_glow(
                (x, -2.55, 7.38 - 0.10 * math.sin(index * 0.9)),
                size=0.22,
                tint=(1.0, 0.32, 0.22) if index % 2 else (1.0, 0.82, 0.34),
                name=f"tower-garland-{index}",
                parent=tower,
                phase=index * 0.8,
                speed=2.4,
                amplitude=0.10,
            )

        # Звезда на шпиле.
        star = make_sphere(self.services.loader, 0.20, "gold", "tower-star", emissive=True)
        star.set_pos(0.0, 0.0, 8.55)
        star.reparent_to(tower)
        self._add_glow(
            (0.0, 0.0, 8.55),
            size=1.05,
            tint=(1.0, 0.84, 0.42),
            name="tower-star-glow",
            parent=tower,
            speed=1.7,
            amplitude=0.06,
        )

    def _build_string_lights(self) -> None:
        strings = (
            (-7.0, -4.8, 3.45, 7.0, -4.8, 3.45, 11, 0.45),
            (-6.6, 2.4, 3.30, 6.6, 2.4, 3.30, 9, 0.36),
        )
        for string_index, (x1, y1, z1, x2, y2, z2, count, sag) in enumerate(strings):
            dx = x2 - x1
            dy = y2 - y1
            # Провод идёт по той же дуге провисания, что и лампочки: раньше
            # это была прямая чёрная палка, а огоньки висели под ней дугой.
            wire_segs = LineSegs(f"garland-wire-{string_index}")
            wire_segs.set_color(0.16, 0.22, 0.32, 0.95)
            wire_segs.set_thickness(1.25)
            samples = 28
            for sample in range(samples + 1):
                t = sample / samples
                drop = math.sin(math.pi * t) * sag
                point = (x1 + dx * t, y1 + dy * t, z1 + (z2 - z1) * t - drop)
                if sample == 0:
                    wire_segs.move_to(*point)
                else:
                    wire_segs.draw_to(*point)
            wire = NodePath(wire_segs.create())
            wire.set_light_off(1)
            wire.set_depth_write(False)
            wire.set_bin("transparent", 35)
            wire.reparent_to(self.root)
            for index in range(count):
                t = (index + 0.5) / count
                drop = math.sin(math.pi * t) * sag
                self._add_glow(
                    (
                        x1 + dx * t,
                        y1 + dy * t,
                        z1 + (z2 - z1) * t - drop,
                    ),
                    size=0.22,
                    tint=(1.0, 0.34, 0.22)
                    if (index + string_index) % 2
                    else (1.0, 0.82, 0.34),
                    name=f"garland-{string_index}-{index}",
                    phase=index * 0.7 + string_index * 1.3,
                    speed=2.2,
                    amplitude=0.11,
                )

    def _build_npcs(self) -> None:
        for index, layout in enumerate(_HOUSES):
            root = NodePath(f"npc-{layout.key}")
            root.set_pos(layout.npc_pos[0], layout.npc_pos[1], 0.0)
            root.set_h(layout.npc_heading)
            root.reparent_to(self.root)
            path = (
                self.services.config.content_dir
                / "models"
                / "characters"
                / f"{layout.npc_model}.bam"
            )
            try:
                model = load_model(self.services.loader, path, target_height=_NPC_HEIGHT)
                model.set_h(180.0)
            except ModelError:
                model = make_sphere(
                    self.services.loader, 0.32, "snow", f"{layout.key}-fallback"
                )
                model.set_pos(0.0, 0.0, 0.9)
            model.reparent_to(root)
            rig = BlockyRig.create(model)
            if rig is not None:
                rig.pose(phase=index * 1.4, speed_frac=0.0, grounded=True)
            shadow = make_blob_shadow(self.services.loader, 0.44)
            shadow.set_pos(layout.npc_pos[0], layout.npc_pos[1], 0.018)
            shadow.reparent_to(self.root)
            brain = NpcBrain(
                key=layout.key,
                route=layout.npc_route,
                heading=layout.npc_heading,
                activity_style=layout.npc_activity,
                config=self._npc_config,
            )
            self._npcs.append(
                Npc(
                    key=layout.key,
                    name=layout.npc_name,
                    role=layout.npc_role,
                    pos=Vec3(layout.npc_pos[0], layout.npc_pos[1], 0.0),
                    root=root,
                    rig=rig,
                    lines=layout.lines,
                    phase=index * 1.7,
                    brain=brain,
                    shadow=shadow,
                )
            )

    # --- запросы и анимация -------------------------------------------------

    def nearest_npc(self, player_pos: Vec3, radius: float = 2.35) -> Npc | None:
        best: Npc | None = None
        best_distance = radius
        for npc in self._npcs:
            if abs((player_pos.z - 0.9) - npc.pos.z) > 1.3:
                continue
            distance = math.hypot(
                player_pos.x - npc.pos.x,
                player_pos.y - npc.pos.y,
            )
            if distance <= best_distance:
                best = npc
                best_distance = distance
        return best

    def frame_update(
        self,
        dt: float,
        player_position: Vec3 | None = None,
        dialogue_npc: Npc | None = None,
        *,
        dialogue_side: float = 0.0,
    ) -> None:
        self._time += dt
        time = self._time
        for glow in self._glows:
            pulse = 1.0 + glow.amplitude * math.sin(time * glow.speed + glow.phase)
            glow.node.set_scale(glow.size * pulse)
        for smoke in self._smoke:
            progress = (time * smoke.speed + smoke.phase) % 1.0
            x, y, z = smoke.base
            smoke.node.set_pos(
                x + progress * 0.48 * _HOUSE_SPAN_SCALE * smoke.drift,
                y - progress * 0.12 * _HOUSE_SPAN_SCALE * smoke.drift,
                z + progress * 1.85 * _HOUSE_HEIGHT_SCALE,
            )
            scale = 0.55 + 0.95 * progress
            smoke.node.set_scale(scale)
            alpha = (1.0 - progress) ** 1.35 * 0.40
            smoke.node.set_color(0.78, 0.86, 0.98, alpha)

        # Жители реагируют только на игрока на том же уровне по высоте:
        # с крыши или террасы они не машут.
        player_xy: tuple[float, float] | None = None
        if player_position is not None and abs((player_position.z - 0.9) - 0.0) <= 1.3:
            player_xy = (player_position.x, player_position.y)

        for npc in self._npcs:
            brain = npc.brain
            if brain is None:
                if npc.rig is not None:
                    npc.rig.update(dt, 0.0, True)
                continue
            talking = npc is dialogue_npc
            # Пока идёт диалог с другим жителем, остальные не отвлекают его
            # приветствием, но продолжают жить своей жизнью.
            target_xy = player_xy if (dialogue_npc is None or talking) else None
            pose: NpcPose = brain.update(
                dt,
                player_xy=target_xy,
                dialogue=talking,
            )
            heading = pose.heading
            if talking and dialogue_side:
                # Лёгкий доворот к диалоговой камере: в боковом плане
                # видно лицо жителя, а не ребро головы.
                heading = (
                    pose.heading - dialogue_side * DIALOGUE_FACE_CHEAT
                ) % 360.0
            self._apply_npc_pose(npc, pose, dt, heading=heading)

    def _apply_npc_pose(
        self,
        npc: Npc,
        pose: NpcPose,
        dt: float,
        *,
        heading: float | None = None,
    ) -> None:
        npc.pos = Vec3(pose.x, pose.y, 0.0)
        npc.root.set_pos(pose.x, pose.y, 0.0)
        npc.root.set_h(pose.heading if heading is None else heading)
        if npc.shadow is not None:
            npc.shadow.set_pos(pose.x, pose.y, 0.018)
        if npc.rig is None:
            return
        npc.rig.update(
            dt,
            pose.moving * self._npc_config.walk_anim_speed,
            True,
            wave=pose.wave,
            talk=pose.talk,
            activity=pose.activity,
            activity_style=pose.activity_style,
            look=pose.look,
            look_pitch=pose.look_pitch,
            tilt=pose.tilt,
        )

    def destroy(self) -> None:
        for light in self._lights:
            self.services.render.clear_light(light)
            light.remove_node()
        self._lights.clear()
        self._glows.clear()
        self._smoke.clear()
        self._npcs.clear()
        if not self.root.is_empty():
            self.root.remove_node()
