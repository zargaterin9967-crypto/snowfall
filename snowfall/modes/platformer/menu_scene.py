"""Живая сцена за меню: заснеженный двор, тёплая изба и герой.

Сцена не участвует в физике и не переиспользует ``Level``: меню должно
загружаться быстро и не тащить за собой коллайдеры. Геометрия, свет и снег
собираются из тех же CC0-ассетов Kenney Holiday Kit, что и уровень, поэтому
фон выглядит частью игры, а не отдельной картинкой.
"""

from __future__ import annotations

import math

from panda3d.core import LColor, NodePath, Point3, PointLight, TransparencyAttrib
from panda3d.core import Vec3 as PandaVec3

from snowfall.core.app.services import Services
from snowfall.core.math.vec3 import Vec3
from snowfall.core.render.graybox import (
    make_blob_shadow,
    make_box,
    make_glow,
    make_hero_hat,
    make_hero_scarf,
)
from snowfall.core.render.materials import color, emissive_material, flat_material
from snowfall.core.render.models import ModelError, load_model
from snowfall.core.render.rig import BlockyRig
from snowfall.core.render.sky import follow_sky, make_sky
from snowfall.core.render.snow import Snowfall

__all__ = ["MenuBackdrop"]

_SHOT_HOLD = 9.0
_SHOT_BLEND = 3.2

# Три «живые заставки». Камера смотрит чуть левее центра, чтобы главный
# объект оказывался справа от стеклянной панели меню.
_SHOTS: tuple[tuple[tuple[float, float, float], tuple[float, float, float]], ...] = (
    ((7.6, -10.2, 3.8), (1.35, 0.15, 2.55)),
    ((-5.7, -10.0, 3.0), (2.45, 0.35, 2.25)),
    ((2.0, -11.8, 4.8), (1.55, 0.25, 2.35)),
)


