"""
layers_panel.py
═══════════════
Panneau de gestion des couches de TileMapEd.

• LayerItem     — ligne de couche (icône type, visibilité, lock, opacité, nom)
• LayersPanel   — liste scrollable + boutons add/del/move
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QScrollArea,
    QPushButton, QLabel, QFrame, QSlider, QSizePolicy,
    QInputDialog, QMenu, QAbstractItemView,
)
from PySide6.QtGui import QColor, QPainter, QFont, QMouseEvent
from PySide6.QtCore import (
    Qt, QSize, Signal, QPoint, QMimeData,
)

from orvyx.editor.ui.theme import get_editor_theme

if TYPE_CHECKING:
    from tilemap_document import TilemapDocument, AnyLayer, TileLayer, ObjectLayer, ImageLayer


# ══════════════════════════════════════════════════════════════════════════════
#  ITEM DE COUCHE
# ══════════════════════════════════════════════════════════════════════════════

class LayerItem(QWidget):
    """
    Représente une couche dans le panneau.
    Signaux : visibility_toggled, lock_toggled, opacity_changed,
              rename_requested, item_clicked.
    """
    visibility_toggled = Signal(int)   # layer_idx
    lock_toggled       = Signal(int)
    opacity_changed    = Signal(int, float)   # (layer_idx, opacity 0-1)
    rename_requested   = Signal(int)
    item_clicked       = Signal(int)

    _ICONS = {
        "tile":   "▦",
        "object": "◎",
        "image":  "🖼",
    }
    _TYPE_COLORS = {
        "tile":   "#89b4fa",
        "object": "#a6e3a1",
        "image":  "#fab387",
    }

    def __init__(self, layer_idx: int, layer: "AnyLayer", parent=None):
        super().__init__(parent)
        self.layer_idx = layer_idx
        self._layer    = layer
        self._active   = False

        self.setFixedHeight(36)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName("layer_item")

        lo = QHBoxLayout(self)
        lo.setContentsMargins(6, 0, 6, 0)
        lo.setSpacing(4)

        # Icône type
        layer_type = self._layer_type()
        self._type_lbl = QLabel(self._ICONS.get(layer_type, "▦"))
        self._type_lbl.setFixedWidth(16)
        self._type_lbl.setStyleSheet(
            f"color:{self._TYPE_COLORS.get(layer_type,'#89b4fa')};font-size:12px;"
        )
        lo.addWidget(self._type_lbl)

        # Bouton visibilité
        self._vis_btn = QPushButton("👁")
        self._vis_btn.setFixedSize(20, 20)
        self._vis_btn.setCheckable(True)
        self._vis_btn.setChecked(layer.visible)
        self._vis_btn.setToolTip(self.i18n.t("tilemapEd.layers.visibility"))
        self._vis_btn.clicked.connect(self._on_vis)
        lo.addWidget(self._vis_btn)

        # Bouton lock
        self._lock_btn = QPushButton("🔓")
        self._lock_btn.setFixedSize(20, 20)
        self._lock_btn.setCheckable(True)
        self._lock_btn.setChecked(getattr(layer, "locked", False))
        self._lock_btn.setToolTip(self.i18n.t("tilemapEd.layers.lock"))
        self._lock_btn.clicked.connect(self._on_lock)
        lo.addWidget(self._lock_btn)

        # Nom
        self._name_lbl = QLabel(layer.name)
        self._name_lbl.setStyleSheet("color:#cdd6f4;font-size:12px;")
        self._name_lbl.setSizePolicy(QSizePolicy.Policy.Expanding,
                                      QSizePolicy.Policy.Preferred)
        lo.addWidget(self._name_lbl, 1)

        # Opacité (slider compact)
        self._opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self._opacity_slider.setRange(0, 100)
        self._opacity_slider.setValue(int(layer.opacity * 100))
        self._opacity_slider.setFixedWidth(56)
        self._opacity_slider.setToolTip(self.i18n.t("tilemapEd.layers.opacity"))
        self._opacity_slider.valueChanged.connect(self._on_opacity)
        lo.addWidget(self._opacity_slider)

        self._apply_style()

    def _layer_type(self) -> str:
        if hasattr(self._layer, "data"):    return "tile"
        if hasattr(self._layer, "objects"): return "object"
        return "image"

    def _apply_style(self) -> None:
        active_bg = "#2a2a3d" if self._active else "transparent"
        border    = "border-left:3px solid #7aa2f7;" if self._active else "border-left:3px solid transparent;"
        self.setStyleSheet(f"""
            QWidget#layer_item {{
                background:{active_bg};
                {border}
            }}
            QWidget#layer_item:hover {{
                background:#252530;
            }}
            QPushButton {{
                background:transparent;
                border:none;
                font-size:13px;
                padding:0;
            }}
            QPushButton:hover {{ background:rgba(255,255,255,0.08); border-radius:3px; }}
            QPushButton:checked {{ opacity:0.3; }}
            QSlider::groove:horizontal {{
                background:#313244; height:3px; border-radius:2px;
            }}
            QSlider::handle:horizontal {{
                background:#7aa2f7; width:8px; height:8px;
                border-radius:4px; margin:-3px 0;
            }}
            QSlider::sub-page:horizontal {{
                background:#7aa2f7; border-radius:2px;
            }}
        """)

    def set_active(self, v: bool) -> None:
        self._active = v
        self._apply_style()

    def refresh(self) -> None:
        self._name_lbl.setText(self._layer.name)
        self._vis_btn.setChecked(self._layer.visible)
        self._lock_btn.setChecked(getattr(self._layer, "locked", False))
        self._opacity_slider.setValue(int(self._layer.opacity * 100))

    # ── slots ──────────────────────────────────────────────────────────────

    def _on_vis(self, checked: bool) -> None:
        self._layer.visible = checked
        self._vis_btn.setText("👁" if checked else "🚫")
        self.visibility_toggled.emit(self.layer_idx)

    def _on_lock(self, checked: bool) -> None:
        if hasattr(self._layer, "locked"):
            self._layer.locked = checked
        self._lock_btn.setText("🔒" if checked else "🔓")
        self.lock_toggled.emit(self.layer_idx)

    def _on_opacity(self, val: int) -> None:
        self._layer.opacity = val / 100.0
        self.opacity_changed.emit(self.layer_idx, val / 100.0)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        self.item_clicked.emit(self.layer_idx)
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        self.rename_requested.emit(self.layer_idx)
        super().mouseDoubleClickEvent(event)

    def contextMenuEvent(self, event) -> None:
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu { background:#21252b; color:#abb2bf;
                    border:1px solid rgba(255,255,255,0.1);
                    border-radius:6px; padding:4px 0; font-size:12px; }
            QMenu::item { padding:5px 20px 5px 10px; }
            QMenu::item:selected { background:rgba(97,175,239,0.2); color:#61afef; }
        """)
        act_rename = menu.addAction("✏️  " + self.i18n.t("tilemapEd.layers.contextRename"))
        act_dup    = menu.addAction("📋  " + self.i18n.t("tilemapEd.layers.contextDuplicate"))
        menu.addSeparator()
        act_del    = menu.addAction("🗑  " + self.i18n.t("tilemapEd.layers.contextDelete"))
        action = menu.exec(self.mapToGlobal(event.pos()))
        if action is act_rename:
            self.rename_requested.emit(self.layer_idx)
        elif action is act_dup:
            # Signale via le parent
            p = self.parent()
            while p and not isinstance(p, LayersPanel):
                p = p.parent()
            if isinstance(p, LayersPanel):
                p._on_duplicate_layer(self.layer_idx)
        elif action is act_del:
            p = self.parent()
            while p and not isinstance(p, LayersPanel):
                p = p.parent()
            if isinstance(p, LayersPanel):
                p._on_del_layer(self.layer_idx)


