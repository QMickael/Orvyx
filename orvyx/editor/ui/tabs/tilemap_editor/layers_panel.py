"""
layers_panel.py
═══════════════
Panneau de gestion des couches de TileMapEd.

• LayerItem     — ligne de couche (type, visibilité, verrou, nom, opacité)
• LayersPanel   — panneau ancrable (OrvyxDockWidget) : liste + actions de l'en-tête
                  (monter, descendre, ajouter, supprimer)

Couleurs et icônes viennent du ThemeManager (rôles), textes de Qt i18n
(contexte « TileMapEd ») : le panneau suit le thème et la langue tout seul.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QCursor, QMouseEvent
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QInputDialog, QLabel, QMenu, QScrollArea, QSizePolicy,
    QSlider, QToolButton, QVBoxLayout, QWidget,
)

from orvyx.core.levels import MAX_FLOOR, layer_level
from orvyx.core.tilemap import TileLayer
from orvyx.editor.i18n import QT_TRANSLATE_NOOP, translate
from orvyx.editor.ui.common.confirm import confirm_delete
from orvyx.editor.ui.common.dock import OrvyxDockWidget
from orvyx.editor.ui.common.metrics import Metrics, Spacing
from orvyx.editor.ui.common.theme_manager import ThemeManager

if TYPE_CHECKING:
    from orvyx.core.tilemap import AnyLayer, TilemapDocument

#: Type de couche → (icône, rôle de couleur)
LAYER_TYPES = {
    "tile":   ("layer.tile",   "palette.blue"),
    "object": ("layer.object", "palette.green"),
    "image":  ("layer.image",  "palette.orange"),
}


def layer_type(layer) -> str:
    """Type d'un calque : ``"tile"``, ``"object"`` ou ``"image"``."""
    if hasattr(layer, "data"):
        return "tile"
    if hasattr(layer, "objects"):
        return "object"
    return "image"


def context_menu_css(theme: ThemeManager) -> str:
    """Style des menus contextuels du panneau (rôles du thème)."""
    t = theme
    return f"""
        QMenu {{
            background: {t.get_css("window.bg")}; color: {t.get_css("text")};
            border: {Metrics.BORDER}px solid {t.get_css("border")};
            border-radius: {Metrics.RADIUS}px; padding: {Spacing.XS}px 0;
        }}
        QMenu::item {{ padding: {Spacing.SM}px {Spacing.XL}px {Spacing.SM}px {Spacing.MD}px; }}
        QMenu::item:selected {{ background: {t.get_css("accent.soft")}; color: {t.get_css("accent")}; }}
        QMenu::separator {{ height: {Metrics.BORDER}px; background: {t.get_css("separator")};
                           margin: {Spacing.XS}px {Spacing.SM}px; }}
    """


# ══════════════════════════════════════════════════════════════════════════════
#  ITEM DE COUCHE
# ══════════════════════════════════════════════════════════════════════════════

