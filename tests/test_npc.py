"""Поведение жителей: прогулки по маршруту, приветствие, диалог и занятия."""

from __future__ import annotations

import math

from snowfall.modes.platformer.npc import NpcBrain, NpcConfig, NpcPose


def _advance(
    brain: NpcBrain,
    seconds: float,
    *,
    dt: float = 1.0 / 60.0,
    player_xy: tuple[float, float] | None = None,
    dialogue: bool = False,
) -> NpcPose:
    pose = brain.update(0.0)
    steps = max(1, round(seconds / dt))
    for _ in range(steps):
        pose = brain.update(dt, player_xy=player_xy, dialogue=dialogue)
    return pose


def _stable_config(**overrides: object) -> NpcConfig:
    defaults = {
        "pause_min": 0.0,
        "pause_max": 0.0,
        "activity_chance": 0.0,
        "turn_speed": 720.0,
    }
    defaults.update(overrides)
    return NpcConfig(**defaults)  # type: ignore[arg-type]


def test_config_from_mapping_uses_defaults_and_clamps() -> None:
    defaults = NpcConfig.from_mapping(None)
    assert defaults.walk_speed > 0.0
    assert defaults.greet_release_radius >= defaults.greet_radius
    custom = NpcConfig.from_mapping(
        {
            "walk_speed": 2.0,
            "greet_radius": 4.0,
            "greet_release_radius": 2.0,
            "activity_chance": 5.0,
            "pause_min": 3.0,
            "pause_max": 1.0,
            "look_max": 200.0,
        }
    )
    assert custom.walk_speed == 2.0
    assert custom.greet_release_radius == 4.0
    assert custom.notice_radius >= 4.0
    assert custom.activity_chance == 1.0
    assert custom.pause_max == custom.pause_min == 3.0
    assert custom.look_max == 89.0


def test_npc_walks_route_and_stays_within_bounds() -> None:
    route = ((0.0, 0.0), (2.0, 0.0), (2.0, 2.0), (0.0, 2.0))
    brain = NpcBrain(
        key="tester",
        route=route,
        heading=-90.0,
        config=_stable_config(walk_speed=2.0),
        seed=7,
    )
    xs = [x for x, _y in route]
    ys = [y for _x, y in route]
    visited: set[int] = set()
    moved = False
    previous = (brain.x, brain.y)
    for _ in range(1500):
        pose = brain.update(1.0 / 60.0)
        assert min(xs) - 0.05 <= pose.x <= max(xs) + 0.05
        assert min(ys) - 0.05 <= pose.y <= max(ys) + 0.05
        if math.hypot(pose.x - previous[0], pose.y - previous[1]) > 1e-4:
            moved = True
        previous = (pose.x, pose.y)
        for index, (wx, wy) in enumerate(route):
            if math.hypot(pose.x - wx, pose.y - wy) <= 0.14:
                visited.add(index)
    assert moved
    assert visited == {0, 1, 2, 3}


def test_npc_is_deterministic_for_same_key() -> None:
    config = NpcConfig(pause_min=1.0, pause_max=2.0, activity_chance=0.5)
    first = NpcBrain(key="grisha", route=((0, 0), (1, 1)), heading=0.0, config=config)
    second = NpcBrain(key="grisha", route=((0, 0), (1, 1)), heading=0.0, config=config)
    for _ in range(400):
        pose_a = first.update(1.0 / 60.0)
        pose_b = second.update(1.0 / 60.0)
        assert pose_a == pose_b


