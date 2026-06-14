"""
layers_widget.py — Layers panel for SpritEd.
"""
from __future__ import annotations

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QScrollArea, QSizePolicy, QFrame, QSlider
)
from PyQt6.QtGui import QPainter, QColor, QPixmap, QImage
from PyQt6.QtCore import Qt, pyqtSignal, QSize

from orvyx.editor.ui.tabs.spritEd.sprite_data import SpriteDocument, pil_to_qimage


# ── LayerItem ─────────────────────────────────────────────────────────────────

class LayerItem(QWidget):
    """Single row in the layers list."""

    clicked       = pyqtSignal(int)   # layer index
    vis_toggled   = pyqtSignal(int)   # layer index

    # Fixed size for the thumbnail
    THUMB_W, THUMB_H = 28, 28

    def __init__(self, layer_idx: int, name: str,
                 visible: bool, opacity: float = 1.0, i18n=None, parent=None):
        super().__init__(parent)
        self._idx     = layer_idx
        self._active  = False
        self._thumb   : QPixmap | None = None
        self._i18n    = i18n

        self.setFixedHeight(40)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,
                           QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(5)

        # Thumbnail label
        self._thumb_lbl = QLabel()
        self._thumb_lbl.setFixedSize(self.THUMB_W, self.THUMB_H)
        self._thumb_lbl.setStyleSheet(
            "border: 1px solid #333; border-radius: 3px;"
            "background: repeating-conic-gradient(#222 0% 25%, #1a1a1a 0% 50%) 0 0 / 6px 6px;"
        )

        # Name
        self._name_lbl = QLabel(name)
        self._name_lbl.mouseDoubleClickEvent = lambda e: self._start_rename()
        self._name_lbl.setStyleSheet("font-size: 11px; color: #ccc;")
        self._name_lbl.setSizePolicy(QSizePolicy.Policy.Expanding,
                                      QSizePolicy.Policy.Preferred)

        # Visibility button
        self._vis_btn = QPushButton("👁" if visible else "⊘")
        self._vis_btn.setFixedSize(22, 22)
        self._vis_btn.setFlat(True)
        self._vis_btn.setStyleSheet("font-size: 12px; color: #666;")
        self._vis_btn.clicked.connect(lambda: self.vis_toggled.emit(self._idx))

        # Layer opacity
        self._opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self._opacity_slider.setRange(0, 100)
        self._opacity_slider.setValue(int(opacity * 100))
        self._opacity_slider.setFixedWidth(48)
        self._opacity_slider.setToolTip(f"{int(opacity * 100)}%")
        self._opacity_slider.setStyleSheet("QSlider::groove:horizontal{height:3px;background:#333;} QSlider::handle:horizontal{width:8px;height:8px;margin:-3px 0;background:#8a6fc0;border-radius:4px;}")
        self._opacity_slider.valueChanged.connect(self._on_opacity_changed)


        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)
        
        layout.addWidget(self._thumb_lbl)
        layout.addWidget(self._name_lbl)
        layout.addWidget(self._vis_btn)
        layout.addWidget(self._opacity_slider)


    def set_active(self, active: bool):
        self._active = active
        self.setStyleSheet(
            "background: #1f1830; border: 1px solid #5a3fa0;"
            "border-radius: 4px;" if active else
            "background: transparent; border: 1px solid transparent;"
            "border-radius: 4px;"
        )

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
        from PyQt6.QtWidgets import QLineEdit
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
        from PyQt6.QtWidgets import QMenu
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

    layer_selected            = pyqtSignal(int)
    layer_visibility_changed  = pyqtSignal(int)
    add_layer_requested       = pyqtSignal()
    remove_layer_requested    = pyqtSignal()
    layer_renamed = pyqtSignal(int, str)  # idx, new_name
    layer_opacity_changed = pyqtSignal(int, float)  # idx, opacity 0.0-1.0
    duplicate_layer_requested = pyqtSignal(int)

    def __init__(self, i18n=None, parent=None):
        super().__init__(parent)
        self.setFixedWidth(168)
        self._doc:         SpriteDocument | None = None
        self._frame_idx:   int = 0
        self._active_idx:  int = 0
        self._items:       list[LayerItem] = []
        self._i18n = i18n

        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Header ────────────────────────────────────────────────────────────
        header = QWidget()
        header.setFixedHeight(28)
        header.setStyleSheet("background: #111114; border-bottom: 1px solid #2a2a30;")
        h_lay = QHBoxLayout(header)
        h_lay.setContentsMargins(8, 0, 6, 0)
        lbl = QLabel("LAYERS")
        lbl.setStyleSheet("font-size: 9px; letter-spacing: 2px; color: #555;")
        add_btn = QPushButton("+")
        add_btn.setFixedSize(18, 18)
        add_btn.setFlat(True)
        add_btn.setStyleSheet("color: #666; font-size: 15px;")
        add_btn.setToolTip("New layer")
        add_btn.clicked.connect(self.add_layer_requested)
        del_btn = QPushButton("−")
        del_btn.setFixedSize(18, 18)
        del_btn.setFlat(True)
        del_btn.setStyleSheet("color: #666; font-size: 15px;")
        del_btn.setToolTip("Delete layer")
        del_btn.clicked.connect(self.remove_layer_requested)
        h_lay.addWidget(lbl)
        h_lay.addStretch()
        h_lay.addWidget(add_btn)
        h_lay.addWidget(del_btn)
        root.addWidget(header)

        # ── Scrollable list ───────────────────────────────────────────────────
        self._list_widget = QWidget()
        self._list_layout = QVBoxLayout(self._list_widget)
        self._list_layout.setContentsMargins(4, 4, 4, 4)
        self._list_layout.setSpacing(2)
        self._list_layout.addStretch()

        scroll = QScrollArea()
        scroll.setWidget(self._list_widget)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("border: none; background: #111114;")
        root.addWidget(scroll, 1)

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
            item = LayerItem(i, layer.name, layer.visible, layer.opacity, i18n=self._i18n)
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