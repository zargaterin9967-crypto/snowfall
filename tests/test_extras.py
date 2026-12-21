"""Тесты новых праздничных механик: сани, объекты, задания, тост и эмбиент."""

from __future__ import annotations

import math
import wave
from dataclasses import replace
from pathlib import Path

import pytest

from snowfall.core.app.bootstrap import SnowfallApp
from snowfall.core.audio.sfx import Sfx
from snowfall.core.math.vec3 import Vec3
from snowfall.core.settings.config import AppConfig, WindowConfig
from snowfall.game import build_registry
from snowfall.modes.platformer.level import (
    Interactable,
    Level,
    LevelError,
    TaskSpec,
    load_level,
)
from snowfall.modes.platformer.sled import SledRun, route_points

ROOT = Path(__file__).resolve().parents[1]
CAMPAIGN = ROOT / "content" / "levels" / "campaign.json"


class _NoServices:
    pass


def _steer_toward_next(run: SledRun) -> float:
    remaining = [p for p in run.pickups if not p.collected]
    target = remaining[0].offset if remaining else 0.0
    return max(-1.0, min(1.0, (target - run.offset) * 3.0))


def test_sled_run_collects_all_with_steering_and_finishes() -> None:
    run = SledRun(duration=13.0)
    assert run.total == 8
    dt = 1.0 / 60.0
    steps = 0
    while not run.finished and steps < 2000:
        run.update(dt, _steer_toward_next(run))
        steps += 1
    assert run.finished
    assert run.collected == run.total
    assert run.progress == pytest.approx(1.0)
    assert run.time == pytest.approx(13.0, abs=0.05)


def test_sled_run_without_steering_misses_lights() -> None:
    run = SledRun()
    while not run.finished:
        run.update(1.0 / 60.0, 0.0)
    assert 0 < run.collected < run.total


def test_sled_route_stays_on_plaza() -> None:
    points = route_points()
    assert len(points) > 50
    for x, y in points:
        assert -7.5 <= x <= 7.5
        assert -19.5 <= y <= -3.0


def test_interact_and_ride_tasks_parse_and_complete(tmp_path: Path) -> None:
    path = tmp_path / "tasks.json"
    path.write_text(
        (
            "{"
            '"name": "Тест", "spawn": [0, 0, 1.05],'
            '"boxes": [{"pos": [0, 0, -0.5], "size": [10, 10, 1]}],'
            '"snowflakes": [{"pos": [0, 0, 1.5], "value": 1}],'
            '"tasks": ['
            '{"id": "mins", "kind": "collect", "label": "Собрать", "amount": 1},'
            '{"id": "box", "kind": "interact", "label": "Открыть", '
            '"target": "present", "required": false},'
            '{"id": "ride", "kind": "ride", "label": "Прокатиться", "required": false}'
            "]}"
        ),
        encoding="utf-8",
    )
    spec = load_level(path)
    assert [task.kind for task in spec.tasks] == ["collect", "interact", "ride"]
    assert spec.tasks[1].target == "present"
    assert spec.tasks[2].required is False

    level = Level(_NoServices(), spec)  # type: ignore[arg-type]
    assert not level.complete
    assert level.mark_interacted("present") == ("Открыть",)
    assert "present" in level.interacted
    assert level.task_rows()[1][1] is True
    assert not level.complete
    rows = level.mark_ridden()
    assert rows == ("Прокатиться",)
    assert level.ridden
    assert not level.complete
    level.collected = 1
    level._refresh_tasks(spec.spawn)
    assert level.complete


def test_required_interact_task_blocks_completion() -> None:
    spec = load_level(ROOT / "content" / "levels" / "yard.json")
    spec = replace(
        spec,
        tasks=(
            TaskSpec(id="gift", kind="interact", label="Открыть подарок", target="present"),
        ),
    )
    level = Level(_NoServices(), spec)  # type: ignore[arg-type]
    assert not level.complete
    level.mark_interacted("present")
    assert level.complete


