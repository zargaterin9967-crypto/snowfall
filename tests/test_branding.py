"""Брендинг меню читается из JSON и безопасно падает на дефолты."""

from __future__ import annotations

import json
from pathlib import Path

from snowfall.core.ui.branding import Branding, load_branding


def test_missing_file_uses_defaults(tmp_path: Path) -> None:
    branding = load_branding(tmp_path / "missing.json")
    assert branding == Branding()


def test_branding_fields_are_loaded(tmp_path: Path) -> None:
    path = tmp_path / "branding.json"
    path.write_text(
        json.dumps(
            {
                "title": "ЗИМА",
                "subtitle": "Тестовая история",
                "developer": "Test Studio",
                "version": "0.1",
                "website": "example.test",
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    branding = load_branding(path)
    assert branding.title == "ЗИМА"
    assert branding.subtitle == "Тестовая история"
    assert branding.developer == "Test Studio"
    assert branding.version == "0.1"
    assert branding.website == "example.test"


def test_invalid_json_uses_defaults(tmp_path: Path) -> None:
    path = tmp_path / "branding.json"
    path.write_text("{not json", encoding="utf-8")
    assert load_branding(path) == Branding()
