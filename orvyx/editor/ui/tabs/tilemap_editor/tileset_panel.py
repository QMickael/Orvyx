"""
tileset_panel.py
════════════════
Panneau de sélection du tileset dans TileMapEd.

• TilesetView   — widget de rendu + sélection de tuile(s)
• TilesetPanel  — panneau ancrable (OrvyxDockWidget) : un onglet par tileset,
                  actions importer / supprimer dans l'en-tête ; en bas, la
                  tuile choisie peut être rendue **solide** (un mur sous elle,
                  voir orvyx.core.solid_tiles), les tuiles solides sont marquées

Couleurs : rôles du ThemeManager ; le panneau suit le thème et la langue seul.
"""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QHBoxLayout, QInputDialog, QLabel, QMessageBox, QScrollArea, QSpinBox,
    QTabWidget,
    QVBoxLayout, QWidget,
)

from orvyx.core import levels, solid_tiles, surfaces
from orvyx.editor.ui.common.metrics import Spacing

from orvyx.editor.i18n import QT_TRANSLATE_NOOP, translate
from orvyx.editor.ui.common.dock import OrvyxDockWidget
from orvyx.editor.ui.common.theme_manager import ThemeManager

if TYPE_CHECKING:
    from orvyx.core.tilemap import TilemapDocument, TilesetRef


#: Surfaces proposées pour une tuile : clé → libellé (voir :mod:`orvyx.core.surfaces`).
SURFACE_PRESETS = (
    ("road",   QT_TRANSLATE_NOOP("TileMapEd", "Road")),
    ("grass",  QT_TRANSLATE_NOOP("TileMapEd", "Grass (slower)")),
    ("sand",   QT_TRANSLATE_NOOP("TileMapEd", "Sand (slower, slides)")),
    ("mud",    QT_TRANSLATE_NOOP("TileMapEd", "Mud (much slower)")),
    ("ice",    QT_TRANSLATE_NOOP("TileMapEd", "Ice (slides)")),
    ("custom", QT_TRANSLATE_NOOP("TileMapEd", "Custom (Tiled properties)")),
)
SURFACES = {"road": None, "grass": surfaces.GRASS, "sand": surfaces.SAND, "mud": surfaces.MUD,
            "ice": surfaces.ICE, "custom": None}


