from __future__ import annotations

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
