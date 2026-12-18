"""
orvyx/editor/ui/tabs/scene_editor/sprite_images.py

Images des composants Sprite pour le canevas de ScenEd.

Le chemin enregistré dans la scène (propriété ``asset``) est relatif à la
racine du projet quand le fichier est dans le projet (``assets/heros.png``),
absolu sinon. Formats : images lues par Qt (PNG…) et sprites Orvyx
(``.osprite``, première image de l'animation, calques fusionnés).

Une entité qui a un composant Animation est dessinée par sa première image
(:meth:`SpriteImageCache.frame`), comme le jeu la montre au repos, pas par sa
planche entière.

Les images sont gardées en cache et relues quand le fichier change sur le
disque (sprite modifié puis enregistré dans SpritEd, par exemple).
"""

from __future__ import annotations

import logging
import time
from pathlib import Path

from PySide6.QtCore import QRect, Qt

from orvyx.core.animation_set import EXTENSION as ANIMATION_EXTENSION, AnimationSet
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


#: Intervalle (s) entre deux lectures de la date d'un fichier : une vue de
#: centaines d'entités se redessine sans interroger le disque à chaque fois.
STAT_INTERVAL = 0.5


class SpriteImageCache:
    """Cache des images de sprites, invalidé par la date de modification
    (relue au plus toutes les :data:`STAT_INTERVAL` secondes)."""

    def __init__(self) -> None:
        self._images: dict[Path, tuple[float, QImage | None]] = {}
        self._paths: dict[tuple[str, str], Path | None] = {}
        self._mtimes: dict[Path, tuple[float, float | None]] = {}
        self._tinted: dict[tuple[Path, float, int], QImage] = {}
        self._frames: dict[tuple, QImage] = {}

    def image(self, path: str, root: str | Path | None, tint: str = "") -> QImage | None:
        """Image de l'asset ``path`` (``None`` : vide, introuvable ou illisible)."""
        key = (path, str(root))
        if key not in self._paths:
            self._paths[key] = resolve_asset(path, root)
        real = self._paths[key]
        if real is None:
            return None
        mtime = self._mtime(real)
        if mtime is None:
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

    def _mtime(self, real: Path) -> float | None:
        """Date de modification de ``real`` (``None`` : absent), relue au plus
        toutes les :data:`STAT_INTERVAL` secondes."""
        now = time.monotonic()
        checked = self._mtimes.get(real)
        if checked is None or now - checked[0] >= STAT_INTERVAL:
            try:
                mtime: float | None = real.stat().st_mtime
            except OSError:
                mtime = None
            checked = (now, mtime)
            self._mtimes[real] = checked
        return checked[1]

    def frame(self, entity, root: str | Path | None, tint: str = "") -> QImage | None:
        """Ce que ScenEd dessine pour ``entity`` : l'image de son Sprite, ou,
        s'il a un composant Animation, la première image de sa planche
        (``sheet`` : une image ou un ``.oanim`` ; vide : l'image du Sprite)."""
        sprite = entity.get_component("Sprite")
        asset = str(sprite.props.get("asset", "") or "") if sprite else ""
        anim = entity.get_component("Animation")
        if anim is None:
            return self.image(asset, root, tint)
        sheet = str(anim.props.get("sheet", "") or "") or asset
        real = resolve_asset(sheet, root)
        try:
            if real is not None and real.suffix.lower() == ANIMATION_EXTENSION:
                animations = AnimationSet.load(real)
                img = self.image(str(animations.resolve_sheet(real.parent)), root, tint)
                direction = next((d for a in animations.animations for d in a.directions if d), "")
            else:
                img = self.image(sheet, root, tint)
                if img is None:
                    return None
                animations, direction = AnimationSet.from_component(
                    anim.props, sheet, (img.width(), img.height()))
        except (OSError, ValueError) as e:
            log.warning("Animation illisible (%s) : %s", sheet, e)
            return self.image(asset, root, tint)
        if img is None:
            return None
        x, y, w, h = animations.first_frame_rect(direction)
        key = (img.cacheKey(), x, y, w, h)
        if key not in self._frames:
            self._frames[key] = img.copy(QRect(x, y, w, h))
        return self._frames[key]

    def clear(self) -> None:
        """Oublie les images en cache (changement de projet)."""
        self._images.clear()
        self._tinted.clear()
        self._frames.clear()
        self._paths.clear()
        self._mtimes.clear()

    def recheck(self) -> None:
        """Relit la date des fichiers au prochain dessin (retour sur la vue
        après un enregistrement ailleurs, dans SpritEd par exemple)."""
        self._mtimes.clear()
