from __future__ import annotations

import json
from pathlib import Path

import pytest

from snowfall.core.settings.config import PROJECT_ROOT
from snowfall.modes.platformer.level import LevelError, load_level

LEVEL = PROJECT_ROOT / "content" / "levels" / "graybox.json"


def test_graybox_level_loads() -> None:
    spec = load_level(LEVEL)
    assert spec.version == 1
    assert spec.name
    assert spec.spawn.z > 0.0
    assert len(spec.boxes) >= 8
    assert len(spec.snowflakes) >= 8


def test_every_box_has_positive_size() -> None:
    spec = load_level(LEVEL)
    for box in spec.boxes:
        assert min(box.size.as_tuple()) > 0.0


def test_missing_file_raises() -> None:
    with pytest.raises(LevelError):
        load_level(Path("нет-такого-файла.json"))


def test_bad_size_raises(tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text(
        '{"version": 1, "spawn": [0,0,1], "boxes": [{"pos": [0,0,0], "size": [0,1,1]}]}',
        encoding="utf-8",
    )
    with pytest.raises(LevelError):
        load_level(bad)


def test_unknown_version_raises(tmp_path: Path) -> None:
    bad = tmp_path / "future.json"
    bad.write_text('{"version": 99, "spawn": [0,0,1], "boxes": []}', encoding="utf-8")
    with pytest.raises(LevelError):
        load_level(bad)


def _level_with_tasks(tmp_path: Path, tasks: list[dict]) -> Path:
    path = tmp_path / "tasks.json"
    path.write_text(
        json.dumps(
            {
                "version": 1,
                "name": "Тест",
                "spawn": [0, 0, 1],
                "boxes": [{"pos": [0, 0, 0], "size": [4, 4, 1]}],
                "snowflakes": [{"pos": [0, 0, 1]}, {"pos": [1, 0, 1]}],
                "tasks": tasks,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return path


def test_tasks_parse_and_validate(tmp_path: Path) -> None:
    path = _level_with_tasks(
        tmp_path,
        [
            {"id": "collect", "kind": "collect", "label": "Собрать", "amount": 2},
            {"id": "talk", "kind": "talk", "label": "Поговорить", "npc": "post"},
            {
                "id": "reach",
                "kind": "reach",
                "label": "Дойти",
                "pos": [1, 2, 3],
                "radius": 2.0,
                "required": False,
            },
        ],
    )
    spec = load_level(path)
    assert [task.kind for task in spec.tasks] == ["collect", "talk", "reach"]
    assert spec.tasks[0].amount == 2
    assert spec.tasks[1].npc == "post"
    assert spec.tasks[2].required is False


@pytest.mark.parametrize(
    "task",
    [
        {"id": "x", "kind": "fly", "label": "Лететь"},
        {"id": "x", "kind": "collect", "label": "Собрать", "amount": 99},
        {"id": "x", "kind": "collect", "label": "Собрать", "amount": 0},
        {"id": "x", "kind": "talk", "label": "Поговорить"},
        {"id": "x", "kind": "reach", "label": "Дойти"},
        {"id": "x", "kind": "collect", "label": ""},
        {"id": "x", "kind": "collect", "label": "Собрать", "required": False},
    ],
)
def test_invalid_task_raises(tmp_path: Path, task: dict) -> None:
    path = _level_with_tasks(tmp_path, [task])
    with pytest.raises(LevelError):
        load_level(path)
