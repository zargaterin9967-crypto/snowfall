"""Загрузка внешних моделей (BAM) с нормализацией размера.

Модели Kenney приходят в сантиметровых масштабах и с разным «нулём»,
поэтому все они проходят через один загрузчик: приводим к нужной высоте,
центрируем по X/Y и ставим ступни на z=0.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from panda3d.core import Filename, NodePath

__all__ = ["ModelError", "load_model"]


class ModelError(RuntimeError):
    pass


# Нормализованный шаблон файла: Panda3D при каждом вызове load_model
# строит граф заново (~1 мс), а копия шаблона даёт тот же узел за ~0.1 мс.
# Переходы загружают сотни моделей, поэтому копируем готовый шаблон.
_TEMPLATES: dict[tuple[str, float | None, float | None], NodePath] = {}


def load_model(
    loader: Any,
    path: Path | str,
    *,
    target_height: float | None = None,
    target_extent: float | None = None,
) -> NodePath:
    path = Path(path)
    if not path.exists():
        raise ModelError(f"нет файла модели: {path}")

    key = (str(path), target_height, target_extent)
    template = _TEMPLATES.get(key)
    if template is None:
        node = loader.load_model(Filename.from_os_specific(str(path)))
        if node is None or node.is_empty():
            raise ModelError(f"модель не загрузилась: {path}")

        if target_height and target_height > 0.0:
            low, high = node.get_tight_bounds()
            height = max(high.z - low.z, 1e-6)
            node.set_scale(target_height / height)
        elif target_extent and target_extent > 0.0:
            low, high = node.get_tight_bounds()
            size = high - low
            extent = max(size.x, size.y, size.z, 1e-6)
            node.set_scale(target_extent / extent)

        # Габариты уже с учётом масштаба: get_tight_bounds возвращает их
        # в системе координат родителя.
        low, high = node.get_tight_bounds()
        node.set_pos(
            -(low.x + high.x) * 0.5,
            -(low.y + high.y) * 0.5,
            -low.z,
        )
        template = node
        _TEMPLATES[key] = template

    root = NodePath(f"{path.stem}-root")
    template.copy_to(root)
    return root
