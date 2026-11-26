"""
sprite_data.py — SpritEd data model for Orvyx.

Wrapper Qt autour de orvyx.core.sprite.SpriteDocument.
Expose la même API qu'avant mais stocke les pixels en PIL.Image
via le modèle partagé, et fournit des helpers de conversion PIL ↔ QImage
pour le canvas et les outils PyQt6.

API publique inchangée :
  SpriteDocument  — document complet
  LayerData       — couche (images PIL, accessible via helpers Qt)
  blank_image()   — QImage transparente (usage interne canvas)
  clone_image()   — copie QImage (usage interne canvas)
  FMT             — QImage.Format pour le canvas
"""
from __future__ import annotations


from PySide6.QtCore import Qt
from PySide6.QtGui  import QColor, QImage

from PIL import Image as PilImage

# Re-export du modèle core (zéro Qt)
from orvyx.core.sprite import (          # noqa: F401
    SpriteDocument,
    LayerData,
    blank_image   as _pil_blank,
    clone_image   as _pil_clone,
    ORVYX_FORMAT_VERSION,
    MAX_UNDO,
    DEFAULT_W,
    DEFAULT_H,
)

# ── Constantes Qt (usage canvas / tools) ─────────────────────────────────────

FMT = QImage.Format.Format_ARGB32_Premultiplied


# ── Helpers PIL ↔ QImage ─────────────────────────────────────────────────────

def pil_to_qimage(img: PilImage.Image) -> QImage:
    """PIL RGBA → QImage ARGB32_Premultiplied."""
    rgba = img.convert("RGBA")
    w, h = rgba.size
    data = rgba.tobytes("raw", "RGBA")
    qimg = QImage(data, w, h, QImage.Format.Format_RGBA8888)
    return qimg.convertToFormat(FMT)


def qimage_to_pil(qimg: QImage) -> PilImage.Image:
    """QImage → PIL RGBA."""
    converted = qimg.convertToFormat(QImage.Format.Format_RGBA8888)
    w, h = converted.width(), converted.height()
    # PySide6 : constBits() est un memoryview de tout le tampon (pas de
    # setsize() comme en PyQt). Les lignes peuvent être complétées jusqu'à
    # bytesPerLine : on passe ce pas à PIL.
    data = bytes(converted.constBits())
    return PilImage.frombuffer("RGBA", (w, h), data, "raw", "RGBA",
                               converted.bytesPerLine(), 1).copy()


# ── Helpers Qt (compatibilité canvas existant) ────────────────────────────────

def blank_image(w: int, h: int) -> QImage:
    """QImage transparente — utilisée par le canvas."""
    img = QImage(w, h, FMT)
    img.fill(QColor(Qt.GlobalColor.transparent))
    return img


def clone_image(img: QImage) -> QImage:
    """Copie indépendante d'une ``QImage``."""
    return img.copy()


# ── Helpers d'accès Qt sur LayerData ─────────────────────────────────────────
# Le canvas accède aux pixels via QImage ; ces fonctions font le pont.

def layer_qimage(layer: LayerData, frame_idx: int) -> QImage:
    """Retourne une QImage (vue sur-copie) du layer à la frame donnée."""
    return pil_to_qimage(layer.images[frame_idx])


def layer_set_qimage(layer: LayerData, frame_idx: int, qimg: QImage) -> None:
    """Remplace l'image PIL du layer par le contenu d'une QImage."""
    layer.images[frame_idx] = qimage_to_pil(qimg)


def composite_qimage(doc: SpriteDocument, frame_idx: int) -> QImage:
    """Composite PIL → QImage pour affichage canvas."""
    return pil_to_qimage(doc.composite(frame_idx))