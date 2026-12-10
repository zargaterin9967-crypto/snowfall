"""Билборды со спином: иконки коллекта, снежинки, будущие монеты.

Модель центрируется по своим габаритам и оборачивается в два узла:

- ``root`` всегда развёрнут к камере (billboard);
- ``spin`` вращается вокруг оси, направленной в камеру, — иконка крутится
  в плоскости экрана, а не «съедается» билбордом.

Оба узла имеют начало в геометрическом центре модели, поэтому вращение и
пульсация не смещают иконку в сторону.
"""

from __future__ import annotations

from panda3d.core import NodePath

__all__ = ["wrap_billboard_spin"]


def wrap_billboard_spin(
    model: NodePath,
    cam: NodePath,
    name: str = "sprite",
) -> tuple[NodePath, NodePath]:
    """Центрировать модель и вернуть (billboard-root, spin-node)."""
    low, high = model.get_tight_bounds()
    center = (low + high) * 0.5
    root = NodePath(name)
    root.set_billboard_axis(cam, 0.0)
    spin = NodePath(f"{name}-spin")
    spin.reparent_to(root)
    model.set_pos(model.get_pos() - center)
    model.reparent_to(spin)
    return root, spin
