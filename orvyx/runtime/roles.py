"""Rôle des entités de la scène pour le moteur : entité, joueur ou objet.

Règle (voir ``Orvyx engine.txt``) : une **entité** a un comportement
(joueur, PNJ, ennemi), tout le reste est un **objet** (coffres, décors…).
Le moteur la lit dans la scène :

- joueur : composant ``PlayerController`` ou tag ``joueur`` / ``player`` ;
- PNJ et ennemis : tag ``pnj`` / ``npc`` / ``ennemi`` / ``enemy`` ;
- unité d'un jeu de stratégie : composant ``Unit`` (voir :mod:`orvyx.runtime.camps`) ;
- objet : entité visible avec un ``Sprite``, sans aucun des rôles ci-dessus.

Les tags se règlent dans ScenEd (champ « Tags »), sans tenir compte de la casse.
"""

from __future__ import annotations

from orvyx.core.scene import EntityData

PLAYER_TAGS = frozenset({"joueur", "player"})
NPC_TAGS = frozenset({"pnj", "npc"})
ENEMY_TAGS = frozenset({"ennemi", "enemy"})
ACTOR_TAGS = PLAYER_TAGS | NPC_TAGS | ENEMY_TAGS


def _tags(entity: EntityData) -> set[str]:
    return {t.strip().lower() for t in entity.tags}


def is_player(entity: EntityData) -> bool:
    """L'entité est-elle pilotée par le joueur ?"""
    return entity.has_component("PlayerController") or bool(_tags(entity) & PLAYER_TAGS)


def is_actor(entity: EntityData) -> bool:
    """L'entité relève-t-elle de l'EntityManager (joueur, PNJ, ennemi,
    entité qui a un ``Brain``, unité) ?"""
    return (is_player(entity) or bool(_tags(entity) & ACTOR_TAGS)
            or entity.has_component("Brain") or entity.has_component("Unit"))


def is_object(entity: EntityData) -> bool:
    """L'entité relève-t-elle de l'ObjectManager (sprite sans rôle d'entité) ?"""
    return entity.has_component("Sprite") and not is_actor(entity)


def kind(entity: EntityData) -> str:
    """``"player"``, ``"unit"``, ``"npc"``, ``"enemy"`` ou ``"object"``."""
    if is_player(entity):
        return "player"
    if entity.has_component("Unit"):
        return "unit"
    tags = _tags(entity)
    if tags & ENEMY_TAGS:
        return "enemy"
    if tags & NPC_TAGS or entity.has_component("Brain"):
        return "npc"
    return "object"
