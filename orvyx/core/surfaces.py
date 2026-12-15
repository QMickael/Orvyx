"""Surfaces du sol : ce que les tuiles font aux véhicules (pur Python, sans Qt).

Une tuile d'un jeu de tuiles porte une surface par ses propriétés de Tiled
(onglet « Propriétés » d'une tuile), comme la propriété ``solide`` (voir
:mod:`orvyx.core.solid_tiles`) :

- ``vitesse`` (ou ``speed``) : multiplie la vitesse maximale (0,5 : l'herbe
  ou la boue la divisent par deux) ;
- ``glisse`` (ou ``slip``) : de 0 à 1, retire de l'adhérence et de la prise
  de l'accélérateur (0,85 : la glace).

Peindre la tuile suffit. Sur une case qui a plusieurs calques, la tuile la
plus haute qui porte une surface l'emporte. Seuls les véhicules
(:mod:`orvyx.runtime.vehicle`) en tiennent compte.
"""

from __future__ import annotations

from dataclasses import dataclass

from orvyx.core.solid_tiles import _properties, _tile_entry, set_tile_property

#: Noms reconnus des propriétés (le premier est celui qu'écrit l'éditeur).
SPEED_KEYS = ("vitesse", "speed")
SLIP_KEYS = ("glisse", "slip")


@dataclass(frozen=True)
class Surface:
    """Ce que le sol fait à un véhicule.

    Attributes:
        speed: multiplicateur de vitesse maximale (1 : la route).
        slip: de 0 (adhère) à 1 (glisse complètement).
    """

    speed: float = 1.0
    slip: float = 0.0


#: Le sol ordinaire.
ROAD = Surface()
#: Surfaces toutes faites (modèles, démos).
GRASS = Surface(speed=0.55, slip=0.1)
MUD = Surface(speed=0.4, slip=0.2)
ICE = Surface(speed=1.0, slip=0.85)
SAND = Surface(speed=0.6, slip=0.3)


def _number(value, default: float) -> float:
    if isinstance(value, bool):
        return default
    try:
        return float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        return default


def surface(tileset, local: int) -> Surface | None:
    """Surface de la tuile ``local`` du jeu ``tileset`` (``None`` : elle n'en a pas)."""
    props = _properties(_tile_entry(tileset, local))
    speed = next((props[k] for k in SPEED_KEYS if k in props), None)
    slip = next((props[k] for k in SLIP_KEYS if k in props), None)
    if speed is None and slip is None:
        return None
    return Surface(speed=max(0.0, _number(speed, 1.0)),
                   slip=max(0.0, min(1.0, _number(slip, 0.0))))


def set_surface(tileset, local: int, value: Surface | None) -> None:
    """Donne la surface ``value`` à la tuile ``local`` (``None`` : la retire).
    Écrit les propriétés ``vitesse`` et ``glisse`` de Tiled, sans toucher le
    reste de la tuile."""
    speed = slip = None
    if value is not None:
        speed = {"name": SPEED_KEYS[0], "type": "float", "value": round(float(value.speed), 3)}
        if value.slip:
            slip = {"name": SLIP_KEYS[0], "type": "float", "value": round(float(value.slip), 3)}
    set_tile_property(tileset, local, SPEED_KEYS, speed)
    set_tile_property(tileset, local, SLIP_KEYS, slip)


def surface_cells(document) -> dict[tuple[int, int], Surface]:
    """Cases ``(i, j)`` de la carte qui ont une surface (calques de tuiles
    visibles ; la tuile du calque le plus haut l'emporte)."""
    from orvyx.core.tilemap import TileLayer
    cache: dict[tuple[int, int], Surface | None] = {}
    cells: dict[tuple[int, int], Surface] = {}
    for layer in document.layers:
        if not isinstance(layer, TileLayer) or not layer.visible:
            continue
        for j in range(layer.height):
            for i in range(layer.width):
                gid = layer.get(i, j)
                if not gid:
                    continue
                tileset = document.tileset_for_gid(gid)
                if tileset is None:
                    continue
                local = tileset.gid_to_local(gid)
                key = (id(tileset), local)
                if key not in cache:
                    cache[key] = surface(tileset, local)
                if cache[key] is not None:
                    cells[(i, j)] = cache[key]
    return cells
