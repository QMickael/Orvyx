"""
menu_canvas.py — ScreenEd : la zone de placement d'un menu.

Le menu est dessiné à la résolution du jeu (fenêtre du projet), avec la même
mise en page que le moteur (:func:`orvyx.runtime.menus.layout`) ; les textes
sont mesurés avec la police de Qt, d'où de petits écarts avec le jeu (l'aperçu
dans le jeu montre le rendu exact).

Souris : un clic choisit l'élément sous le curseur (rien : le menu lui-même),
glisser le déplace — il garde son ancrage, ou prend celui du centre s'il
suivait la colonne. Molette avec Ctrl : zoom.

Couleurs : celles du menu ; le cadre et la sélection suivent le ThemeManager.
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontDatabase, QFontMetricsF, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QSizePolicy, QWidget

from orvyx.editor.ui.common.theme_manager import ThemeManager
from orvyx.runtime import menus

#: Marge autour de la fenêtre du jeu, dans la zone (pixels de l'écran).
MARGIN = 24
ZOOM_MIN, ZOOM_MAX = 0.1, 4.0

# Couleurs du jeu (pas du thème de l'éditeur) : celles du moteur.
_GAME_TEXT = menus.color(menus.TEXT_COLOR)
_GAME_SELECTED = menus.color(menus.SELECTED_COLOR)
_GAME_DIM = (0, 0, 0, 160)
_GAME_OPAQUE = (20, 24, 32, 255)
_GAME_UNDER = (60, 90, 70, 255)        # le jeu, sous un menu non opaque


def _qcolor(rgba: tuple[int, int, int, int]) -> QColor:
    return QColor(*rgba)


class MenuCanvas(QWidget):
    """Le menu à la résolution du jeu, éléments choisis et déplacés à la souris.

    Signals:
        selected(int): élément choisi (-1 : le menu).
        moved(int, str, float, float): élément glissé : ancrage, x, y.
        drag_finished(): fin d'un glissement.
        zoom_changed(float): nouveau zoom.
    """

    selected = Signal(int)
    moved = Signal(int, str, float, float)
    drag_finished = Signal()
    zoom_changed = Signal(float)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(320, 200)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMouseTracking(True)
        self.menu: dict = {"elements": []}
        self.view = (1280.0, 720.0)
        self.root: Path | None = None
        self.default_font: str = ""
        self.current = -1
        self.zoom = 0.5
        self.fit = True
        #: ``text(element, index) -> str`` : texte affiché d'un élément (traduit).
        self.text_of: Callable[[dict, int], str] = lambda e, i: str(e.get("text", ""))
        self.placed: list[menus.Placed] = []
        self._pixmaps: dict[str, QPixmap | None] = {}
        self._families: dict[str, str] = {}
        self._drag: tuple[int, QPointF, menus.Placed] | None = None

    # --- données --------------------------------------------------------------------

    def set_menu(self, menu: dict, view: tuple[float, float], root: Path | None,
                 default_font: str = "") -> None:
        """Le menu à dessiner, la taille de la fenêtre du jeu, la racine du projet."""
        self.menu, self.view, self.root, self.default_font = menu, view, root, default_font
        self.relayout()

    def set_current(self, index: int) -> None:
        """Élément choisi (-1 : aucun)."""
        self.current = index
        self.update()

    def relayout(self) -> None:
        """Refait la mise en page (après une modification)."""
        elements = self.menu.get("elements") or []
        shown = [(i, e, self.text_of(e, i)) for i, e in enumerate(elements) if isinstance(e, dict)]
        self.placed = menus.layout(self.menu, shown, self.view, self._measure, self._image_size)
        if self.fit:
            self._fit()
        self.update()

    # --- zoom -----------------------------------------------------------------------

    def set_zoom(self, zoom: float) -> None:
        """Zoom (1 : un pixel du jeu par pixel de l'écran)."""
        self.fit = False
        self.zoom = max(ZOOM_MIN, min(ZOOM_MAX, zoom))
        self.zoom_changed.emit(self.zoom)
        self.update()

    def zoom_to_fit(self) -> None:
        """La fenêtre du jeu entière dans la zone."""
        self.fit = True
        self._fit()
        self.update()

    def _fit(self) -> None:
        w, h = self.view
        zoom = min((self.width() - 2 * MARGIN) / max(1.0, w),
                   (self.height() - 2 * MARGIN) / max(1.0, h))
        self.zoom = max(ZOOM_MIN, min(ZOOM_MAX, zoom))
        self.zoom_changed.emit(self.zoom)

    def resizeEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Zoom ajusté : suit la taille de la zone."""
        if self.fit:
            self._fit()
        super().resizeEvent(event)

    def wheelEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Ctrl + molette : zoom."""
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.set_zoom(self.zoom * (1.15 if event.angleDelta().y() > 0 else 1 / 1.15))

    # --- mesures --------------------------------------------------------------------

    def _family(self, font: str | None) -> str:
        font = font or self.default_font
        if not font:
            return ""
        if font not in self._families:
            family = font
            if Path(font).suffix.lower() in (".ttf", ".otf") and self.root is not None:
                fid = QFontDatabase.addApplicationFont(str(self.root / font))
                families = QFontDatabase.applicationFontFamilies(fid) if fid >= 0 else []
                family = families[0] if families else ""
            self._families[font] = family
        return self._families[font]

    def _font(self, size: float, font: str | None) -> QFont:
        qfont = QFont(self._family(font)) if self._family(font) else QFont()
        qfont.setPixelSize(max(1, round(size * 96 / 72)))       # points de pyglet → pixels
        return qfont

    def _measure(self, text: str, size: float, font: str | None) -> tuple[float, float]:
        metrics = QFontMetricsF(self._font(size, font))
        return metrics.horizontalAdvance(text), metrics.height()

    def _pixmap(self, path: str) -> QPixmap | None:
        if path not in self._pixmaps:
            full = (self.root / path) if self.root is not None and path else None
            pixmap = QPixmap(str(full)) if full is not None and full.is_file() else None
            self._pixmaps[path] = pixmap if pixmap is not None and not pixmap.isNull() else None
        return self._pixmaps[path]

    def forget_images(self) -> None:
        """Relit les images (fichier changé)."""
        self._pixmaps.clear()

    def _image_size(self, path: str) -> tuple[float, float]:
        pixmap = self._pixmap(path)
        return (float(pixmap.width()), float(pixmap.height())) if pixmap else (64.0, 32.0)

    # --- coordonnées ----------------------------------------------------------------

    def _origin(self) -> QPointF:
        w, h = self.view
        return QPointF((self.width() - w * self.zoom) / 2, (self.height() - h * self.zoom) / 2)

    def to_game(self, point: QPointF) -> tuple[float, float]:
        """Point de la zone → pixels de la fenêtre du jeu."""
        o = self._origin()
        return (point.x() - o.x()) / self.zoom, (point.y() - o.y()) / self.zoom

    def element_at(self, x: float, y: float) -> int:
        """Élément sous le point ``(x, y)`` du jeu (-1 : aucun) ; le dernier dessiné d'abord."""
        for placed in reversed(self.placed):
            if placed.contains(x, y):
                return placed.index
        return -1

    # --- souris ---------------------------------------------------------------------

    def mousePressEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Choisit l'élément sous la souris, prépare le glissement."""
        if event.button() != Qt.MouseButton.LeftButton:
            return
        x, y = self.to_game(event.position())
        index = self.element_at(x, y)
        self.current = index
        self.selected.emit(index)
        placed = next((p for p in self.placed if p.index == index), None)
        self._drag = (index, event.position(), placed) if placed is not None else None
        self.update()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Glisse l'élément choisi."""
        if self._drag is None or not event.buttons() & Qt.MouseButton.LeftButton:
            return
        index, start, placed = self._drag
        dx = (event.position().x() - start.x()) / self.zoom
        dy = (event.position().y() - start.y()) / self.zoom
        if abs(dx) < 1 and abs(dy) < 1:
            return
        self.drag_to(index, placed, placed.x + dx, placed.y + dy)

    def drag_to(self, index: int, placed: menus.Placed, left: float, top: float) -> None:
        """Place l'élément ``index`` (boîte ``placed``) avec son coin en ``(left, top)``."""
        element = placed.element
        anchor = element.get("anchor") if element.get("anchor") in menus.ANCHORS else "center"
        ax, ay = menus.ANCHORS[anchor]
        w, h = self.view
        x = left + ax * placed.width - ax * w
        y = top + ay * placed.height - ay * h
        self.moved.emit(index, anchor, x, y)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Fin du glissement."""
        if self._drag is not None:
            self._drag = None
            self.drag_finished.emit()

    # --- dessin ---------------------------------------------------------------------

    def paintEvent(self, _event) -> None:  # noqa: N802 (API Qt)
        """Le menu, le cadre de la fenêtre du jeu et l'élément choisi."""
        t = ThemeManager.instance()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        painter.fillRect(self.rect(), t.get_color("canvas.bg"))
        o, z = self._origin(), self.zoom
        w, h = self.view
        frame = QRectF(o.x(), o.y(), w * z, h * z)
        painter.save()
        painter.setClipRect(frame)
        painter.translate(o)
        painter.scale(z, z)
        self._paint_menu(painter)
        painter.restore()
        painter.setPen(QPen(t.get_color("canvas.border"), 1))
        painter.drawRect(frame)
        if self.current >= 0:
            placed = next((p for p in self.placed if p.index == self.current), None)
            if placed is not None:
                pen = QPen(t.get_color("accent"), 2)
                pen.setStyle(Qt.PenStyle.DashLine)
                painter.setPen(pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRect(QRectF(o.x() + placed.x * z - 3, o.y() + placed.y * z - 3,
                                        placed.width * z + 6, placed.height * z + 6))
        painter.end()

    def _paint_menu(self, painter: QPainter) -> None:
        w, h = self.view
        menu = self.menu
        background = menu.get("background")
        spec = background if isinstance(background, dict) else {"color": background}
        opaque = menu.get("opaque", False)
        if not opaque:
            painter.fillRect(QRectF(0, 0, w, h), _qcolor(_GAME_UNDER))
        default = _GAME_OPAQUE if opaque or opaque is None else _GAME_DIM
        fill = menus.color(spec.get("color"), default) if spec.get("color") else default
        painter.fillRect(QRectF(0, 0, w, h), _qcolor(fill))
        if spec.get("image"):
            pixmap = self._pixmap(str(spec["image"]))
            if pixmap is not None:
                painter.drawPixmap(QRectF(0, 0, w, h), pixmap, QRectF(pixmap.rect()))
        focusable = [p for p in self.placed if p.element.get("type") in menus.FOCUSABLE]
        first = min(focusable, key=lambda p: (p.element.get("order", p.index), p.index)) \
            if focusable else None
        for placed in self.placed:
            self._paint_element(painter, placed, placed is first)

    def _paint_element(self, painter: QPainter, placed: menus.Placed, chosen: bool) -> None:
        menu, element = self.menu, placed.element
        kind = element.get("type")
        box = QRectF(placed.x, placed.y, placed.width, placed.height)
        if kind == "image":
            pixmap = self._pixmap(str(element.get("image", "")))
            if pixmap is not None:
                painter.drawPixmap(box, pixmap, QRectF(pixmap.rect()))
            else:                                       # image absente : un cadre
                pen = QPen(_qcolor(_GAME_TEXT), 1)
                pen.setStyle(Qt.PenStyle.DashLine)
                painter.setPen(pen)
                painter.drawRect(box)
            return
        if kind == "bar":                               # pleine : l'aperçu ne joue pas
            painter.fillRect(box, _qcolor(menus.color(element.get("back"), menus.BAR_BACK)))
            painter.fillRect(box, _qcolor(menus.color(element.get("color"), menus.BAR_COLOR)))
            return
        size = float(menus.style(menu, element, "size", menus.TEXT_SIZE))
        font = menus.style(menu, element, "font", None)
        normal = menus.color(menus.style(menu, element, "color", None), _GAME_TEXT)
        selected = menus.color(menus.style(menu, element, "selected_color", None), _GAME_SELECTED)
        color = _qcolor(selected if chosen else normal)
        painter.setFont(self._font(size, font))
        painter.setPen(color)
        label = placed.label
        if kind in ("text", "button", "choice"):
            if chosen and kind != "text":
                label = f"›  {label}  ‹"
            painter.drawText(QRectF(box.x() - 200, box.y(), box.width() + 400, box.height()),
                             Qt.AlignmentFlag.AlignCenter, label)
            return
        left = box.x() + (menus.CHECK_SIZE + menus.CHECK_GAP if kind == "checkbox" else 0)
        painter.drawText(QRectF(left, box.y(), box.width(), box.height()),
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, label)
        cy = box.center().y()
        if kind == "slider":
            bar = QRectF(box.right() - menus.SLIDER_WIDTH, cy - menus.SLIDER_HEIGHT / 2,
                         menus.SLIDER_WIDTH, menus.SLIDER_HEIGHT)
            painter.fillRect(bar, _qcolor((255, 255, 255, 60)))
            painter.fillRect(bar, color)
        elif kind == "checkbox":
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(QRectF(box.x(), cy - menus.CHECK_SIZE / 2, menus.CHECK_SIZE,
                                    menus.CHECK_SIZE))
