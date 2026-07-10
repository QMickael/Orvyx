"""
layers_widget.py — Layers panel for SpritEd.
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QScrollArea, QSizePolicy, QFrame, QSlider
)
from PySide6.QtGui import QPainter, QColor, QPixmap, QImage
from PySide6.QtCore import Qt, Signal, QSize

from orvyx.editor.ui.theme import get_chrome_colors, get_editor_theme

from orvyx.editor.ui.tabs.spritEd.sprite_data import SpriteDocument, pil_to_qimage


# ── LayerItem ─────────────────────────────────────────────────────────────────

class LayerItem(QWidget):
    """Single row in the layers list."""

    clicked       = Signal(int)   # layer index
    vis_toggled   = Signal(int)   # layer index

    # Fixed size for the thumbnail
    THUMB_W, THUMB_H = 28, 28

    def __init__(self, layer_idx: int, name: str,
             visible: bool, opacity: float = 1.0, i18n=None,
             theme_name: str = "dark", parent=None):
        super().__init__(parent)
        self._idx        = layer_idx
        self._active     = False
        self._thumb      : QPixmap | None = None
        self._i18n       = i18n
        self._theme_name = theme_name

        self.setFixedHeight(40)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(5)

        self._thumb_lbl = QLabel()
        self._thumb_lbl.setFixedSize(self.THUMB_W, self.THUMB_H)

        self._name_lbl = QLabel(name)
        self._name_lbl.mouseDoubleClickEvent = lambda e: self._start_rename()
        self._name_lbl.setSizePolicy(QSizePolicy.Policy.Expanding,
                                    QSizePolicy.Policy.Preferred)

        self._vis_btn = QPushButton("👁" if visible else "⊘")
        self._vis_btn.setFixedSize(22, 22)
        self._vis_btn.setFlat(True)
        self._vis_btn.clicked.connect(lambda: self.vis_toggled.emit(self._idx))

        self._opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self._opacity_slider.setRange(0, 100)
        self._opacity_slider.setValue(int(opacity * 100))
        self._opacity_slider.setFixedWidth(48)
        self._opacity_slider.setToolTip(f"{int(opacity * 100)}%")
        self._opacity_slider.valueChanged.connect(self._on_opacity_changed)

        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)

        layout.addWidget(self._thumb_lbl)
        layout.addWidget(self._name_lbl)
        layout.addWidget(self._vis_btn)
        layout.addWidget(self._opacity_slider)

        self.apply_theme(theme_name)

    def apply_theme(self, theme_name: str) -> None:
        from orvyx.editor.ui.theme import get_sprited_theme
        self._theme_name = theme_name
        c  = get_chrome_colors(theme_name)
        et = get_editor_theme(theme_name)
        sp  = get_sprited_theme(theme_name)
        ed = et["editor"]
        ap = et["app"]
        bg  = sp["canvas_bg"]

        self._thumb_lbl.setStyleSheet(
            f"border: 1px solid {c['border']}; border-radius: 3px;"
            f"background: {bg};"
        )
        self._name_lbl.setStyleSheet(f"font-size: 11px; color: {ed['fg']};")
        self._vis_btn.setStyleSheet(f"font-size: 12px; color: {ap['fg_dim']};")
        self._opacity_slider.setStyleSheet(
            f"QSlider::groove:horizontal {{ height: 3px; background: {c['border']}; }}"
            f"QSlider::handle:horizontal {{ width: 8px; height: 8px; margin: -3px 0;"
            f"background: {ap['accent']}; border-radius: 4px; }}"
        )
        self._refresh_active_style()

    def _refresh_active_style(self) -> None:
        from orvyx.editor.ui.theme import get_sprited_theme, get_editor_theme
        ap = get_editor_theme(self._theme_name)["app"]
        sp  = get_sprited_theme(self._theme_name)
        bg  = sp["canvas_bg"]
        if self._active:
            self.setStyleSheet(
                f"background: {ap['checked']}; border: 1px solid {ap['accent']};"
                f"border-radius: 4px;"
            )
        else:
            self.setStyleSheet(
                "background: {bg}; border: 1px solid transparent;"
                "border-radius: 4px;"
            )

    def set_active(self, active: bool):
        self._active = active
        self._refresh_active_style()

    def set_visible(self, visible: bool):
        self._vis_btn.setText("👁" if visible else "⊘")

    def set_thumbnail(self, img):
        qimg = pil_to_qimage(img)
        pix = QPixmap.fromImage(
            qimg.scaled(self.THUMB_W, self.THUMB_H,
                       Qt.AspectRatioMode.IgnoreAspectRatio,
                       Qt.TransformationMode.FastTransformation)
        )
        self._thumb_lbl.setPixmap(pix)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self._idx)

    def update_index(self, idx: int):
        self._idx = idx

    def _start_rename(self):
        from PySide6.QtWidgets import QLineEdit
        self._edit = QLineEdit(self._name_lbl.text(), self)
        self._edit.setGeometry(self._name_lbl.geometry())
        self._edit.setStyleSheet("font-size: 11px; color: #ccc; background: #2a2a30; border: 1px solid #5a3fa0; border-radius: 2px;")
        self._edit.selectAll()
        self._edit.show()
        self._edit.setFocus()
        self._edit.editingFinished.connect(self._finish_rename)
        self._edit.focusOutEvent = lambda e: self._finish_rename()

    def _finish_rename(self):
        if not hasattr(self, "_edit") or self._edit is None:
            return
        new_name = self._edit.text().strip() or self._name_lbl.text()
        self._name_lbl.setText(new_name)
        self._edit.deleteLater()
        self._edit = None
        # remonte au LayersPanel
        p = self.parent()
        while p is not None:
            if hasattr(p, "layer_renamed"):
                p.layer_renamed.emit(self._idx, new_name)
                break
            p = p.parent()

    
    def _on_opacity_changed(self, value: int):
        self._opacity_slider.setToolTip(f"{value}%")
        p = self.parent()
        while p is not None:
            if hasattr(p, "layer_opacity_changed"):
                p.layer_opacity_changed.emit(self._idx, value / 100.0)
                break
            p = p.parent()

    def _show_context_menu(self, pos):
        from PySide6.QtWidgets import QMenu
        menu = QMenu(self)
        label = self._i18n.t("sprited.duplicate_layer") if self._i18n else "Duplicate"
        dup = menu.addAction(label)
        action = menu.exec(self.mapToGlobal(pos))
        if action == dup:
            p = self.parent()
            while p is not None:
                if hasattr(p, "duplicate_layer_requested"):
                    p.duplicate_layer_requested.emit(self._idx)
                    break
                p = p.parent()


# ── LayersPanel ───────────────────────────────────────────────────────────────

class LayersPanel(QWidget):
    """
    Full layers panel: header, scrollable list, action buttons.

    Signals
    -------
    layer_selected(idx)
    layer_visibility_changed(idx)
    add_layer_requested()
    remove_layer_requested()
    """

    layer_selected            = Signal(int)
    layer_visibility_changed  = Signal(int)
    add_layer_requested       = Signal()
    remove_layer_requested    = Signal()
    layer_renamed = Signal(int, str)  # idx, new_name
    layer_opacity_changed = Signal(int, float)  # idx, opacity 0.0-1.0
    duplicate_layer_requested = Signal(int)

    def __init__(self, i18n=None, parent=None):
        super().__init__(parent)
        self.setFixedWidth(168)
        self._doc:         SpriteDocument | None = None
        self._frame_idx:   int = 0
        self._active_idx:  int = 0
        self._items:       list[LayerItem] = []
        self._i18n = i18n
        self._theme_name  = "dark"

        self._build_ui()

    def _t(self, key: str) -> str:
        return self._i18n.t(key) if self._i18n else key.split(".")[-1]

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Header ────────────────────────────────────────────────────────────
        header = QWidget()
        header.setObjectName("layers_header")
        header.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        header.setFixedHeight(28)
        self._header = header
        h_lay = QHBoxLayout(header)
        h_lay.setContentsMargins(8, 0, 6, 0)

        lbl = self._t("sprited.layers_title") if self._i18n else "LAYERS"
        self._lbl_header = QLabel(lbl)

        self._btn_add = QPushButton("+")
        self._btn_add.setFixedSize(18, 18)
        self._btn_add.setFlat(True)
        self._btn_add.setToolTip(self._i18n.t("sprited.add_layer") if self._i18n else "New layer")
        self._btn_add.clicked.connect(self.add_layer_requested)

        self._btn_del = QPushButton("−")
        self._btn_del.setFixedSize(18, 18)
        self._btn_del.setFlat(True)
        self._btn_del.setToolTip(self._i18n.t("sprited.remove_layer") if self._i18n else "Delete layer")
        self._btn_del.clicked.connect(self.remove_layer_requested)

        h_lay.addWidget(self._lbl_header)
        h_lay.addStretch()
        h_lay.addWidget(self._btn_add)
        h_lay.addWidget(self._btn_del)
        root.addWidget(header)

        # ── Scrollable list ───────────────────────────────────────────────────
        self._list_widget = QWidget()
        self._list_layout = QVBoxLayout(self._list_widget)
        self._list_layout.setContentsMargins(4, 4, 4, 4)
        self._list_layout.setSpacing(2)
        self._list_layout.addStretch()

        self._scroll = QScrollArea()
        self._scroll.setWidget(self._list_widget)
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        root.addWidget(self._scroll, 1)

        self.apply_theme("dark")

    # ── Public API ────────────────────────────────────────────────────────────

    def set_document(self, doc: SpriteDocument):
        self._doc = doc
        self._active_idx = 0
        self.refresh()

    def set_frame(self, idx: int):
        self._frame_idx = idx
        self._refresh_thumbnails()

    def set_active(self, idx: int):
        self._active_idx = idx
        for item in self._items:
            item.set_active(item._idx == idx)

    def refresh(self):
        """Rebuild the layer list from scratch."""
        # Clear old items
        for item in self._items:
            self._list_layout.removeWidget(item)
            item.deleteLater()
        self._items.clear()

        if self._doc is None:
            return

        for i, layer in enumerate(self._doc.layers):
            item = LayerItem(i, layer.name, layer.visible, layer.opacity, i18n=self._i18n,
                             theme_name=getattr(self, "_theme_name", "dark"))
            item.set_active(i == self._active_idx)
            # thumbnail
            if self._frame_idx < len(layer.images):
                item.set_thumbnail(layer.images[self._frame_idx])
            item.clicked.connect(self._on_item_clicked)
            item.vis_toggled.connect(self._on_vis_toggled)
            self._list_layout.insertWidget(
                self._list_layout.count() - 1, item)
            self._items.append(item)

    def _refresh_thumbnails(self):
        if self._doc is None:
            return
        for item in self._items:
            li = item._idx
            if li < len(self._doc.layers):
                layer = self._doc.layers[li]
                if self._frame_idx < len(layer.images):
                    item.set_thumbnail(layer.images[self._frame_idx])

    def refresh_thumbnails(self):
        self._refresh_thumbnails()

    def _on_item_clicked(self, idx: int):
        self.set_active(idx)
        self.layer_selected.emit(idx)

    def _on_vis_toggled(self, idx: int):
        self.layer_visibility_changed.emit(idx)

    def apply_theme(self, theme_name: str) -> None:
        from orvyx.editor.ui.theme import get_sprited_theme
        self._theme_name = theme_name
        c  = get_chrome_colors(theme_name)
        et = get_editor_theme(theme_name)
        sp  = get_sprited_theme(theme_name)
        ap = et["app"]
        bg = sp["canvas_bg"]

        self.setStyleSheet(f"""
            QWidget#layers_header {{
                background: {bg};
                border-bottom: 1px solid {c['border']};
            }}
            QScrollArea {{ border: none; background: {bg}; }}
            QWidget {{ background: {bg}; }}
        """)
        self._lbl_header.setStyleSheet(
            f"font-size: 9px; letter-spacing: 2px; color: {ap['fg_dim']};"
        )
        btn_style = f"color: {ap['fg_dim']}; font-size: 15px;"
        self._btn_add.setStyleSheet(btn_style)
        self._btn_del.setStyleSheet(btn_style)

        for item in self._items:
            item.apply_theme(theme_name)