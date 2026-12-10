"""Objets tuiles : l'image d'une tuile posée librement dans un calque d'objets
(pur Python, sans Qt).

Comme dans Tiled, un objet tuile a un ``gid`` (avec ses bits de
retournement) ; ``width`` × ``height`` est la taille de son image, posée
**au-dessus** de son point ``(x, y)`` :

- en orthogonal, ``(x, y)`` est le coin bas-gauche de l'image ;
- en isométrique, ``(x, y)`` (espace de la carte) est, une fois projeté, le
  milieu du bas de l'image. C'est le coin avant de son **emprise au sol**.

L'**emprise au sol** est le rectangle de la carte que l'objet occupe : celui
de la physique, et celui qui le trie avec les personnages en isométrique (un
personnage derrière une maison de 2 × 2 cases passe derrière elle, devant elle
il passe devant). En isométrique, elle fait par défaut ``n`` × ``n`` cases,
``n`` étant la largeur de l'image en tuiles ; la propriété d'objet
``emprise`` (ou ``footprint``) la donne à la main : ``"2x3"`` (cases le long
de x, puis de y) ou ``"2"``. En orthogonal, c'est le rectangle de l'image.

Un objet tuile dont la tuile est **solide** (voir :mod:`orvyx.core.solid_tiles`)
est un mur : son emprise entière (``solide`` vrai), ou un rectangle centré
réduit de cette fraction (0,4 : un tronc).
"""

from __future__ import annotations

import re

from orvyx.core.isometric import is_isometric
from orvyx.core.tilemap import ObjectLayer, TilemapObject, property_items

#: Noms reconnus de la propriété d'emprise.
FOOTPRINT_KEYS = ("emprise", "footprint")

Rect = tuple[float, float, float, float]


def tile_objects(document) -> list[tuple[ObjectLayer, TilemapObject]]:
    """Objets tuiles visibles des calques d'objets visibles, dans l'ordre."""
    return [(layer, obj) for layer in document.layers
            if isinstance(layer, ObjectLayer) and layer.visible
            for obj in layer.objects if obj.gid and obj.visible]


def tile_of(document, obj: TilemapObject):
    """``(jeu de tuiles, numéro local)`` de l'image de ``obj``, ``None`` si
    son GID n'appartient à aucun jeu de tuiles."""
    tileset = document.tileset_for_gid(obj.gid) if obj.gid else None
    if tileset is None:
        return None
    return tileset, tileset.gid_to_local(obj.gid)


def footprint_cells(document, obj: TilemapObject) -> tuple[int, int]:
    """Emprise d'un objet tuile isométrique, en cases ``(le long de x, de y)``."""
    for name, value in property_items(obj.properties):
        if str(name).strip().lower() in FOOTPRINT_KEYS:
            numbers = [int(n) for n in re.findall(r"\d+", str(value))]
            if numbers:
                a = max(1, numbers[0])
                return a, max(1, numbers[1]) if len(numbers) > 1 else a
    tw = float(document.tile_width) or 1.0
    n = max(1, round(float(obj.width) / tw))
    return n, n


def footprint(document, obj: TilemapObject) -> Rect:
    """Emprise au sol de ``obj`` dans l'espace de la carte ``(x, y, l, h)``."""
    x, y = float(obj.x), float(obj.y)
    if is_isometric(document.orientation):
        a, b = footprint_cells(document, obj)
        side = float(document.tile_height)
        return x - a * side, y - b * side, a * side, b * side
    w, h = float(obj.width), float(obj.height)
    return x, y - h, w, h


def solid_rect(document, obj: TilemapObject) -> Rect | None:
    """Mur de ``obj`` (espace de la carte), ``None`` si sa tuile n'est pas solide."""
    from orvyx.core.solid_tiles import solidity

    tile = tile_of(document, obj)
    fraction = solidity(*tile) if tile is not None else 0.0
    if fraction <= 0:
        return None
    x, y, w, h = footprint(document, obj)
    if fraction >= 1:
        return x, y, w, h
    return (x + w * (1 - fraction) / 2, y + h * (1 - fraction) / 2,
            w * fraction, h * fraction)


def nearest_point(rect: Rect, px: float, py: float) -> tuple[float, float]:
    """Point de ``rect`` le plus proche de ``(px, py)`` : la profondeur de ce
    point dit si l'objet passe devant ou derrière un personnage en ``(px, py)``."""
    x, y, w, h = rect
    return min(max(px, x), x + w), min(max(py, y), y + h)
