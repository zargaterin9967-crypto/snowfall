"""Контейнер зависимостей (Facade + Service Locator).

Единственное место, где геймплей получает доступ к движку. Экспорт глобалов
Panda3D наружу (base/render/loader) запрещён правилом слоёв.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from snowfall.core.debug.overlay import DebugOverlay
from snowfall.core.events.bus import EventBus
from snowfall.core.input.action_map import ActionMap
from snowfall.core.physics.world import PhysicsWorld
from snowfall.core.settings.config import AppConfig
from snowfall.core.tuning.store import TuningStore

__all__ = ["Services"]


@dataclass(slots=True)
class Services:
    base: Any
    render: Any
    loader: Any
    config: AppConfig
    events: EventBus
    actions: ActionMap
    physics: PhysicsWorld
    tuning: TuningStore
    font: Any | None = None
    font_bold: Any | None = None
    overlay: DebugOverlay | None = None
    machine: Any = None
    # Сюжетная вставка при первом входе в игру; сбрасывается только выходом.
    story_intro_seen: bool = False
    # Прогресс сюжетной кампании: минуты прошлых уровней и итог истории.
    campaign_minutes: int = 0
    campaign_total: int = 12
    campaign_complete: bool = False

    def attach(self, node: Any, name: str | None = None) -> Any:
        if name:
            node.set_name(name)
        node.reparent_to(self.render)
        return node

    @property
    def fps(self) -> float:
        return float(self.base.clock.get_average_frame_rate())
