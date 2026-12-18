"""Название игры, разработчик и данные для титров.

Брендинг вынесен в JSON, чтобы меню и интро не зависели от строк в коде.
Для релиза достаточно поправить ``content/ui/branding.json``.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

__all__ = ["Branding", "load_branding"]

_LOG = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class Branding:
    title: str = "СНЕГОПАД"
    subtitle: str = "Тик и пропавшие минуты"
    tagline: str = "Маленький герой. Большая зима."
    developer: str = "Snowfall Studio"
    developer_note: str = "представляет"
    version: str = "1.0"
    copyright: str = "© 2026 Snowfall Studio"
    engine: str = "Panda3D"
    website: str = ""

    @classmethod
    def from_mapping(cls, data: dict[str, Any] | None) -> Branding:
        values = data or {}
        default = cls()
        return cls(
            title=str(values.get("title", default.title)),
            subtitle=str(values.get("subtitle", default.subtitle)),
            tagline=str(values.get("tagline", default.tagline)),
            developer=str(values.get("developer", default.developer)),
            developer_note=str(values.get("developer_note", default.developer_note)),
            version=str(values.get("version", default.version)),
            copyright=str(values.get("copyright", default.copyright)),
            engine=str(values.get("engine", default.engine)),
            website=str(values.get("website", default.website)),
        )


def load_branding(path: Path) -> Branding:
    """Прочитать брендинг; при ошибке вернуть безопасный дефолт."""
    if not path.exists():
        return Branding()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        _LOG.warning("branding.json не прочитан (%s), беру значения по умолчанию", exc)
        return Branding()
    if not isinstance(data, dict):
        _LOG.warning("branding.json: ожидался объект, беру значения по умолчанию")
        return Branding()
    return Branding.from_mapping(data)
