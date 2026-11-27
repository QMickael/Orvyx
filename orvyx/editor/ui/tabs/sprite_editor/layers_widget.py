"""
layers_widget.py — Layers panel for SpritEd.

``LayersPanel`` est un panneau ancrable (OrvyxDockWidget) : liste des calques
(vignette, nom, visibilité, opacité) et actions de l'en-tête (ajouter,
supprimer). Couleurs et icônes : rôles du ThemeManager ; il suit le thème et
la langue tout seul.
"""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QLineEdit, QMenu, QScrollArea, QSizePolicy, QSlider,
    QToolButton, QVBoxLayout, QWidget,
)

from orvyx.editor.i18n import QT_TRANSLATE_NOOP, translate
from orvyx.editor.ui.common.dock import OrvyxDockWidget
from orvyx.editor.ui.common.metrics import Metrics, Spacing
from orvyx.editor.ui.common.theme_manager import ThemeManager
from orvyx.editor.ui.tabs.sprite_editor.sprite_data import SpriteDocument, pil_to_qimage


def _menu_css(t: ThemeManager) -> str:
    return f"""
        QMenu {{
            background: {t.get_css("window.bg")}; color: {t.get_css("text")};
            border: {Metrics.BORDER}px solid {t.get_css("border")};
            border-radius: {Metrics.RADIUS}px; padding: {Spacing.XS}px 0;
        }}
        QMenu::item {{ padding: {Spacing.SM}px {Spacing.XL}px {Spacing.SM}px {Spacing.MD}px; }}
        QMenu::item:selected {{ background: {t.get_css("accent.soft")}; color: {t.get_css("accent")}; }}
    """


# ── LayerItem ─────────────────────────────────────────────────────────────────

