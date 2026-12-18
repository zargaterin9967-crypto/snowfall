"""Регрессия: сбор всех часиков-минут и победа на каждом уровне кампании."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_win_screen_after_all_flakes() -> None:
    env = {
        **os.environ,
        "PYTHONIOENCODING": "utf-8",
    }
    result = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "win_check.py")],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
    )
    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert "OK: level completed" in output, output
    assert "OK: campaign completed 12/12" in output, output
