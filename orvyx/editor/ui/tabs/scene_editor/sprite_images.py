"""
orvyx/editor/ui/tabs/scene_editor/sprite_images.py

Images des composants Sprite pour le canevas de ScenEd.

Le chemin enregistré dans la scène (propriété ``asset``) est relatif à la
racine du projet quand le fichier est dans le projet (``assets/heros.png``),
absolu sinon. Formats : images lues par Qt (PNG…) et sprites Orvyx
(``.osprite``, première image de l'animation, calques fusionnés).

Les images sont gardées en cache et relues quand le fichier change sur le
disque (sprite modifié puis enregistré dans SpritEd, par exemple).
"""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPainter

log = logging.getLogger(__name__)


def resolve_asset(path: str, root: str | Path | None) -> Path | None:
    """Chemin réel d'un asset (relatif à ``root`` s'il n'est pas absolu)."""
    if not path:
        return None
    p = Path(path)
    if not p.is_absolute():
        if root is None:
            return None
        p = Path(root) / p
    return p


def relative_asset(path: str | Path, root: str | Path | None) -> str:
    """Chemin à enregistrer dans la scène : relatif à ``root`` (séparateurs
    « / ») si le fichier est dans le projet, absolu sinon."""
    p = Path(path)
    if root is not None:
        try:
            return p.resolve().relative_to(Path(root).resolve()).as_posix()
        except ValueError:
            pass
    return str(p)


def _load(path: Path) -> QImage | None:
    if path.suffix.lower() == ".osprite":
        from orvyx.core.sprite import SpriteDocument
        from orvyx.editor.ui.tabs.sprite_editor.sprite_data import pil_to_qimage
        doc = SpriteDocument.load_orvyx(path)
        img = pil_to_qimage(doc.composite(0))
    else:
        img = QImage(str(path))
    return None if img.isNull() else img


def tinted(img: QImage, tint: QColor) -> QImage:
    """``img`` multipliée par ``tint`` (blanc : inchangée), alpha conservé."""
    if not tint.isValid() or tint.rgb() == QColor(Qt.GlobalColor.white).rgb():
        return img
    out = img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    p = QPainter(out)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Multiply)
    p.fillRect(out.rect(), tint)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
    p.drawImage(0, 0, img)                     # remet la transparence d'origine
    p.end()
    return out


class SpriteImageCache:
    """Cache des images de sprites, invalidé par la date de modification."""

    def __init__(self) -> None:
        self._images: dict[Path, tuple[float, QImage | None]] = {}
        self._tinted: dict[tuple[Path, float, int], QImage] = {}

    def image(self, path: str, root: str | Path | None, tint: str = "") -> QImage | None:
        """Image de l'asset ``path`` (``None`` : vide, introuvable ou illisible)."""
        real = resolve_asset(path, root)
        if real is None:
            return None
        try:
            mtime = real.stat().st_mtime
        except OSError:
            return None
        cached = self._images.get(real)
        if cached is None or cached[0] != mtime:
            try:
                img = _load(real)
            except Exception as e:              # fichier abîmé : pas d'image
                log.warning("Sprite illisible (%s) : %s", real, e)
                img = None
            self._images[real] = (mtime, img)
            cached = self._images[real]
        img = cached[1]
        if img is None:
            return None
        color = QColor(tint) if tint else QColor()
        if not color.isValid() or color.rgb() == QColor(Qt.GlobalColor.white).rgb():
            return img
        key = (real, mtime, color.rgb())
        if key not in self._tinted:
            self._tinted[key] = tinted(img, color)
        return self._tinted[key]

    def clear(self) -> None:
        """Oublie les images en cache (changement de projet)."""
        self._images.clear()
        self._tinted.clear()
