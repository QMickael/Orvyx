"""
timeline_widget.py — Frame timeline strip for SpritEd.

``TimelineWidget`` est un panneau ancrable (OrvyxDockWidget) : bande de
vignettes des images, vitesse d'animation (images par seconde) et actions de
l'en-tête (ajouter, dupliquer, supprimer). Couleurs : rôles du ThemeManager.
"""
from __future__ import annotations

from PySide6.QtCore import QMimeData, Qt, Signal
from PySide6.QtGui import QDrag, QImage, QPixmap
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QMenu, QScrollArea, QSpinBox, QVBoxLayout, QWidget,
)

from orvyx.editor.i18n import QT_TRANSLATE_NOOP, translate
from orvyx.editor.ui.common.dock import OrvyxDockWidget
from orvyx.editor.ui.common.metrics import Metrics, Spacing
from orvyx.editor.ui.common.theme_manager import ThemeManager
from orvyx.editor.ui.tabs.sprite_editor.sprite_data import SpriteDocument, composite_qimage


THUMB_W = 36
THUMB_H = 36
ITEM_W  = 44
ITEM_H  = 52


class _FrameThumb(QWidget):
    """Single frame thumbnail in the timeline."""

    clicked = Signal(int)
    duplicate_requested = Signal(int)
    moved = Signal(int, int)          # from_idx, to_idx

    def __init__(self, idx: int, theme_name: str | None = None, parent=None):
        super().__init__(parent)
        self._idx    = idx
        self._active = False
        self.theme = ThemeManager.instance()
        self.setObjectName("sprite_frame")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedSize(ITEM_W, ITEM_H)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAcceptDrops(True)

        root = QVBoxLayout(self)
        root.setContentsMargins(Spacing.SM, Spacing.SM, Spacing.SM, Spacing.XS)
        root.setSpacing(Spacing.XS)

        self._thumb_lbl = QLabel()
        self._thumb_lbl.setObjectName("sprite_frame_thumb")
        self._thumb_lbl.setFixedSize(THUMB_W, THUMB_H)
        self._thumb_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._num_lbl = QLabel(str(idx + 1))
        self._num_lbl.setObjectName("sprite_frame_number")
        self._num_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        root.addWidget(self._thumb_lbl)
        root.addWidget(self._num_lbl)
        self.apply_theme()

    def apply_theme(self, theme_name: str | None = None) -> None:
        t = self.theme
        bg = t.get_css("accent.soft") if self._active else "transparent"
        border = t.get_css("accent") if self._active else "transparent"
        number = t.get_css("accent") if self._active else t.get_css("text.secondary")
        self.setStyleSheet(f"""
            QWidget#sprite_frame {{
                background: {bg}; border: {Metrics.BORDER}px solid {border};
                border-radius: {Metrics.RADIUS}px;
            }}
            QWidget#sprite_frame:hover {{ background: {t.get_css("surface.hover")}; }}
            QLabel {{ background: transparent; border: none; }}
            QLabel#sprite_frame_thumb {{
                border: {Metrics.BORDER}px solid {t.get_css("border")}; border-radius: 2px;
                background: {t.get_css("window.bg")};
            }}
            QLabel#sprite_frame_number {{ font-size: 9px; color: {number}; }}
        """)

    def set_active(self, active: bool):
        self._active = active
        self.apply_theme()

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
        t = self.theme
        menu = QMenu(self)
        menu.setStyleSheet(f"""
            QMenu {{ background: {t.get_css("window.bg")}; color: {t.get_css("text")};
                     border: {Metrics.BORDER}px solid {t.get_css("border")}; }}
            QMenu::item:selected {{ background: {t.get_css("accent.soft")}; color: {t.get_css("accent")}; }}
        """)
        dup = menu.addAction(t.get_icon("file.copy"), translate("SpritEd", "Duplicate frame"))
        if menu.exec(event.globalPos()) is dup:
            self.clicked.emit(self._idx)  # sélectionne d'abord
            self.duplicate_requested.emit(self._idx)

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.MouseButton.LeftButton:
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
            self.moved.emit(from_idx, self._idx)
        event.acceptProposedAction()