def surface_index(found) -> int:
    """Rang dans :data:`SURFACE_PRESETS` de la surface ``found`` d'une tuile."""
    if found is None:
        return 0
    for i, (key, _label) in enumerate(SURFACE_PRESETS):
        if key not in ("road", "custom") and SURFACES[key] == found:
            return i
    return len(SURFACE_PRESETS) - 1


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

    def __init__(self, parent=None):
        super().__init__(parent)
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
        """Affiche le jeu de tuiles ``ts`` (image relative à ``base_path``)."""
        self._ts = ts
        img_path = ts.image
        if base_path and not img_path.startswith("/"):
            img_path = str(base_path / img_path)
        self._pixmap = QPixmap(img_path)
        if self._pixmap.isNull():
            self._pixmap = None
        elif (ts.image_width, ts.image_height) != (self._pixmap.width(), self._pixmap.height()):
            # Image agrandie (tuiles ajoutées) : le nombre de tuiles suit l'image.
            ts.image_width, ts.image_height = self._pixmap.width(), self._pixmap.height()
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
        """Qt : image du jeu, grille, tuile survolée et sélection."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)

        t = ThemeManager.instance()
        if self._pixmap is None or self._ts is None:
            painter.fillRect(self.rect(), t.get_color("window.bg"))
            painter.setPen(t.get_color("text.dim"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter,
                             translate("TileMapEd", "No tileset\nloaded"))
            return

        def ink(alpha: int) -> QColor:
            c = t.get_color("canvas.ink")
            c.setAlpha(alpha)
            return c

        tw = self._ts.tile_width  * self._zoom
        th = self._ts.tile_height * self._zoom

        # Image complète zoomée
        painter.drawPixmap(self.rect(), self._pixmap)

        # Grille
        pen = QPen(ink(30))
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

        # Tuiles solides : un coin hachuré
        solid = t.get_color("scene.collider")
        for local in range(self._ts.tile_count):
            if solid_tiles.solidity(self._ts, local) <= 0.0:
                continue
            col, row = local % max(1, cols), local // max(1, cols)
            size = max(6, int(min(tw, th) / 4))
            corner = QRect(int((col + 1) * tw) - size - 1, int(row * th) + 1, size, size)
            painter.fillRect(corner, solid)

        # Tuiles qui ont une surface (course) : un coin bas-gauche
        ground = t.get_color("warning")
        for local in range(self._ts.tile_count):
            if surfaces.surface(self._ts, local) is None:
                continue
            col, row = local % max(1, cols), local // max(1, cols)
            size = max(6, int(min(tw, th) / 4))
            painter.fillRect(QRect(int(col * tw) + 1, int((row + 1) * th) - size - 1, size, size),
                             ground)

        # Tuiles d'eau : un coin bas-droit bleu
        water = t.get_color("info")
        for local in range(self._ts.tile_count):
            if not solid_tiles.is_water(self._ts, local):
                continue
            col, row = local % max(1, cols), local // max(1, cols)
            size = max(6, int(min(tw, th) / 4))
            painter.fillRect(QRect(int((col + 1) * tw) - size - 1, int((row + 1) * th) - size - 1,
                                   size, size), water)

        # Hover
        if self._hover_tx >= 0:
            rx = int(self._hover_tx * tw)
            ry = int(self._hover_ty * th)
            painter.fillRect(QRect(rx, ry, int(tw), int(th)), ink(20))

        # Sélection
        sel = self._sel_rect()
        if sel:
            rx = int(sel.x()      * tw)
            ry = int(sel.y()      * th)
            rw = int(sel.width()  * tw)
            rh = int(sel.height() * th)
            accent = t.get_color("accent")
            painter.setPen(QPen(accent, 2))
            fill = QColor(accent)
            fill.setAlpha(40)
            painter.setBrush(fill)
            painter.drawRect(QRect(rx, ry, rw, rh))

    # ── souris ────────────────────────────────────────────────────────────

    def mousePressEvent(self, event: QMouseEvent) -> None:
        """Qt : commence la sélection d'une tuile (ou d'un motif en glissant)."""
        if event.button() == Qt.MouseButton.LeftButton and self._ts:
            tx, ty = self._widget_to_tile(int(event.position().x()),
                                          int(event.position().y()))
            self._sel_start = (tx, ty)
            self._sel_end   = (tx, ty)
            self._dragging  = True
            self._emit_selection()
            self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        """Qt : tuile survolée ; agrandit la sélection pendant un glissé."""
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
        """Qt : termine la sélection."""
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = False

    def leaveEvent(self, event) -> None:
        """Qt : plus de tuile survolée."""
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

class TilesetPanel(OrvyxDockWidget):
    """
    Panneau ancrable : un onglet par tileset, actions d'import / suppression.
    Relaie tile_selected et stamp_selected depuis TilesetView.
    """

    tile_selected  = Signal(int)
    stamp_selected = Signal(list)
    #: Le jeu de tuiles affiché a changé (onglet, document).
    current_changed = Signal()
    #: Une tuile a été rendue solide ou ne l'est plus (annulable).
    edited = Signal()

    def __init__(self, app, parent=None):
        self.app  = app
        self.selected_gid = 0               # dernière tuile choisie (0 : aucune)
        self._doc: "TilemapDocument | None" = None
        self._views: list[TilesetView] = []
        self._content: QWidget | None = None
        super().__init__("tilemap.tilesets", QT_TRANSLATE_NOOP("TileMapEd", "Tilesets"), parent,
                         tr_context="TileMapEd", floatable=True, movable=True)

        self.add_title_action("tileset.add", QT_TRANSLATE_NOOP("TileMapEd", "Add a tileset (PNG)"),
                              "list.add", self._on_add_tileset)
        self.add_title_action("tileset.delete",
                              QT_TRANSLATE_NOOP("TileMapEd", "Delete active tileset"),
                              "list.remove", self._on_del_tileset)

        self._content = QWidget()
        self._content.setObjectName("tilesets_content")
        lo = QVBoxLayout(self._content)
        lo.setContentsMargins(0, 0, 0, 0)
        lo.setSpacing(0)

        self._tabs = QTabWidget()
        self._tabs.setTabPosition(QTabWidget.TabPosition.North)
        self._tabs.setMovable(False)
        self._tabs.setDocumentMode(True)
        self._tabs.currentChanged.connect(self._on_tab_changed)
        lo.addWidget(self._tabs, 1)

        solid_row = QHBoxLayout()
        solid_row.setContentsMargins(Spacing.SM, Spacing.XS, Spacing.SM, Spacing.XS)
        self.solid_check = QCheckBox()
        self.solid_size = QSpinBox()
        self.solid_size.setRange(5, 100)
        self.solid_size.setSingleStep(5)
        self.solid_size.setSuffix(" %")
        self.solid_check.toggled.connect(self._on_solid_edited)
        self.solid_size.valueChanged.connect(self._on_solid_edited)
        solid_row.addWidget(self.solid_check)
        solid_row.addWidget(self.solid_size)
        self.cliff_label = QLabel()
        self.cliff_size = QSpinBox()
        self.cliff_size.setRange(0, solid_tiles.MAX_CLIFF)
        self.cliff_size.setSingleStep(4)
        self.cliff_size.setSuffix(" px")
        self.cliff_size.valueChanged.connect(self._on_cliff_edited)
        solid_row.addWidget(self.cliff_label)
        solid_row.addWidget(self.cliff_size)
        self.stairs_check = QCheckBox()
        self.stairs_check.toggled.connect(self._on_stairs_edited)
        solid_row.addWidget(self.stairs_check)
        self.water_check = QCheckBox()
        self.water_check.toggled.connect(self._on_water_edited)
        solid_row.addWidget(self.water_check)
        self.surface_label = QLabel()
        self.surface_combo = QComboBox()
        for key, _label in SURFACE_PRESETS:
            self.surface_combo.addItem("", key)
        self.surface_combo.currentIndexChanged.connect(self._on_surface_edited)
        solid_row.addStretch(1)
        lo.addLayout(solid_row)
        surface_row = QHBoxLayout()
        surface_row.setContentsMargins(Spacing.SM, 0, Spacing.SM, Spacing.XS)
        surface_row.addWidget(self.surface_label)
        surface_row.addWidget(self.surface_combo, 1)
        lo.addLayout(surface_row)
        self._solid_busy = False
        self.setWidget(self._content)

        self._update_actions()
        self._apply_theme()
        self._retranslate()                 # le parent l'a appelé avant les réglages

    # ── thème / langue ────────────────────────────────────────────────────

    def _apply_theme(self) -> None:
        super()._apply_theme()
        if self._content is None:          # appelé par le constructeur parent
            return
        t = self.theme
        self._content.setStyleSheet(f"""
            QWidget#tilesets_content {{ background: {t.get_css("window.bg")}; }}
            QTabWidget::pane {{ border: none; }}
            QTabBar::tab {{
                background: {t.get_css("surface")}; color: {t.get_css("text.secondary")};
                padding: 4px 12px; border: none;
                border-right: 1px solid {t.get_css("border")};
            }}
            QTabBar::tab:selected {{ background: {t.get_css("window.bg")}; color: {t.get_css("text")}; }}
            QTabBar::tab:hover    {{ color: {t.get_css("text")}; }}
            QScrollArea {{ border: none; background: {t.get_css("window.bg")}; }}
        """)
        for view in self._views:
            view.update()

    def _retranslate(self) -> None:
        super()._retranslate()
        if self._content is not None:
            self.solid_check.setText(translate("TileMapEd", "Solid"))
            self.solid_check.setToolTip(translate(
                "TileMapEd", "The chosen tile blocks the way: painting it is enough, "
                "no wall to draw under it."))
            self.solid_size.setToolTip(translate(
                "TileMapEd", "Footprint: the side of the wall, centred in the cell "
                "(100 %: the whole cell; less: a tree trunk)."))
            self.cliff_label.setText(translate("TileMapEd", "Top"))
            tip = translate(
                "TileMapEd", "Cliff or tall wall: how many pixels above its cell the top "
                "of the chosen tile is drawn. The wall goes on under that top, so nobody "
                "stands behind it looking as if walking on it (0: a flat tile).")
            self.cliff_label.setToolTip(tip)
            self.cliff_size.setToolTip(tip)
            self.surface_label.setText(translate("TileMapEd", "Surface"))
            self.surface_combo.setToolTip(translate(
                "TileMapEd", "What the chosen tile does to vehicles: grass and mud slow "
                "them down, ice makes them slide."))
            for i, (_key, label) in enumerate(SURFACE_PRESETS):
                self.surface_combo.setItemText(i, translate("TileMapEd", label))
            self.stairs_check.setText(translate("TileMapEd", "Stairs"))
            self.stairs_check.setToolTip(translate(
                "TileMapEd", "The chosen tile is a staircase: it links the level of its "
                "layer to the one above (layer menu: Level)."))
            self.water_check.setText(translate("TileMapEd", "Water"))
            self.water_check.setToolTip(translate(
                "TileMapEd", "The chosen tile is water: boats sail on it, fish and "
                "docks need it (strategy). Make it solid too, so walkers stay out."))
        for view in self._views:
            view.update()  # redessine « Aucun tileset chargé » si pertinent

    def apply_theme(self, theme_name: str | None = None) -> None:
        """Compatibilité : le panneau suit déjà le ThemeManager tout seul."""
        self._apply_theme()

    def _update_actions(self) -> None:
        self.title_action("tileset.add").setEnabled(self._doc is not None)
        self.title_action("tileset.delete").setEnabled(len(self._views) > 0)
        self.refresh_solid()

    # ── tuiles solides ────────────────────────────────────────────────────

    def refresh_solid(self) -> None:
        """Remet le réglage « Solide » sur la tuile choisie (après une
        annulation, un changement de tuile ou de jeu)."""
        if self._content is None:
            return
        ts, local = self.current_tileset(), self.selected_local()
        value = solid_tiles.solidity(ts, local) if ts is not None and local is not None else 0.0
        self._solid_busy = True
        self.solid_check.setEnabled(local is not None)
        self.solid_check.setChecked(value > 0.0)
        self.solid_size.setValue(round(value * 100) if value > 0.0 else 100)
        self.solid_size.setEnabled(value > 0.0)
        self.cliff_size.setEnabled(local is not None)
        self.cliff_size.setValue(solid_tiles.cliff_height(ts, local)
                                 if ts is not None and local is not None else 0)
        found = surfaces.surface(ts, local) if ts is not None and local is not None else None
        self.surface_combo.setEnabled(local is not None)
        self.surface_combo.setCurrentIndex(surface_index(found))
        self.stairs_check.setEnabled(local is not None)
        self.stairs_check.setChecked(ts is not None and local is not None
                                     and levels.is_stairs(ts, local))
        self.water_check.setEnabled(local is not None)
        self.water_check.setChecked(ts is not None and local is not None
                                    and solid_tiles.is_water(ts, local))
        self._solid_busy = False
        for view in self._views:
            view.update()

    def set_solid(self, value: float) -> bool:
        """Rend la tuile choisie solide (``value`` : 1 = toute la case, 0 = pas
        solide) ; annulable. ``False`` si aucune tuile n'est choisie."""
        ts, local = self.current_tileset(), self.selected_local()
        if ts is None or local is None:
            return False
        self._doc.set_tile_solidity(ts, local, value)
        self.refresh_solid()
        self.edited.emit()
        return True

    def _on_solid_edited(self, *_args) -> None:
        if self._solid_busy:
            return
        self.set_solid(self.solid_size.value() / 100 if self.solid_check.isChecked() else 0.0)

    def set_cliff(self, height: int) -> bool:
        """Règle la hauteur du dessus de la tuile choisie (une falaise : elle
        devient aussi solide) ; annulable. ``False`` sans tuile choisie."""
        ts, local = self.current_tileset(), self.selected_local()
        if ts is None or local is None:
            return False
        if height > 0 and solid_tiles.solidity(ts, local) < 1.0:
            self._doc.set_tile_solidity(ts, local, 1.0)      # le prolongement suit un mur plein
        self._doc.set_tile_cliff(ts, local, height)
        self.refresh_solid()
        self.edited.emit()
        return True

    def _on_cliff_edited(self, value: int) -> None:
        if not self._solid_busy:
            self.set_cliff(value)

    def set_surface(self, key: str) -> bool:
        """Donne à la tuile choisie la surface ``key`` de :data:`SURFACE_PRESETS`
        (``"road"`` : aucune) ; annulable. ``False`` sans tuile choisie."""
        ts, local = self.current_tileset(), self.selected_local()
        if ts is None or local is None or key not in SURFACES:
            return False
        if key == "custom":                          # réglée à la main dans Tiled : gardée
            return False
        self._doc.set_tile_surface(ts, local, SURFACES[key])
        self.refresh_solid()
        self.edited.emit()
        return True

    def _on_surface_edited(self, index: int) -> None:
        if not self._solid_busy and index >= 0:
            self.set_surface(self.surface_combo.itemData(index))

    def set_stairs(self, stairs: bool) -> bool:
        """Fait de la tuile choisie un escalier ou non (voir
        :mod:`orvyx.core.levels`) ; annulable. ``False`` sans tuile choisie."""
        ts, local = self.current_tileset(), self.selected_local()
        if ts is None or local is None:
            return False
        self._doc.set_tile_stairs(ts, local, stairs)
        self.refresh_solid()
        self.edited.emit()
        return True

    def _on_stairs_edited(self, checked: bool) -> None:
        if not self._solid_busy:
            self.set_stairs(checked)

    def set_water(self, water: bool) -> bool:
        """Fait de la tuile choisie de l'eau ou non (les bateaux y naviguent) ;
        annulable. ``False`` sans tuile choisie."""
        ts, local = self.current_tileset(), self.selected_local()
        if ts is None or local is None:
            return False
        self._doc.set_tile_water(ts, local, water)
        self.refresh_solid()
        self.edited.emit()
        return True

    def _on_water_edited(self, checked: bool) -> None:
        if not self._solid_busy:
            self.set_water(checked)

    # ── document ──────────────────────────────────────────────────────────

    def set_document(self, doc: "TilemapDocument") -> None:
        """Affiche les jeux de tuiles de ``doc``."""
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
        self._update_actions()
        self.current_changed.emit()

    def _add_tab_for_tileset(self, ts: "TilesetRef",
                              base: Path | None = None) -> TilesetView:
        view = TilesetView()
        view.set_tileset(ts, base)
        view.tile_selected.connect(self._on_tile_selected)
        view.stamp_selected.connect(self.stamp_selected.emit)

        scroll = QScrollArea()
        scroll.setWidget(view)
        scroll.setWidgetResizable(False)
        scroll.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)

        self._tabs.addTab(scroll, ts.name or translate("TileMapEd", "Tileset"))
        self._views.append(view)
        return view

    # ── slots ─────────────────────────────────────────────────────────────

    def _on_tab_changed(self, idx: int) -> None:
        self.refresh_solid()
        self.current_changed.emit()

    def _on_tile_selected(self, gid: int) -> None:
        self.selected_gid = gid
        self.refresh_solid()
        self.tile_selected.emit(gid)

    def current_tileset(self):
        """Le jeu de tuiles affiché (``None`` : aucun)."""
        idx = self._tabs.currentIndex()
        if self._doc is None or not 0 <= idx < len(self._doc.tilesets):
            return None
        return self._doc.tilesets[idx]

    def selected_local(self) -> int | None:
        """Numéro, dans le jeu affiché, de la tuile choisie (``None`` : aucune)."""
        ts = self.current_tileset()
        if ts is None or not self.selected_gid or self._doc.tileset_for_gid(self.selected_gid) is not ts:
            return None
        return ts.gid_to_local(self.selected_gid)

    def _on_add_tileset(self) -> None:
        if self._doc is None:
            return
        path = self.app.file_manager.open_file(
            self, translate("TileMapEd", "Import a PNG tileset"),
            translate("TileMapEd", "Images (*.png *.jpg *.bmp *.gif)"), kind="tileset")
        if not path:
            return

        pm = QPixmap(path)
        if pm.isNull():
            QMessageBox.warning(self,
                translate("TileMapEd", "Error"),
                translate("TileMapEd", "Could not load the image."))
            return

        # Taille de tuile
        tw, ok = QInputDialog.getInt(
            self, translate("TileMapEd", "Tile size"),
            translate("TileMapEd", "Tile width (px):"),
            self._doc.tile_width, 1, 512, 1
        )
        if not ok:
            return
        th, ok = QInputDialog.getInt(
            self, translate("TileMapEd", "Tile size"),
            translate("TileMapEd", "Tile height (px):"),
            self._doc.tile_height, 1, 512, 1
        )
        if not ok:
            return

        name = Path(path).stem

        from orvyx.core.tilemap import TilesetRef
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
        self._add_tab_for_tileset(ts, base)
        self._tabs.setCurrentIndex(self._tabs.count() - 1)
        self._update_actions()

    def _on_del_tileset(self) -> None:
        if self._doc is None or not self._views:
            return
        idx = self._tabs.currentIndex()
        if idx < 0:
            return
        name = self._doc.tilesets[idx].name if idx < len(self._doc.tilesets) else "?"
        ret  = QMessageBox.question(
            self, translate("TileMapEd", "Delete tileset"),
            translate("TileMapEd", "Delete « {name} »? Tiles from this source will be lost.").format(name=name),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if ret != QMessageBox.StandardButton.Yes:
            return

        del self._doc.tilesets[idx]
        self._views.pop(idx)
        self._tabs.removeTab(idx)
        self._doc._mark_modified()
        self._update_actions()
        self.current_changed.emit()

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
            self.selected_gid = gid
            self._tabs.setCurrentIndex(idx)
            self._views[idx].select_gid(gid)
            self.refresh_solid()