class LayerItem(QWidget):
    """Single row in the layers list."""

    clicked       = Signal(int)   # layer index
    vis_toggled   = Signal(int)   # layer index
    renamed       = Signal(int, str)
    opacity_changed = Signal(int, float)
    duplicate_requested = Signal(int)

    # Fixed size for the thumbnail
    THUMB_W, THUMB_H = 28, 28

    def __init__(self, layer_idx: int, name: str,
                 visible: bool, opacity: float = 1.0,
                 theme_name: str | None = None, parent=None):
        super().__init__(parent)
        self._idx        = layer_idx
        self._active     = False
        self._visible    = visible
        self._edit: QLineEdit | None = None
        self.theme = ThemeManager.instance()

        self.setObjectName("sprite_layer_item")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedHeight(Metrics.ROW_HEIGHT)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(Spacing.SM, Spacing.XS, Spacing.SM, Spacing.XS)
        layout.setSpacing(Spacing.SM)

        self._thumb_lbl = QLabel()
        self._thumb_lbl.setObjectName("sprite_layer_thumb")
        self._thumb_lbl.setFixedSize(self.THUMB_W, self.THUMB_H)

        self._name_lbl = QLabel(name)
        self._name_lbl.setObjectName("sprite_layer_name")
        self._name_lbl.mouseDoubleClickEvent = lambda e: self._start_rename()
        self._name_lbl.setSizePolicy(QSizePolicy.Policy.Expanding,
                                     QSizePolicy.Policy.Preferred)

        self._vis_btn = QToolButton()
        self._vis_btn.setAutoRaise(True)
        self._vis_btn.setFixedSize(Metrics.BUTTON_SM, Metrics.BUTTON_SM)
        self._vis_btn.setIconSize(QSize(Metrics.ICON_SM, Metrics.ICON_SM))
        self._vis_btn.clicked.connect(lambda: self.vis_toggled.emit(self._idx))

        self._opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self._opacity_slider.setRange(0, 100)
        self._opacity_slider.setValue(int(opacity * 100))
        self._opacity_slider.setFixedWidth(Metrics.SLIDER_SM)
        self._opacity_slider.setToolTip(f"{int(opacity * 100)}%")
        self._opacity_slider.valueChanged.connect(self._on_opacity_changed)

        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)

        layout.addWidget(self._thumb_lbl)
        layout.addWidget(self._name_lbl)
        layout.addWidget(self._vis_btn)
        layout.addWidget(self._opacity_slider)

        self.retranslate()
        self.apply_theme()

    # ── Apparence ─────────────────────────────────────────────────────────

    def retranslate(self) -> None:
        """Retraduit les infobulles de la ligne."""
        self._vis_btn.setToolTip(translate("SpritEd", "Show / hide layer"))

    def apply_theme(self, theme_name: str | None = None) -> None:
        """Recolore la ligne selon le thème (``theme_name`` ignoré, compatibilité)."""
        t = self.theme
        self._update_vis_icon()
        active_bg = t.get_css("accent.soft") if self._active else "transparent"
        border = t.get_css("accent") if self._active else "transparent"
        self.setStyleSheet(f"""
            QWidget#sprite_layer_item {{
                background: {active_bg};
                border: {Metrics.BORDER}px solid {border};
                border-radius: {Metrics.RADIUS}px;
            }}
            QWidget#sprite_layer_item:hover {{ background: {t.get_css("surface.hover")}; }}
            QLabel {{ background: transparent; border: none; }}
            QLabel#sprite_layer_thumb {{
                border: {Metrics.BORDER}px solid {t.get_css("border")};
                border-radius: 3px; background: {t.get_css("window.bg")};
            }}
            QLabel#sprite_layer_name {{ color: {t.get_css("text")}; }}
            QToolButton {{ background: transparent; border: none; }}
            QSlider {{ background: transparent; }}
            QSlider::groove:horizontal {{ height: 3px; background: {t.get_css("surface.selected")}; }}
            QSlider::handle:horizontal {{
                width: 8px; height: 8px; margin: -3px 0;
                background: {t.get_css("accent")}; border-radius: 4px;
            }}
            QLineEdit {{
                color: {t.get_css("text")}; background: {t.get_css("window.bg")};
                border: {Metrics.BORDER}px solid {t.get_css("accent")}; border-radius: 2px;
            }}
        """)

    def _update_vis_icon(self) -> None:
        self._vis_btn.setIcon(self.theme.get_icon(
            "item.visible" if self._visible else "item.hidden",
            "text" if self._visible else "text.secondary"))

    def set_active(self, active: bool):
        """Met la ligne en avant (calque actif) ou non."""
        self._active = active
        self.apply_theme()

    def set_visible(self, visible: bool):
        """Icône de visibilité (œil ouvert ou barré)."""
        self._visible = visible
        self._update_vis_icon()

    def set_thumbnail(self, img):
        """Vignette du calque (image PIL)."""
        qimg = pil_to_qimage(img)
        pix = QPixmap.fromImage(
            qimg.scaled(self.THUMB_W, self.THUMB_H,
                        Qt.AspectRatioMode.IgnoreAspectRatio,
                        Qt.TransformationMode.FastTransformation)
        )
        self._thumb_lbl.setPixmap(pix)

    def mousePressEvent(self, event):
        """Qt : un clic rend le calque actif."""
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self._idx)

    def update_index(self, idx: int):
        """Nouvel index du calque (après un ajout ou une suppression)."""
        self._idx = idx

    # ── Renommer ──────────────────────────────────────────────────────────

    def _start_rename(self):
        self._edit = QLineEdit(self._name_lbl.text(), self)
        self._edit.setGeometry(self._name_lbl.geometry())
        self._edit.selectAll()
        self._edit.show()
        self._edit.setFocus()
        self._edit.editingFinished.connect(self._finish_rename)
        self._edit.focusOutEvent = lambda e: self._finish_rename()

    def _finish_rename(self):
        if self._edit is None:
            return
        new_name = self._edit.text().strip() or self._name_lbl.text()
        self._name_lbl.setText(new_name)
        self._edit.deleteLater()
        self._edit = None
        self.renamed.emit(self._idx, new_name)

    def _on_opacity_changed(self, value: int):
        self._opacity_slider.setToolTip(f"{value}%")
        self.opacity_changed.emit(self._idx, value / 100.0)

    def _show_context_menu(self, pos):
        menu = QMenu(self)
        menu.setStyleSheet(_menu_css(self.theme))
        dup = menu.addAction(self.theme.get_icon("file.copy"), translate("SpritEd", "Duplicate layer"))
        if menu.exec(self.mapToGlobal(pos)) is dup:
            self.duplicate_requested.emit(self._idx)


# ── LayersPanel ───────────────────────────────────────────────────────────────