def test_npc_greets_once_then_rearms_after_player_leaves() -> None:
    config = NpcConfig(
        greet_radius=3.0,
        greet_release_radius=4.0,
        greet_duration=1.0,
        greet_cooldown=2.0,
        pause_min=0.0,
        pause_max=0.0,
        activity_chance=0.0,
    )
    brain = NpcBrain(key="marta", route=((0.0, 0.0),), heading=0.0, config=config)

    # Игрок подходит со стороны -Y: житель останавливается, машет и
    # поворачивается к нему (курс 180°).
    pose = _advance(brain, 0.5, player_xy=(0.0, -2.0))
    assert brain.state == "greet"
    assert pose.wave == 1.0
    assert pose.moving == 0.0
    assert abs(((pose.heading - 180.0 + 180.0) % 360.0) - 180.0) < 20.0

    # Приветствие закончилось, но игрок всё ещё рядом — повторно не машет.
    pose = _advance(brain, 1.2, player_xy=(0.0, -2.0))
    assert brain.state == "idle"
    assert pose.wave == 0.0
    pose = _advance(brain, 1.0, player_xy=(0.0, -2.0))
    assert pose.wave == 0.0

    # Игрок ушёл за радиус приветствия, затем вернулся — можно здороваться снова.
    _advance(brain, 2.2, player_xy=(12.0, 0.0))
    pose = _advance(brain, 0.1, player_xy=(0.0, -2.0))
    assert brain.state == "greet"
    assert pose.wave == 1.0


def test_npc_stops_and_faces_player_during_dialogue() -> None:
    config = _stable_config(walk_speed=2.0)
    brain = NpcBrain(key="polina", route=((0.0, 0.0), (5.0, 0.0)), heading=0.0, config=config)
    # Дожидаемся начала прогулки.
    for _ in range(600):
        brain.update(1.0 / 60.0)
        if brain.state == "walk" and brain.x > 0.3:
            break
    assert brain.state == "walk"
    x_before, y_before = brain.x, brain.y
    pose = brain.update(0.1, player_xy=(-2.0, 0.0), dialogue=True)
    assert brain.state == "talk"
    assert pose.talk == 1.0
    assert pose.moving == 0.0
    assert (pose.x, pose.y) == (x_before, y_before)
    # За полсекунды поворачивается к игроку (игрок слева, это курс +90°).
    for _ in range(30):
        pose = brain.update(1.0 / 60.0, player_xy=(-2.0, 0.0), dialogue=True)
    assert abs(((pose.heading - 90.0 + 180.0) % 360.0) - 180.0) < 2.0
    assert (pose.x, pose.y) == (x_before, y_before)
    # После разговора не начинает махать, пока игрок не отойдёт.
    pose = brain.update(0.05, player_xy=(-2.0, 0.0), dialogue=False)
    assert brain.state != "talk"
    assert pose.talk == 0.0
    assert pose.wave == 0.0


def test_npc_has_profession_activity_only_at_idle() -> None:
    config = NpcConfig(
        pause_min=1.0,
        pause_max=1.0,
        activity_chance=1.0,
        activity_min=1.5,
        activity_max=1.5,
        activity_interval_min=0.0,
        activity_interval_max=0.0,
    )
    brain = NpcBrain(
        key="marta",
        route=((0.0, 0.0),),
        heading=0.0,
        activity_style="knead",
        config=config,
    )
    pose = brain.update(1.0 / 60.0)
    assert pose.activity == 1.0
    assert pose.activity_style == "knead"
    assert pose.moving == 0.0
    pose = _advance(brain, 4.0)
    assert pose.activity == 0.0
    assert pose.activity_style == ""

    plain = NpcBrain(
        key="plain",
        route=((0.0, 0.0),),
        heading=0.0,
        activity_style="",
        config=config,
    )
    assert _advance(plain, 0.2).activity == 0.0


def test_npc_looks_at_nearby_player() -> None:
    config = _stable_config()
    brain = NpcBrain(key="grisha", route=((0.0, 0.0),), heading=0.0, config=config)
    # Игрок в поле зрения справа (+X) — курс -90°, голова доворачивается
    # в его сторону, но корпус остаётся на месте.
    pose = brain.update(0.1, player_xy=(4.5, 1.5))
    assert brain.heading == 0.0
    assert pose.look < -20.0
    # Игрок далеко — голова смотрит прямо.
    pose = brain.update(0.1, player_xy=(15.0, 0.0))
    assert pose.look == 0.0