# ══════════════════════════════════════════════════════════════════════════════
#  PANNEAU LAYERS
# ══════════════════════════════════════════════════════════════════════════════

class LayersPanel(QWidget):
    """
    Panneau complet de gestion des couches.
    Signaux : layer_selected(idx), layers_changed()
    """

    layer_selected = Signal(int)
    layers_changed = Signal()   # ajout / suppression / réordonnement

    def __init__(self, app, parent=None):
        super().__init__(parent)
        self.app  = app
        self.i18n = app.i18n
        self._doc: "TilemapDocument | None" = None
        self._active_idx = 0
        self._items: list[LayerItem] = []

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
        self._title_lbl = QLabel(self.i18n.t("tilemapEd.layers.title"))
        self._title_lbl.setStyleSheet("color:#abb2bf;font-size:11px;font-weight:600;")
        hlo.addWidget(self._title_lbl)
        hlo.addStretch()

        # Boutons d'action
        self._btn_up = QPushButton("▲")
        self._btn_up.setFixedSize(22, 22)
        self._btn_up.setToolTip(self.i18n.t("tilemapEd.layers.moveUp"))
        self._btn_up.clicked.connect(self._on_move_up)
        hlo.addWidget(self._btn_up)

        self._btn_down = QPushButton("▼")
        self._btn_down.setFixedSize(22, 22)
        self._btn_down.setToolTip(self.i18n.t("tilemapEd.layers.moveDown"))
        self._btn_down.clicked.connect(self._on_move_down)
        hlo.addWidget(self._btn_down)

        self._btn_add = QPushButton("+")
        self._btn_add.setFixedSize(22, 22)
        self._btn_add.setToolTip(self.i18n.t("tilemapEd.layers.add"))
        self._btn_add.clicked.connect(self._on_add_menu)
        hlo.addWidget(self._btn_add)

        self._btn_del = QPushButton("−")
        self._btn_del.setFixedSize(22, 22)
        self._btn_del.setToolTip(self.i18n.t("tilemapEd.layers.delete"))
        self._btn_del.clicked.connect(lambda: self._on_del_layer(self._active_idx))
        hlo.addWidget(self._btn_del)

        lo.addWidget(header)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("color:#2a2a30;")
        lo.addWidget(sep)

        # ── Zone scrollable ────────────────────────────────────────────────
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self._container = QWidget()
        self._vlo = QVBoxLayout(self._container)
        self._vlo.setContentsMargins(0, 0, 0, 0)
        self._vlo.setSpacing(0)
        self._vlo.addStretch()

        self._scroll.setWidget(self._container)
        lo.addWidget(self._scroll, 1)

        self._apply_style()

    # ── style ──────────────────────────────────────────────────────────────

    def _apply_style(self) -> None:
        et = get_editor_theme(self.app.current_theme)["app"]
        self.setStyleSheet(f"""
            QWidget {{ background:{et['bg']}; }}
            QScrollArea {{ background:{et['bg']}; border:none; }}
            QPushButton {{
                background:{et['surface_alt']}; color:{et['fg_dim']};
                border:1px solid {et['border']}; border-radius:3px;
                font-size:12px;
            }}
            QPushButton:hover {{ background:{et['hover']}; color:{et['fg']}; }}
        """)

    def apply_theme(self, theme_name: str) -> None:
        self._apply_style()

    # ── Langue ──────────────────────────────────────────────────────────────

    def _on_language_changed(self, lang: str) -> None:
        self._title_lbl.setText(self.i18n.t("tilemapEd.layers.title"))
        self._btn_up.setToolTip(self.i18n.t("tilemapEd.layers.moveUp"))
        self._btn_down.setToolTip(self.i18n.t("tilemapEd.layers.moveDown"))
        self._btn_add.setToolTip(self.i18n.t("tilemapEd.layers.add"))
        self._btn_del.setToolTip(self.i18n.t("tilemapEd.layers.delete"))
        for item in self._items:
            item._vis_btn.setToolTip(self.i18n.t("tilemapEd.layers.visibility"))
            item._lock_btn.setToolTip(self.i18n.t("tilemapEd.layers.lock"))
            item._opacity_slider.setToolTip(self.i18n.t("tilemapEd.layers.opacity"))

    # ── document ───────────────────────────────────────────────────────────

    def set_document(self, doc: "TilemapDocument") -> None:
        self._doc = doc
        self._active_idx = 0
        self._rebuild()

    def _rebuild(self) -> None:
        # Retirer tous les items existants
        item = LayerItem(idx, layer, self.i18n, self._container)
        for item in self._items:
            self._vlo.removeWidget(item)
            item.deleteLater()
        self._items.clear()

        if self._doc is None:
            return

        # Les couches sont affichées du haut vers le bas (index 0 = sommet visuel)
        # On les affiche en ordre inversé : couche 0 en haut de liste
        for idx, layer in enumerate(self._doc.layers):
            item = LayerItem(idx, layer, self.i18n, self._container)
            item.visibility_toggled.connect(lambda i: self.layers_changed.emit())
            item.lock_toggled.connect(lambda i: self.layers_changed.emit())
            item.opacity_changed.connect(lambda i, v: self.layers_changed.emit())
            item.rename_requested.connect(self._on_rename)
            item.item_clicked.connect(self._select)
            self._vlo.insertWidget(idx, item)
            self._items.append(item)

        self._select(min(self._active_idx, max(0, len(self._items) - 1)))
        self._btn_del.setEnabled(len(self._items) > 1)

    # ── sélection ──────────────────────────────────────────────────────────

    def _select(self, idx: int) -> None:
        self._active_idx = idx
        for i, item in enumerate(self._items):
            item.set_active(i == idx)
        self.layer_selected.emit(idx)

    def set_active_layer(self, idx: int) -> None:
        if 0 <= idx < len(self._items):
            self._select(idx)

    # ── actions ────────────────────────────────────────────────────────────

    def _on_add_menu(self) -> None:
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu { background:#21252b; color:#abb2bf;
                    border:1px solid rgba(255,255,255,0.1);
                    border-radius:6px; padding:4px 0; font-size:12px; }
            QMenu::item { padding:5px 20px 5px 10px; }
            QMenu::item:selected { background:rgba(97,175,239,0.2); color:#61afef; }
        """)
        act_tile   = menu.addAction("▦  " + self.i18n.t("tilemapEd.layers.addTile"))
        act_object = menu.addAction("◎  " + self.i18n.t("tilemapEd.layers.addObject"))
        act_image  = menu.addAction("🖼  " + self.i18n.t("tilemapEd.layers.addImage"))
        action = menu.exec(self._btn_add.mapToGlobal(
            QPoint(0, self._btn_add.height())))
        if self._doc is None:
            return
        if action is act_tile:
            self._doc.add_tile_layer(index=self._active_idx)
        elif action is act_object:
            self._doc.add_object_layer(index=self._active_idx)
        elif action is act_image:
            self._doc.add_image_layer(index=self._active_idx)
        else:
            return
        self._rebuild()
        self.layers_changed.emit()

    def _on_del_layer(self, idx: int) -> None:
        if self._doc is None or len(self._doc.layers) <= 1:
            return
        self._doc.remove_layer(idx)
        self._active_idx = min(idx, len(self._doc.layers) - 1)
        self._rebuild()
        self.layers_changed.emit()

    def _on_duplicate_layer(self, idx: int) -> None:
        if self._doc is None:
            return
        src = self._doc.layer_at(idx)
        if src is None:
            return
        clone = src.clone()
        clone.name = clone.name + self.i18n.t("tilemapEd.layers.duplicateSuffix")
        clone.id   = self._doc._alloc_layer_id()
        self._doc.layers.insert(idx + 1, clone)
        self._doc._mark_modified()
        self._rebuild()
        self.layers_changed.emit()

    def _on_rename(self, idx: int) -> None:
        if self._doc is None:
            return
        layer = self._doc.layer_at(idx)
        if layer is None:
            return
        name, ok = QInputDialog.getText(
            self,
            self.i18n.t("tilemapEd.layers.renameDialog.title"),
            self.i18n.t("tilemapEd.layers.renameDialog.prompt"),
            text=layer.name
        )
        if ok and name.strip():
            layer.name = name.strip()
            self._items[idx].refresh()
            self.layers_changed.emit()

    def _on_move_up(self) -> None:
        idx = self._active_idx
        if self._doc is None or idx <= 0:
            return
        self._doc.move_layer(idx, idx - 1)
        self._active_idx = idx - 1
        self._rebuild()
        self.layers_changed.emit()

    def _on_move_down(self) -> None:
        idx = self._active_idx
        if self._doc is None or idx >= len(self._doc.layers) - 1:
            return
        self._doc.move_layer(idx, idx + 1)
        self._active_idx = idx + 1
        self._rebuild()
        self.layers_changed.emit()

    # ── propriétés ─────────────────────────────────────────────────────────

    @property
    def active_index(self) -> int:
        return self._active_idx