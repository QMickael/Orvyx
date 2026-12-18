"""technology.py — effets d'une technologie (composant ``Technology``).

Un effet s'écrit « ``Composant.réglage+valeur`` » (``Attack.amount+2``,
``Unit.speed-4``) : une fois la technologie finie, le moteur ajoute la valeur
à ce réglage de chaque entité du camp qui a ce composant
(:class:`orvyx.runtime.managers.economy.EconomyManager`).
"""
from __future__ import annotations

import re

from orvyx.core.scene import EntityData

#: Réglages d'une technologie qui portent un effet.
EFFECT_KEYS = ("effect_1", "effect_2", "effect_3")

_EFFECT = re.compile(r"(\w+)\.(\w+)([+-][0-9]*\.?[0-9]+)")


def parse_effect(text: str) -> tuple[str, str, float] | None:
    """``(composant, réglage, ajout)`` de l'effet ``text`` (``None`` : mal écrit)."""
    m = _EFFECT.fullmatch(str(text or "").replace(" ", ""))
    return (m.group(1), m.group(2), float(m.group(3))) if m else None


def effects_of(template: EntityData | None) -> list[tuple[str, str, float]]:
    """Effets de la technologie ``template`` (ceux mal écrits sont ignorés)."""
    component = template.get_component("Technology") if template is not None else None
    if component is None:
        return []
    found = (parse_effect(component.props.get(key, "")) for key in EFFECT_KEYS)
    return [effect for effect in found if effect is not None]