def _smoothstep(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def _lerp3(a: tuple[float, float, float], b: tuple[float, float, float], t: float) -> tuple[float, float, float]:
    return (
        a[0] + (b[0] - a[0]) * t,
        a[1] + (b[1] - a[1]) * t,
        a[2] + (b[2] - a[2]) * t,
    )


class MenuBackdrop:
    """Двор у избушки с медленным кинематографичным облётом."""

    def __init__(self, services: Services) -> None:
        self.services = services
        self.root = NodePath("menu-diorama")
        self.root.reparent_to(services.render)
        self._visuals: list[NodePath] = []
        self._lights: list[NodePath] = []
        self._time = 0.0
        self._shot = 0
        self._shot_clock = 0.0
        self._camera_target = Point3(0.0, 0.0, 2.0)

        self.sky = make_sky(services.loader, services.base.camera, scale=70.0)
        self.snow = Snowfall(
            count=720,
            radius=21.0,
            height=15.0,
            fall_speed=1.8,
            wind=(0.55, 0.18),
            thickness=4.4,
            seed=731,
        ).attach(services.render)

        self._build_ground()
        self._build_cabin()
        self._build_tree()
        self._build_hero()
        self._build_props()
        self.show_shot(0, immediate=True)
        self.fixed_update(0.0)

    # --- построение ---------------------------------------------------------

    def _model(
        self,
        name: str,
        pos: tuple[float, float, float],
        *,
        height: float | None = None,
        yaw: float = 0.0,
        scale: float = 1.0,
        shadow: bool = True,
        shadow_radius: float | None = None,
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
        node.set_scale(scale)
        node.set_h(yaw)
        node.set_pos(*pos)
        node.reparent_to(self.root)
        self._visuals.append(node)

        if shadow:
            if shadow_radius is None:
                bounds = node.get_tight_bounds()
                shadow_radius = 0.55
                if bounds is not None:
                    low, high = bounds
                    shadow_radius = max(0.25, min(1.6, max(high.x - low.x, high.y - low.y) * 0.42))
            blob = make_blob_shadow(self.services.loader, shadow_radius)
            blob.set_pos(pos[0], pos[1], 0.018)
            blob.reparent_to(self.root)
            self._visuals.append(blob)
        return node

    def _box(
        self,
        size: tuple[float, float, float],
        pos: tuple[float, float, float],
        color_name: str,
        *,
        name: str = "menu-box",
        grid: bool = False,
    ) -> NodePath:
        node = make_box(self.services.loader, Vec3(*size), color_name, name, grid=grid)
        node.set_pos(*pos)
        node.reparent_to(self.root)
        self._visuals.append(node)
        return node

    def _warm_box(
        self,
        size: tuple[float, float, float],
        pos: tuple[float, float, float],
        *,
        name: str,
    ) -> NodePath:
        node = self._box(size, pos, "gold", name=name)
        node.set_material(emissive_material(color("gold"), "window-glow", strength=1.35))
        return node

    def _build_ground(self) -> None:
        ground = make_box(
            self.services.loader,
            Vec3(34.0, 30.0, 1.0),
            "snow",
            "menu-ground",
            grid=True,
        )
        ground.set_material(flat_material((0.30, 0.40, 0.56, 1.0), "menu-snow-mat"))
        ground.set_pos(0.0, 2.0, -0.5)
        ground.reparent_to(self.root)
        self._visuals.append(ground)

        # Утоптанная тропинка от героя к дому: пара голубых плит.
        for index, (x, y, yaw) in enumerate(
            ((-0.3, -4.0, 8.0), (0.5, -2.4, -5.0), (1.2, -0.8, 9.0), (2.1, 0.7, -6.0))
        ):
            path = self._box(
                (3.4 - index * 0.2, 0.7, 0.035),
                (x, y, 0.018),
                "ice",
                name=f"menu-path-{index}",
            )
            path.set_h(yaw)

        self._model("snow-flat-large", (-4.8, 1.0, 0.02), scale=0.85)
        self._model("snow-bunker", (-5.6, 5.6, 0.0), scale=1.15)
        self._model("snow-pile", (0.0, 4.5, 0.0), scale=1.25)

    def _build_cabin(self) -> None:
        """Модульная изба Kenney: полный сруб, фронтоны и двускатная крыша."""
        # Стены. Модель-сегмент стоит на z=0, поэтому второй ряд поднимается
        # ровно на 1.0. Фасад и задняя стена утоплены в габарит боковин, чтобы
        # углы сходились без щелей и ничего не висело в воздухе.
        for row in (0.0, 1.0):
            for x in (3.6, 4.6, 5.6):
                self._model("cabin-wall", (x, 3.65, row), yaw=0.0, shadow=False)
                self._model("cabin-wall", (x, 6.35, row), yaw=180.0, shadow=False)

        # Боковые стены: левая и правая, по три сегмента в глубину.
        for y in (4.0, 5.0, 6.0):
            for row in (0.0, 1.0):
                self._model("cabin-wall", (3.05, y, row), yaw=-90.0, shadow=False)
                self._model("cabin-wall", (6.15, y, row), yaw=90.0, shadow=False)

        # Треугольные фронтоны из Kenney-модели: закрывают щель между
        # коробкой стен и скатами, поэтому крыша больше не «парит».
        for y, yaw in ((3.65, 0.0), (6.35, 180.0)):
            gable = self._model(
                "cabin-wall-roof-center",
                (4.6, y, 2.0),
                yaw=yaw,
                shadow=False,
            )
            if gable is not None:
                gable.set_scale(3.2, 1.0, 1.17)

        # Двускатная крыша: скаты сходятся в коньке над центром избы и
        # немного нависают над стенами со всех сторон.
        roof_angle = math.degrees(math.atan2(1.15, 1.8))
        left_roof = self._box((2.2, 3.5, 0.18), (3.7, 5.0, 2.595), "snow", name="roof-left")
        left_roof.set_r(-roof_angle)
        right_roof = self._box((2.2, 3.5, 0.18), (5.5, 5.0, 2.595), "snow", name="roof-right")
        right_roof.set_r(roof_angle)
        self._box((0.22, 3.62, 0.16), (4.6, 5.0, 3.19), "coal", name="roof-ridge")
        self._box((3.40, 0.20, 0.18), (4.6, 3.56, 2.0), "wood", name="cabin-fascia")
        self._box((1.45, 0.80, 0.08), (4.6, 3.12, 0.04), "wood", name="cabin-step")

        # Окна и дверь прижаты к фасаду (y≈3.5), а не висят перед ним.
        for index, x in enumerate((3.85, 5.35)):
            self._box((0.76, 0.05, 0.66), (x, 3.475, 1.27), "coal", name=f"window-frame-{index}")
            self._warm_box((0.62, 0.06, 0.52), (x, 3.445, 1.27), name=f"window-{index}")
            self._box((0.06, 0.04, 0.55), (x, 3.405, 1.27), "wood", name=f"window-bar-v-{index}")
            self._box((0.60, 0.04, 0.06), (x, 3.405, 1.27), "wood", name=f"window-bar-h-{index}")
            glow = make_glow(
                self.services.base.cam,
                size=1.10,
                tint=(1.0, 0.57, 0.20),
                name=f"window-glow-{index}",
            )
            glow.set_pos(x, 3.33, 1.30)
            glow.reparent_to(self.root)
            self._visuals.append(glow)
        self._model(
            "door-rotate",
            (4.6, 3.63, 0.0),
            height=1.85,
            folder="platformer",
            shadow=False,
        )
        self._model("cabin-wall-wreath", (4.6, 3.56, 2.38), height=0.52, shadow=False)

        # Труба и дымные «клубы» — простой, но живой силуэт.
        self._box((0.46, 0.46, 1.2), (5.75, 5.35, 2.85), "wood", name="chimney")
        self._box((0.60, 0.60, 0.14), (5.75, 5.35, 3.50), "snow", name="chimney-cap")
        for index in range(4):
            puff = self._box(
                (0.24 + index * 0.09, 0.20 + index * 0.08, 0.18 + index * 0.06),
                (5.75 + index * 0.10, 5.35 - index * 0.06, 3.68 + index * 0.33),
                "snow",
                name=f"smoke-{index}",
            )
            puff.set_light_off(1)
            puff.set_color(0.72, 0.82, 0.95, 0.28)
            puff.set_transparency(TransparencyAttrib.MAlpha)

        # Гирлянда по фасаду — перед стеной, чтобы огоньки не прятались в срубе.
        for index, x in enumerate((3.65, 4.1, 4.6, 5.1, 5.55)):
            bulb = make_glow(
                self.services.base.cam,
                size=0.18,
                tint=(1.0, 0.35, 0.22) if index % 2 else (1.0, 0.80, 0.30),
                name=f"garland-{index}",
            )
            bulb.set_pos(x, 3.40, 2.03 + math.sin(index * 1.7) * 0.06)
            bulb.reparent_to(self.root)
            self._visuals.append(bulb)

        # Тёплый свет из окон и от крыльца.
        light = PointLight("cabin-warm-light")
        light.set_color(LColor(1.0, 0.50, 0.18, 1.0))
        light.set_attenuation(PandaVec3(1.0, 0.14, 0.045))
        light.set_max_distance(9.0)
        light_node = self.services.render.attach_new_node(light)
        light_node.set_pos(4.6, 3.15, 1.5)
        self.services.render.set_light(light_node)
        self._lights.append(light_node)

    def _build_tree(self) -> None:
        self._model("tree-decorated-snow", (0.95, 1.9, 0.0), height=5.7, shadow_radius=1.2)
        star = make_glow(
            self.services.base.cam,
            size=0.75,
            tint=(1.0, 0.84, 0.36),
            name="tree-star-glow",
        )
        star.set_pos(0.95, 1.9, 5.65)
        star.reparent_to(self.root)
        self._visuals.append(star)

        self._model("tree-snow-a", (-2.4, 2.8, 0.0), height=4.2, scale=1.0)
        self._model("tree-snow-b", (-4.0, 1.0, 0.0), height=3.1, scale=1.0)
        self._model("tree-snow-c", (-0.4, 5.4, 0.0), height=3.8, scale=1.0)
        self._model("tree-snow-b", (8.9, 3.8, 0.0), height=3.5, scale=1.0)

    def _build_hero(self) -> None:
        path = self.services.config.content_dir / "models" / "characters" / "character-k.bam"
        try:
            model = load_model(self.services.loader, path, target_height=1.85)
        except ModelError:
            from snowfall.core.render.graybox import make_player_visual

            model = make_player_visual(self.services.loader)
            model.set_scale(0.92)

        model.set_h(18.0)
        model.set_pos(3.15, -1.35, 0.0)
        model.reparent_to(self.root)
        self._visuals.append(model)
        self._hero = model
        self._rig = BlockyRig.create(model)
        if self._rig is not None:
            hat = make_hero_hat(self.services.loader, 1.85)
            hat.reparent_to(model)
            hat.wrt_reparent_to(self._rig.head)
            scarf = make_hero_scarf(self.services.loader, 1.85)
            scarf.reparent_to(model)
            scarf.wrt_reparent_to(self._rig.torso)
            self._rig.update(1.0 / 60.0, 0.0, True)

        shadow = make_blob_shadow(self.services.loader, 0.48)
        shadow.set_pos(3.15, -1.35, 0.02)
        shadow.reparent_to(self.root)
        self._visuals.append(shadow)

    def _build_props(self) -> None:
        presents = (
            ("present-a-cube", (0.25, -0.15, 0.0), 0.62, 18.0),
            ("present-b-cube", (1.15, 0.35, 0.0), 0.58, -24.0),
            ("present-a-rectangle", (2.15, 0.55, 0.0), 0.54, 12.0),
            ("present-a-round", (0.75, 1.05, 0.0), 0.62, 0.0),
        )
        for name, pos, height, yaw in presents:
            self._model(name, pos, height=height, yaw=yaw)

        self._model("reindeer", (-1.55, 2.4, 0.0), height=1.35, yaw=72.0, shadow_radius=0.7)
        self._model("sled", (5.25, -2.15, 0.0), height=0.55, yaw=-24.0, shadow_radius=0.65)
        self._model("lantern", (2.1, -2.85, 0.0), height=1.72, shadow_radius=0.36)
        self._model("lantern", (-3.1, -1.4, 0.0), height=1.62, shadow_radius=0.36)
        self._model("candy-cane-red", (2.75, 1.15, 0.0), height=1.45, yaw=-12.0)
        self._model("cabin-fence", (-4.4, -1.6, 0.0), height=0.7, yaw=82.0)
        self._model("cabin-fence", (0.2, 5.2, 0.0), height=0.7, yaw=4.0)
        self._model("rocks-small", (-3.5, 0.0, 0.0), height=0.5, scale=1.3)
        self._model("rocks-large", (-5.8, 3.0, 0.0), height=1.0, scale=1.5)

        for x, y in ((2.1, -2.85), (-3.1, -1.4)):
            light = PointLight(f"menu-lantern-{x:+.1f}")
            light.set_color(LColor(1.0, 0.58, 0.22, 1.0))
            light.set_attenuation(PandaVec3(1.0, 0.11, 0.028))
            light.set_max_distance(7.0)
            node = self.services.render.attach_new_node(light)
            node.set_pos(x, y, 1.15)
            self.services.render.set_light(node)
            self._lights.append(node)
            glow = make_glow(
                self.services.base.cam,
                size=1.05,
                tint=(1.0, 0.55, 0.18),
                name=f"menu-lantern-glow-{x:+.1f}",
            )
            glow.set_pos(x, y, 1.12)
            glow.reparent_to(self.root)
            self._visuals.append(glow)

        # Тёплая подсветка ёлки: фонарики не должны тонуть в синем свете.
        light = PointLight("tree-warm-light")
        light.set_color(LColor(1.0, 0.54, 0.20, 1.0))
        light.set_attenuation(PandaVec3(1.0, 0.12, 0.04))
        light.set_max_distance(8.0)
        node = self.services.render.attach_new_node(light)
        node.set_pos(0.95, 1.9, 3.0)
        self.services.render.set_light(node)
        self._lights.append(node)

    # --- камера и анимация --------------------------------------------------

    def show_shot(self, index: int, *, immediate: bool = False) -> None:
        self._shot = index % len(_SHOTS)
        self._shot_clock = 0.0
        if immediate:
            eye, target = _SHOTS[self._shot]
            self._set_camera(eye, target)

    def _set_camera(
        self,
        eye: tuple[float, float, float],
        target: tuple[float, float, float],
    ) -> None:
        self._camera_target = Point3(*target)
        # Мировой узел камеры, а не дочерний Camera-узел: после выхода из
        # игры base.camera уже сдвинут FollowCamera, и локальные координаты
        # на base.cam дали бы неправильный ракурс при возврате в меню.
        self.services.base.camera.set_pos(*eye)
        self.services.base.camera.look_at(self._camera_target)
        follow_sky(self.sky, self.services.base.camera)

    def _camera_for_time(self) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
        current = _SHOTS[self._shot]
        next_shot = _SHOTS[(self._shot + 1) % len(_SHOTS)]
        if self._shot_clock <= _SHOT_HOLD:
            return current
        t = _smoothstep((self._shot_clock - _SHOT_HOLD) / _SHOT_BLEND)
        return (
            _lerp3(current[0], next_shot[0], t),
            _lerp3(current[1], next_shot[1], t),
        )

    def fixed_update(self, dt: float) -> None:
        self._time += dt
        self._shot_clock += dt

        if self._shot_clock > _SHOT_HOLD + _SHOT_BLEND:
            self._shot = (self._shot + 1) % len(_SHOTS)
            self._shot_clock = 0.0

        eye, target = self._camera_for_time()
        # Очень лёгкое дыхание камеры, чтобы кадр не был «мёртвым».
        eye = (
            eye[0] + math.sin(self._time * 0.17) * 0.10,
            eye[1] + math.cos(self._time * 0.13) * 0.08,
            eye[2] + math.sin(self._time * 0.21) * 0.05,
        )
        self._set_camera(eye, target)

        if self._rig is not None:
            self._rig.update(dt, 0.0, True)

        self.snow.update(dt, Vec3(1.4, 0.0, 5.4))

    def destroy(self) -> None:
        for visual in self._visuals:
            if not visual.is_empty():
                visual.remove_node()
        self._visuals.clear()
        for light in self._lights:
            self.services.render.clear_light(light)
            light.remove_node()
        self._lights.clear()
        self.snow.destroy()
        self.sky.remove_node()
        self.root.remove_node()