class LayersPanel(OrvyxDockWidget):
    """
    Panneau ancrable des calques.

    Signals
    -------
    layer_selected(idx)
    layer_visibility_changed(idx)
    add_layer_requested()
    remove_layer_requested()
    layer_renamed(idx, name)
    layer_opacity_changed(idx, opacity)
    duplicate_layer_requested(idx)
    """

    layer_selected            = Signal(int)
    layer_visibility_changed  = Signal(int)
    add_layer_requested       = Signal()
    remove_layer_requested    = Signal()
    layer_renamed = Signal(int, str)  # idx, new_name
    layer_opacity_changed = Signal(int, float)  # idx, opacity 0.0-1.0
    duplicate_layer_requested = Signal(int)

    def __init__(self, parent=None):
        self._doc:         SpriteDocument | None = None
        self._frame_idx:   int = 0
        self._active_idx:  int = 0
        self._items:       list[LayerItem] = []
        self._content: QWidget | None = None
        super().__init__("sprite.layers", QT_TRANSLATE_NOOP("SpritEd", "Layers"), parent,
                         tr_context="SpritEd", floatable=True, movable=True)
        self.add_title_action("layer.add", QT_TRANSLATE_NOOP("SpritEd", "New layer"),
                              "list.add", self.add_layer_requested.emit)
        self.add_title_action("layer.delete", QT_TRANSLATE_NOOP("SpritEd", "Delete layer"),
                              "list.remove", self.remove_layer_requested.emit)
        self._build_ui()

    def _build_ui(self):
        self._content = QWidget()
        self._content.setObjectName("sprite_layers_content")
        root = QVBoxLayout(self._content)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self._list_widget = QWidget()
        self._list_widget.setObjectName("sprite_layers_list")
        self._list_layout = QVBoxLayout(self._list_widget)
        self._list_layout.setContentsMargins(Spacing.SM, Spacing.SM, Spacing.SM, Spacing.SM)
        self._list_layout.setSpacing(Spacing.XS)
        self._list_layout.addStretch()

        self._scroll = QScrollArea()
        self._scroll.setWidget(self._list_widget)
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        root.addWidget(self._scroll, 1)
        self.setWidget(self._content)
        self._apply_theme()

    # ── Thème / langue ────────────────────────────────────────────────────

    def _apply_theme(self) -> None:
        super()._apply_theme()
        if self._content is None:          # appelé par le constructeur parent
            return
        bg = self.theme.get_css("window.bg")
        self._content.setStyleSheet(f"""
            QWidget#sprite_layers_content, QWidget#sprite_layers_list, QScrollArea {{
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

    # ── Public API ────────────────────────────────────────────────────────────

    def set_document(self, doc: SpriteDocument):
        """Affiche les calques de ``doc``."""
        self._doc = doc
        self._active_idx = 0
        self.refresh()

    def set_frame(self, idx: int):
        """Image de l'animation montrée dans les vignettes."""
        self._frame_idx = idx
        self._refresh_thumbnails()

    def set_active(self, idx: int):
        """Rend actif le calque ``idx`` (mise en avant de sa ligne)."""
        self._active_idx = idx
        for item in self._items:
            item.set_active(item._idx == idx)

    def refresh(self):
        """Rebuild the layer list from scratch."""
        for item in self._items:
            self._list_layout.removeWidget(item)
            item.hide()                      # sinon visible jusqu'à sa destruction différée
            item.deleteLater()
        self._items.clear()

        if self._doc is not None:
            for i, layer in enumerate(self._doc.layers):
                item = LayerItem(i, layer.name, layer.visible, layer.opacity)
                item.set_active(i == self._active_idx)
                if self._frame_idx < len(layer.images):
                    item.set_thumbnail(layer.images[self._frame_idx])
                item.clicked.connect(self._on_item_clicked)
                item.vis_toggled.connect(self.layer_visibility_changed.emit)
                item.renamed.connect(self.layer_renamed.emit)
                item.opacity_changed.connect(self.layer_opacity_changed.emit)
                item.duplicate_requested.connect(self.duplicate_layer_requested.emit)
                self._list_layout.insertWidget(self._list_layout.count() - 1, item)
                self._items.append(item)
        self.title_action("layer.delete").setEnabled(len(self._items) > 1)

    def _refresh_thumbnails(self):
        if self._doc is None:
            return
        for item in self._items:
            li = item._idx
            if li < len(self._doc.layers):
                layer = self._doc.layers[li]
                item.set_visible(layer.visible)
                if self._frame_idx < len(layer.images):
                    item.set_thumbnail(layer.images[self._frame_idx])

    def refresh_thumbnails(self):
        """Redessine les vignettes (après un dessin)."""
        self._refresh_thumbnails()

    def _on_item_clicked(self, idx: int):
        self.set_active(idx)
        self.layer_selected.emit(idx)