class LayerItem(QWidget):
    """
    Représente une couche dans le panneau.
    Signaux : visibility_toggled, lock_toggled, opacity_changed,
              rename_requested, item_clicked, duplicate_requested, delete_requested.
    """
    visibility_toggled  = Signal(int)   # layer_idx
    lock_toggled        = Signal(int)
    opacity_changed     = Signal(int, float)   # (layer_idx, opacity 0-1)
    rename_requested    = Signal(int)
    level_requested     = Signal(int)
    item_clicked        = Signal(int)
    duplicate_requested = Signal(int)
    delete_requested    = Signal(int)

    def __init__(self, layer_idx: int, layer: "AnyLayer", parent=None):
        super().__init__(parent)
        self.layer_idx = layer_idx
        self._layer    = layer
        self._active   = False
        self.theme     = ThemeManager.instance()

        self.setFixedHeight(Metrics.ROW_HEIGHT)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName("layer_item")

        lo = QHBoxLayout(self)
        lo.setContentsMargins(Spacing.SM, 0, Spacing.SM, 0)
        lo.setSpacing(Spacing.XS)

        # Icône du type de couche
        self._type_lbl = QLabel()
        self._type_lbl.setFixedWidth(Metrics.ICON_SM + Spacing.XS)
        lo.addWidget(self._type_lbl)

        self._vis_btn = self._toggle_button(layer.visible, self._on_vis)
        lo.addWidget(self._vis_btn)
        self._lock_btn = self._toggle_button(getattr(layer, "locked", False), self._on_lock)
        lo.addWidget(self._lock_btn)

        self._name_lbl = QLabel(self._label())
        self._name_lbl.setObjectName("layer_name")
        self._name_lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        lo.addWidget(self._name_lbl, 1)

        self._opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self._opacity_slider.setRange(0, 100)
        self._opacity_slider.setValue(int(layer.opacity * 100))
        self._opacity_slider.setFixedWidth(Metrics.SLIDER_SM)
        self._opacity_slider.valueChanged.connect(self._on_opacity)
        lo.addWidget(self._opacity_slider)

        self.retranslate()
        self.apply_theme()

    def _label(self) -> str:
        """Nom affiché : celui du calque, et son niveau s'il en a un (estrades)."""
        level = layer_level(self._layer)
        if not level:
            return self._layer.name
        return translate("TileMapEd", "{name} (level {level})").format(
            name=self._layer.name, level=level)

    def _toggle_button(self, checked: bool, slot) -> QToolButton:
        btn = QToolButton()
        btn.setCheckable(True)
        btn.setChecked(checked)
        btn.setAutoRaise(True)
        btn.setFixedSize(Metrics.BUTTON_SM, Metrics.BUTTON_SM)
        btn.setIconSize(QSize(Metrics.ICON_SM, Metrics.ICON_SM))
        btn.clicked.connect(slot)
        return btn

    def _layer_type(self) -> str:
        return layer_type(self._layer)

    # ── Apparence ─────────────────────────────────────────────────────────

    def retranslate(self) -> None:
        """Retraduit les infobulles de la ligne."""
        self._vis_btn.setToolTip(translate("TileMapEd", "Visibility"))
        self._lock_btn.setToolTip(translate("TileMapEd", "Lock"))
        self._opacity_slider.setToolTip(translate("TileMapEd", "Opacity"))

    def apply_theme(self) -> None:
        """Recolore la ligne et ses icônes selon le thème."""
        t = self.theme
        icon, role = LAYER_TYPES[self._layer_type()]
        self._type_lbl.setPixmap(t.icons.pixmap(icon, Metrics.ICON_SM, role))
        self._update_toggle_icons()
        active_bg = t.get_css("accent.soft") if self._active else "transparent"
        border = t.get_css("accent") if self._active else "transparent"
        self.setStyleSheet(f"""
            QWidget#layer_item {{
                background: {active_bg};
                border-left: 3px solid {border};
            }}
            QWidget#layer_item:hover {{ background: {t.get_css("surface.hover")}; }}
            QLabel#layer_name {{ color: {t.get_css("text")}; background: transparent; }}
            QLabel {{ background: transparent; }}
            QToolButton {{ background: transparent; border: none; padding: 0; }}
            QToolButton:hover {{ background: {t.get_css("surface.hover")};
                                 border-radius: {Metrics.RADIUS}px; }}
            QSlider {{ background: transparent; }}
            QSlider::groove:horizontal {{
                background: {t.get_css("surface.selected")}; height: 3px; border-radius: 2px;
            }}
            QSlider::handle:horizontal {{
                background: {t.get_css("accent")}; width: 8px; height: 8px;
                border-radius: 4px; margin: -3px 0;
            }}
            QSlider::sub-page:horizontal {{ background: {t.get_css("accent")}; border-radius: 2px; }}
        """)

    def _update_toggle_icons(self) -> None:
        t = self.theme
        visible = self._vis_btn.isChecked()
        locked = self._lock_btn.isChecked()
        self._vis_btn.setIcon(t.get_icon("item.visible" if visible else "item.hidden",
                                         "text" if visible else "text.secondary"))
        self._lock_btn.setIcon(t.get_icon("item.locked" if locked else "item.unlocked",
                                          "warning" if locked else "text.secondary"))

    def set_active(self, v: bool) -> None:
        """Met la ligne en avant (calque actif) ou non."""
        self._active = v
        self.apply_theme()

    def refresh(self) -> None:
        """Relit le calque : nom (et niveau), visibilité, verrou, opacité."""
        self._name_lbl.setText(self._label())
        self._vis_btn.setChecked(self._layer.visible)
        self._lock_btn.setChecked(getattr(self._layer, "locked", False))
        self._opacity_slider.setValue(int(self._layer.opacity * 100))
        self._update_toggle_icons()

    # ── slots ──────────────────────────────────────────────────────────────

    def _on_vis(self, checked: bool) -> None:
        self._layer.visible = checked
        self._update_toggle_icons()
        self.visibility_toggled.emit(self.layer_idx)

    def _on_lock(self, checked: bool) -> None:
        if hasattr(self._layer, "locked"):
            self._layer.locked = checked
        self._update_toggle_icons()
        self.lock_toggled.emit(self.layer_idx)

    def _on_opacity(self, val: int) -> None:
        self._layer.opacity = val / 100.0
        self.opacity_changed.emit(self.layer_idx, val / 100.0)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        """Qt : un clic rend le calque actif."""
        self.item_clicked.emit(self.layer_idx)
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        """Qt : un double-clic demande à renommer le calque."""
        self.rename_requested.emit(self.layer_idx)
        super().mouseDoubleClickEvent(event)

    def contextMenuEvent(self, event) -> None:
        """Qt : menu Renommer / Dupliquer / Supprimer."""
        t = self.theme
        menu = QMenu(self)
        menu.setStyleSheet(context_menu_css(t))
        act_rename = menu.addAction(t.get_icon("item.rename"), translate("TileMapEd", "Rename"))
        act_dup    = menu.addAction(t.get_icon("file.copy"), translate("TileMapEd", "Duplicate"))
        act_level = None
        if isinstance(self._layer, TileLayer):
            act_level = menu.addAction(t.get_icon("layer.level"), translate("TileMapEd", "Level…"))
        menu.addSeparator()
        act_del    = menu.addAction(t.get_icon("edit.delete", "danger"), translate("TileMapEd", "Delete"))
        action = menu.exec(self.mapToGlobal(event.pos()))
        if action is act_rename:
            self.rename_requested.emit(self.layer_idx)
        elif action is act_dup:
            self.duplicate_requested.emit(self.layer_idx)
        elif action is not None and action is act_level:
            self.level_requested.emit(self.layer_idx)
        elif action is act_del:
            self.delete_requested.emit(self.layer_idx)


