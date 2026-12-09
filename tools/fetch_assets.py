"""Скачивание CC0-ассетов для проекта «Снегопад».

Скрипт идемпотентный: повторный запуск перекачивает только отсутствующие архивы.
Все паки — CC0 (public domain), см. LICENSES.md.

Запуск:
    .venv\\Scripts\\python.exe tools\\fetch_assets.py
    .venv\\Scripts\\python.exe tools\\fetch_assets.py --force
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOWNLOADS = ROOT / "assets" / "_downloads"
THIRD_PARTY = ROOT / "assets" / "third_party"

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) snowfall-asset-fetcher/0.1"

# (slug на kenney.nl, имя папки в assets/third_party, что берём)
KENNEY: list[tuple[str, str, str]] = [
    ("holiday-kit", "kenney_holiday_kit", "3D: ёлки, подарки, снеговики, дома, сани"),
    ("platformer-kit", "kenney_platformer_kit", "3D: блоки, платформы, персонаж, враги"),
    ("blocky-characters", "kenney_blocky_characters", "3D: анимированный персонаж"),
    ("ui-pack", "kenney_ui_pack", "2D: HUD, кнопки, панели"),
    ("particle-pack", "kenney_particle_pack", "2D: снег, искры, дым"),
    ("input-prompts", "kenney_input_prompts", "2D: иконки клавиш и геймпада"),
    ("music-jingles", "kenney_music_jingles", "audio: джинглы на коллект/финиш"),
    ("impact-sounds", "kenney_impact_sounds", "audio: хруст снега, удары"),
    ("ui-audio", "kenney_ui_audio", "audio: клики интерфейса"),
]


def _get(url: str, *, referer: str | None = None, timeout: int = 60) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    if referer:
        req.add_header("Referer", referer)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _download(url: str, dest: Path, *, referer: str | None = None) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    if referer:
        req.add_header("Referer", referer)
    with urllib.request.urlopen(req, timeout=120) as resp, tmp.open("wb") as fh:
        total = int(resp.headers.get("Content-Length") or 0)
        done = 0
        while chunk := resp.read(256 * 1024):
            fh.write(chunk)
            done += len(chunk)
            if total:
                pct = done * 100 // total
                print(f"\r      {done / 1e6:7.1f} / {total / 1e6:.1f} MB ({pct:3d}%)", end="")
    print()
    tmp.replace(dest)


def _unzip(archive: Path, target: Path) -> int:
    target.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as zf:
        members = [m for m in zf.infolist() if not m.is_dir()]
        zf.extractall(target)
    return len(members)


def fetch_kenney(slug: str, out_name: str, note: str, *, force: bool = False) -> None:
    page_url = f"https://kenney.nl/assets/{slug}"
    archive = DOWNLOADS / f"{slug}.zip"
    target = THIRD_PARTY / out_name

    print(f"[kenney] {slug} — {note}")

    if archive.exists() and not force:
        print("      архив уже есть, пропускаю загрузку")
    else:
        html = _get(page_url).decode("utf-8", "replace")
        match = re.search(r"data-download-id=['\"]([^'\"]+)['\"]", html)
        if not match:
            print("      ! не нашёл data-download-id, пропускаю")
            return
        token = match.group(1)
        try:
            payload = json.loads(_get(f"https://kenney.nl/download-link/{token}", referer=page_url))
        except (urllib.error.URLError, json.JSONDecodeError) as exc:
            print(f"      ! download-link не ответил: {exc}")
            return
        url = payload.get("url")
        if not url:
            print(f"      ! пустой url в ответе: {payload}")
            return
        _download(url, archive, referer=page_url)

    if target.exists() and any(target.iterdir()) and not force:
        print("      уже распаковано")
        return

    count = _unzip(archive, target)
    print(f"      распаковано файлов: {count} -> {target.relative_to(ROOT)}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="перекачать и распаковать заново")
    args = parser.parse_args(argv)

    started = time.time()
    failed: list[str] = []
    for slug, out_name, note in KENNEY:
        try:
            fetch_kenney(slug, out_name, note, force=args.force)
        except (urllib.error.URLError, OSError, zipfile.BadZipFile) as exc:
            print(f"      ! ошибка: {exc}")
            failed.append(slug)

    print(f"\nГотово за {time.time() - started:.1f} с -> {THIRD_PARTY.relative_to(ROOT)}")
    if failed:
        print("Не скачалось: " + ", ".join(failed))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
