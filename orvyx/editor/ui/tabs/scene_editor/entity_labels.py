"""
entity_labels.py — Badges et étiquettes lisibles dans la vue de ScenEd.

Une entité sans image (musique, météo, groupe, caméra…) est montrée par un
**badge** : un petit rond avec l'icône de son type. Des badges posés au même
endroit (souvent en (0, 0)) sont rangés côte à côte au lieu de s'empiler.

Chaque entité a une **étiquette** (son nom), posée à côté de son image ou de
son badge, à la première place libre : à droite, en dessous, à gauche, au
dessus, puis décalée vers le bas ou le haut. Rien ici ne dessine : on calcule
des rectangles (en pixels de la vue), que la vue dessine ensuite.
"""
from __future__ import annotations

from collections.abc import Iterable

from PySide6.QtCore import QPointF, QRectF, QSizeF

from orvyx.core.scene import EntityData

#: Rayon d'un badge, en pixels de la vue (même taille à tous les zooms).
BADGE_R = 11.0
#: Écart entre deux badges rangés côte à côte, et autour d'une étiquette.
GAP = 3.0
#: Décalages essayés (en hauteurs d'étiquette) quand les quatre côtés sont pris.
NUDGES = 6

#: Composant → icône du badge, dans l'ordre de priorité.
BADGE_ICONS: tuple[tuple[str, str], ...] = (
    ("Camera", "view.camera"),
    ("AudioSource", "entity.audio"),
    ("ParticleEmitter", "particles"),
    ("Ambience", "entity.ambience"),
    ("Light", "entity.light"),
    ("TilemapRenderer", "file.map"),
    ("Parallax", "layer.image"),
    ("Brain", "entity.brain"),
    ("RaceGate", "entity.race_gate"),
    ("RaceDriver", "entity.race_driver"),
    ("Script", "file.code"),
    ("Logic", "file.code"),
    ("BoxCollider", "view.collider"),
    ("CircleCollider", "view.collider"),
)


def badge_icon(entity: EntityData) -> str:
    """Icône du badge de ``entity`` (voir :data:`BADGE_ICONS`) : un groupe
    (aucun composant, des enfants) a un dossier, le reste un rond."""
    for type_id, icon in BADGE_ICONS:
        if entity.has_component(type_id):
            return icon
    if entity.children and all(c.type_id == "Transform" for c in entity.components):
        return "file.folder"
    return "entity.generic"


def spread_badges(anchors: list[tuple[str, QPointF]]) -> dict[str, QRectF]:
    """Rectangle de chaque badge : centré sur son point, ou rangé à droite des
    badges déjà posés qu'il chevaucherait (même point, ou presque)."""
    size = 2 * BADGE_R
    placed: dict[str, QRectF] = {}
    for uid, point in anchors:
        rect = QRectF(point.x() - BADGE_R, point.y() - BADGE_R, size, size)
        while any(rect.intersects(other) for other in placed.values()):
            rect.translate(size + GAP, 0)
        placed[uid] = rect
    return placed


def _candidates(anchor: QRectF, size: QSizeF) -> Iterable[QRectF]:
    w, h = size.width(), size.height()
    cx, cy = anchor.center().x(), anchor.center().y()
    right = QRectF(anchor.right() + GAP, cy - h / 2, w, h)
    yield right
    yield QRectF(cx - w / 2, anchor.bottom() + GAP, w, h)              # dessous
    yield QRectF(anchor.left() - GAP - w, cy - h / 2, w, h)            # à gauche
    yield QRectF(cx - w / 2, anchor.top() - GAP - h, w, h)             # dessus
    for step in range(1, NUDGES + 1):                                   # à droite, décalé
        yield right.translated(0, step * (h + 1))
        yield right.translated(0, -step * (h + 1))


def place_labels(items: list[tuple[str, QRectF, QSizeF]],
                 obstacles: Iterable[QRectF] = ()) -> dict[str, QRectF]:
    """Place l'étiquette de chaque entité, dans l'ordre de ``items``.

    Args:
        items: ``(uid, rectangle de l'image ou du badge, taille du texte)`` ;
            les premières sont servies d'abord (la sélection, par exemple).
        obstacles: rectangles à ne pas couvrir (badges, images).

    Returns:
        uid → rectangle de l'étiquette : la première place qui ne chevauche ni
        une étiquette déjà posée ni un obstacle ; sinon la première qui ne
        chevauche aucune étiquette ; sinon à droite.
    """
    walls = list(obstacles)
    placed: dict[str, QRectF] = {}
    for uid, anchor, size in items:
        labels = list(placed.values())
        options = list(_candidates(anchor, size))
        choice = (next((r for r in options if not _hits(r, labels) and not _hits(r, walls, anchor)), None)
                  or next((r for r in options if not _hits(r, labels)), None)
                  or options[0])
        placed[uid] = choice
    return placed


def _hits(rect: QRectF, others: list[QRectF], own: QRectF | None = None) -> bool:
    """``rect`` chevauche-t-il l'un des ``others`` (sauf ``own``, l'image de l'entité) ?"""
    return any(rect.intersects(o) for o in others if own is None or o != own)
