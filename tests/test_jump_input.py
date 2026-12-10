"""Регрессия: прыжок работает после перехода из меню в игру.

Баг был в том, что меню при выходе делало base.ignore("space") и сносило
привязку ActionMap. Тест гоняет реальный путь меню → игра → Space.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_jump_works_after_menu() -> None:
    env = {
        **os.environ,
        "PYTHONIOENCODING": "utf-8",
    }
    result = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "jump_check.py")],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
    )
    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert "OK: jump fired" in output, output
