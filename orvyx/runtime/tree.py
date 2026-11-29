"""Hiérarchie des entités : une entité et ses sous-entités se déplacent ensemble."""

from __future__ import annotations

from collections.abc import Callable

from orvyx.core.scene import EntityData


def with_descendants(entity: EntityData) -> list[EntityData]:
    """``entity`` suivie de toutes ses sous-entités, en profondeur."""
    result = [entity]
    for child in entity.children:
        result.extend(with_descendants(child))
    return result


def translate(entity: EntityData, dx: float, dy: float,
              skip: Callable[[EntityData], bool] | None = None) -> None:
    """Déplace ``entity`` et ses sous-entités de ``(dx, dy)``.

    Args:
        skip: sous-entités à ne pas déplacer (ni leurs propres sous-entités),
            par exemple celles qui ont leur propre corps physique.
    """
    entity.x += dx
    entity.y += dy
    for child in entity.children:
        if skip is None or not skip(child):
            translate(child, dx, dy, skip)
