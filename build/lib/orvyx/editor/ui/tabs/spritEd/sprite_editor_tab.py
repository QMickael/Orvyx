from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFileDialog, QScrollArea,
    QSpinBox, QCheckBox, QFrame, QColorDialog
)
from PyQt6.QtGui import (
    QPixmap, QPainter, QPen, QColor, QTransform,
    QDragEnterEvent, QDragLeaveEvent, QDropEvent
)
from PyQt6.QtCore import Qt, QRect, pyqtSignal

from orvyx.editor.i18n.i18n import I18n


ZOOM_STEPS = [0.1, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0, 4.0]
ZOOM_DEFAULT_INDEX = 4  # 1.0

IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".bmp", ".gif")


# ──────────────────────────────────────────────────────────────────────────────
# QScrollArea qui gère le drag & drop lui-même (évite le problème du viewport)
# ──────────────────────────────────────────────────────────────────────────────

class DroppableScrollArea(QScrollArea):
    """QScrollArea sous-classé pour capturer les events drag directement."""

    image_dropped = pyqtSignal(str)   # path de l'image droppée
    drag_entered  = pyqtSignal()
    drag_left     = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            path = event.mimeData().urls()[0].toLocalFile()
            if path.lower().endswith(IMAGE_EXTENSIONS):
                event.acceptProposedAction()
                self.drag_entered.emit()
                return
        event.ignore()

    def dragLeaveEvent(self, event: QDragLeaveEvent):
        self.drag_left.emit()

    def dropEvent(self, event: QDropEvent):
        if event.mimeData().hasUrls():
            path = event.mimeData().urls()[0].toLocalFile()
            if path.lower().endswith(IMAGE_EXTENSIONS):
                event.acceptProposedAction()
                self.image_dropped.emit(path)
                return
        event.ignore()


# ──────────────────────────────────────────────────────────────────────────────
# Canvas
# ──────────────────────────────────────────────────────────────────────────────