def test_interact_task_requires_target(tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    path.write_text(
        (
            "{"
            '"name": "Тест", "spawn": [0, 0, 1.05],'
            '"boxes": [{"pos": [0, 0, -0.5], "size": [10, 10, 1]}],'
            '"tasks": [{"id": "box", "kind": "interact", "label": "Открыть"}]'
            "}"
        ),
        encoding="utf-8",
    )
    with pytest.raises(LevelError, match="target"):
        load_level(path)


def test_nearest_interactable_checks_radius_and_height() -> None:
    spec = load_level(ROOT / "content" / "levels" / "yard.json")
    level = Level(_NoServices(), spec)  # type: ignore[arg-type]
    level._interactables = [
        Interactable(
            key=0,
            target="present",
            label="Заглянуть",
            flavor="Пряник",
            pos=Vec3(0.0, 0.0, 0.0),
        ),
        Interactable(
            key=1,
            target="lantern",
            label="Фонарь",
            flavor="Свет",
            pos=Vec3(5.0, 0.0, 0.0),
        ),
    ]
    assert level.nearest_interactable(Vec3(1.0, 0.0, 0.9)).target == "present"
    # По высоте (крыша) подарок на земле не взаимодействует.
    assert level.nearest_interactable(Vec3(0.5, 0.0, 4.0)) is None
    assert level.nearest_interactable(Vec3(4.0, 0.0, 0.9)).target == "lantern"
    assert level.nearest_interactable(Vec3(15.0, 0.0, 0.9)) is None


def test_campaign_levels_have_npc_interactions_and_sleds() -> None:
    from snowfall.modes.platformer.campaign import load_campaign

    campaign = load_campaign(CAMPAIGN)
    for entry in campaign.levels:
        kinds = {task.kind for task in entry.spec.tasks}
        assert "interact" in kinds or "ride" in kinds
        if "ride" in kinds:
            assert any(prop.model == "sled" for prop in entry.spec.props)
    yard = campaign.levels[0].spec
    assert any(task.kind == "interact" for task in yard.tasks)
    assert any(task.kind == "ride" for task in yard.tasks)


def test_ambient_track_is_looped_pcm_and_sfx_safe_without_audio() -> None:
    path = ROOT / "content" / "audio" / "ambient.wav"
    assert path.exists()
    with wave.open(str(path), "rb") as track:
        assert track.getnchannels() == 1
        assert track.getsampwidth() == 2
        assert track.getframerate() == 22050
        assert track.getnframes() > 22050 * 30
    sfx = Sfx(object(), ROOT / "content" / "audio")
    sfx.play_loop("ambient", volume=0.2)
    sfx.stop_loop("ambient")
    sfx.stop_all()


@pytest.fixture(scope="module")
def extras_app():
    config = AppConfig(
        window=WindowConfig(width=320, height=180, headless=True),
        debug=False,
        autostart="play",
    )
    app = SnowfallApp(config, build_registry())
    try:
        yield app
    finally:
        app.destroy()


def test_interactive_props_prompt_toast_and_tasks(extras_app: SnowfallApp) -> None:
    app = extras_app
    play = app.services.machine.current
    assert play.name == "play"
    for _ in range(4):
        app.taskMgr.step()

    present = next(item for item in play.level._interactables if item.target == "present")
    play.player.respawn(Vec3(present.pos.x, present.pos.y + 1.05, 1.05))
    for _ in range(6):
        app.taskMgr.step()

    assert play._nearby_interactable is not None
    assert play._nearby_interactable.target == "present"
    assert play.story is not None and play.story._prompt_text is not None
    assert "E — " in play.story._prompt_text

    play._interact(play._nearby_interactable)
    assert "present" in play.level.interacted
    rows = {
        task.id: done
        for task, (_label, done, _required) in zip(
            play.level.spec.tasks, play.level.task_rows(), strict=True
        )
    }
    assert rows["marta_present"] is True
    assert play.toast is not None and play.toast.active
    assert "Задание выполнено" in play.toast.text

    # Тост гаснет сам.
    for _ in range(260):
        app.taskMgr.step()
    assert play.toast is not None and not play.toast.active


def test_sled_minigame_start_ride_and_finish(extras_app: SnowfallApp) -> None:
    app = extras_app
    play = app.services.machine.current
    for _ in range(4):
        app.taskMgr.step()

    sled = next(item for item in play.level._interactables if item.target == "sled")
    dock = play.level.sled_dock
    assert dock is not None
    play.player.respawn(Vec3(sled.pos.x, sled.pos.y + 1.1, 1.05))
    for _ in range(6):
        app.taskMgr.step()
    assert play._nearby_interactable is not None
    assert play._nearby_interactable.target == "sled"
    assert play.story is not None and "прокатиться" in (play.story._prompt_text or "")

    start = play.player.position
    play._interact(play._nearby_interactable)
    assert play._sled is not None
    assert play.player.seated is True
    assert play.level.reindeer_node is not None
    assert len(play._sled_markers) == play._sled.total
    for _ in range(90):
        app.taskMgr.step()
    assert play._sled is not None
    assert play._sled.progress > 0.05
    moved = math.hypot(
        play.player.position.x - start.x, play.player.position.y - start.y
    )
    assert moved > 1.0
    assert play._nearby_interactable is None
    assert play.story is not None and play.story._prompt_text is None

    # Тик сидит: ноги вытянуты вперёд и не шагают.
    assert play.player.rig is not None
    leg_left = play.player.model.find("**/leg-left")
    leg_right = play.player.model.find("**/leg-right")
    assert leg_left.get_p() < -70.0
    assert leg_right.get_p() < -70.0
    left_pitch = leg_left.get_p()
    right_pitch = leg_right.get_p()
    for _ in range(20):
        app.taskMgr.step()
    assert leg_left.get_p() == pytest.approx(left_pitch, abs=0.01)
    assert leg_right.get_p() == pytest.approx(right_pitch, abs=0.01)

    # Олень припряжён спереди и едет вместе с санями.
    heading = math.radians(play._sled.heading)
    forward = (-math.sin(heading), math.cos(heading))
    sled_pos = play.level.sled_node.get_pos()
    deer_pos = play.level.reindeer_node.get_pos()
    dx = deer_pos.x - sled_pos.x
    dy = deer_pos.y - sled_pos.y
    ahead = dx * forward[0] + dy * forward[1]
    assert ahead == pytest.approx(1.30, abs=0.15)
    assert math.hypot(dx, dy) < 1.6

    play._finish_sled(completed=True)
    assert play._sled is None
    assert play.player.seated is False
    assert play._sled_markers == []
    assert play.level.ridden is True
    assert play.toast is not None and "Задание выполнено" in play.toast.text
    assert "Огоньки:" in play.toast.text
    assert play.level.sled_node is not None
    home = play.level.sled_node.get_pos()
    assert math.hypot(home.x - dock.x, home.y - dock.y) < 0.05
    deer_home = play.level.reindeer_node.get_pos()
    assert math.hypot(deer_home.x - home.x, deer_home.y - home.y) == pytest.approx(
        1.14, abs=0.15
    )
    assert play.level.reindeer_node.get_h() == pytest.approx(
        play.level._sled_home_yaw
    )
    assert math.hypot(
        play.player.position.x - dock.x, play.player.position.y - dock.y
    ) < 0.5
    rows = {
        task.id: done
        for task, (_label, done, _required) in zip(
            play.level.spec.tasks, play.level.task_rows(), strict=True
        )
    }
    assert rows["grisha_ride"] is True
