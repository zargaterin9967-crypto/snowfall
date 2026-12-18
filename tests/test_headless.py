"""Смоук-тест: игра реально запускается, крутит физику и не падает.

Окно не создаётся (offscreen), поэтому тест годится для CI.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_headless_game_runs() -> None:
    env = {
        **os.environ,
        "SNOWFALL_HEADLESS": "1",
        "SNOWFALL_FRAMES": "180",
        "SNOWFALL_AUTOSTART": "play",
    }
    result = subprocess.run(
        [sys.executable, str(ROOT / "main.py")],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
    )
    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert "Traceback" not in output, output


def test_headless_menu_and_intro_run() -> None:
    for autostart, frames in (("menu", "90"), ("intro", "60")):
        env = {
            **os.environ,
            "SNOWFALL_HEADLESS": "1",
            "SNOWFALL_FRAMES": frames,
            "SNOWFALL_AUTOSTART": autostart,
        }
        result = subprocess.run(
            [sys.executable, str(ROOT / "main.py")],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            timeout=300,
        )
        output = result.stdout + result.stderr
        assert result.returncode == 0, output
        assert "Traceback" not in output, output
