"""
animations_panel.py — Panneau « Animations » de SpritEd : fait un fichier
``.oanim`` (voir :mod:`orvyx.core.animation_set`), lu par l'AnimationManager.

1. **Planche** : une image PNG, découpée en cases (taille, marge autour,
   espacement entre les cases) ; la grille est dessinée sur la planche.
2. **Animations** : nommées (``walk``, ``idle``, ``attack``…), en boucle ou
   non. Pour chaque direction (ou « toutes »), un clic sur une case de la
   planche ajoute une image à la fin ; chaque image a sa durée.
3. **Aperçu** : l'animation choisie joue dans la direction choisie.

Chaque modification peut être annulée (Ctrl+Z quand le focus est dans le
panneau) ; « Enregistrer » écrit le ``.oanim`` à côté de la planche.
"""
from __future__ import annotations

import os
import time
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView, QButtonGroup, QCheckBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QPushButton, QScrollArea, QSpinBox, QToolButton, QVBoxLayout,
    QWidget,
)

from orvyx.core.animation_set import (
    ANY, DEFAULT_DURATION, DIRECTIONS, EXTENSION, Animation, AnimationSet, Frame,
)
from orvyx.core.undo import SnapshotUndo
from orvyx.editor.i18n import QT_TRANSLATE_NOOP, translate
from orvyx.editor.ui.common.dock import OrvyxDockWidget
from orvyx.editor.ui.common.metrics import Metrics, Spacing
from orvyx.editor.ui.common.theme_manager import ThemeManager

#: Directions proposées : (clé du fichier, libellé).
DIRECTION_CHOICES = (
    (ANY, QT_TRANSLATE_NOOP("SpritEd", "All")),
    ("down", QT_TRANSLATE_NOOP("SpritEd", "Down")),
    ("left", QT_TRANSLATE_NOOP("SpritEd", "Left")),
    ("right", QT_TRANSLATE_NOOP("SpritEd", "Right")),
    ("up", QT_TRANSLATE_NOOP("SpritEd", "Up")),
)
#: Noms proposés pour une nouvelle animation, dans l'ordre (ceux que le jeu joue).
SUGGESTED_NAMES = ("idle", "walk", "attack")


# ══════════════════════════════════════════════════════════════════════════════
#  Planche et aperçu
# ══════════════════════════════════════════════════════════════════════════════

