"""Риг блочного персонажа: суставы находятся по именам, позы считаются кодом."""

from __future__ import annotations

import math

import pytest
from panda3d.core import NodePath

from snowfall.core.render.rig import BlockyRig


def _fake_character(scale: float = 0.5) -> NodePath:
    """Минимальная копия иерархии Kenney: без загрузки BAM."""
    model = NodePath("model")
    inner = NodePath("inner")
    inner.set_scale(scale)
    inner.reparent_to(model)
    torso = inner.attach_new_node("torso")
    torso.set_pos(0.0, 0.0, 0.7)
    inner.attach_new_node("leg-left").set_pos(0.2, 0.0, 1.0)
    inner.attach_new_node("leg-right").set_pos(-0.2, 0.0, 1.0)
    torso.attach_new_node("arm-left").set_pos(0.4, 0.1, 1.1)
    torso.attach_new_node("arm-right").set_pos(-0.4, 0.1, 1.1)
    torso.attach_new_node("head").set_pos(0.0, 0.0, 1.2)
    return model


def test_create_finds_joints_and_unit() -> None:
    rig = BlockyRig.create(_fake_character(0.5))
    assert rig is not None
    assert rig.head.name == "head"
    assert rig.torso.name == "torso"


def test_create_returns_none_without_joints() -> None:
    assert BlockyRig.create(NodePath("empty")) is None


def test_walk_pose_swings_opposite_limbs() -> None:
    model = _fake_character(0.5)
    rig = BlockyRig.create(model)
    assert rig is not None

    rig.pose(phase=math.pi / 2.0, speed_frac=1.0, grounded=True)

    leg_left = model.find("**/leg-left")
    leg_right = model.find("**/leg-right")
    arm_left = model.find("**/arm-left")
    arm_right = model.find("**/arm-right")

    assert leg_left.get_p() > 30.0
    assert leg_right.get_p() < -30.0
    assert arm_left.get_p() < -20.0
    assert arm_right.get_p() > 20.0
    # Торс проседает на контакте; единица модели 0.5 м, значит локально вдвое больше.
    assert abs(rig.torso.get_z() - (0.7 - 0.04)) < 1e-6


def test_crouch_pose_shortens_legs_and_lowers_torso() -> None:
    model = _fake_character(0.5)
    rig = BlockyRig.create(model)
    assert rig is not None

    rig.pose(phase=0.0, speed_frac=0.0, grounded=True, crouch=1.0)

    leg = model.find("**/leg-left")
    assert leg.get_z() < 0.8
    assert leg.get_scale().z < 0.8
    assert model.find("**/arm-left").get_p() < -8.0
    # Корпус наклоняется именно вперёд (положительный pitch), а не назад.
    assert rig.torso.get_p() > 8.0
    # Ноги укорачиваются, корпус опускается вслед за бёдрами и ещё проседает.
    assert rig.torso.get_z() < 0.7 - 0.3


def test_idle_and_air_poses() -> None:
    model = _fake_character()
    rig = BlockyRig.create(model)
    assert rig is not None

    rig.pose(phase=0.0, speed_frac=0.0, grounded=True)
    assert model.find("**/leg-left").get_p() == 0.0

    rig.pose(phase=0.0, speed_frac=1.0, grounded=False, vertical_speed=8.0)
    assert model.find("**/arm-left").get_p() < -40.0
    assert model.find("**/leg-left").get_p() < 0.0


def test_expression_wave_talk_look_and_activity() -> None:
    model = _fake_character()
    rig = BlockyRig.create(model)
    assert rig is not None
    head = model.find("**/head")
    arm_left = model.find("**/arm-left")
    arm_right = model.find("**/arm-right")
    torso = model.find("**/torso")

    rig.pose(phase=0.0, speed_frac=0.0, grounded=True, wave=1.0)
    assert arm_right.get_r() > 90.0
    assert arm_left.get_r() == 0.0

    rig.pose(phase=0.0, speed_frac=0.0, grounded=True, talk=1.0)
    assert arm_left.get_p() < -15.0
    assert arm_right.get_p() < -15.0
    assert arm_left.get_r() < -10.0
    assert arm_right.get_r() > 10.0

    rig.pose(
        phase=0.0,
        speed_frac=0.0,
        grounded=True,
        activity=1.0,
        activity_style="knead",
    )
    assert arm_left.get_p() < -35.0
    assert arm_right.get_p() < -35.0
    assert torso.get_p() > 5.0

    rig.pose(
        phase=0.0,
        speed_frac=0.0,
        grounded=True,
        activity=1.0,
        activity_style="tinker",
    )
    assert arm_right.get_p() < -45.0
    assert torso.get_p() > 9.0

    rig.pose(
        phase=0.0,
        speed_frac=0.0,
        grounded=True,
        activity=1.0,
        activity_style="sort",
    )
    assert arm_left.get_p() < -30.0
    assert arm_right.get_p() < -30.0

    # Неизвестный стиль не ломает позу: руки остаются как в idle.
    rig.pose(
        phase=0.0,
        speed_frac=0.0,
        grounded=True,
        activity=1.0,
        activity_style="unknown",
    )
    assert abs(arm_left.get_p()) < 2.0
    assert abs(arm_right.get_p()) < 2.0

    rig.pose(
        phase=0.0,
        speed_frac=0.0,
        grounded=True,
        look=30.0,
        look_pitch=12.0,
        tilt=-8.0,
    )
    assert abs(head.get_h() - 30.0) < 1e-6
    assert abs(head.get_p() - 12.0) < 1e-6
    assert abs(head.get_r() + 8.0) < 1e-6

    # update() тоже принимает жесты и плавно подводит суставы.
    rig.update(0.1, 0.0, True, wave=1.0)
    rig.update(0.5, 0.0, True, wave=1.0)
    assert arm_right.get_r() > 60.0


def test_seated_pose_extends_legs_and_keeps_them_still() -> None:
    model = _fake_character()
    rig = BlockyRig.create(model)
    assert rig is not None

    rig.pose(phase=0.0, speed_frac=0.0, grounded=True, seated=1.0)
    leg_left = model.find("**/leg-left")
    leg_right = model.find("**/leg-right")
    arm_left = model.find("**/arm-left")
    assert leg_left.get_p() == pytest.approx(-80.0)
    assert leg_right.get_p() == pytest.approx(-80.0)
    assert arm_left.get_p() < -40.0
    assert rig.torso.get_z() < 0.7 - 0.05

    # Даже при ненулевой скорости шаг не включается: ноги зафиксированы.
    rig.update(0.5, 1.0, True, seated=1.0)
    rig.update(0.5, 1.0, True, seated=1.0)
    assert leg_left.get_p() == pytest.approx(-80.0)
    assert leg_right.get_p() == pytest.approx(-80.0)
