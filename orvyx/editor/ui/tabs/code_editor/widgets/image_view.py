"""
orvyx/editor/ui/tabs/code_editor/widgets/image_view.py

Images dans CodEd : un onglet ``ImageTab`` affiche l'image dans une
``ImageView`` (lecture seule) au lieu d'un éditeur de texte.

La vue remplit d'abord l'espace (sans dépasser la taille réelle des petites
images, agrandies en pixels nets) ; la molette zoome autour du pointeur, le
glisser déplace l'image, le double-clic revient à « remplir ». Le fichier
est suivi : modifié ailleurs (SpritEd…), la vue se recharge.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QFileSystemWatcher, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from PySide6.QtWidgets import QWidget

from orvyx.editor.i18n import translate
from orvyx.editor.ui.common.file_icons import image_suffixes
from orvyx.editor.ui.common.theme_manager import ThemeManager

ZOOM_MIN, ZOOM_MAX = 0.05, 64.0
WHEEL_STEP = 1.15
CHECKER = 8                        # côté d'une case du damier (px écran)
MARGIN = 16                        # air autour de l'image en mode « remplir »


def is_image_file(path: str) -> bool:
    """``path`` est-il une image que Qt sait lire (``.png``, ``.jpg``…) ?"""
    return Path(path).suffix.lower() in image_suffixes()


class ImageView(QWidget):
    """Affiche une image (lecture seule), avec zoom et déplacement.

    Signal ``info_changed(str)`` : taille ou zoom changé (voir :meth:`info`)."""

    info_changed = Signal(str)

    def __init__(self, path: str, parent=None):
        super().__init__(parent)
        self.setObjectName("code_image_view")
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.path = path
        self.image = QImage()
        self.error = ""
        self._zoom = 1.0
        self._fit = True               # suit la taille de la vue
        self._offset = QPointF()       # coin haut-gauche de l'image (écran)
        self._drag: QPointF | None = None
        self._checker = QPixmap()
        self._watcher = QFileSystemWatcher(self)
        self._watcher.fileChanged.connect(self._on_file_changed)
        self.apply_theme()
        self.reload()

    # ── Fichier ───────────────────────────────────────────────────────────

    def reload(self) -> None:
        """(Re)lit l'image ; illisible : :attr:`error` est renseigné."""
        image = QImage(self.path)
        self.image = image
        self.error = "" if not image.isNull() else translate("CodEd", "Cannot read this image.")
        if self.path not in self._watcher.files() and Path(self.path).is_file():
            self._watcher.addPath(self.path)
        if self._fit:
            self._apply_fit()
        self.update()
        self.info_changed.emit(self.info())

    def _on_file_changed(self, _path: str) -> None:
        # Un enregistrement atomique remplace le fichier : le suivi est à refaire
        self._watcher.removePath(self.path)
        self.reload()

    def set_path(self, path: str) -> None:
        """L'image suivie est désormais ``path`` (fichier renommé)."""
        if self.path in self._watcher.files():
            self._watcher.removePath(self.path)
        self.path = path
        self.reload()

    # ── Zoom ──────────────────────────────────────────────────────────────

    @property
    def zoom(self) -> float:
        """Pixels d'écran par pixel de l'image."""
        return self._zoom

    @property
    def fit(self) -> bool:
        """Vrai tant que l'image suit la taille de la vue."""
        return self._fit

    def zoom_fit(self) -> None:
        """Remplit la vue (sans agrandir au-delà d'un pixel entier par pixel)."""
        self._fit = True
        self._apply_fit()
        self.update()

    def set_zoom(self, zoom: float, anchor: QPointF | None = None) -> None:
        """Zoom ``zoom`` autour du point d'écran ``anchor`` (centre par défaut)."""
        zoom = max(ZOOM_MIN, min(ZOOM_MAX, zoom))
        anchor = anchor if anchor is not None else QPointF(self.width() / 2, self.height() / 2)
        ratio = zoom / self._zoom
        self._offset = anchor - (anchor - self._offset) * ratio
        self._zoom = zoom
        self._fit = False
        self.update()
        self.info_changed.emit(self.info())

    def _apply_fit(self) -> None:
        if self.image.isNull() or self.width() <= 0 or self.height() <= 0:
            return
        w, h = self.image.width(), self.image.height()
        zoom = min((self.width() - MARGIN) / w, (self.height() - MARGIN) / h)
        if zoom >= 1:
            zoom = float(int(zoom))    # petite image : pixels nets (×2, ×3…)
        self._zoom = max(ZOOM_MIN, zoom)
        self._offset = QPointF((self.width() - w * self._zoom) / 2,
                               (self.height() - h * self._zoom) / 2)
        self.info_changed.emit(self.info())

    def info(self) -> str:
        """Taille et zoom, pour la barre d'état (« 32 × 32 px · 800 % »)."""
        if self.image.isNull():
            return self.error
        return f"{self.image.width()} × {self.image.height()} px · {round(self._zoom * 100)} %"

    # ── Thème ─────────────────────────────────────────────────────────────

    def apply_theme(self) -> None:
        """Couleurs du thème courant (fond, damier de transparence)."""
        t = ThemeManager.instance()
        self._bg = t.get_color("window.bg")
        self._text = t.get_color("text.dim")
        a, b = t.get_color("pixel.checker.a"), t.get_color("pixel.checker.b")
        tile = QPixmap(CHECKER * 2, CHECKER * 2)
        tile.fill(a)
        p = QPainter(tile)
        p.fillRect(CHECKER, 0, CHECKER, CHECKER, b)
        p.fillRect(0, CHECKER, CHECKER, CHECKER, b)
        p.end()
        self._checker = tile
        self.update()

    # ── Qt ────────────────────────────────────────────────────────────────

    def paintEvent(self, _event) -> None:
        """Qt : fond, damier sous l'image, image (pixels nets si agrandie)."""
        painter = QPainter(self)
        painter.fillRect(self.rect(), self._bg)
        if self.image.isNull():
            painter.setPen(self._text)
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.error)
            painter.end()
            return
        target = QRectF(self._offset, self.image.size().toSizeF() * self._zoom)
        painter.drawTiledPixmap(target, self._checker)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, self._zoom < 1)
        painter.drawImage(target, self.image)
        painter.setPen(QColor(self._text))
        painter.drawRect(target.adjusted(-0.5, -0.5, 0.5, 0.5))
        painter.end()

    def resizeEvent(self, event) -> None:
        """Qt : en mode « remplir », l'image suit la vue ; sinon, son centre."""
        super().resizeEvent(event)
        if self._fit:
            self._apply_fit()
        else:
            delta = event.size() - event.oldSize()
            if event.oldSize().isValid():
                self._offset += QPointF(delta.width() / 2, delta.height() / 2)

    def wheelEvent(self, event) -> None:
        """Qt : la molette zoome autour du pointeur."""
        dy = event.angleDelta().y()
        if dy:
            factor = WHEEL_STEP if dy > 0 else 1 / WHEEL_STEP
            self.set_zoom(self._zoom * factor, event.position())
        event.accept()

    def mousePressEvent(self, event) -> None:
        """Qt : début du déplacement de l'image."""
        if event.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.MiddleButton):
            self._drag = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, event) -> None:
        """Qt : déplace l'image."""
        if self._drag is not None:
            self._offset += event.position() - self._drag
            self._drag = event.position()
            self._fit = False
            self.update()

    def mouseReleaseEvent(self, _event) -> None:
        """Qt : fin du déplacement."""
        self._drag = None
        self.unsetCursor()

    def mouseDoubleClickEvent(self, _event) -> None:
        """Qt : le double-clic revient à « remplir la vue »."""
        self.zoom_fit()


class ImageTab:
    """Une image ouverte dans CodEd : même rôle qu'un
    :class:`~.file_tabs.EditorTab`, mais sans éditeur de texte (``editor`` vaut
    ``None``) ; la vue est :attr:`widget`."""

    is_image = True
    modified = False
    encoding = "—"

    def __init__(self, app, path: str):
        self.app = app
        self.path = path
        self.editor = None
        self.widget = ImageView(path)
        self.language = translate("CodEd", "Image")

    @property
    def title(self) -> str:
        """Nom affiché dans l'onglet."""
        return self.path.split("/")[-1]
