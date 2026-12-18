"""Сюжетная кампания: 4 уровня, 12 минут, цели и задачи."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from snowfall.core.math.vec3 import Vec3
from snowfall.core.settings.config import PROJECT_ROOT
from snowfall.modes.platformer.campaign import CampaignError, load_campaign
from snowfall.modes.platformer.level import Level, TaskSpec

CAMPAIGN = PROJECT_ROOT / "content" / "levels" / "campaign.json"
NPC_KEYS = {"bakery", "workshop", "post"}


def _minimal_level(level_id: str = "test") -> dict[str, Any]:
    return {
        "version": 1,
        "id": level_id,
        "name": "Тест",
        "spawn": [0, 0, 1],
        "boxes": [{"pos": [0, 0, 0], "size": [4, 4, 1]}],
    }


def _write_level(path: Path, level_id: str = "test") -> None:
    path.write_text(
        json.dumps(_minimal_level(level_id), ensure_ascii=False),
        encoding="utf-8",
    )


def test_campaign_loads_four_levels_with_twelve_minutes() -> None:
    campaign = load_campaign(CAMPAIGN)
    assert len(campaign) == 4
    assert [entry.id for entry in campaign.levels] == [
        "yard",
        "bakery_roofs",
        "post_route",
        "clocktower",
    ]
    assert campaign.total_minutes == 12
    for entry in campaign.levels:
        spec = entry.spec
        assert spec.id == entry.id
        assert spec.name
        assert spec.objective
        assert spec.total_minutes == 3
        assert spec.tasks
        collect = [task for task in spec.tasks if task.kind == "collect"]
        assert len(collect) == 1
        assert collect[0].required
        assert collect[0].amount == spec.total_minutes
        for task in spec.tasks:
            assert task.label
            if task.kind == "talk":
                assert task.npc in NPC_KEYS


def test_campaign_rejects_duplicate_ids(tmp_path: Path) -> None:
    _write_level(tmp_path / "a.json", "same")
    _write_level(tmp_path / "b.json", "same")
    manifest = tmp_path / "campaign.json"
    manifest.write_text(
        json.dumps(
            {
                "version": 1,
                "levels": [
                    {"id": "same", "file": "a.json"},
                    {"id": "same", "file": "b.json"},
                ],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(CampaignError):
        load_campaign(manifest)


def test_campaign_rejects_mismatched_level_id(tmp_path: Path) -> None:
    _write_level(tmp_path / "a.json", "other")
    manifest = tmp_path / "campaign.json"
    manifest.write_text(
        json.dumps(
            {
                "version": 1,
                "levels": [{"id": "expected", "file": "a.json"}],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(CampaignError):
        load_campaign(manifest)


def test_campaign_rejects_missing_or_unsafe_file(tmp_path: Path) -> None:
    manifest = tmp_path / "campaign.json"
    manifest.write_text(
        json.dumps(
            {
                "version": 1,
                "levels": [{"id": "a", "file": "../a.json"}],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(CampaignError):
        load_campaign(manifest)

    manifest.write_text(
        json.dumps(
            {
                "version": 1,
                "levels": [{"id": "a", "file": "missing.json"}],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(CampaignError):
        load_campaign(manifest)


class _NoServices:
    pass


def test_yard_level_completes_by_collecting_minutes() -> None:
    campaign = load_campaign(CAMPAIGN)
    spec = campaign.levels[0].spec
    level = Level(_NoServices(), spec)  # type: ignore[arg-type]
    assert not level.complete
    assert level.clock_text == "23:48"
    assert level.task_rows()[1][1] is False

    level.collected = 3
    level._refresh_tasks(spec.spawn)
    assert level.complete
    rows = level.task_rows()
    assert rows[0][1] is True
    # Необязательные задачи не блокируют переход на следующий уровень.
    assert rows[1][1] is False
    assert level.clock_text == "23:51"


def test_talk_and_reach_tasks_and_story_clock() -> None:
    campaign = load_campaign(CAMPAIGN)
    spec = replace(
        campaign.levels[0].spec,
        tasks=(
            TaskSpec(id="npc", kind="talk", label="Поговорить", npc="post"),
            TaskSpec(
                id="spot",
                kind="reach",
                label="Дойти",
                pos=Vec3(2.0, 0.0, 1.0),
                radius=1.5,
            ),
        ),
    )
    level = Level(_NoServices(), spec, story_minutes=9)  # type: ignore[arg-type]
    assert level.clock_text == "23:57"
    assert not level.complete

    level.mark_talked("post")
    level._refresh_tasks(Vec3(0.0, 0.0, 1.0))
    assert not level.complete

    level._refresh_tasks(Vec3(3.0, 0.0, 1.0))
    assert level.complete
    level.collected = 3
    assert level.clock_text == "00:00"


def test_campaign_talk_tasks_use_real_npcs() -> None:
    campaign = load_campaign(CAMPAIGN)
    for entry in campaign.levels:
        for task in entry.spec.tasks:
            if task.kind == "talk":
                assert task.npc in NPC_KEYS