class SpriteCanvas(QLabel):
    """Label personnalisé qui dessine la grille par-dessus l'image."""

    zoom_in_requested  = pyqtSignal()
    zoom_out_requested = pyqtSignal()
    frame_selected     = pyqtSignal(int, int)  # col, row

    def __init__(self):
        super().__init__()
        self._pixmap     = None
        self._show_grid  = True
        self._frame_w    = 32
        self._frame_h    = 32
        self._grid_color = QColor(255, 0, 0, 180)
        self._zoom       = 1.0
        self._selected   = None  # (col, row) ou None

    # ── Setters ───────────────────────────────────────────────

    def set_pixmap(self, pixmap: QPixmap):
        self._pixmap   = pixmap
        self._selected = None
        self._refresh_size()
        self.update()

    def set_grid(self, frame_w: int, frame_h: int, show: bool, color: QColor = None):
        self._frame_w   = max(1, frame_w)
        self._frame_h   = max(1, frame_h)
        self._show_grid = show
        if color:
            self._grid_color = color
        if self._selected and self._pixmap:
            max_col = max(0, self._pixmap.width()  // self._frame_w - 1)
            max_row = max(0, self._pixmap.height() // self._frame_h - 1)
            col, row = self._selected
            if col > max_col or row > max_row:
                self._selected = None
        self.update()

    def set_zoom(self, zoom: float):
        self._zoom = max(0.1, zoom)
        self._refresh_size()
        self.update()

    def set_drop_highlight(self, active: bool):
        if active:
            self.setStyleSheet("border: 2px dashed #4fc3f7;")
        else:
            if self._pixmap is None:
                self.setStyleSheet("color: grey; border: 2px dashed #555;")
            else:
                self.setStyleSheet("")

    def clear_selection(self):
        self._selected = None
        self.update()

    # ── Interne ───────────────────────────────────────────────

    def _refresh_size(self):
        if self._pixmap:
            self.resize(
                int(self._pixmap.width()  * self._zoom),
                int(self._pixmap.height() * self._zoom),
            )

    def _frame_at(self, px: int, py: int):
        if self._pixmap is None or self._frame_w <= 0 or self._frame_h <= 0:
            return None
        col = int(px / (self._frame_w * self._zoom))
        row = int(py / (self._frame_h * self._zoom))
        max_col = self._pixmap.width()  // self._frame_w - 1
        max_row = self._pixmap.height() // self._frame_h - 1
        if col > max_col or row > max_row:
            return None
        return col, row

    # ── Événements ────────────────────────────────────────────

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._pixmap:
            pos   = event.position().toPoint()
            frame = self._frame_at(pos.x(), pos.y())
            if frame:
                self._selected = frame
                self.frame_selected.emit(*frame)
                self.update()

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            if event.angleDelta().y() > 0:
                self.zoom_in_requested.emit()
            else:
                self.zoom_out_requested.emit()
            event.accept()
        else:
            super().wheelEvent(event)

    # ── Rendu ─────────────────────────────────────────────────

    def paintEvent(self, event):
        if self._pixmap is None:
            super().paintEvent(event)
            return

        painter = QPainter(self)

        scaled = self._pixmap.transformed(
            QTransform().scale(self._zoom, self._zoom),
            Qt.TransformationMode.FastTransformation,
        )
        painter.drawPixmap(0, 0, scaled)

        fw = int(self._frame_w * self._zoom)
        fh = int(self._frame_h * self._zoom)
        w  = scaled.width()
        h  = scaled.height()

        if self._show_grid and fw > 0 and fh > 0:
            pen = QPen(self._grid_color)
            pen.setWidth(1)
            painter.setPen(pen)
            x = 0
            while x <= w:
                painter.drawLine(x, 0, x, h)
                x += fw
            y = 0
            while y <= h:
                painter.drawLine(0, y, w, y)
                y += fh

        if self._selected and fw > 0 and fh > 0:
            col, row = self._selected
            rect = QRect(col * fw, row * fh, fw, fh)
            painter.fillRect(rect, QColor(255, 255, 255, 50))
            sel_pen = QPen(QColor(255, 255, 255, 230))
            sel_pen.setWidth(2)
            painter.setPen(sel_pen)
            painter.drawRect(rect)

        painter.end()


# ──────────────────────────────────────────────────────────────────────────────
# Tab principal
# ──────────────────────────────────────────────────────────────────────────────

class SpriteEditorTab(QWidget):
    def __init__(self, i18n: I18n):
        super().__init__()
        self._i18n           = i18n
        self._current_pixmap = None
        self._current_path   = None
        self._grid_color     = QColor(255, 0, 0, 180)
        self._zoom_index     = ZOOM_DEFAULT_INDEX
        self._setup_ui()

    def _t(self, key: str, **kwargs) -> str:
        s = self._i18n.t(key)
        return s.format(**kwargs) if kwargs else s

    def _setup_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        # ── Toolbar ──────────────────────────────────────────
        toolbar = QHBoxLayout()

        self.btn_open = QPushButton(self._t("spritEd.btn.open"))
        self.btn_open.clicked.connect(self._open_image)

        self.lbl_filename = QLabel(self._t("spritEd.no_file"))
        self.lbl_filename.setStyleSheet("color: grey;")

        self.btn_zoom_out = QPushButton("−")
        self.btn_zoom_out.setFixedWidth(28)
        self.btn_zoom_out.setToolTip(self._t("spritEd.zoom.out"))
        self.btn_zoom_out.clicked.connect(self._zoom_out)

        self.lbl_zoom = QLabel(self._zoom_label())
        self.lbl_zoom.setFixedWidth(46)
        self.lbl_zoom.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.btn_zoom_in = QPushButton("+")
        self.btn_zoom_in.setFixedWidth(28)
        self.btn_zoom_in.setToolTip(self._t("spritEd.zoom.in"))
        self.btn_zoom_in.clicked.connect(self._zoom_in)

        self.btn_zoom_reset = QPushButton("1:1")
        self.btn_zoom_reset.setFixedWidth(36)
        self.btn_zoom_reset.setToolTip(self._t("spritEd.zoom.reset"))
        self.btn_zoom_reset.clicked.connect(self._zoom_reset)

        toolbar.addWidget(self.btn_open)
        toolbar.addWidget(self.lbl_filename)
        toolbar.addStretch()
        toolbar.addWidget(self.btn_zoom_out)
        toolbar.addWidget(self.lbl_zoom)
        toolbar.addWidget(self.btn_zoom_in)
        toolbar.addWidget(self.btn_zoom_reset)

        # ── Panneau grille ───────────────────────────────────
        grid_panel = QHBoxLayout()

        self.chk_grid = QCheckBox(self._t("spritEd.grid.show"))
        self.chk_grid.setChecked(True)
        self.chk_grid.toggled.connect(self._update_grid)

        self.spin_fw   = self._make_spinbox(self._t("spritEd.grid.frame_w"), 1, 2048, 32)
        self.spin_fh   = self._make_spinbox(self._t("spritEd.grid.frame_h"), 1, 2048, 32)
        self.spin_cols = QSpinBox(); self.spin_cols.setRange(1, 512); self.spin_cols.setValue(1)
        self.spin_rows = QSpinBox(); self.spin_rows.setRange(1, 512); self.spin_rows.setValue(1)

        self.spin_cols.valueChanged.connect(self._sync_from_cols_rows)
        self.spin_rows.valueChanged.connect(self._sync_from_cols_rows)
        self.spin_fw.valueChanged.connect(self._sync_from_frame_size)
        self.spin_fh.valueChanged.connect(self._sync_from_frame_size)

        self.btn_color = QPushButton("🎨")
        self.btn_color.setFixedWidth(32)
        self.btn_color.setToolTip(self._t("spritEd.grid.color"))
        self.btn_color.clicked.connect(self._pick_color)

        grid_panel.addWidget(self.chk_grid)
        grid_panel.addWidget(QLabel(self._t("spritEd.grid.frame_w")))
        grid_panel.addWidget(self.spin_fw)
        grid_panel.addWidget(QLabel(self._t("spritEd.grid.frame_h")))
        grid_panel.addWidget(self.spin_fh)
        grid_panel.addWidget(QLabel(self._t("spritEd.grid.cols")))
        grid_panel.addWidget(self.spin_cols)
        grid_panel.addWidget(QLabel(self._t("spritEd.grid.rows")))
        grid_panel.addWidget(self.spin_rows)
        grid_panel.addWidget(self.btn_color)
        grid_panel.addStretch()

        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)

        # ── Canvas ───────────────────────────────────────────
        self.canvas = SpriteCanvas()
        self.canvas.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.canvas.setText(self._t("spritEd.drop_hint"))
        self.canvas.setStyleSheet("color: grey; border: 2px dashed #555;")
        self.canvas.setMinimumSize(400, 300)

        self.canvas.zoom_in_requested.connect(self._zoom_in)
        self.canvas.zoom_out_requested.connect(self._zoom_out)
        self.canvas.frame_selected.connect(self._on_frame_selected)

        # DroppableScrollArea à la place de QScrollArea
        self.scroll = DroppableScrollArea()
        self.scroll.setWidget(self.canvas)
        self.scroll.setWidgetResizable(False)
        self.scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Connexion des signaux drag & drop
        self.scroll.image_dropped.connect(self._load_image)
        self.scroll.drag_entered.connect(lambda: self.canvas.set_drop_highlight(True))
        self.scroll.drag_left.connect(lambda: self.canvas.set_drop_highlight(False))

        # ── Info bar ─────────────────────────────────────────
        self.lbl_info = QLabel("")

        layout.addLayout(toolbar)
        layout.addWidget(separator)
        layout.addLayout(grid_panel)
        layout.addWidget(self.scroll)
        layout.addWidget(self.lbl_info)
        self.setLayout(layout)

    def _make_spinbox(self, tooltip: str, min_: int, max_: int, default: int) -> QSpinBox:
        sb = QSpinBox()
        sb.setRange(min_, max_)
        sb.setValue(default)
        sb.setToolTip(tooltip)
        sb.setFixedWidth(70)
        return sb

    # ── Zoom ──────────────────────────────────────────────────

    def _zoom_label(self) -> str:
        return f"{int(ZOOM_STEPS[self._zoom_index] * 100)}%"

    def _apply_zoom(self):
        self.canvas.set_zoom(ZOOM_STEPS[self._zoom_index])
        self.lbl_zoom.setText(self._zoom_label())
        self.btn_zoom_out.setEnabled(self._zoom_index > 0)
        self.btn_zoom_in.setEnabled(self._zoom_index < len(ZOOM_STEPS) - 1)

    def _zoom_in(self):
        if self._zoom_index < len(ZOOM_STEPS) - 1:
            self._zoom_index += 1
            self._apply_zoom()

    def _zoom_out(self):
        if self._zoom_index > 0:
            self._zoom_index -= 1
            self._apply_zoom()

    def _zoom_reset(self):
        self._zoom_index = ZOOM_DEFAULT_INDEX
        self._apply_zoom()

    # ── Image ─────────────────────────────────────────────────

    def _open_image(self):
        path, _ = QFileDialog.getOpenFileName(
            self, self._t("spritEd.btn.open"), "",
            "Images (*.png *.jpg *.jpeg *.bmp *.gif)",
        )
        if path:
            self._load_image(path)

    def _load_image(self, path: str):
        pixmap = QPixmap(path)
        if pixmap.isNull():
            self.lbl_filename.setText(self._t("spritEd.error.invalid"))
            return

        self._current_pixmap = pixmap
        self._current_path   = path

        self.canvas.set_pixmap(pixmap)
        self.canvas.setStyleSheet("")

        self.lbl_filename.setText(path.split("/")[-1])
        self.lbl_filename.setStyleSheet("")

        self._apply_zoom()
        self._sync_from_frame_size()

    # ── Grille ────────────────────────────────────────────────

    def _update_grid(self):
        self.canvas.set_grid(
            self.spin_fw.value(),
            self.spin_fh.value(),
            self.chk_grid.isChecked(),
            self._grid_color,
        )
        self._update_info()

    def _sync_from_frame_size(self):
        if self._current_pixmap is None:
            self._update_grid()
            return
        fw   = max(1, self.spin_fw.value())
        fh   = max(1, self.spin_fh.value())
        cols = max(1, self._current_pixmap.width()  // fw)
        rows = max(1, self._current_pixmap.height() // fh)
        self.spin_cols.blockSignals(True)
        self.spin_rows.blockSignals(True)
        self.spin_cols.setValue(cols)
        self.spin_rows.setValue(rows)
        self.spin_cols.blockSignals(False)
        self.spin_rows.blockSignals(False)
        self._update_grid()

    def _sync_from_cols_rows(self):
        if self._current_pixmap is None:
            return
        cols = max(1, self.spin_cols.value())
        rows = max(1, self.spin_rows.value())
        fw   = max(1, self._current_pixmap.width()  // cols)
        fh   = max(1, self._current_pixmap.height() // rows)
        self.spin_fw.blockSignals(True)
        self.spin_fh.blockSignals(True)
        self.spin_fw.setValue(fw)
        self.spin_fh.setValue(fh)
        self.spin_fw.blockSignals(False)
        self.spin_fh.blockSignals(False)
        self._update_grid()

    def _pick_color(self):
        color = QColorDialog.getColor(self._grid_color, self, self._t("spritEd.grid.color"))
        if color.isValid():
            self._grid_color = color
            self._update_grid()

    # ── Sélection ─────────────────────────────────────────────

    def _on_frame_selected(self, col: int, row: int):
        if self._current_pixmap is None:
            return
        fw    = self.spin_fw.value()
        fh    = self.spin_fh.value()
        cols  = max(1, self._current_pixmap.width() // fw)
        index = row * cols + col
        self.lbl_info.setText(
            self._t(
                "spritEd.info",
                w=self._current_pixmap.width(),
                h=self._current_pixmap.height(),
                cols=self.spin_cols.value(),
                rows=self.spin_rows.value(),
                fw=fw,
                fh=fh,
            ) + f"   |   frame [{col}, {row}]  #index {index}"
        )

    # ── Info bar ──────────────────────────────────────────────

    def _update_info(self):
        if self._current_pixmap is None:
            return
        self.lbl_info.setText(self._t(
            "spritEd.info",
            w=self._current_pixmap.width(),
            h=self._current_pixmap.height(),
            cols=self.spin_cols.value(),
            rows=self.spin_rows.value(),
            fw=self.spin_fw.value(),
            fh=self.spin_fh.value(),
        ))