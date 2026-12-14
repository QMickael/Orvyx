"""shooter.py — géométrie d'un composant ``Shooter`` (« Tir »), commune au
moteur et à ScenEd.

Le moteur (:class:`orvyx.runtime.managers.projectiles.ProjectileManager`)
lance ses projectiles avec :func:`volley` ; ScenEd dessine les mêmes
directions avec :func:`preview`, sans lancer le jeu.

Les angles sont en degrés : 0 à droite, 90 en haut, 180 à gauche (le monde
a son y vers le bas : un angle de 90 monte à l'écran).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from orvyx.core.scene import ComponentData, EntityData

# Nombre de tirs montrés par l'aperçu quand la direction tourne (``spin``).
PREVIEW_SHOTS = 4


def setting(props: dict, key: str) -> Any:
    """Réglage ``key`` d'un ``Shooter`` (sa valeur par défaut s'il manque).

    Args:
        props: propriétés du composant.
        key: nom du réglage.
    """
    if key in props:
        return props[key]
    return next((f["default"] for f in ComponentData.REGISTRY.get("Shooter", [])
                 if f["key"] == key), None)


def volley(base: float, count: int, spread: float) -> list[float]:
    """Angles des ``count`` projectiles d'un tir, écartés de ``spread``
    degrés et centrés sur ``base``."""
    count = max(1, int(count))
    return [base + (i - (count - 1) / 2) * spread for i in range(count)]


def velocity(angle: float, speed: float) -> tuple[float, float]:
    """Vitesse ``(vx, vy)`` dans le monde (y vers le bas) d'un projectile
    lancé à ``angle`` degrés."""
    a = math.radians(angle)
    return speed * math.cos(a), -speed * math.sin(a)


@dataclass
class ShotPreview:
    """Ce que tire une entité, pour l'aperçu de l'éditeur.

    Attributes:
        muzzle: point de départ des projectiles, dans le monde.
        shots: angles des projectiles de chaque tir (le premier, puis les
            suivants quand la direction tourne).
        range: distance parcourue par un projectile avant de disparaître
            (``speed × life``), en pixels.
        aim: les tirs visent la cible la plus proche : les angles montrés
            sont ceux sans cible.
        target: qui les projectiles blessent (``player``, ``enemies``, ``all``).
        fire: quand l'entité tire (``auto``, ``key``, ``actions``).
        spin: rotation à chaque tir (degrés).
        reach: portée de la visée, autour du canon (pixels ; 0 : sans limite).
    """

    muzzle: tuple[float, float]
    shots: list[list[float]] = field(default_factory=list)
    range: float = 0.0
    aim: bool = False
    target: str = "player"
    fire: str = "auto"
    spin: float = 0.0
    reach: float = 0.0


def preview(entity: EntityData, shots: int = PREVIEW_SHOTS) -> ShotPreview | None:
    """Aperçu des tirs de ``entity`` (``None`` sans ``Shooter``).

    Args:
        entity: l'entité.
        shots: nombre de tirs montrés quand la direction tourne (un seul sinon).
    """
    component = entity.get_component("Shooter")
    if component is None:
        return None
    props = component.props
    spin = float(setting(props, "spin") or 0.0)
    base = float(setting(props, "direction"))
    count, spread = int(setting(props, "count")), float(setting(props, "spread"))
    n = max(1, shots) if spin % 360 else 1
    return ShotPreview(
        muzzle=(entity.x + float(setting(props, "offset_x")),
                entity.y + float(setting(props, "offset_y"))),
        shots=[volley(base + k * spin, count, spread) for k in range(n)],
        range=max(0.0, float(setting(props, "speed"))) * max(0.0, float(setting(props, "life"))),
        aim=bool(setting(props, "aim")),
        target=str(setting(props, "target")),
        fire=str(setting(props, "fire")),
        spin=spin,
        reach=max(0.0, float(setting(props, "range") or 0.0)),
    )