class SheetView(QWidget):
    """La planche agrandie, sa grille, et les cases de l'animation choisie.

    Signals:
        cell_clicked(int, int): clic sur la case ``(colonne, ligne)``.
    """

    cell_clicked = Signal(int, int)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.image = QImage()
        self.data = AnimationSet()
        self.used: list[tuple[int, int]] = []         # cases des images, dans l'ordre
        self.zoom = 4
        self._room = QSize(384, 384)
        self._hover: tuple[int, int] | None = None
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_sheet(self, image: QImage, data: AnimationSet, used: list[tuple[int, int]]) -> None:
        """Planche, découpe et cases à marquer."""
        self.image, self.data, self.used = image, data, used
        self.fit(self._room)

    def fit(self, room: QSize) -> None:
        """Le plus grand zoom entier (8 au plus) qui fait tenir la planche dans ``room``."""
        self._room = room
        if not self.image.isNull():
            self.zoom = max(1, min(8, room.width() // max(1, self.image.width()),
                                   room.height() // max(1, self.image.height())))
        self.setFixedSize(self.sizeHint())
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802 (API Qt)
        """Qt : la planche agrandie."""
        if self.image.isNull():
            return QSize(200, 120)
        return QSize(self.image.width() * self.zoom + 1, self.image.height() * self.zoom + 1)

    def cell_at(self, pos: QPointF) -> tuple[int, int] | None:
        """Case sous ``pos`` (``None`` : hors de la grille, ou dans une marge)."""
        if self.image.isNull():
            return None
        columns, rows = self.data.grid((self.image.width(), self.image.height()))
        x, y = pos.x() / self.zoom, pos.y() / self.zoom
        for col in range(columns):
            for row in range(rows):
                cx, cy, w, h = self.data.cell_rect(col, row)
                if cx <= x < cx + w and cy <= y < cy + h:
                    return col, row
        return None

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : case survolée."""
        cell = self.cell_at(event.position())
        if cell != self._hover:
            self._hover = cell
            self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : plus de case survolée."""
        self._hover = None
        self.update()

    def mousePressEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : un clic sur une case l'ajoute à l'animation."""
        cell = self.cell_at(event.position())
        if cell is not None and event.button() == Qt.MouseButton.LeftButton:
            self.cell_clicked.emit(*cell)

    def paintEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : damier, planche, grille, cases utilisées (numérotées)."""
        t = ThemeManager.instance()
        painter = QPainter(self)
        painter.fillRect(self.rect(), t.get_color("canvas.bg"))
        if self.image.isNull():
            painter.setPen(t.get_color("text.dim"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter,
                             translate("SpritEd", "No sprite sheet"))
            return
        z = self.zoom
        a, b = t.get_color("pixel.checker.a"), t.get_color("pixel.checker.b")
        step = 4 * z
        for y in range(0, self.image.height() * z, step):
            for x in range(0, self.image.width() * z, step):
                painter.fillRect(x, y, step, step, a if (x // step + y // step) % 2 else b)
        painter.drawImage(QRectF(0, 0, self.image.width() * z, self.image.height() * z), self.image)
        columns, rows = self.data.grid((self.image.width(), self.image.height()))
        grid = QColor(t.get_color("text.dim"))
        grid.setAlpha(160)
        painter.setPen(QPen(grid, 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for col in range(columns):
            for row in range(rows):
                x, y, w, h = self.data.cell_rect(col, row)
                painter.drawRect(QRectF(x * z, y * z, w * z, h * z))
        accent = t.get_color("accent")
        seen: dict[tuple[int, int], int] = {}
        for index, (col, row) in enumerate(self.used):
            x, y, w, h = self.data.cell_rect(col, row)
            rect = QRectF(x * z, y * z, w * z, h * z)
            painter.setPen(QPen(accent, 2))
            painter.drawRect(rect.adjusted(1, 1, -1, -1))
            again = seen.get((col, row), 0)               # case déjà prise : numéro à côté
            seen[(col, row)] = again + 1
            badge = QRectF(rect.x() + 2 + again * 15, rect.y() + 2, 14, 12)
            painter.fillRect(badge, accent)
            painter.setPen(t.get_color("window.bg"))
            painter.drawText(badge, Qt.AlignmentFlag.AlignCenter, str(index + 1))
        if self._hover is not None:
            x, y, w, h = self.data.cell_rect(*self._hover)
            hover = QColor(accent)
            hover.setAlpha(60)
            painter.fillRect(QRectF(x * z, y * z, w * z, h * z), hover)
        painter.end()


class AnimationPreview(QWidget):
    """Joue une animation (images de la planche, à leurs durées)."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.image = QImage()
        self.data = AnimationSet()
        self.animation: Animation | None = None
        self.direction = ANY
        self._start = time.monotonic()
        self._timer = QTimer(self)
        self._timer.setInterval(30)
        self._timer.timeout.connect(self.update)
        self.setMinimumSize(96, 96)

    def set_animation(self, image: QImage, data: AnimationSet, animation: Animation | None,
                      direction: str) -> None:
        """Ce qu'il faut jouer ; l'animation repart du début si elle change."""
        if animation is not self.animation or direction != self.direction:
            self._start = time.monotonic()
        self.image, self.data, self.animation, self.direction = image, data, animation, direction
        self.update()

    def current_frame(self) -> Frame | None:
        """Image affichée maintenant."""
        if self.animation is None:
            return None
        return self.animation.frame_at(time.monotonic() - self._start, self.direction)

    def showEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : joue tant qu'il est visible."""
        self._timer.start()
        super().showEvent(event)

    def hideEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : s'arrête, caché."""
        self._timer.stop()
        super().hideEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : l'image courante, agrandie au plus grand entier qui tient."""
        t = ThemeManager.instance()
        painter = QPainter(self)
        painter.fillRect(self.rect(), t.get_color("canvas.bg"))
        frame = self.current_frame()
        if frame is None or self.image.isNull():
            painter.setPen(t.get_color("text.dim"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, translate("SpritEd", "No frame"))
            return
        x, y, w, h = self.data.cell_rect(*frame.cell)
        z = max(1, min(self.width() // max(1, w), self.height() // max(1, h)))
        target = QRectF((self.width() - w * z) / 2, (self.height() - h * z) / 2, w * z, h * z)
        painter.drawImage(target, self.image, QRectF(x, y, w, h))
        painter.end()


# ══════════════════════════════════════════════════════════════════════════════
#  Panneau
# ══════════════════════════════════════════════════════════════════════════════

def _spin(low: int, high: int, suffix: str = "") -> QSpinBox:
    spin = QSpinBox()
    spin.setRange(low, high)
    spin.setSuffix(suffix)
    spin.setKeyboardTracking(False)
    return spin


class AnimationsPanel(OrvyxDockWidget):
    """Panneau des animations d'une planche.

    Attributes:
        data: les animations en cours d'édition.
        path: le fichier ``.oanim`` (``None`` : pas encore enregistré).
        sheet_image: la planche.

    Signals:
        changed(): les animations ont changé (titre, boutons annuler / refaire).
    """

    changed = Signal()

    def __init__(self, parent=None, *, open_file: Callable | None = None,
                 save_file: Callable | None = None) -> None:
        self.data = AnimationSet()
        self.path: Path | None = None
        self.sheet_image = QImage()
        self.current_name = ""
        self.direction = ANY
        self.selected_frame = -1
        self._saved = self.data.to_dict()
        self._filling = False
        self._open_file = open_file
        self._save_file = save_file
        self.history = SnapshotUndo(self.data.copy, self._restore)
        super().__init__("sprite.animations", QT_TRANSLATE_NOOP("SpritEd", "Animations"), parent,
                         tr_context="SpritEd", floatable=True, movable=True)
        self.add_title_action("anim.new", QT_TRANSLATE_NOOP("SpritEd", "New animations…"),
                              "file.new", self._ask_new)
        self.add_title_action("anim.open", QT_TRANSLATE_NOOP("SpritEd", "Open animations…"),
                              "file.open", self._ask_open)
        self.add_title_action("anim.save", QT_TRANSLATE_NOOP("SpritEd", "Save animations"),
                              "file.save", self._ask_save)
        self._build_ui()
        self._retranslate()
        self._refresh()

    # --- construction -----------------------------------------------------------

    def _build_ui(self) -> None:
        content = QWidget()
        root = QHBoxLayout(content)
        root.setContentsMargins(Spacing.SM, Spacing.SM, Spacing.SM, Spacing.SM)
        root.setSpacing(Spacing.MD)

        # Découpe
        cut = QWidget()
        form = QFormLayout(cut)
        form.setContentsMargins(0, 0, 0, 0)
        self.sheet_label = QLabel()
        self.sheet_label.setWordWrap(True)
        self.sheet_button = QPushButton()
        self.sheet_button.clicked.connect(self._ask_sheet)
        self.cell_w, self.cell_h = _spin(1, 4096, " px"), _spin(1, 4096, " px")
        self.margin_x, self.margin_y = _spin(0, 1024, " px"), _spin(0, 1024, " px")
        self.gap_x, self.gap_y = _spin(0, 1024, " px"), _spin(0, 1024, " px")
        for spin in (self.cell_w, self.cell_h, self.margin_x, self.margin_y, self.gap_x, self.gap_y):
            spin.valueChanged.connect(self._on_cut_changed)
        self._cut_labels = [QLabel() for _ in range(4)]
        form.addRow(self._cut_labels[0], self.sheet_label)
        form.addRow("", self.sheet_button)
        form.addRow(self._cut_labels[1], _pair(self.cell_w, self.cell_h))
        form.addRow(self._cut_labels[2], _pair(self.margin_x, self.margin_y))
        form.addRow(self._cut_labels[3], _pair(self.gap_x, self.gap_y))
        root.addWidget(cut)

        # Planche
        self.sheet_view = SheetView()
        self.sheet_view.cell_clicked.connect(self.add_frame)
        scroll = _FitScroll(self.sheet_view)
        scroll.setWidget(self.sheet_view)
        scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)
        scroll.setMinimumWidth(220)
        root.addWidget(scroll, 2)

        # Animations
        anims = QVBoxLayout()
        self.anim_list = QListWidget()
        self.anim_list.setMaximumWidth(170)
        self.anim_list.currentTextChanged.connect(self._on_anim_selected)
        row = QHBoxLayout()
        self.add_anim_button = _tool("list.add", self._add_suggested)
        self.remove_anim_button = _tool("list.remove", lambda: self.remove_animation(self.current_name))
        row.addWidget(self.add_anim_button)
        row.addWidget(self.remove_anim_button)
        row.addStretch()
        self.name_edit = QLineEdit()
        self.name_edit.editingFinished.connect(lambda: self.rename_animation(self.name_edit.text()))
        self.loop_box = QCheckBox()
        self.loop_box.toggled.connect(self.set_loop)
        anims.addWidget(self.anim_list, 1)
        anims.addLayout(row)
        anims.addWidget(self.name_edit)
        anims.addWidget(self.loop_box)
        root.addLayout(anims)

        # Images de l'animation
        frames = QVBoxLayout()
        dirs = QHBoxLayout()
        self.direction_group = QButtonGroup(self)
        self.direction_group.setExclusive(True)
        self.direction_buttons: dict[str, QToolButton] = {}
        for key, _label in DIRECTION_CHOICES:
            button = QToolButton()
            button.setCheckable(True)
            button.clicked.connect(lambda _c=False, k=key: self.set_direction(k))
            self.direction_group.addButton(button)
            self.direction_buttons[key] = button
            dirs.addWidget(button)
        dirs.addStretch()
        frames.addLayout(dirs)
        self.frame_list = QListWidget()
        self.frame_list.setViewMode(QListWidget.ViewMode.IconMode)
        self.frame_list.setFlow(QListWidget.Flow.LeftToRight)
        self.frame_list.setWrapping(False)
        self.frame_list.setMovement(QListWidget.Movement.Static)
        self.frame_list.setIconSize(QSize(Metrics.THUMB_MD, Metrics.THUMB_MD))
        self.frame_list.setFixedHeight(Metrics.THUMB_MD + Metrics.ROW_HEIGHT + Spacing.SM)
        self.frame_list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.frame_list.currentRowChanged.connect(self._on_frame_selected)
        frames.addWidget(self.frame_list)
        tools = QHBoxLayout()
        self.prev_button = _tool("nav.prev", lambda: self.move_frame(self.selected_frame, self.selected_frame - 1))
        self.next_button = _tool("nav.next", lambda: self.move_frame(self.selected_frame, self.selected_frame + 1))
        self.remove_frame_button = _tool("list.remove", lambda: self.remove_frame(self.selected_frame))
        self.duration_spin = _spin(10, 10000, " ms")
        self.duration_spin.setSingleStep(10)
        self.duration_spin.valueChanged.connect(
            lambda ms: self.set_frame_duration(self.selected_frame, ms / 1000))
        self.all_durations = QPushButton()
        self.all_durations.clicked.connect(lambda: self.set_all_durations(self.duration_spin.value() / 1000))
        self._duration_label = QLabel()
        for widget in (self.prev_button, self.next_button, self.remove_frame_button,
                       self._duration_label, self.duration_spin, self.all_durations):
            tools.addWidget(widget)
        tools.addStretch()
        frames.addLayout(tools)
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        self.hint.setObjectName("sprite_anim_hint")
        frames.addWidget(self.hint)
        frames.addStretch()
        root.addLayout(frames, 2)

        self.preview = AnimationPreview()
        self.preview.setFixedSize(Metrics.PREVIEW_MD, Metrics.PREVIEW_MD)
        root.addWidget(self.preview, 0, Qt.AlignmentFlag.AlignTop)
        self.setWidget(content)

    def _retranslate(self) -> None:
        super()._retranslate()
        if not hasattr(self, "preview"):
            return
        for label, text in zip(self._cut_labels, (QT_TRANSLATE_NOOP("SpritEd", "Sprite sheet"),
                                                  QT_TRANSLATE_NOOP("SpritEd", "Cell"),
                                                  QT_TRANSLATE_NOOP("SpritEd", "Margin"),
                                                  QT_TRANSLATE_NOOP("SpritEd", "Spacing"))):
            label.setText(translate("SpritEd", text))
        self.sheet_button.setText(translate("SpritEd", "Choose…"))
        for key, text in DIRECTION_CHOICES:
            self.direction_buttons[key].setText(translate("SpritEd", text))
        self.loop_box.setText(translate("SpritEd", "Loop"))
        self.name_edit.setPlaceholderText(translate("SpritEd", "Animation name"))
        self.add_anim_button.setToolTip(translate("SpritEd", "Add an animation"))
        self.remove_anim_button.setToolTip(translate("SpritEd", "Remove the animation"))
        self.prev_button.setToolTip(translate("SpritEd", "Move the frame earlier"))
        self.next_button.setToolTip(translate("SpritEd", "Move the frame later"))
        self.remove_frame_button.setToolTip(translate("SpritEd", "Remove the frame"))
        self._duration_label.setText(translate("SpritEd", "Duration"))
        self.all_durations.setText(translate("SpritEd", "For all frames"))
        self.hint.setText(translate(
            "SpritEd", "Click cells of the sheet to add frames to the animation, in order. "
                       "“All” frames serve every direction that has none of its own."))
        self._update_title()

    def _apply_theme(self) -> None:
        super()._apply_theme()
        if hasattr(self, "hint"):
            self.hint.setStyleSheet(f"color: {self.theme.get_css('text.dim')};")
            for button, icon in ((self.add_anim_button, "list.add"), (self.remove_anim_button, "list.remove"),
                                 (self.prev_button, "nav.prev"), (self.next_button, "nav.next"),
                                 (self.remove_frame_button, "list.remove")):
                button.setIcon(self.theme.get_icon(icon, "text.secondary"))
            self._refresh()

    # --- état -------------------------------------------------------------------

    @property
    def modified(self) -> bool:
        """Les animations diffèrent-elles du fichier ?"""
        return self.data.to_dict() != self._saved

    @property
    def animation(self) -> Animation | None:
        """L'animation choisie."""
        return self.data.get(self.current_name)

    def frames(self) -> list[Frame]:
        """Images de l'animation choisie, dans la direction choisie (les siennes)."""
        animation = self.animation
        return animation.directions.get(self.direction, []) if animation else []

    def _restore(self, snapshot: AnimationSet) -> None:
        self.data = snapshot.copy()
        if self.current_name not in self.data.names():
            self.current_name = self.data.names()[0] if self.data.animations else ""
        self._load_sheet()
        self._refresh()

    def _edit(self, label: str) -> None:
        """Point d'annulation avant une modification."""
        self.history.checkpoint(label)

    def undo(self) -> bool:
        """Annule la dernière modification des animations."""
        done = self.history.undo()
        if done:
            self._refresh()
        return done

    def redo(self) -> bool:
        """Rétablit la dernière modification annulée."""
        done = self.history.redo()
        if done:
            self._refresh()
        return done

    @property
    def can_undo(self) -> bool:
        """Y a-t-il une modification à annuler ?"""
        return self.history.can_undo

    @property
    def can_redo(self) -> bool:
        """Y a-t-il une modification à rétablir ?"""
        return self.history.can_redo

    # --- fichier ----------------------------------------------------------------

    def new_set(self, sheet: str | Path, cell: tuple[int, int] | None = None) -> None:
        """Nouvelles animations pour la planche ``sheet`` (case : devinée)."""
        image = QImage(str(sheet))
        if cell is None and not image.isNull():
            from orvyx.editor.ui.tabs.sprite_editor.import_sheet_dialog import guess_frame_size
            cell = guess_frame_size(image.width(), image.height())
        self.data = AnimationSet(str(Path(sheet).resolve()), cell or (16, 16))
        self.path = None
        self._saved = AnimationSet().to_dict()
        self.history = SnapshotUndo(self.data.copy, self._restore)
        self.current_name, self.direction, self.selected_frame = "", ANY, -1
        self._load_sheet()
        self._refresh()

    def clear(self) -> None:
        """Plus aucune animation (ni planche, ni fichier)."""
        self.data = AnimationSet()
        self.path = None
        self._saved = self.data.to_dict()
        self.history = SnapshotUndo(self.data.copy, self._restore)
        self.current_name, self.direction, self.selected_frame = "", ANY, -1
        self._load_sheet()
        self._refresh()

    def open(self, path: str | Path) -> bool:
        """Ouvre un fichier ``.oanim`` ; ``False`` s'il est illisible."""
        try:
            data = AnimationSet.load(path)
        except (OSError, ValueError):
            return False
        self.path = Path(path).resolve()
        data.sheet = str(data.resolve_sheet(self.path.parent).resolve())
        self.data = data
        self._saved = self.data.to_dict()
        self.history = SnapshotUndo(self.data.copy, self._restore)
        self.current_name = data.names()[0] if data.animations else ""
        self.direction, self.selected_frame = ANY, -1
        self._load_sheet()
        self._refresh()
        return True

    def save(self, path: str | Path | None = None) -> Path | None:
        """Enregistre (dans ``path``, sinon le fichier ouvert) ; la planche y est
        notée relativement au fichier. Renvoie le fichier, ``None`` sans chemin."""
        target = Path(path) if path else self.path
        if target is None:
            return None
        if target.suffix.lower() != EXTENSION:
            target = target.with_suffix(EXTENSION)
        target = target.resolve()
        self._file_set(target).save(target)
        self.path = target
        self._saved = self.data.to_dict()
        self._update_title()
        return target

    def _file_set(self, target: Path) -> AnimationSet:
        data = self.data.copy()
        if data.sheet:
            data.sheet = Path(os.path.relpath(data.sheet, target.parent)).as_posix()
        return data

    def maybe_save(self, ask: Callable[[str], str] | None = None) -> bool:
        """Animations modifiées : ``ask(nom)`` dit ``"save"``, ``"discard"`` ou
        ``"cancel"`` ; ``False`` si l'utilisateur annule."""
        if not self.modified or not self.data.animations or ask is None:
            return True
        choice = ask(self.path.name if self.path else translate("SpritEd", "animations"))
        if choice == "cancel":
            return False
        if choice == "save":
            return self._ask_save() is not None
        return True

    def _ask_new(self) -> None:
        if self._open_file is None:
            return
        path = self._open_file(translate("SpritEd", "Sprite sheet for the animations"),
                               translate("SpritEd", "Images (*.png)"))
        if path:
            self.new_set(path)

    def _ask_open(self) -> None:
        if self._open_file is None:
            return
        path = self._open_file(translate("SpritEd", "Open animations"),
                               translate("SpritEd", "Animations (*.oanim)"))
        if path:
            self.open(path)

    def _ask_save(self) -> Path | None:
        if self.path is None:
            if self._save_file is None:
                return None
            default = Path(self.data.sheet).with_suffix(EXTENSION) if self.data.sheet else Path("animations.oanim")
            chosen = self._save_file(translate("SpritEd", "Save animations"),
                                     translate("SpritEd", "Animations (*.oanim)"), str(default))
            if not chosen:
                return None
            return self.save(chosen)
        return self.save()

    def _ask_sheet(self) -> None:
        if self._open_file is None:
            return
        path = self._open_file(translate("SpritEd", "Sprite sheet for the animations"),
                               translate("SpritEd", "Images (*.png)"))
        if path:
            self.set_sheet(path)

    # --- découpe ----------------------------------------------------------------

    def set_sheet(self, path: str | Path) -> None:
        """Change de planche (les animations restent)."""
        self._edit(translate("SpritEd", "Change the sprite sheet"))
        self.data.sheet = str(Path(path).resolve())
        self._load_sheet()
        self._refresh()

    def _load_sheet(self) -> None:
        self.sheet_image = QImage(self.data.sheet) if self.data.sheet else QImage()

    def set_cut(self, cell: tuple[int, int] | None = None, margin: tuple[int, int] | None = None,
                spacing: tuple[int, int] | None = None) -> None:
        """Découpe : taille des cases, marge, espacement (en pixels)."""
        new = (cell or self.data.cell, margin or self.data.margin, spacing or self.data.spacing)
        if new == (self.data.cell, self.data.margin, self.data.spacing):
            return
        self._edit(translate("SpritEd", "Change the cutting"))
        self.data.cell, self.data.margin, self.data.spacing = (tuple(map(int, v)) for v in new)
        self._refresh()

    def _on_cut_changed(self) -> None:
        if not self._filling:
            self.set_cut((self.cell_w.value(), self.cell_h.value()),
                         (self.margin_x.value(), self.margin_y.value()),
                         (self.gap_x.value(), self.gap_y.value()))

    # --- animations -------------------------------------------------------------

    def _add_suggested(self) -> None:
        names = self.data.names()
        name = next((n for n in SUGGESTED_NAMES if n not in names), None)
        if name is None:
            i = 1
            while f"animation {i}" in names:
                i += 1
            name = f"animation {i}"
        self.add_animation(name)

    def add_animation(self, name: str, loop: bool = True) -> Animation | None:
        """Ajoute l'animation ``name`` et la choisit (``None`` : nom pris ou vide)."""
        name = name.strip()
        if not name or name in self.data.names():
            return None
        self._edit(translate("SpritEd", "Add animation {name}").format(name=name))
        animation = Animation(name, loop)
        self.data.animations.append(animation)
        self.current_name, self.selected_frame = name, -1
        self._refresh()
        return animation

    def remove_animation(self, name: str) -> None:
        """Retire l'animation ``name``."""
        animation = self.data.get(name)
        if animation is None:
            return
        self._edit(translate("SpritEd", "Remove animation {name}").format(name=name))
        index = self.data.animations.index(animation)
        self.data.animations.remove(animation)
        names = self.data.names()
        self.current_name = names[min(index, len(names) - 1)] if names else ""
        self._refresh()

    def rename_animation(self, name: str) -> None:
        """Renomme l'animation choisie."""
        name = name.strip()
        animation = self.animation
        if animation is None or not name or name == animation.name or name in self.data.names():
            self._refresh()
            return
        self._edit(translate("SpritEd", "Rename animation {name}").format(name=animation.name))
        animation.name = self.current_name = name
        self._refresh()

    def select_animation(self, name: str) -> None:
        """Choisit l'animation ``name``."""
        if name in self.data.names() and name != self.current_name:
            self.current_name, self.selected_frame = name, -1
            self._refresh()

    def _on_anim_selected(self, name: str) -> None:
        if not self._filling and name:
            self.select_animation(name)

    def set_loop(self, loop: bool) -> None:
        """L'animation choisie boucle-t-elle ?"""
        animation = self.animation
        if self._filling or animation is None or animation.loop == bool(loop):
            return
        self._edit(translate("SpritEd", "Change the loop of {name}").format(name=animation.name))
        animation.loop = bool(loop)
        self._refresh()

    def set_direction(self, direction: str) -> None:
        """Direction dont on voit et modifie les images (``""`` : toutes)."""
        if direction in dict(DIRECTION_CHOICES):
            self.direction, self.selected_frame = direction, -1
            self._refresh()

    # --- images -----------------------------------------------------------------

    def add_frame(self, col: int, row: int, duration: float | None = None) -> None:
        """Ajoute la case ``(col, row)`` à la fin des images de l'animation
        choisie, dans la direction choisie (sans animation : en crée une)."""
        if self.animation is None:
            self._add_suggested()
        animation = self.animation
        frames = self.frames()
        if duration is None:
            duration = frames[-1].duration if frames else DEFAULT_DURATION
        self._edit(translate("SpritEd", "Add a frame to {name}").format(name=animation.name))
        animation.directions.setdefault(self.direction, []).append(Frame((col, row), duration))
        self.selected_frame = len(self.frames()) - 1
        self._refresh()

    def remove_frame(self, index: int) -> None:
        """Retire l'image ``index``."""
        frames = self.frames()
        if not 0 <= index < len(frames):
            return
        self._edit(translate("SpritEd", "Remove a frame of {name}").format(name=self.current_name))
        frames.pop(index)
        if not frames:
            self.animation.directions.pop(self.direction, None)
        self.selected_frame = min(index, len(self.frames()) - 1)
        self._refresh()

    def move_frame(self, index: int, to: int) -> None:
        """Déplace l'image ``index`` à la place ``to``."""
        frames = self.frames()
        if not (0 <= index < len(frames) and 0 <= to < len(frames)) or index == to:
            return
        self._edit(translate("SpritEd", "Move a frame of {name}").format(name=self.current_name))
        frames.insert(to, frames.pop(index))
        self.selected_frame = to
        self._refresh()

    def set_frame_duration(self, index: int, seconds: float) -> None:
        """Durée de l'image ``index`` (secondes)."""
        frames = self.frames()
        if self._filling or not 0 <= index < len(frames) or abs(frames[index].duration - seconds) < 1e-6:
            return
        self._edit(translate("SpritEd", "Change a frame duration"))
        frames[index].duration = max(0.01, float(seconds))
        self._refresh()

    def set_all_durations(self, seconds: float) -> None:
        """Même durée pour toutes les images de l'animation choisie (toutes directions)."""
        animation = self.animation
        if animation is None:
            return
        self._edit(translate("SpritEd", "Change the frame durations of {name}").format(name=animation.name))
        for frames in animation.directions.values():
            for frame in frames:
                frame.duration = max(0.01, float(seconds))
        self._refresh()

    def _on_frame_selected(self, row: int) -> None:
        if self._filling:
            return
        self.selected_frame = row
        self._refresh()

    # --- affichage --------------------------------------------------------------

    def _update_title(self) -> None:
        title = self.tr_text(self._title_source)
        if getattr(self, "path", None):
            title = f"{title} — {self.path.name}{' *' if self.modified else ''}"
        self.setWindowTitle(title)
        self.title_label().setText(title.upper())

    def _refresh(self) -> None:
        """Met tout le panneau à jour depuis :attr:`data`."""
        if not hasattr(self, "preview"):
            return
        self._filling = True
        try:
            data = self.data
            self.sheet_label.setText(Path(data.sheet).name if data.sheet else
                                     translate("SpritEd", "No sprite sheet"))
            self.sheet_label.setToolTip(data.sheet)
            for spin, value in ((self.cell_w, data.cell[0]), (self.cell_h, data.cell[1]),
                                (self.margin_x, data.margin[0]), (self.margin_y, data.margin[1]),
                                (self.gap_x, data.spacing[0]), (self.gap_y, data.spacing[1])):
                spin.setValue(value)
            self.anim_list.clear()
            for name in data.names():
                self.anim_list.addItem(name)
                if name == self.current_name:
                    self.anim_list.setCurrentRow(self.anim_list.count() - 1)
            animation = self.animation
            has_anim = animation is not None
            self.name_edit.setText(animation.name if has_anim else "")
            self.loop_box.setChecked(animation.loop if has_anim else True)
            for widget in (self.name_edit, self.loop_box, self.remove_anim_button, self.all_durations):
                widget.setEnabled(has_anim)
            for key, button in self.direction_buttons.items():
                button.setChecked(key == self.direction)
                own = has_anim and bool(animation.directions.get(key))
                font = button.font()
                font.setBold(own)                        # direction qui a ses images
                button.setFont(font)
            frames = self.frames()
            self.frame_list.clear()
            for i, frame in enumerate(frames):
                item = QListWidgetItem(self._thumb(frame.cell), f"{round(frame.duration * 1000)} ms")
                item.setToolTip(translate("SpritEd", "Frame {n}: cell {col}, {row}").format(
                    n=i + 1, col=frame.cell[0], row=frame.cell[1]))
                self.frame_list.addItem(item)
            if not 0 <= self.selected_frame < len(frames):
                self.selected_frame = len(frames) - 1 if frames else -1
            self.frame_list.setCurrentRow(self.selected_frame)
            has_frame = self.selected_frame >= 0
            for widget in (self.prev_button, self.next_button, self.remove_frame_button, self.duration_spin):
                widget.setEnabled(has_frame)
            if has_frame:
                self.duration_spin.setValue(round(frames[self.selected_frame].duration * 1000))
            self.sheet_view.set_sheet(self.sheet_image, data, [f.cell for f in frames])
            shown = self.direction if self.direction else (
                next((d for d in DIRECTIONS if has_anim and animation.directions.get(d)), ANY))
            self.preview.set_animation(self.sheet_image, data, animation, shown)
        finally:
            self._filling = False
        self._update_title()
        self.changed.emit()

    def _thumb(self, cell: tuple[int, int]):
        from PySide6.QtGui import QIcon
        if self.sheet_image.isNull():
            return QIcon()
        x, y, w, h = self.data.cell_rect(*cell)
        image = self.sheet_image.copy(x, y, w, h)
        return QIcon(QPixmap.fromImage(image.scaled(Metrics.THUMB_MD, Metrics.THUMB_MD, Qt.AspectRatioMode.KeepAspectRatio,
                                                    Qt.TransformationMode.FastTransformation)))


class _FitScroll(QScrollArea):
    """Défilement de la planche, qui l'agrandit autant que la place le permet."""

    def __init__(self, view: SheetView) -> None:
        super().__init__()
        self._view = view

    def resizeEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : nouveau zoom de la planche."""
        super().resizeEvent(event)
        self._view.fit(self.viewport().size())


def _pair(a: QWidget, b: QWidget) -> QWidget:
    box = QWidget()
    lay = QHBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(Spacing.XS)
    lay.addWidget(a)
    lay.addWidget(b)
    return box


def _tool(icon: str, slot) -> QToolButton:
    button = QToolButton()
    button.setAutoRaise(True)
    button.setIconSize(QSize(Metrics.ICON_SM, Metrics.ICON_SM))
    button.setIcon(ThemeManager.instance().get_icon(icon, "text.secondary"))
    button.clicked.connect(slot)
    return button
