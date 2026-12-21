"""Скриншот сцены без открытия окна — для проверки вида после правок.

Запуск:
    .venv\\Scripts\\python.exe tools\\screenshot.py [имя]
"""

from __future__ import annotations

import math
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

os.environ.setdefault("SNOWFALL_HEADLESS", "1")
os.environ.setdefault("SNOWFALL_FRAMES", "0")

if "--intro" in sys.argv:
    os.environ["SNOWFALL_AUTOSTART"] = "intro"
elif "--menu" in sys.argv or "--controls" in sys.argv or "--about" in sys.argv:
    os.environ["SNOWFALL_AUTOSTART"] = "menu"
else:
    os.environ.setdefault("SNOWFALL_AUTOSTART", "play")

from panda3d.core import Filename  # noqa: E402

from snowfall.core.app.bootstrap import SnowfallApp  # noqa: E402
from snowfall.core.settings.config import load_config  # noqa: E402
from snowfall.game import build_registry  # noqa: E402


def main() -> int:
    name = sys.argv[1] if len(sys.argv) > 1 else "m0"
    wide = "--wide" in sys.argv
    app = SnowfallApp(load_config(), build_registry())
    intro_frames = 245 if "--intro-title" in sys.argv else 45
    for _ in range(intro_frames if "--intro" in sys.argv else 45):
        app.taskMgr.step()

    current = app.services.machine.current
    play = current if current.name == "play" else None
    if play is not None and "--level" in sys.argv:
        from snowfall.modes.platformer.campaign import load_campaign
        from snowfall.modes.platformer.states import PlayState

        level_index = int(sys.argv[sys.argv.index("--level") + 1])
        campaign = load_campaign(
            app.services.config.content_dir / "levels" / "campaign.json"
        )
        app.services.campaign_minutes = sum(
            entry.spec.total_minutes for entry in campaign.levels[:level_index]
        )
        play = PlayState(app.services, campaign_index=level_index)
        app.services.machine.replace(play)
        for _ in range(18):
            app.taskMgr.step()
    if "--menu" in sys.argv or "--controls" in sys.argv or "--about" in sys.argv:
        menu = current
        if "--controls" in sys.argv:
            menu._show_controls()
        elif "--about" in sys.argv:
            menu._show_about()
        if "--shot" in sys.argv:
            index = int(sys.argv[sys.argv.index("--shot") + 1])
            menu._backdrop.show_shot(index, immediate=True)
        for _ in range(6):
            app.taskMgr.step()
    elif ("--opening" in sys.argv or "--ending" in sys.argv) and play is not None:
        from snowfall.modes.platformer.cutscene import StoryCutsceneState

        kind = "ending" if "--ending" in sys.argv else "opening"
        play.camera.snap(play.player.position)
        play.services.machine.push(
            StoryCutsceneState(play.services, play=play, kind=kind)
        )
        cutscene = play.services.machine.current
        index = (
            int(sys.argv[sys.argv.index("--shot") + 1])
            if "--shot" in sys.argv
            else 0
        )
        cutscene.show_shot(index, immediate=True)
        for _ in range(3):
            app.taskMgr.step()
    elif "--dialogue" in sys.argv and play is not None:
        from snowfall.core.math.vec3 import Vec3

        npcs = play.level.village.npcs
        if npcs:
            index = (
                int(sys.argv[sys.argv.index("--npc") + 1])
                if "--npc" in sys.argv
                else 0
            )
            npc = npcs[index % len(npcs)]
            # Тик стоит перед жителем: камеру диалога PlayState сам ставит
            # сбоку от пары и разворачивает обоих лицами в три четверти,
            # так что подгонять yaw/дистанцию игровой камеры не нужно.
            play.player.respawn(Vec3(npc.pos.x - 0.35, npc.pos.y - 1.9, npc.pos.z))
            play.camera.snap(play.player.position)
            play._start_dialogue(npc)
            for _ in range(14):
                app.taskMgr.step()
            if "--line" in sys.argv:
                line = int(sys.argv[sys.argv.index("--line") + 1])
                for _ in range(max(0, line)):
                    play._advance_dialogue()
                    app.taskMgr.step()
    elif wide and play is not None:
        play.camera.distance = 24.0
        play.camera.pitch = 38.0
        play.camera.snap(play.player.position)
        app.taskMgr.step()
    elif "--crouch" in sys.argv and play is not None:
        # Проверка shift + WASD через настоящий ActionMap.
        play.services.actions.press("shift")
        play.services.actions.press("w")
        for _ in range(45):
            app.taskMgr.step()
        rig = getattr(play.player, "rig", None)
        if rig is not None:
            rig.pose(phase=math.pi * 0.5, speed_frac=0.45, grounded=True, crouch=1.0)
        play.camera.yaw = 90.0
        play.camera.distance = 5.0
        play.camera.pitch = 10.0
        play.camera.snap(play.player.position)
        app.graphicsEngine.render_frame()
    elif "--walk" in sys.argv and play is not None:
        # Зафиксировать середину шага для кадра (иначе персонаж стоит в idle).
        rig = getattr(play.player, "rig", None)
        if rig is not None:
            rig.pose(phase=math.pi * 0.5, speed_frac=1.0, grounded=True)
            app.graphicsEngine.render_frame()
    elif "--jump" in sys.argv and play is not None:
        rig = getattr(play.player, "rig", None)
        if rig is not None:
            rig.pose(phase=0.0, speed_frac=1.0, grounded=False, vertical_speed=6.0)
            app.graphicsEngine.render_frame()
    elif "--pause" in sys.argv and play is not None:
        from snowfall.modes.platformer.states import PauseState

        play.services.machine.push(PauseState(play.services))
        for _ in range(4):
            app.taskMgr.step()
    elif "--ride" in sys.argv and play is not None:
        # Мини-игра на санях: старт у саней и несколько кадров заезда.
        from snowfall.core.math.vec3 import Vec3

        sled = next(
            (it for it in play.level._interactables if it.target == "sled"), None
        )
        if sled is not None:
            play.player.respawn(Vec3(sled.pos.x, sled.pos.y + 1.0, 1.05))
            play._start_sled(sled)
            frames_arg = sys.argv.index("--ride") + 1
            frames = (
                int(sys.argv[frames_arg])
                if frames_arg < len(sys.argv) and sys.argv[frames_arg].isdigit()
                else 62
            )
            for _ in range(frames):
                app.taskMgr.step()
    elif ("--near" in sys.argv or "--use" in sys.argv) and play is not None:
        # Поставить Тика у интерактивного объекта (и при --use нажать E).
        from snowfall.core.math.vec3 import Vec3

        target = (
            sys.argv[sys.argv.index("--near") + 1]
            if "--near" in sys.argv
            else "present"
        )
        item = next(
            (it for it in play.level._interactables if it.target == target), None
        )
        if item is not None:
            play.player.respawn(Vec3(item.pos.x, item.pos.y + 1.1, 1.05))
            play.camera.snap(play.player.position)
            for _ in range(4):
                app.taskMgr.step()
            if "--use" in sys.argv:
                play._interact(item)
                for _ in range(12):
                    app.taskMgr.step()
    elif "--win" in sys.argv and play is not None:
        # Экран победы для документации: добираем счётчик, задачи и показываем плашку.
        for task in play.level.spec.tasks:
            if task.kind == "talk":
                play.level.mark_talked(task.npc)
            elif task.kind == "reach":
                play.level._reached.add(task.id)
            elif task.kind == "interact":
                play.level._interacted.add(task.target)
            elif task.kind == "ride":
                play.level._ridden = True
        play.level.collected = play.level.total
        play.level._refresh_tasks(play.level.spawn)
        play.elapsed = 83.0
        play._win()
        for _ in range(12):
            app.taskMgr.step()

    target = ROOT / "docs" / "shots" / f"{name}.png"
    target.parent.mkdir(parents=True, exist_ok=True)
    app.win.save_screenshot(Filename.from_os_specific(str(target)))
    print(target)
    app.destroy()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
