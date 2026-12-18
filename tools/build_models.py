"""Сборка моделей: GLB из Kenney → BAM в content/models.

Конвертация кэшируется: файл пересобирается только если GLB новее BAM.
Текстуры копируются рядом с BAM, поэтому игра не зависит от assets/third_party.
Выбранные модели Holiday Kit идут в props/, дверь Platformer Kit — в
отдельную папку platformer/ со своей Textures/colormap.png.

Запуск:
    .venv\\Scripts\\python.exe tools\\build_models.py
    .venv\\Scripts\\python.exe tools\\build_models.py --report   # габариты моделей
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
THIRD_PARTY = ROOT / "assets" / "third_party"

CHARACTERS_PACK = THIRD_PARTY / "kenney_blocky_characters" / "Models" / "GLB format"
HOLIDAY_PACK = THIRD_PARTY / "kenney_holiday_kit" / "Models" / "GLB format"
PLATFORMER_PACK = THIRD_PARTY / "kenney_platformer_kit" / "Models" / "GLB format"

TARGET_CHARACTERS = ROOT / "content" / "models" / "characters"
TARGET_PROPS = ROOT / "content" / "models" / "props"
TARGET_PLATFORMER = ROOT / "content" / "models" / "platformer"

CHARACTERS = [f"character-{letter}" for letter in "abcdefghijklmnopqr"]

PROPS = [
    "tree",
    "tree-decorated-snow",
    "tree-snow-a",
    "tree-snow-b",
    "tree-snow-c",
    "snow-pile",
    "snow-flat-large",
    "snow-bunker",
    "present-a-cube",
    "present-a-rectangle",
    "present-a-round",
    "present-b-cube",
    "candy-cane-red",
    "lantern",
    "cabin-wall",
    "cabin-wall-roof-center",
    "cabin-wall-wreath",
    "cabin-corner",
    "cabin-roof-snow",
    "cabin-roof-snow-corner",
    "cabin-window-a",
    "cabin-window-large",
    "cabin-roof-chimney",
    "lights-colored",
    "lights-red",
    "floor-wood-snow",
    "sled",
    "reindeer",
    "rocks-large",
    "rocks-small",
    "cabin-fence",
    "snowman-hat",
]

# Двери из Platformer Kit (CC0): живут в отдельной папке, потому что у пака
# своя текстура Textures/colormap.png и её нельзя смешивать с Holiday Kit.
PLATFORMER_PROPS = [
    "door-rotate",
]


def convert(source: Path, target: Path) -> bool:
    if target.exists() and target.stat().st_mtime >= source.stat().st_mtime:
        return False
    if not source.exists():
        raise SystemExit(f"нет исходной модели: {source}")
    target.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            sys.executable,
            "-m",
            "gltf.cli",
            str(source),
            str(target),
            "--textures",
            "copy",
            "--legacy-materials",
        ],
        check=True,
    )
    return True


def build() -> tuple[int, int]:
    sources = [
        (CHARACTERS_PACK, CHARACTERS, TARGET_CHARACTERS),
        (HOLIDAY_PACK, PROPS, TARGET_PROPS),
        (PLATFORMER_PACK, PLATFORMER_PROPS, TARGET_PLATFORMER),
    ]
    converted = 0
    total = 0
    for pack, names, target_dir in sources:
        for name in names:
            total += 1
            if convert(pack / f"{name}.glb", target_dir / f"{name}.bam"):
                converted += 1
    return converted, total


def report() -> None:
    from panda3d.core import Filename, load_prc_file_data

    load_prc_file_data("", "window-type offscreen\nwin-size 64 64\nwindow-title report\n")

    from direct.showbase.ShowBase import ShowBase

    app = ShowBase()
    try:
        entries = (
            sorted(TARGET_CHARACTERS.glob("*.bam"))
            + sorted(TARGET_PROPS.glob("*.bam"))
            + sorted(TARGET_PLATFORMER.glob("*.bam"))
        )
        for path in entries:
            node = app.loader.load_model(Filename.from_os_specific(str(path)))
            low, high = node.get_tight_bounds()
            size = high - low
            print(
                f"{path.parent.name:>10}/{path.stem:<22} "
                f"size = {size.x:5.2f} x {size.y:5.2f} x {size.z:5.2f}  "
                f"min_z = {low.z:5.2f}"
            )
            node.remove_node()
    finally:
        app.destroy()


def main() -> int:
    if "--report" in sys.argv:
        report()
        return 0
    converted, total = build()
    print(f"моделей всего: {total}, пересобрано: {converted}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
