from __future__ import annotations

import pytest

from snowfall.core.loop.fixed_step import FixedStep


def test_single_step_for_one_frame() -> None:
    clock = FixedStep()
    assert clock.advance(1.0 / 60.0) == 1
    assert clock.alpha == pytest.approx(0.0, abs=1e-9)


def test_no_step_for_half_frame() -> None:
    clock = FixedStep()
    assert clock.advance(1.0 / 120.0) == 0
    assert 0.0 <= clock.alpha < 1.0


def test_accumulates_two_half_frames() -> None:
    clock = FixedStep()
    clock.advance(1.0 / 120.0)
    assert clock.advance(1.0 / 120.0) == 1


def test_alpha_in_range() -> None:
    clock = FixedStep()
    for dt in (0.0, 1.0 / 200.0, 1.0 / 70.0, 0.03):
        clock.advance(dt)
        assert 0.0 <= clock.alpha < 1.0


def test_max_steps_protects_from_spiral_of_death() -> None:
    clock = FixedStep(max_steps=5)
    steps = clock.advance(10.0)
    assert steps == 5
    assert clock.dropped_time > 0.0


def test_long_frame_is_clamped() -> None:
    clock = FixedStep(max_frame_time=0.25, max_steps=5)
    steps = clock.advance(3.0)
    assert steps == 5
    assert clock.dropped_time > 0.0


def test_invalid_step_rejected() -> None:
    with pytest.raises(ValueError):
        FixedStep(step=0.0)