# ══════════════════════════════════════════════════════════════════════════════
#  PANNEAU LAYERS
# ══════════════════════════════════════════════════════════════════════════════

class LayersPanel(OrvyxDockWidget):
    """
    Panneau ancrable de gestion des couches.
    Signaux : layer_selected(idx), layers_changed()
    """

    layer_selected = Signal(int)
    layers_changed = Signal()   # ajout / suppression / réordonnement

    def __init__(self, app, parent=None):
        self.app  = app
        self._doc: "TilemapDocument | None" = None
        self._active_idx = 0
        self._items: list[LayerItem] = []
        self._content: QWidget | None = None
        super().__init__("tilemap.layers", QT_TRANSLATE_NOOP("TileMapEd", "Layers"), parent,
                         tr_context="TileMapEd", floatable=True, movable=True)

        self.add_title_action("layer.up", QT_TRANSLATE_NOOP("TileMapEd", "Move layer up"),
                              "item.up", self._on_move_up)
        self.add_title_action("layer.down", QT_TRANSLATE_NOOP("TileMapEd", "Move layer down"),
                              "item.down", self._on_move_down)
        self.add_title_action("layer.add", QT_TRANSLATE_NOOP("TileMapEd", "Add layer"),
                              "list.add", self._on_add_menu)
        self.add_title_action("layer.delete", QT_TRANSLATE_NOOP("TileMapEd", "Delete active layer"),
                              "list.remove", lambda: self._on_del_layer(self._active_idx))

        # ── Zone scrollable ────────────────────────────────────────────────
        self._content = QWidget()
        self._content.setObjectName("layers_content")
        lo = QVBoxLayout(self._content)
        lo.setContentsMargins(0, 0, 0, 0)
        lo.setSpacing(0)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self._container = QWidget()
        self._container.setObjectName("layers_list")
        self._vlo = QVBoxLayout(self._container)
        self._vlo.setContentsMargins(0, 0, 0, 0)
        self._vlo.setSpacing(0)
        self._vlo.addStretch()

        self._scroll.setWidget(self._container)
        lo.addWidget(self._scroll, 1)
        self.setWidget(self._content)

        self._update_actions()
        self._apply_theme()

    # ── thème / langue ─────────────────────────────────────────────────────

    def _apply_theme(self) -> None:
        super()._apply_theme()
        if self._content is None:          # appelé par le constructeur parent
            return
        bg = self.theme.get_css("window.bg")
        self._content.setStyleSheet(f"""
            QWidget#layers_content, QWidget#layers_list, QScrollArea {{
                background: {bg}; border: none;
            }}
        """)
        for item in self._items:
            item.apply_theme()

    def _retranslate(self) -> None:
        super()._retranslate()
        for item in self._items:
            item.retranslate()

    def apply_theme(self, theme_name: str | None = None) -> None:
        """Compatibilité : le panneau suit déjà le ThemeManager tout seul."""
        self._apply_theme()

    # ── document ───────────────────────────────────────────────────────────

    def set_document(self, doc: "TilemapDocument") -> None:
        """Affiche les calques de ``doc``."""
        self._doc = doc
        self._active_idx = 0
        self._rebuild()

    def _rebuild(self) -> None:
        for item in self._items:
            self._vlo.removeWidget(item)
            item.hide()                      # sinon visible jusqu'à sa destruction différée
            item.deleteLater()
        self._items.clear()

        if self._doc is not None:
            for idx, layer in enumerate(self._doc.layers):
                item = LayerItem(idx, layer, self._container)
                item.visibility_toggled.connect(lambda i: self.layers_changed.emit())
                item.lock_toggled.connect(lambda i: self.layers_changed.emit())
                item.opacity_changed.connect(lambda i, v: self.layers_changed.emit())
                item.rename_requested.connect(self._on_rename)
                item.level_requested.connect(self._on_level)
                item.item_clicked.connect(self._select)
                item.duplicate_requested.connect(self._on_duplicate_layer)
                item.delete_requested.connect(self._on_del_layer)
                self._vlo.insertWidget(idx, item)
                self._items.append(item)
            self._select(min(self._active_idx, max(0, len(self._items) - 1)))
        self._update_actions()

    def _update_actions(self) -> None:
        count = len(self._items)
        has_doc = self._doc is not None
        self.title_action("layer.add").setEnabled(has_doc)
        self.title_action("layer.delete").setEnabled(count > 1)
        self.title_action("layer.up").setEnabled(has_doc and self._active_idx > 0)
        self.title_action("layer.down").setEnabled(has_doc and self._active_idx < count - 1)

    # ── sélection ──────────────────────────────────────────────────────────

    def _select(self, idx: int) -> None:
        self._active_idx = idx
        for i, item in enumerate(self._items):
            item.set_active(i == idx)
        self._update_actions()
        self.layer_selected.emit(idx)

    def set_active_layer(self, idx: int) -> None:
        """Rend actif le calque ``idx`` (mise en avant de sa ligne)."""
        if 0 <= idx < len(self._items):
            self._select(idx)

    # ── actions ────────────────────────────────────────────────────────────

    def _on_add_menu(self) -> None:
        if self._doc is None:
            return
        t = self.theme
        menu = QMenu(self)
        menu.setStyleSheet(context_menu_css(t))
        act_tile   = menu.addAction(t.get_icon("layer.tile", "palette.blue"),
                                    translate("TileMapEd", "Tile layer"))
        act_object = menu.addAction(t.get_icon("layer.object", "palette.green"),
                                    translate("TileMapEd", "Object layer"))
        act_image  = menu.addAction(t.get_icon("layer.image", "palette.orange"),
                                    translate("TileMapEd", "Image layer"))
        action = menu.exec(QCursor.pos())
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
        layer = self._doc.layer_at(idx)
        if not confirm_delete(self, self.app, f"« {getattr(layer, 'name', '')} »"):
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
        clone.name = clone.name + translate("TileMapEd", " (copy)")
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
            translate("TileMapEd", "Rename layer"),
            translate("TileMapEd", "New name:"),
            text=layer.name
        )
        if ok and name.strip():
            layer.name = name.strip()
            self._items[idx].refresh()
            self.layers_changed.emit()

    def refresh_items(self) -> None:
        """Relit chaque calque (après une annulation : nom, niveau…)."""
        for item in self._items:
            item.refresh()

    def _on_level(self, idx: int) -> None:
        """Demande le niveau du calque (estrades, voir :mod:`orvyx.core.levels`)."""
        if self._doc is None:
            return
        layer = self._doc.layer_at(idx)
        if not isinstance(layer, TileLayer):
            return
        level, ok = QInputDialog.getInt(
            self, translate("TileMapEd", "Layer level"),
            translate("TileMapEd", "Level (0: the ground; 1 and more: a platform):"),
            layer_level(layer), 0, MAX_FLOOR // 2)
        if ok:
            self.set_level(idx, level)

    def set_level(self, idx: int, level: int) -> None:
        """Donne au calque ``idx`` le niveau ``level`` (annulable)."""
        layer = self._doc.layer_at(idx) if self._doc is not None else None
        if not isinstance(layer, TileLayer):
            return
        self._doc.set_layer_level(layer, level)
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
        """Index du calque actif."""
        return self._active_idx
