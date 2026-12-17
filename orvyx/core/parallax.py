"""
parallax.py — Calcul des calques en parallaxe, commun au moteur et à ScenEd
(sans Qt ni pyglet), et images du modèle de projet Platformer.

**Placement d'un calque** : quand la vue montre le coin haut-gauche du niveau,
le coin haut-gauche de l'image est à la position de l'entité (plus son
décalage et son défilement continu) ; ensuite, il glisse de
``(1 - facteur) ×`` le déplacement de la vue. Facteur 0 : le calque reste fixe
à l'écran (un ciel) ; 1 : il suit le monde ; entre les deux : plus lent que le
monde (montagnes, collines) ; plus de 1 : plus rapide (premier plan).
"""
from __future__ import annotations

import math
import struct
import zlib
from pathlib import Path

#: Au-delà, une image répétée n'est plus copiée (image minuscule ou zoom extrême).
MAX_TILES = 400


def layer_props(props: dict) -> dict:
    """Réglages d'un composant ``Parallax`` lus sans erreur (valeurs par défaut
    pour ce qui manque ou est invalide)."""
    def num(key: str, default: float) -> float:
        try:
            value = float(props.get(key, default))
        except (TypeError, ValueError):
            return default
        return value if math.isfinite(value) else default

    return {
        "asset": str(props.get("asset", "") or ""),
        "factor_x": num("factor_x", 0.5), "factor_y": num("factor_y", 0.5),
        "repeat_x": bool(props.get("repeat_x", True)), "repeat_y": bool(props.get("repeat_y", False)),
        "offset_x": num("offset_x", 0.0), "offset_y": num("offset_y", 0.0),
        "speed_x": num("speed_x", 0.0), "speed_y": num("speed_y", 0.0),
        "depth": max(0, min(99, int(num("depth", 0)))),
        "front": bool(props.get("front", False)),
        "opacity": max(0.0, min(1.0, num("opacity", 1.0))),
    }


def layer_origin(anchor: tuple[float, float], factor: tuple[float, float],
                 view_center: tuple[float, float], view_size: tuple[float, float],
                 level_origin: tuple[float, float] = (0.0, 0.0)) -> tuple[float, float]:
    """Coin haut-gauche d'une copie de l'image, dans le monde.

    Args:
        anchor: position de l'entité, décalage et défilement continu compris.
        factor: facteurs de défilement ``(x, y)``.
        view_center: centre de la vue, dans le monde.
        view_size: taille de la vue, dans le monde.
        level_origin: coin haut-gauche du niveau (limites de la caméra).
    """
    moved_x = view_center[0] - (level_origin[0] + view_size[0] / 2)
    moved_y = view_center[1] - (level_origin[1] + view_size[1] / 2)
    return (anchor[0] + moved_x * (1.0 - factor[0]),
            anchor[1] + moved_y * (1.0 - factor[1]))


def tile_starts(origin: float, size: float, low: float, high: float, repeat: bool) -> list[float]:
    """Débuts des copies d'une image de taille ``size`` posée en ``origin``
    pour couvrir ``[low, high]`` (sans répétition : ``[origin]``)."""
    if not repeat or size <= 0:
        return [origin]
    first = origin + math.floor((low - origin) / size) * size
    count = min(MAX_TILES, max(1, math.ceil((high - first) / size)))
    return [first + i * size for i in range(count)]


def tiles(origin: tuple[float, float], size: tuple[float, float],
          view: tuple[float, float, float, float], repeat: tuple[bool, bool],
          zoom: float = 1.0) -> list[tuple[float, float, float, float]]:
    """Rectangles ``(x, y, largeur, hauteur)`` des copies qui couvrent la vue
    ``(x, y, largeur, hauteur)``, calés sur les pixels de l'écran : chaque
    copie commence où finit la précédente, sans fente ni chevauchement."""
    zoom = max(1e-6, zoom)
    snap = lambda v: round(v * zoom) / zoom            # noqa: E731
    vx, vy, vw, vh = view
    xs = tile_starts(origin[0], size[0], vx, vx + vw, repeat[0])
    ys = tile_starts(origin[1], size[1], vy, vy + vh, repeat[1])
    # Bords partagés : la fin d'une copie est exactement le début de la suivante.
    x_edges = [snap(x) for x in xs] + [snap(xs[-1] + size[0])]
    y_edges = [snap(y) for y in ys] + [snap(ys[-1] + size[1])]
    out = [(x_edges[i], y_edges[j], x_edges[i + 1] - x_edges[i], y_edges[j + 1] - y_edges[j])
           for j in range(len(ys)) for i in range(len(xs))]
    return out[:MAX_TILES]


# ── Images du modèle Platformer ──────────────────────────────────────────────

#: Calques du modèle Platformer : fichier, réglages du composant, échelle.
TEMPLATE_LAYERS = (
    ("Sky", "assets/backgrounds/sky.png",
     {"factor_x": 0.0, "factor_y": 0.0, "speed_x": -8.0, "depth": 10}, 1.0),
    ("Hills", "assets/backgrounds/hills.png",
     {"factor_x": 0.4, "factor_y": 0.4, "depth": 5}, 1.0),
)


def write_png(path: Path, width: int, height: int, pixel) -> None:
    """Écrit une image RGBA ; ``pixel(x, y)`` donne ``(r, g, b, a)``."""
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        for x in range(width):
            raw.extend(pixel(x, y))

    def chunk(kind: bytes, data: bytes) -> bytes:
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n"
                     + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
                     + chunk(b"IEND", b""))


#: Taille des images du ciel et des collines du modèle (pixels).
#: Échelle 1 : leurs pixels ont la taille de ceux des tuiles (vue de 480 × 270).
SKY_SIZE = (480, 270)
HILLS_SIZE = (640, 180)


def write_template_images(root: Path) -> None:
    """Écrit les images des calques du modèle Platformer dans le projet ``root``."""
    from orvyx.core import platformer_art as art      # dessin : import tardif
    art.sky(*SKY_SIZE).save(root / TEMPLATE_LAYERS[0][1])
    art.hills(*HILLS_SIZE).save(root / TEMPLATE_LAYERS[1][1])
