"""Сюжетные данные: вступление и финал читаются из JSON и валидируются."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from snowfall.core.settings.config import PROJECT_ROOT
from snowfall.modes.platformer.story import StoryError, load_cutscene

STORY = PROJECT_ROOT / "content" / "story" / "story.json"


def test_story_has_opening_and_ending() -> None:
    opening = load_cutscene(STORY, "opening")
    ending = load_cutscene(STORY, "ending")
    assert len(opening) >= 4
    assert len(ending) >= 4
    for shot in (*opening, *ending):
        assert shot.duration > 0.0
        assert shot.text
        assert len(shot.eye) == 3
        assert len(shot.target) == 3


def test_missing_story_file_raises(tmp_path: Path) -> None:
    with pytest.raises(StoryError):
        load_cutscene(tmp_path / "missing.json", "opening")


def test_invalid_story_shot_raises(tmp_path: Path) -> None:
    path = tmp_path / "story.json"
    path.write_text(
        json.dumps(
            {
                "version": 1,
                "opening": [
                    {
                        "eye": [0, 0, 1],
                        "target": [0, 1, 1],
                        "duration": 0,
                        "text": "пусто",
                    }
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    with pytest.raises(StoryError):
        load_cutscene(path, "opening")
