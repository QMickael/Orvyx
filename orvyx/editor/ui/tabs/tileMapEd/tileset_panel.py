"""
tileset_panel.py
════════════════
Panneau de sélection du tileset dans TileMapEd.

• TilesetView   — widget de rendu + sélection de tuile(s)
• TilesetPanel  — conteneur avec onglets tilesets + boutons import/suppr
"""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QScrollArea,
    QPushButton, QLabel, QTabBar, QTabWidget, QSizePolicy,
    QFileDialog, QInputDialog, QMessageBox, QFrame,
)
from PySide6.QtGui import (
    QPainter, QPixmap, QColor, QPen, QBrush, QMouseEvent,
)
from PySide6.QtCore import (
    Qt, QRect, QSize, Signal, QPoint,
)

from orvyx.editor.ui.theme import get_editor_theme, icon_color

if TYPE_CHECKING:
    from orvyx.editor.ui.tabs.tileMapEd.tilemap_document import TilemapDocument, AnyLayer, TileLayer, ObjectLayer, ImageLayer


# ══════════════════════════════════════════════════════════════════════════════
#  VUE TILESET
# ══════════════════════════════════════════════════════════════════════════════

class TilesetView(QWidget):
    """
    Affiche l'image d'un tileset et permet de sélectionner une ou plusieurs tuiles.
    Émet tile_selected(gid) pour une tuile unique, stamp_selected(stamp) pour multi.
    """
    tile_selected  = Signal(int)              # GID unique
    stamp_selected = Signal(list)             # list[list[int]]

    def __init__(self, i18n, parent=None):
        super().__init__(parent)
        self.i18n = i18n
        self.setMouseTracking(True)
        self._ts:      "TilesetRef | None" = None
        self._pixmap:  QPixmap | None      = None
        self._zoom:    float = 2.0           # zoom d'affichage du tileset
        self._hover_tx: int = -1
        self._hover_ty: int = -1

        # Sélection
        self._sel_start: tuple[int,int] | None = None
        self._sel_end:   tuple[int,int] | None = None
        self._dragging:  bool = False

        self.setMinimumHeight(80)

    # ── chargement ────────────────────────────────────────────────────────

    def set_tileset(self, ts: "TilesetRef", base_path: Path | None = None) -> None:
        self._ts = ts
        img_path = ts.image
        if base_path and not img_path.startswith("/"):
            img_path = str(base_path / img_path)
        self._pixmap = QPixmap(img_path)
        if self._pixmap.isNull():
            self._pixmap = None
        self._sel_start = None
        self._sel_end   = None
        self._update_size()
        self.update()

    def _update_size(self) -> None:
        if self._ts is None:
            self.setMinimumSize(80, 80)
            return
        cols = max(1, self._ts.columns)
        rows = max(1, self._ts.tile_count // max(1, cols))
        w = int(cols * self._ts.tile_width  * self._zoom)
        h = int(rows * self._ts.tile_height * self._zoom)
        self.setMinimumSize(w, h)
        self.setFixedSize(w, h)

    # ── coordonnées ───────────────────────────────────────────────────────

    def _widget_to_tile(self, wx: int, wy: int) -> tuple[int, int]:
        if self._ts is None:
            return -1, -1
        tw = self._ts.tile_width  * self._zoom
        th = self._ts.tile_height * self._zoom
        return int(wx / tw), int(wy / th)

    def _sel_rect(self) -> QRect | None:
        if self._sel_start is None or self._sel_end is None:
            return None
        x0 = min(self._sel_start[0], self._sel_end[0])
        y0 = min(self._sel_start[1], self._sel_end[1])
        x1 = max(self._sel_start[0], self._sel_end[0])
        y1 = max(self._sel_start[1], self._sel_end[1])
        return QRect(x0, y0, x1 - x0 + 1, y1 - y0 + 1)

    # ── rendu ─────────────────────────────────────────────────────────────

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)

        if self._pixmap is None or self._ts is None:
            painter.fillRect(self.rect(), QColor("#1e1e2e"))
            painter.setPen(QColor("#555565"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter,
                             self.i18n.t("tilemapEd.tileset.noTileset"))
            return

        tw = self._ts.tile_width  * self._zoom
        th = self._ts.tile_height * self._zoom

        # Image complète zoomée
        painter.drawPixmap(self.rect(), self._pixmap)

        # Grille
        pen = QPen(QColor(255, 255, 255, 30))
        pen.setWidth(0)
        painter.setPen(pen)
        cols = self._ts.columns
        rows = (self._ts.tile_count + cols - 1) // max(1, cols)
        for col in range(cols + 1):
            x = col * tw
            painter.drawLine(QPoint(int(x), 0), QPoint(int(x), self.height()))
        for row in range(rows + 1):
            y = row * th
            painter.drawLine(QPoint(0, int(y)), QPoint(self.width(), int(y)))

        # Hover
        if self._hover_tx >= 0:
            rx = int(self._hover_tx * tw)
            ry = int(self._hover_ty * th)
            painter.fillRect(QRect(rx, ry, int(tw), int(th)),
                             QColor(255, 255, 255, 20))

        # Sélection
        sel = self._sel_rect()
        if sel:
            rx = int(sel.x()      * tw)
            ry = int(sel.y()      * th)
            rw = int(sel.width()  * tw)
            rh = int(sel.height() * th)
            painter.setPen(QPen(QColor("#61afef"), 2))
            painter.setBrush(QColor(97, 175, 239, 40))
            painter.drawRect(QRect(rx, ry, rw, rh))

    # ── souris ────────────────────────────────────────────────────────────

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._ts:
            tx, ty = self._widget_to_tile(int(event.position().x()),
                                          int(event.position().y()))
            self._sel_start = (tx, ty)
            self._sel_end   = (tx, ty)
            self._dragging  = True
            self._emit_selection()
            self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._ts is None:
            return
        tx, ty = self._widget_to_tile(int(event.position().x()),
                                      int(event.position().y()))
        self._hover_tx = tx
        self._hover_ty = ty
        if self._dragging:
            self._sel_end = (tx, ty)
            self._emit_selection()
        self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = False

    def leaveEvent(self, event) -> None:
        self._hover_tx = -1
        self._hover_ty = -1
        self.update()

    # ── émission ──────────────────────────────────────────────────────────

    def _emit_selection(self) -> None:
        if self._ts is None or self._sel_start is None:
            return
        sel = self._sel_rect()
        if sel is None:
            return

        cols = self._ts.columns
        if sel.width() == 1 and sel.height() == 1:
            # Tuile unique → GID
            local = sel.y() * cols + sel.x()
            gid   = self._ts.first_gid + local
            self.tile_selected.emit(gid)
        else:
            # Multi → stamp
            stamp: list[list[int]] = []
            for row in range(sel.height()):
                row_data = []
                for col in range(sel.width()):
                    local = (sel.y() + row) * cols + (sel.x() + col)
                    gid   = self._ts.first_gid + local
                    row_data.append(gid)
                stamp.append(row_data)
            self.stamp_selected.emit(stamp)

    def select_gid(self, gid: int) -> None:
        """Sélectionne programmatiquement une tuile par son GID."""
        if self._ts is None:
            return
        local = self._ts.gid_to_local(gid)
        col, row = self._ts.local_to_cell(local)
        self._sel_start = (col, row)
        self._sel_end   = (col, row)
        self.update()


# ══════════════════════════════════════════════════════════════════════════════
#  PANNEAU TILESET COMPLET
# ══════════════════════════════════════════════════════════════════════════════

class TilesetPanel(QWidget):
    """
    Panneau latéral : onglets par tileset + boutons d'ajout/suppression.
    Relaie tile_selected et stamp_selected depuis TilesetView.
    """

    tile_selected  = Signal(int)
    stamp_selected = Signal(list)

    def __init__(self, app, parent=None):
        super().__init__(parent)
        self.app  = app
        self.i18n = app.i18n
        self._doc: "TilemapDocument | None" = None
        self._views: list[TilesetView] = []

        app.signals.language_changed.connect(self._on_language_changed)

        lo = QVBoxLayout(self)
        lo.setContentsMargins(0, 0, 0, 0)
        lo.setSpacing(0)

        # ── Header ────────────────────────────────────────────────────────
        header = QWidget()
        header.setFixedHeight(32)
        hlo = QHBoxLayout(header)
        hlo.setContentsMargins(6, 2, 6, 2)
        hlo.setSpacing(4)
        self._title_lbl = QLabel(self.i18n.t("tilemapEd.tileset.title"))
        self._title_lbl.setStyleSheet("color:#abb2bf;font-size:11px;font-weight:600;")
        hlo.addWidget(self._title_lbl)
        hlo.addStretch()

        self._btn_add = QPushButton("+")
        self._btn_add.setFixedSize(22, 22)
        self._btn_add.setToolTip(self.i18n.t("tilemapEd.tileset.add"))
        self._btn_add.clicked.connect(self._on_add_tileset)

        self._btn_del = QPushButton("−")
        self._btn_del.setFixedSize(22, 22)
        self._btn_del.setToolTip(self.i18n.t("tilemapEd.tileset.delete"))
        self._btn_del.clicked.connect(self._on_del_tileset)

        hlo.addWidget(self._btn_add)
        hlo.addWidget(self._btn_del)
        lo.addWidget(header)

        # ── Séparateur ────────────────────────────────────────────────────
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("color:#2a2a30;")
        lo.addWidget(sep)

        # ── Onglets tilesets ──────────────────────────────────────────────
        self._tabs = QTabWidget()
        self._tabs.setTabPosition(QTabWidget.TabPosition.North)
        self._tabs.setMovable(False)
        self._tabs.setDocumentMode(True)
        self._tabs.currentChanged.connect(self._on_tab_changed)
        lo.addWidget(self._tabs, 1)

        self._apply_theme()

    # ── thème ─────────────────────────────────────────────────────────────

    def _apply_theme(self) -> None:
        et = get_editor_theme(self.app.current_theme)["app"]
        self.setStyleSheet(f"""
            QWidget {{ background:{et['bg']}; }}
            QTabWidget::pane {{ border:none; }}
            QTabBar::tab {{
                background:{et['surface']}; color:{et['fg_dim']};
                padding:4px 12px; font-size:11px;
                border:none; border-right:1px solid {et['border']};
            }}
            QTabBar::tab:selected {{ background:{et['bg']}; color:{et['fg']}; }}
            QTabBar::tab:hover    {{ color:{et['fg']}; }}
            QPushButton {{
                background:{et['surface_alt']}; color:{et['fg_dim']};
                border:1px solid {et['border']}; border-radius:3px;
                font-size:14px;
            }}
            QPushButton:hover {{ background:{et['hover']}; color:{et['fg']}; }}
            QScrollArea {{ border:none; background:{et['bg']}; }}
        """)

    def apply_theme(self, theme_name: str) -> None:
        self._apply_theme()

    # ── thème ─────────────────────────────────────────────────────────────

    def _on_language_changed(self, lang: str) -> None:
        self._title_lbl.setText(self.i18n.t("tilemapEd.tileset.title"))
        self._btn_add.setToolTip(self.i18n.t("tilemapEd.tileset.add"))
        self._btn_del.setToolTip(self.i18n.t("tilemapEd.tileset.delete"))
        for view in self._views:
            view.update()  # redessine "Aucun tileset chargé" si pertinent

    # ── document ──────────────────────────────────────────────────────────

    def set_document(self, doc: "TilemapDocument") -> None:
        self._doc = doc
        self._rebuild_tabs()

    def _rebuild_tabs(self) -> None:
        self._tabs.blockSignals(True)
        while self._tabs.count():
            self._tabs.removeTab(0)
        self._views.clear()

        if self._doc:
            base = self._doc.path.parent if self._doc.path else None
            for ts in self._doc.tilesets:
                self._add_tab_for_tileset(ts, base)

        self._tabs.blockSignals(False)
        self._btn_del.setEnabled(len(self._views) > 0)

    def _add_tab_for_tileset(self, ts: "TilesetRef",
                              base: Path | None = None) -> TilesetView:
        view = TilesetView(self.i18n)
        view.set_tileset(ts, base)
        view.tile_selected.connect(self.tile_selected.emit)
        view.stamp_selected.connect(self.stamp_selected.emit)

        scroll = QScrollArea()
        scroll.setWidget(view)
        scroll.setWidgetResizable(False)
        scroll.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)

        self._tabs.addTab(scroll, ts.name or self.i18n.t("tilemapEd.tileset.defaultName"))
        self._views.append(view)
        return view

    # ── slots ─────────────────────────────────────────────────────────────

    def _on_tab_changed(self, idx: int) -> None:
        pass  # rien de spécial, on pourrait filtrer les tuiles visibles

    def _on_add_tileset(self) -> None:
        if self._doc is None:
            return
        path, _ = QFileDialog.getOpenFileName(
            self, self.i18n.t("tilemapEd.tileset.dialog.import.title"), "",
            self.i18n.t("tilemapEd.tileset.dialog.import.filter")
        )
        if not path:
            return

        pm = QPixmap(path)
        if pm.isNull():
            QMessageBox.warning(self,
                self.i18n.t("tilemapEd.tileset.dialog.loadError.title"),
                self.i18n.t("tilemapEd.tileset.dialog.loadError.text"))
            return

        # Taille de tuile
        tw, ok = QInputDialog.getInt(
            self, self.i18n.t("tilemapEd.tileset.dialog.tileSize.title"),
            self.i18n.t("tilemapEd.tileset.dialog.tileSize.width"),
            self._doc.tile_width, 1, 512, 1
        )
        if not ok:
            return
        th, ok = QInputDialog.getInt(
            self, self.i18n.t("tilemapEd.tileset.dialog.tileSize.title"),
            self.i18n.t("tilemapEd.tileset.dialog.tileSize.height"),
            self._doc.tile_height, 1, 512, 1
        )
        if not ok:
            return

        name = Path(path).stem

        from orvyx.editor.ui.tabs.tileMapEd.tilemap_document import TilesetRef
        ts = TilesetRef(
            first_gid    = 1,
            name         = name,
            image        = path,
            tile_width   = tw,
            tile_height  = th,
            image_width  = pm.width(),
            image_height = pm.height(),
        )
        self._doc.add_tileset(ts)

        base = self._doc.path.parent if self._doc.path else None
        view = self._add_tab_for_tileset(ts, base)
        self._tabs.setCurrentIndex(self._tabs.count() - 1)
        self._btn_del.setEnabled(True)

    def _on_del_tileset(self) -> None:
        if self._doc is None or not self._views:
            return
        idx = self._tabs.currentIndex()
        if idx < 0:
            return
        name = self._doc.tilesets[idx].name if idx < len(self._doc.tilesets) else "?"
        ret  = QMessageBox.question(
            self, self.i18n.t("tilemapEd.tileset.dialog.delete.title"),
            self.i18n.t("tilemapEd.tileset.dialog.delete.text").format(name=name),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if ret != QMessageBox.StandardButton.Yes:
            return

        del self._doc.tilesets[idx]
        self._views.pop(idx)
        self._tabs.removeTab(idx)
        self._btn_del.setEnabled(len(self._views) > 0)

    # ── API publique ──────────────────────────────────────────────────────

    def select_gid(self, gid: int) -> None:
        """Sélectionne la tuile correspondant au GID (feedback eyedropper)."""
        if self._doc is None:
            return
        ts = self._doc.tileset_for_gid(gid)
        if ts is None:
            return
        try:
            idx = self._doc.tilesets.index(ts)
        except ValueError:
            return
        if 0 <= idx < len(self._views):
            self._tabs.setCurrentIndex(idx)
            self._views[idx].select_gid(gid)