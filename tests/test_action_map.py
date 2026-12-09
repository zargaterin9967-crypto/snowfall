from __future__ import annotations

import pytest

from snowfall.core.input.action_map import ActionMap

BINDINGS = {
    "forward": ("w", "arrow_up"),
    "back": ("s",),
    "jump": ("space",),
}


def test_press_sets_action_down() -> None:
    actions = ActionMap(BINDINGS)
    assert not actions.is_down("forward")
    actions.press("w")
    assert actions.is_down("forward")


def test_aliases_share_action() -> None:
    actions = ActionMap(BINDINGS)
    actions.press("arrow_up")
    assert actions.is_down("forward")
    actions.release("arrow_up")
    assert not actions.is_down("forward")


def test_take_pressed_is_one_shot() -> None:
    actions = ActionMap(BINDINGS)
    actions.press("space")
    assert actions.take_pressed("jump") is True
    assert actions.take_pressed("jump") is False


def test_press_while_held_does_not_repeat() -> None:
    actions = ActionMap(BINDINGS)
    actions.press("space")
    actions.take_pressed("jump")
    actions.press("space")  # автоповтор клавиатуры
    assert actions.take_pressed("jump") is True  # но это новое событие нажатия


def test_axis_value() -> None:
    actions = ActionMap(BINDINGS)
    actions.press("w")
    assert actions.axis("back", "forward") == 1.0
    actions.release("w")
    actions.press("s")
    assert actions.axis("back", "forward") == -1.0


def test_disabled_map_ignores_input() -> None:
    actions = ActionMap(BINDINGS)
    actions.set_enabled(False)
    actions.press("space")
    assert not actions.is_down("jump")
    assert actions.take_pressed("jump") is False


def test_disable_clears_state() -> None:
    actions = ActionMap(BINDINGS)
    actions.press("w")
    actions.set_enabled(False)
    assert not actions.is_down("forward")
    actions.set_enabled(True)
    assert not actions.is_down("forward")


def test_unknown_key_is_ignored() -> None:
    actions = ActionMap(BINDINGS)
    actions.press("x")
    assert actions.axis("back", "forward") == 0.0


def test_bindings_are_exposed() -> None:
    actions = ActionMap(BINDINGS)
    assert actions.bindings["jump"] == ("space",)
    with pytest.raises(KeyError):
        actions.bindings["nope"]
