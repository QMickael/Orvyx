"""
timeline_widget.py — Frame timeline strip for SpritEd.
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QScrollArea,
    QLabel, QPushButton, QSizePolicy, QFrame,
)
from PySide6.QtGui import QPainter, QColor, QImage, QPixmap
from PySide6.QtCore import Qt, Signal, QSize

from orvyx.editor.ui.theme import get_chrome_colors, get_editor_theme

from orvyx.editor.ui.tabs.spritEd.sprite_data import SpriteDocument, composite_qimage


THUMB_W = 36
THUMB_H = 36
ITEM_W  = 44
ITEM_H  = 52


class _FrameThumb(QWidget):
    """Single frame thumbnail in the timeline."""

    clicked = Signal(int)
    duplicate_frame_requested = Signal(int)

    def __init__(self, idx: int, i18n=None, theme_name: str = "dark", parent=None):
        super().__init__(parent)
        self._idx    = idx
        self._active = False
        self._i18n = i18n
        self._theme_name = theme_name
        self.setFixedSize(ITEM_W, ITEM_H)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAcceptDrops(True)

        lay = QPainter.__class__  # just for typing
        root = QVBoxLayout(self)
        root.setContentsMargins(4, 4, 4, 2)
        root.setSpacing(2)

        self._thumb_lbl = QLabel()
        self._thumb_lbl.setFixedSize(THUMB_W, THUMB_H)
        self._thumb_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._thumb_lbl.setStyleSheet(
            "border: 1px solid #333; border-radius: 2px;"
            "background: repeating-conic-gradient(#222 0% 25%, #1a1a1a 0% 50%) 0 0 / 6px 6px;"
        )

        self._num_lbl = QLabel(str(idx + 1))
        self._num_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._num_lbl.setStyleSheet("font-size: 9px; color: #555;")

        root.addWidget(self._thumb_lbl)
        root.addWidget(self._num_lbl)

        self._set_style()

        self.apply_theme(theme_name)


    def apply_theme(self, theme_name: str) -> None:
        self._theme_name = theme_name
        c  = get_chrome_colors(theme_name)
        et = get_editor_theme(theme_name)
        ap = et["app"]
        ed = et["editor"]

        self._thumb_lbl.setStyleSheet(
            f"border: 1px solid {c['border']}; border-radius: 2px;"
            f"background: {ed['bg']};"
        )
        self._num_lbl.setStyleSheet(
            f"font-size: 9px; color: {ap['fg_dim']};"
        )
        self._set_style()

    def _set_style(self):
        ap = get_editor_theme(self._theme_name)["app"]
        if self._active:
            self.setStyleSheet(
                f"background: {ap['checked']}; border: 1px solid {ap['accent']}; border-radius: 4px;"
            )
        else:
            self.setStyleSheet(
                "background: transparent; border: 1px solid transparent; border-radius: 4px;"
            )

    def set_active(self, active: bool):
        self._active = active
        self._set_style()
        ap = get_editor_theme(self._theme_name)["app"]
        self._num_lbl.setStyleSheet(
            f"font-size: 9px; color: {ap['accent'] if active else ap['fg_dim']};"
        )

    def set_thumbnail(self, img: QImage):
        pix = QPixmap.fromImage(
            img.scaled(THUMB_W, THUMB_H,
                       Qt.AspectRatioMode.KeepAspectRatio,
                       Qt.TransformationMode.FastTransformation)
        )
        self._thumb_lbl.setPixmap(pix)



    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self._idx)

    def contextMenuEvent(self, event):
        from PySide6.QtWidgets import QMenu
        menu = QMenu(self)
        label = self._i18n.t("sprited.duplicate_frame") if self._i18n else "Duplicate"
        dup = menu.addAction(label)
        action = menu.exec(event.globalPos())
        if action == dup:
            self.clicked.emit(self._idx)  # sélectionne d'abord
            # remonte au TimelineWidget via le parent
            p = self.parent()
            while p is not None:
                if hasattr(p, "duplicate_frame_requested"):
                    p.duplicate_frame_requested.emit(self._idx)
                    break
                p = p.parent()

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.MouseButton.LeftButton:
            from PySide6.QtCore import QMimeData
            from PySide6.QtGui import QDrag
            drag = QDrag(self)
            mime = QMimeData()
            mime.setText(str(self._idx))
            drag.setMimeData(mime)
            drag.exec(Qt.DropAction.MoveAction)

    def dragEnterEvent(self, event):
        if event.mimeData().hasText():
            event.acceptProposedAction()

    def dropEvent(self, event):
        from_idx = int(event.mimeData().text())
        if from_idx != self._idx:
            p = self.parent()
            while p is not None:
                if hasattr(p, "frame_moved"):
                    p.frame_moved.emit(from_idx, self._idx)
                    break
                p = p.parent()
        event.acceptProposedAction()


class TimelineWidget(QWidget):
    """
    Horizontal strip showing all frames of the document.

    Signals
    -------
    frame_selected(idx)
    add_frame_requested()
    remove_frame_requested()
    duplicate_frame_requested()
    """

    frame_selected       = Signal(int)
    add_frame_requested  = Signal()
    remove_frame_requested = Signal()
    duplicate_frame_requested = Signal(int)
    frame_moved = Signal(int, int)  # from_idx, to_idx

    def __init__(self, i18n=None, parent=None):
        super().__init__(parent)
        self.setFixedHeight(ITEM_H + 28)
        self._doc:        SpriteDocument | None = None
        self._active_idx: int = 0
        self._thumbs:     list[_FrameThumb] = []
        self._i18n       = i18n
        self._theme_name = "dark"
        self._i18n = i18n
        self._build_ui()
        self.apply_theme("dark")

    
    def apply_theme(self, theme_name: str) -> None:
        from orvyx.editor.ui.theme import get_sprited_theme
        self._theme_name = theme_name
        c  = get_chrome_colors(theme_name)
        et = get_editor_theme(theme_name)
        sp  = get_sprited_theme(theme_name)
        ap = et["app"]
        bg  = sp["canvas_bg"]

        self.setStyleSheet(f"""
            QWidget#timeline_header {{
                background: {bg};
                border-bottom: 1px solid {c['border']};
            }}
            QScrollArea {{ border: none; background: {bg}; }}
            QWidget {{ background: {bg}; }}
        """)

        self._lbl_header.setText(
            self._i18n.t("sprited.timeline_title") if self._i18n else "FRAMES"
        )
        self._lbl_header.setStyleSheet(
            f"font-size: 9px; letter-spacing: 2px; color: {ap['fg_dim']};"
        )
        btn_style = f"color: {ap['fg_dim']}; font-size: 15px;"
        self._btn_add.setStyleSheet(btn_style)
        self._btn_del.setStyleSheet(btn_style)

        if self._i18n:
            self._btn_add.setToolTip(self._i18n.t("sprited.add_frame"))
            self._btn_del.setToolTip(self._i18n.t("sprited.remove_frame"))

        for thumb in self._thumbs:
            thumb.apply_theme(theme_name)


    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Header ────────────────────────────────────────────────────────────
        header = QWidget()
        header.setObjectName("timeline_header")
        header.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        header.setFixedHeight(24)
        self._header = header
        h_lay = QHBoxLayout(header)
        h_lay.setContentsMargins(8, 0, 6, 0)

        self._lbl_header = QLabel()
        self._btn_add = QPushButton("+")
        self._btn_add.setFixedSize(18, 18)
        self._btn_add.setFlat(True)
        self._btn_add.clicked.connect(self.add_frame_requested)

        self._btn_del = QPushButton("−")
        self._btn_del.setFixedSize(18, 18)
        self._btn_del.setFlat(True)
        self._btn_del.clicked.connect(self.remove_frame_requested)

        h_lay.addWidget(self._lbl_header)
        h_lay.addStretch()
        h_lay.addWidget(self._btn_add)
        h_lay.addWidget(self._btn_del)
        root.addWidget(header)

        # ── Scrollable strip ──────────────────────────────────────────────────
        self._strip = QWidget()
        self._strip_lay = QHBoxLayout(self._strip)
        self._strip_lay.setContentsMargins(4, 2, 4, 2)
        self._strip_lay.setSpacing(2)
        self._strip_lay.addStretch()

        self._scroll = QScrollArea()
        self._scroll.setWidget(self._strip)
        self._scroll.setWidgetResizable(True)
        self._scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._scroll.setFixedHeight(ITEM_H + 6)
        root.addWidget(self._scroll)


    # ── Public API ────────────────────────────────────────────────────────────

    def set_document(self, doc: SpriteDocument):
        self._doc = doc
        self._active_idx = 0
        self.refresh()

    def set_active(self, idx: int):
        self._active_idx = idx
        for t in self._thumbs:
            t.set_active(t._idx == idx)

    def refresh(self):
        """Rebuild thumbnails from scratch."""
        for t in self._thumbs:
            self._strip_lay.removeWidget(t)
            t.deleteLater()
        self._thumbs.clear()

        if self._doc is None:
            return

        for i in range(self._doc.frame_count):
            thumb = _FrameThumb(i, i18n=self._i18n, theme_name=self._theme_name)
            thumb.set_active(i == self._active_idx)
            thumb.set_thumbnail(composite_qimage(self._doc, i))
            thumb.clicked.connect(self._on_thumb_clicked)
            self._strip_lay.insertWidget(self._strip_lay.count() - 1, thumb)
            self._thumbs.append(thumb)

    def refresh_thumbnails(self):
        """Refresh only the thumbnail images (no rebuild)."""
        if self._doc is None:
            return
        for thumb in self._thumbs:
            if thumb._idx < self._doc.frame_count:
                thumb.set_thumbnail(composite_qimage(self._doc, thumb._idx))

    def _on_thumb_clicked(self, idx: int):
        self.set_active(idx)
        self.frame_selected.emit(idx)