class TimelineWidget(OrvyxDockWidget):
    """
    Panneau ancrable des images de l'animation.

    Signals
    -------
    frame_selected(idx)
    add_frame_requested()
    remove_frame_requested()
    duplicate_frame_requested(idx)
    frame_moved(from_idx, to_idx)
    fps_changed(fps)
    """

    frame_selected       = Signal(int)
    add_frame_requested  = Signal()
    remove_frame_requested = Signal()
    duplicate_frame_requested = Signal(int)
    frame_moved = Signal(int, int)  # from_idx, to_idx
    fps_changed = Signal(int)

    def __init__(self, parent=None):
        self._doc:        SpriteDocument | None = None
        self._active_idx: int = 0
        self._thumbs:     list[_FrameThumb] = []
        self._content: QWidget | None = None
        super().__init__("sprite.timeline", QT_TRANSLATE_NOOP("SpritEd", "Frames"), parent,
                         tr_context="SpritEd", floatable=True, movable=True)
        self.add_title_action("frame.add", QT_TRANSLATE_NOOP("SpritEd", "Add frame"),
                              "list.add", self.add_frame_requested.emit)
        self.add_title_action("frame.duplicate", QT_TRANSLATE_NOOP("SpritEd", "Duplicate frame"),
                              "file.copy", lambda: self.duplicate_frame_requested.emit(self._active_idx))
        self.add_title_action("frame.delete", QT_TRANSLATE_NOOP("SpritEd", "Delete frame"),
                              "list.remove", self.remove_frame_requested.emit)
        self._build_ui()

    def _build_ui(self):
        self._content = QWidget()
        self._content.setObjectName("sprite_timeline_content")
        root = QHBoxLayout(self._content)
        root.setContentsMargins(Spacing.SM, 0, 0, 0)
        root.setSpacing(Spacing.MD)

        # Vitesse de l'animation
        fps_box = QVBoxLayout()
        fps_box.setSpacing(Spacing.XS)
        self._lbl_fps = QLabel()
        self._lbl_fps.setObjectName("sprite_timeline_label")
        self._spin_fps = QSpinBox()
        self._spin_fps.setRange(1, 60)
        self._spin_fps.setValue(8)
        self._spin_fps.setSuffix(" fps")
        self._spin_fps.valueChanged.connect(self.fps_changed.emit)
        fps_box.addStretch()
        fps_box.addWidget(self._lbl_fps)
        fps_box.addWidget(self._spin_fps)
        fps_box.addStretch()
        root.addLayout(fps_box)

        self._strip = QWidget()
        self._strip.setObjectName("sprite_timeline_strip")
        self._strip_lay = QHBoxLayout(self._strip)
        self._strip_lay.setContentsMargins(Spacing.XS, Spacing.XS, Spacing.XS, Spacing.XS)
        self._strip_lay.setSpacing(Spacing.XS)
        self._strip_lay.addStretch()

        self._scroll = QScrollArea()
        self._scroll.setWidget(self._strip)
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._scroll.setFixedHeight(ITEM_H + 16)
        root.addWidget(self._scroll, 1)
        self.setWidget(self._content)
        self._retranslate()
        self._apply_theme()

    # ── Thème / langue ────────────────────────────────────────────────────

    def _apply_theme(self) -> None:
        super()._apply_theme()
        if self._content is None:          # appelé par le constructeur parent
            return
        t = self.theme
        self._content.setStyleSheet(f"""
            QWidget#sprite_timeline_content, QWidget#sprite_timeline_strip, QScrollArea {{
                background: {t.get_css("window.bg")}; border: none;
            }}
            QLabel#sprite_timeline_label {{ color: {t.get_css("text.secondary")}; }}
        """)
        for thumb in self._thumbs:
            thumb.apply_theme()

    def _retranslate(self) -> None:
        super()._retranslate()
        if self._content is not None:
            self._lbl_fps.setText(translate("SpritEd", "Speed"))
            self._spin_fps.setToolTip(translate("SpritEd", "Animation frame rate"))

    def apply_theme(self, theme_name: str | None = None) -> None:
        """Compatibilité : le panneau suit déjà le ThemeManager tout seul."""
        self._apply_theme()

    # ── Public API ────────────────────────────────────────────────────────────

    @property
    def fps(self) -> int:
        """Vitesse de l'animation (images par seconde)."""
        return self._spin_fps.value()

    def set_fps(self, fps: int) -> None:
        """Affiche la vitesse du document (sans émettre ``fps_changed``)."""
        self._spin_fps.blockSignals(True)
        self._spin_fps.setValue(fps)
        self._spin_fps.blockSignals(False)

    def set_document(self, doc: SpriteDocument):
        """Affiche les images de ``doc`` (et sa vitesse)."""
        self._doc = doc
        self._active_idx = 0
        self.set_fps(doc.frame_rate)
        self.refresh()

    def set_active(self, idx: int):
        """Met en avant l'image ``idx``."""
        self._active_idx = idx
        for t in self._thumbs:
            t.set_active(t._idx == idx)

    def refresh(self):
        """Rebuild thumbnails from scratch."""
        for t in self._thumbs:
            self._strip_lay.removeWidget(t)
            t.hide()                         # sinon visible jusqu'à sa destruction différée
            t.deleteLater()
        self._thumbs.clear()

        if self._doc is not None:
            for i in range(self._doc.frame_count):
                thumb = _FrameThumb(i)
                thumb.set_active(i == self._active_idx)
                thumb.set_thumbnail(composite_qimage(self._doc, i))
                thumb.clicked.connect(self._on_thumb_clicked)
                thumb.duplicate_requested.connect(self.duplicate_frame_requested.emit)
                thumb.moved.connect(self.frame_moved.emit)
                self._strip_lay.insertWidget(self._strip_lay.count() - 1, thumb)
                self._thumbs.append(thumb)
        self.title_action("frame.delete").setEnabled(len(self._thumbs) > 1)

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
