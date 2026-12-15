"""Camps d'un jeu de stratégie : à qui appartient une unité ou un bâtiment.

Une entité a un **camp** avec un composant ``Unit`` (« Unité ») ou
``Building`` (« Bâtiment ») : un numéro de 1 à :data:`MAX_CAMP`. Le camp 1
est celui du joueur (il sélectionne ses unités et leur donne des ordres) ;
les autres sont des adversaires, menés par l'IA (voir
:mod:`orvyx.runtime.managers.strategy`). 0 : sans camp.

Les coups, les tirs et les dégâts au contact dont la cible est « les autres
camps » (``foes``) blessent les entités d'un autre camp que le leur (voir
:func:`orvyx.runtime.managers.health.hurts`).

Pur Python : ni pyglet ni Qt.
"""

from __future__ import annotations

from orvyx.core.scene import EntityData

#: Camp du joueur.
PLAYER_CAMP = 1
#: Plus grand numéro de camp.
MAX_CAMP = 8
#: Composants qui donnent un camp.
CAMP_COMPONENTS = ("Unit", "Building")
#: Couleur de chaque camp (sélection, minicarte), du camp 1 au camp 8.
CAMP_COLORS: tuple[tuple[int, int, int], ...] = (
    (70, 140, 255), (230, 60, 60), (80, 200, 90), (240, 200, 50),
    (170, 90, 220), (240, 140, 40), (60, 210, 210), (230, 230, 230))


def camp_of(entity: EntityData | None) -> int:
    """Camp de ``entity`` (0 : aucun)."""
    if entity is None:
        return 0
    for name in CAMP_COMPONENTS:
        component = entity.get_component(name)
        if component is not None:
            try:
                camp = int(component.props.get("camp", PLAYER_CAMP))
            except (TypeError, ValueError):
                return PLAYER_CAMP
            return max(0, min(MAX_CAMP, camp))
    return 0


def foes(camp: int, entity: EntityData) -> bool:
    """``entity`` est-elle d'un autre camp que ``camp`` ? (Sans camp : non.)"""
    other = camp_of(entity)
    return other != 0 and other != camp


def color(camp: int) -> tuple[int, int, int]:
    """Couleur du camp ``camp`` (blanc sans camp)."""
    if 1 <= camp <= len(CAMP_COLORS):
        return CAMP_COLORS[camp - 1]
    return 255, 255, 255
