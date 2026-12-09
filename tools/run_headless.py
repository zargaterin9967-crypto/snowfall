"""Запуск игры без окна: удобно для CI и быстрой проверки после правок.

Пример: .venv\\Scripts\\python.exe tools\\run_headless.py
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    env = {
        **os.environ,
        "SNOWFALL_HEADLESS": "1",
        "SNOWFALL_FRAMES": os.environ.get("SNOWFALL_FRAMES", "240"),
        "SNOWFALL_AUTOSTART": os.environ.get("SNOWFALL_AUTOSTART", "play"),
    }
    return subprocess.call([sys.executable, str(ROOT / "main.py")], cwd=ROOT, env=env)


if __name__ == "__main__":
    raise SystemExit(main())
