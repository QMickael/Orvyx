from __future__ import annotations

import qtawesome as qta
import re
import subprocess
import json

from pathlib import Path

from PyQt6.QtWidgets import (
    QWidget, QHBoxLayout, QMenuBar, QMessageBox, QPlainTextEdit,
    QSplitter, QTreeView, QScrollArea, QLabel, QPushButton,
    QFileDialog, QStackedWidget, QSizePolicy, QStyle, QStyledItemDelegate,
    QStyleOptionViewItem, QTextEdit, QToolBar, QVBoxLayout
)
from PyQt6.QtGui import (
    QAction, QFont, QFileSystemModel, QWheelEvent,
    QPainter, QColor, QSyntaxHighlighter, QTextCharFormat,
    QTextCursor, QTextFormat, QKeySequence, QShortcut
)
from PyQt6.QtCore import (
    Qt, QDir, QSize, pyqtSignal, QModelIndex, QRect, QTimer,
    QVariantAnimation, QEasingCurve
)
from i18n.i18n import I18n
from ui.tabs.codEd.outline_panel import OutlinePanel
from ui.theme import icon_color, get_editor_theme


# ══════════════════════════════════════════════════════════════════════════════
#  COLORATION SYNTAXIQUE PYTHON
# ══════════════════════════════════════════════════════════════════════════════

class PythonHighlighter(QSyntaxHighlighter):
    """Highlighter regex pour Python. Gère les triple-quotes multi-lignes."""

    KEYWORDS = {
        "False", "None", "True", "and", "as", "assert", "async", "await",
        "break", "class", "continue", "def", "del", "elif", "else", "except",
        "finally", "for", "from", "global", "if", "import", "in", "is",
        "lambda", "nonlocal", "not", "or", "pass", "raise", "return", "try",
        "while", "with", "yield",
    }
    BUILTINS = {
        "abs", "all", "any", "bin", "bool", "breakpoint", "bytearray", "bytes",
        "callable", "chr", "classmethod", "compile", "complex", "delattr",
        "dict", "dir", "divmod", "enumerate", "eval", "exec", "filter",
        "float", "format", "frozenset", "getattr", "globals", "hasattr",
        "hash", "help", "hex", "id", "input", "int", "isinstance",
        "issubclass", "iter", "len", "list", "locals", "map", "max",
        "memoryview", "min", "next", "object", "oct", "open", "ord", "pow",
        "print", "property", "range", "repr", "reversed", "round", "set",
        "setattr", "slice", "sorted", "staticmethod", "str", "sum", "super",
        "tuple", "type", "vars", "zip", "NotImplemented", "Ellipsis",
        "Exception", "ValueError", "TypeError", "KeyError", "IndexError",
        "AttributeError", "RuntimeError", "StopIteration", "OSError",
        "FileNotFoundError", "PermissionError", "ImportError", "NameError",
    }

    _STATE_NONE      = -1
    _STATE_TRIPLE_SQ =  1
    _STATE_TRIPLE_DQ =  2

    def __init__(self, document, app):
        super().__init__(document)
        self.app  = app
        self.i18n = app.i18n
        # Couleurs issues du thème actif (instance, pas classe)
        self._C: dict[str, str] = get_editor_theme(app.current_theme)["syntax"]
        self._rules: list[tuple[re.Pattern, str]] = [
            (re.compile(r"@[\w\.]+"),                                    "decorator"),
            (re.compile(r"\bdef\s+(\w+)"),                               "funcname"),
            (re.compile(r"\bclass\s+(\w+)"),                             "classname"),
            (re.compile(r"\.(\w+)\s*(?=\()"),                            "method"),
            (re.compile(r"\b(self|cls)\b"),                              "self_cls"),
            (re.compile(r"\b(0x[0-9a-fA-F]+|0b[01]+|0o[0-7]+"
                        r"|\d+\.\d*([eE][+-]?\d+)?|\d+[jJ]?)\b"),       "number"),
            (re.compile(r'([bBfFrRuU]*)("(?:[^"\\]|\\.)*"|'
                        r"'(?:[^'\\]|\\.)*')"),                          "string"),
            (re.compile(r"#[^\n]*"),                                     "comment"),
        ]

    def update_theme(self, syntax_colors: dict[str, str]) -> None:
        """Met à jour la palette syntaxique et re-colore le document."""
        self._C = syntax_colors
        self.rehighlight()

    # ── Formatage ─────────────────────────────────────────────────────

    def _fmt(self, key: str, bold=False, italic=False) -> QTextCharFormat:
        f = QTextCharFormat()
        f.setForeground(QColor(self._C[key]))
        if bold:   f.setFontWeight(QFont.Weight.Bold)
        if italic: f.setFontItalic(True)
        return f

    def highlightBlock(self, text: str):
        self.setCurrentBlockState(self._STATE_NONE)
        self._string_ranges: list[tuple[int, int]] = []

        # 1. Keywords / builtins
        for m in re.finditer(r"\b\w+\b", text):
            word = m.group()
            if word in self.KEYWORDS:
                self.setFormat(m.start(), len(word), self._fmt("keyword", bold=True))
            elif word in self.BUILTINS:
                self.setFormat(m.start(), len(word), self._fmt("builtin"))

        # 2. Règles regex — on capture les ranges "string" au passage
        for pattern, key in self._rules:
            fmt = self._fmt(key,
                            bold=(key in ("keyword", "classname", "funcname")),
                            italic=(key == "comment"))
            for m in pattern.finditer(text):
                if key in ("funcname", "classname", "method") and m.lastindex:
                    s, e = m.span(1)
                else:
                    s, e = m.span()
                self.setFormat(s, e - s, fmt)
                if key == "string":
                    self._string_ranges.append((s, e))

        # 3. Triple-quotes — ignorent les positions déjà dans une string simple
        self._multiline(text, "'''", self._STATE_TRIPLE_SQ)
        self._multiline(text, '"""', self._STATE_TRIPLE_DQ)

    def _in_string_range(self, pos: int) -> bool:
        return any(s <= pos < e for s, e in self._string_ranges)

    def _multiline(self, text: str, delim: str, state: int):
        fmt  = self._fmt("string")
        prev = self.previousBlockState()
        pos  = 0
        if prev == state:
            end = text.find(delim)
            if end == -1:
                self.setCurrentBlockState(state)
                self.setFormat(0, len(text), fmt)
                return
            end += len(delim)
            self.setFormat(0, end, fmt)
            pos = end
        while True:
            idx = text.find(delim, pos)
            if idx == -1:
                break
            if self._in_string_range(idx):   # ← skip si déjà dans une string simple
                pos = idx + 1
                continue
            end = text.find(delim, idx + len(delim))
            if end == -1:
                self.setCurrentBlockState(state)
                self.setFormat(idx, len(text) - idx, fmt)
                return
            end += len(delim)
            self.setFormat(idx, end - idx, fmt)
            pos = end


# ══════════════════════════════════════════════════════════════════════════════
#  NUMÉROS DE LIGNE
# ══════════════════════════════════════════════════════════════════════════════

class LineNumberArea(QWidget):
    def __init__(self, editor: "CodeEditor"):
        super().__init__(editor)
        self._editor = editor

    def sizeHint(self) -> QSize:
        return QSize(self._editor.line_number_area_width(), 0)

    def paintEvent(self, event):
        self._editor.paint_line_numbers(event)


# ══════════════════════════════════════════════════════════════════════════════
#  ÉDITEUR AUGMENTÉ
# ══════════════════════════════════════════════════════════════════════════════

class CodeEditor(QPlainTextEdit):
    """QPlainTextEdit + gutter + ligne courante + Tab→4 espaces."""

    cursor_moved = pyqtSignal(int, int)   # (ligne 1-based, col 1-based)

    def __init__(self, app, parent=None):
        super().__init__(parent)
        self.app = app
        self.setFont(QFont("Monospace", 11))

        # Couleurs initialisées depuis le thème
        self._load_colors(get_editor_theme(app.current_theme)["editor"])

        self._gutter      = LineNumberArea(self)
        self._highlighter : PythonHighlighter | None = None

        self.blockCountChanged.connect(self._update_gutter_width)
        self.updateRequest.connect(self._update_gutter)
        self.cursorPositionChanged.connect(self._highlight_current_line)
        self.cursorPositionChanged.connect(self._emit_cursor)

        self._update_gutter_width(0)
        self._highlight_current_line()

    def _load_colors(self, ed: dict) -> None:
        """Charge les QColor depuis le dict 'editor' du thème."""
        self._BG            = QColor(ed["bg"])
        self._FG            = QColor(ed["fg"])
        self._SELECTION     = QColor(ed["selection"])
        self._GUTTER_BG     = QColor(ed["gutter_bg"])
        self._GUTTER_FG     = QColor(ed["gutter_fg"])
        self._GUTTER_FG_CUR = QColor(ed["gutter_fg_cur"])
        self._GUTTER_SEP    = QColor(ed["gutter_sep"])
        self._LINE_HL       = QColor(ed["line_hl"])

    def apply_theme(self, editor_theme: dict) -> None:
        """Met à jour les couleurs et le stylesheet puis re-peint."""
        self._load_colors(editor_theme)
        self._apply_stylesheet()
        self._highlight_current_line()
        self._gutter.update()
        if self._highlighter:
            self._highlighter.update_theme(
                get_editor_theme(self.app.current_theme)["syntax"]
            )

    def _apply_stylesheet(self) -> None:
        self.setStyleSheet(f"""
            QPlainTextEdit {{
                background: {self._BG.name()};
                color: {self._FG.name()};
                border: none;
                selection-background-color: {self._SELECTION.name()};
            }}
        """)

    # ── Gutter ────────────────────────────────────────────────────────

    def line_number_area_width(self) -> int:
        digits = max(3, len(str(self.blockCount())))
        return 12 + self.fontMetrics().horizontalAdvance("9") * digits

    def _update_gutter_width(self, _):
        self.setViewportMargins(self.line_number_area_width(), 0, 0, 0)

    def _update_gutter(self, rect: QRect, dy: int):
        if dy:
            self._gutter.scroll(0, dy)
        else:
            self._gutter.update(0, rect.y(),
                                self._gutter.width(), rect.height())
        if rect.contains(self.viewport().rect()):
            self._update_gutter_width(0)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        cr = self.contentsRect()
        self._gutter.setGeometry(
            QRect(cr.left(), cr.top(),
                  self.line_number_area_width(), cr.height())
        )

    def paint_line_numbers(self, event):
        painter = QPainter(self._gutter)
        painter.fillRect(event.rect(), self._GUTTER_BG)
        painter.setPen(self._GUTTER_SEP)
        x = self._gutter.width() - 1
        painter.drawLine(x, event.rect().top(), x, event.rect().bottom())

        block      = self.firstVisibleBlock()
        block_num  = block.blockNumber()
        top        = round(self.blockBoundingGeometry(block)
                           .translated(self.contentOffset()).top())
        bottom     = top + round(self.blockBoundingRect(block).height())
        cur_line   = self.textCursor().blockNumber()
        line_h     = self.fontMetrics().height()
        right_m    = self._gutter.width() - 6

        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                is_cur = (block_num == cur_line)
                painter.setPen(
                    self._GUTTER_FG_CUR if is_cur else self._GUTTER_FG
                )
                f = painter.font()
                f.setBold(is_cur)
                painter.setFont(f)
                painter.drawText(0, top, right_m, line_h,
                                 Qt.AlignmentFlag.AlignRight,
                                 str(block_num + 1))
            block     = block.next()
            top       = bottom
            bottom    = top + round(self.blockBoundingRect(block).height())
            block_num += 1

    # ── Ligne courante ────────────────────────────────────────────────

    def _highlight_current_line(self):
        sels: list[QTextEdit.ExtraSelection] = []
        if not self.isReadOnly():
            sel = QTextEdit.ExtraSelection()
            sel.format.setBackground(self._LINE_HL)
            sel.format.setProperty(
                QTextFormat.Property.FullWidthSelection, True)
            sel.cursor = self.textCursor()
            sel.cursor.clearSelection()
            sels.append(sel)
        self.setExtraSelections(sels)

    # ── Signal curseur ────────────────────────────────────────────────

    def _emit_cursor(self):
        c = self.textCursor()
        self.cursor_moved.emit(c.blockNumber() + 1, c.columnNumber() + 1)

    # ── Tab → 4 espaces ───────────────────────────────────────────────

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Tab:
            c = self.textCursor()
            if c.hasSelection():
                self._indent_lines(c, True)
            else:
                c.insertText("    ")
            return
        if event.key() == Qt.Key.Key_Backtab:
            self._indent_lines(self.textCursor(), False)
            return
        super().keyPressEvent(event)

    def _indent_lines(self, cursor: QTextCursor, indent: bool):
        s = cursor.selectionStart()
        e = cursor.selectionEnd()
        cursor.setPosition(s)
        cursor.movePosition(QTextCursor.MoveOperation.StartOfBlock)
        cursor.beginEditBlock()
        while cursor.position() <= e:
            if indent:
                cursor.insertText("    ")
                e += 4
            else:
                line   = cursor.block().text()
                spaces = min(4, len(line) - len(line.lstrip(" ")))
                for _ in range(spaces):
                    cursor.deleteChar()
                e -= spaces
            if not cursor.movePosition(QTextCursor.MoveOperation.NextBlock):
                break
        cursor.endEditBlock()

    # ── Highlighting ──────────────────────────────────────────────────

    def enable_python_highlight(self):
        if self._highlighter is None:
            self._highlighter = PythonHighlighter(self.document(), self.app)

    def disable_highlight(self):
        if self._highlighter:
            self._highlighter.setDocument(None)
            self._highlighter = None


# ══════════════════════════════════════════════════════════════════════════════
#  ONGLET ÉDITEUR
# ══════════════════════════════════════════════════════════════════════════════

class EditorTab:
    _LANG = {
        ".py": "Python",    ".js": "JavaScript", ".ts": "TypeScript",
        ".html": "HTML",    ".css": "CSS",        ".json": "JSON",
        ".md": "Markdown",  ".txt": "Texte",      ".sh": "Shell",
        ".c": "C",          ".cpp": "C++",        ".h": "C/C++ Header",
        ".rs": "Rust",      ".go": "Go",          ".java": "Java",
        ".lua": "Lua",      ".xml": "XML",        ".yaml": "YAML",
        ".yml": "YAML",     ".toml": "TOML",      ".csv": "CSV",
    }

    def __init__(self, app, path: str, content: str):
        self.app = app
        self.i18n = app.i18n
        self.path     : str  = path
        self.modified : bool = False
        self.encoding : str  = "UTF-8"

        self.editor = CodeEditor(self.app)
        self.editor._apply_stylesheet()
        self.editor.setPlainText(content)
        self.editor.document().setModified(False)

        ext = ("." + path.rsplit(".", 1)[-1].lower()) if "." in path else ""
        self.language: str = self._LANG.get(ext, self.i18n.t("codEd.text"))
        if self.language == "Python":
            self.editor.enable_python_highlight()

    @property
    def title(self) -> str:
        return self.path.split("/")[-1] if self.path else self.i18n.t("codEd.untitled")


# ══════════════════════════════════════════════════════════════════════════════
#  DELEGATE ARBORESCENCE
# ══════════════════════════════════════════════════════════════════════════════

class OpenFilesDelegate(QStyledItemDelegate):

    _RADIUS = 4

    def __init__(self, open_paths: set[str], model: QFileSystemModel,
                 tree_theme: dict, parent=None):
        super().__init__(parent)
        self._open_paths = open_paths
        self._model      = model
        self._load_colors(tree_theme)

    def _load_colors(self, t: dict) -> None:
        self._BG_OPEN  = QColor(t["open_bg"])
        self._FG_OPEN  = QColor(t["open_fg"])
        self._BG_HOVER = QColor(t["hover_bg"])
        self._FG       = QColor(t["fg"])
        self._BG_SELECT  = QColor(t["select_bg"])   # ← nouveau
        self._FG_SELECT  = QColor(t["select_fg"]) 

    def apply_theme(self, tree_theme: dict) -> None:
        self._load_colors(tree_theme)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem,
              index: QModelIndex):
        path    = self._model.filePath(index)
        is_open = path in self._open_paths
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = option.rect

        is_selected = bool(option.state & QStyle.StateFlag.State_Selected)
        is_hover    = bool(option.state & QStyle.StateFlag.State_MouseOver)

        if is_selected:
            bg = self._BG_SELECT
        elif is_open:
            bg = self._BG_OPEN
        elif is_hover:
            bg = self._BG_HOVER
        elif option.state & QStyle.StateFlag.State_MouseOver:    # type: ignore
            bg = self._BG_HOVER
        else:
            bg = QColor(0, 0, 0, 0)

        if option.state & QStyle.StateFlag.State_Selected:       # type: ignore
            bg = bg.lighter(140) if is_open else QColor("#2a3f6f")

        if is_selected:
            fg = self._FG_SELECT
        elif is_open:
            fg = self._FG_OPEN
        else:
            fg = self._FG

        painter.setPen(fg)
        painter.setBrush(bg)
        painter.drawRoundedRect(rect.adjusted(2, 1, -2, -1),
                                self._RADIUS, self._RADIUS)

        icon = index.data(Qt.ItemDataRole.DecorationRole)
        icon_rect = rect.adjusted(4, 2, 0, -2)
        icon_rect.setWidth(16)
        if icon and not icon.isNull():
            icon.paint(painter, icon_rect, Qt.AlignmentFlag.AlignCenter)

        text      = index.data(Qt.ItemDataRole.DisplayRole) or ""
        text_rect = rect.adjusted(icon_rect.width() + 8, 0, -4, 0)
        painter.setPen(self._FG_OPEN if is_open else self._FG)
        f = painter.font(); f.setBold(is_open or is_selected); painter.setFont(f)
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter, text)
        painter.restore()

    def sizeHint(self, option: QStyleOptionViewItem,
                 index: QModelIndex) -> QSize:
        return QSize(super().sizeHint(option, index).width(), 24)


# ══════════════════════════════════════════════════════════════════════════════
#  BOUTON D'ONGLET
# ══════════════════════════════════════════════════════════════════════════════

class TabButton(QWidget):
    clicked         = pyqtSignal()
    close_requested = pyqtSignal()

    def __init__(self, title: str, tabs_theme: dict, parent=None):
        super().__init__(parent)
        self.setObjectName("tab_btn")
        self.setFixedHeight(36)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        lo = QHBoxLayout(self)
        lo.setContentsMargins(10, 0, 4, 0)
        lo.setSpacing(4)

        self._dot = QLabel("●")
        self._dot.setFixedWidth(12)
        self._dot.hide()

        self._label = QLabel(title)
        self._label.setMinimumWidth(60)
        self._label.setMaximumWidth(180)

        self._close_btn = QPushButton("✕")
        self._close_btn.setFixedSize(18, 18)
        self._close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._close_btn.clicked.connect(self.close_requested.emit)

        lo.addWidget(self._dot)
        lo.addWidget(self._label)
        lo.addWidget(self._close_btn)

        self._is_active = False
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.apply_theme(tabs_theme)

    def apply_theme(self, t: dict) -> None:
        self._tabs_theme = t
        self._ACT = (
            f"QWidget#tab_btn{{"
            f"background:{t['active_bg']};"
            f"border-top:3px solid {t['active_border']};"
            f"border-right:1px solid {t['bar_border']};}}"
        )
        self._INA = (
            f"QWidget#tab_btn{{"
            f"background:{t['inactive_bg']};"
            f"border-top:3px solid transparent;"
            f"border-right:1px solid {t['bar_border']};}}"
            f"QWidget#tab_btn:hover{{background:{t['hover_bg']};}}"
        )

        transparent = "background:transparent;"
        self._dot.setStyleSheet(f"{transparent}color:{t['modified_fg']};font-size:10px;")
        self._label.setStyleSheet(f"{transparent}color:{t['fg']};font-size:12px;")
        self._close_btn.setStyleSheet(
            f"QPushButton{{background:transparent;color:{t['close_fg']};"
            f"border:none;font-size:11px;padding:0;}}"
            f"QPushButton:hover{{color:{t['close_hover']};}}"
        )
        self.set_active(self._is_active)

    def set_title(self, t: str):
        self._label.setText(t)
        w = self._label.fontMetrics().horizontalAdvance(t) + 60
        self.setFixedWidth(max(100, min(w, 240)))

    def set_modified(self, v: bool): self._dot.setVisible(v)

    def set_active(self, v: bool):
        self._is_active = v
        self.setStyleSheet(self._ACT if v else self._INA)
        # texte blanc pur sur actif, grisé sur inactif
        color  = self._tabs_theme["active_fg"] if v else self._tabs_theme["fg"]
        weight = "font-weight:600;" if v else ""
        self._label.setStyleSheet(f"background:transparent;color:{color};font-size:12px;{weight}")

    def mousePressEvent(self, e):
        self.clicked.emit(); super().mousePressEvent(e)


# ══════════════════════════════════════════════════════════════════════════════
#  BARRE D'ONGLETS SCROLLABLE
# ══════════════════════════════════════════════════════════════════════════════

class TabBar(QScrollArea):
    tab_selected = pyqtSignal(int)
    tab_closed   = pyqtSignal(int)

    def __init__(self, tabs_theme: dict, parent=None):
        super().__init__(parent)
        self._tabs_theme = tabs_theme
        self.setFixedHeight(40)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setWidgetResizable(True)
        self.setFrameShape(self.Shape.NoFrame)
        self._container = QWidget()
        self._lo = QHBoxLayout(self._container)
        self._lo.setContentsMargins(0, 0, 0, 0)
        self._lo.setSpacing(0)
        self._lo.addStretch()
        self.setWidget(self._container)
        self._btns: list[TabButton] = []
        self._apply_stylesheet(tabs_theme)

    def _apply_stylesheet(self, t: dict) -> None:
        self.setStyleSheet(
            f"background:{t['bar_bg']};"
            f"border-bottom:1px solid {t['bar_border']};"
        )
        self._container.setStyleSheet(f"background:{t['bar_bg']};")

    def apply_theme(self, tabs_theme: dict) -> None:
        self._tabs_theme = tabs_theme
        self._apply_stylesheet(tabs_theme)
        for btn in self._btns:
            btn.apply_theme(tabs_theme)

    def add_tab(self, title: str) -> int:
        btn = TabButton(title, self._tabs_theme)
        btn.set_title(title)
        idx = len(self._btns)
        btn.clicked.connect(lambda b=btn: self._click(self._btns.index(b)))
        btn.close_requested.connect(lambda b=btn: (
            print(f"[DEBUG] close_requested émis pour {self._btns.index(b)}"),
            self.tab_closed.emit(self._btns.index(b))
            ))
        self._btns.append(btn)
        self._lo.insertWidget(self._lo.count() - 1, btn)
        return idx

    def remove_tab(self, idx: int):
        if 0 <= idx < len(self._btns):
            btn = self._btns.pop(idx)
            self._lo.removeWidget(btn)
            btn.deleteLater()
            self._rewire()

    def set_active(self, idx: int):
        for i, b in enumerate(self._btns): b.set_active(i == idx)
        if 0 <= idx < len(self._btns):
            self.ensureWidgetVisible(self._btns[idx])

    def set_modified(self, idx: int, v: bool):
        if 0 <= idx < len(self._btns): self._btns[idx].set_modified(v)

    def update_title(self, idx: int, t: str):
        if 0 <= idx < len(self._btns): self._btns[idx].set_title(t)

    def count(self) -> int: return len(self._btns)

    def _click(self, idx: int):
        self.set_active(idx); self.tab_selected.emit(idx)

    def _rewire(self):
        for i, btn in enumerate(self._btns):
            try: btn.clicked.disconnect(); btn.close_requested.disconnect()
            except RuntimeError: pass
            btn.clicked.connect(lambda ii=i: self._click(ii))
            btn.close_requested.connect(lambda ii=i: self.tab_closed.emit(ii))

    def wheelEvent(self, e: QWheelEvent):
        self.horizontalScrollBar().setValue(
            self.horizontalScrollBar().value() - e.angleDelta().y() // 2)
        e.accept()


# ══════════════════════════════════════════════════════════════════════════════
#  BARRE DE STATUT
# ══════════════════════════════════════════════════════════════════════════════

class StatusBar(QWidget):

    def __init__(self, status_theme: dict, parent=None):
        super().__init__(parent)
        self.setObjectName("status_bar")
        self.setFixedHeight(24)

        lo = QHBoxLayout(self)
        lo.setContentsMargins(4, 0, 4, 0)
        lo.setSpacing(0)

        self._pos  = QLabel()
        self._lang = QLabel()
        self._enc  = QLabel("UTF-8")
        self._tabs_lbl = QLabel()
        self._sep1 = QLabel("│")
        self._sep2 = QLabel("│")

        lo.addWidget(self._pos)
        lo.addWidget(self._sep1)
        lo.addWidget(self._lang)
        lo.addStretch()
        lo.addWidget(self._enc)
        lo.addWidget(self._sep2)
        lo.addWidget(self._tabs_lbl)

        self.apply_theme(status_theme)
        self.update_cursor(1, 1)
        self.update_language("—")
        self.update_tab_count(0)

    def apply_theme(self, t: dict) -> None:
        self.setStyleSheet(
            f"QWidget#status_bar{{background:{t['bg']};border-top:1px solid {t['border']};}}"
            f"QLabel{{color:{t['fg']};font-size:11px;padding:0 8px;}}"
        )
        hi_style = f"color:{t['fg_hi']};font-size:11px;padding:0 8px;"
        for w in (self._pos, self._lang, self._enc, self._tabs_lbl):
            w.setStyleSheet(hi_style)
        for sep in (self._sep1, self._sep2):
            sep.setStyleSheet(f"color:{t['fg']};font-size:11px;padding:0 8px;")

    def update_cursor(self, line: int, col: int):
        self._pos.setText(f"Ln {line},  Col {col}")

    def update_language(self, lang: str):
        self._lang.setText(lang)

    def update_encoding(self, enc: str):
        self._enc.setText(enc)

    def update_tab_count(self, n: int):
        self._tabs_lbl.setText(f"{n} {'onglet' if n <= 1 else 'onglets'}")


# ══════════════════════════════════════════════════════════════════════════════
#  WIDGET PRINCIPAL
# ══════════════════════════════════════════════════════════════════════════════

class CodeEditorTab(QWidget):
    _SESSION_FILE = Path.home() / ".config" / "orvyx" / "coded_session.json"

    def __init__(self, app):
        super().__init__()
        lo = QVBoxLayout(self)
        lo.setContentsMargins(0, 0, 0, 0)
        lo.setSpacing(0)

        self.app  = app
        self.i18n = app.i18n

        app.signals.language_changed.connect(self._rebuild_menu)
        app.signals.theme_changed.connect(self._on_theme_changed)

        # État interne
        self._tabs           : list[EditorTab] = []
        self._path_to_tab  : dict[str, EditorTab]  = {}
        self._open_paths     : set[str]         = set()

        # ── Menu ──────────────────────────────────────────────────────
        self.menu_bar = QMenuBar()
        self.menu_bar.setMaximumHeight(30)
        self._build_menu()

        color = icon_color(app.current_theme)

        self._undo_btn = QPushButton()
        self._undo_btn.setIcon(qta.icon("fa5s.undo", color=color))
        self._undo_btn.setToolTip(self.i18n.t("codEd.menu.btn.undo") + "  Ctrl+Z")
        self._undo_btn.setFixedSize(26, 26)
        self._undo_btn.setEnabled(False)
        self._undo_btn.clicked.connect(self._on_undo)

        self._redo_btn = QPushButton()
        self._redo_btn.setIcon(qta.icon("fa5s.redo", color=color))
        self._redo_btn.setToolTip(self.i18n.t("codEd.menu.btn.redo") + "  Ctrl+Y")
        self._redo_btn.setFixedSize(26, 26)
        self._redo_btn.setEnabled(False)
        self._redo_btn.clicked.connect(self._on_redo)

        self._outline_btn = QPushButton()
        self._outline_btn.setIcon(qta.icon("fa5s.stream", color=color))
        self._outline_btn.setToolTip(self.i18n.t("codEd.menu.btn.outline") + "  Ctrl+Shift+O")
        self._outline_btn.setFixedSize(26, 26)
        self._outline_btn.setCheckable(True)
        self._outline_btn.setChecked(True)
        self._outline_btn.clicked.connect(self._toggle_outline)

        self.format_btn = QPushButton()
        self.format_btn.setIcon(qta.icon("fa5s.broom", color=color))
        self.format_btn.setToolTip(self.i18n.t("codEd.menu.btn.format"))
        self.format_btn.setShortcut("Ctrl+Shift+F")
        self.format_btn.clicked.connect(self.format_file_with_ruff)
        self.format_btn.setFixedSize(26, 26)

        corner = QWidget()
        corner_lo = QHBoxLayout(corner)
        corner_lo.setContentsMargins(0, 0, 4, 0)
        corner_lo.setSpacing(2)
        corner_lo.addWidget(self._outline_btn)
        corner_lo.addWidget(self._undo_btn)
        corner_lo.addWidget(self._redo_btn)
        corner_lo.addWidget(self.format_btn)
        self.menu_bar.setCornerWidget(corner, Qt.Corner.TopRightCorner)


        lo.addWidget(self.menu_bar)

        # ── Splitter ──────────────────────────────────────────────────
        self._splitter = QSplitter(Qt.Orientation.Horizontal)
        self._splitter.setHandleWidth(4)
        self._apply_splitter_style(get_editor_theme(app.current_theme)["splitter"])

        # ── Arborescence ──────────────────────────────────────────────
        self.tree = QTreeView()
        self.tree.setMouseTracking(True)
        self.tree.setMinimumWidth(100)
        self._apply_tree_style(get_editor_theme(app.current_theme)["tree"])

        self.fs_model = QFileSystemModel()
        self.fs_model.setRootPath(QDir.homePath())
        self.tree.setModel(self.fs_model)
        self.tree.setRootIndex(self.fs_model.index(QDir.homePath()))
        self.tree.setHeaderHidden(True)
        for col in range(1, 4):
            self.tree.hideColumn(col)
        self.tree.setIndentation(16)
        self.tree.setAnimated(True)
        self.tree.setExpandsOnDoubleClick(False)

        self._delegate = OpenFilesDelegate(
            self._open_paths, self.fs_model,
            get_editor_theme(app.current_theme)["tree"],
            self.tree,
        )
        self.tree.setItemDelegate(self._delegate)
        self.tree.clicked.connect(self._on_tree_clicked)

        # ── Zone droite ───────────────────────────────────────────────
        right = QWidget()
        rlo   = QVBoxLayout(right)
        rlo.setContentsMargins(0, 0, 0, 0)
        rlo.setSpacing(0)

        et = get_editor_theme(app.current_theme)
        self.tab_bar   = TabBar(et["tabs"])
        self.status_bar = StatusBar(et["status"])
        self.tab_bar.tab_selected.connect(self._on_tab_selected)
        self.tab_bar.tab_closed.connect(self._on_tab_closed)

        self._outline_timer = QTimer()
        self._outline_timer.setSingleShot(True)
        self._outline_timer.timeout.connect(self._update_outline_delayed)
        self._pending_editor = None

        self._outline_visible    : bool               = True
        self._outline_last_width : int                = 240
        self._outline_anim       : QVariantAnimation  = QVariantAnimation()
        self._outline_anim.setDuration(200)
        self._outline_anim.setEasingCurve(QEasingCurve.Type.InOutQuad)
        self._outline_anim.valueChanged.connect(self._on_outline_anim)

        self._outline_shortcut = QShortcut(QKeySequence("Ctrl+Shift+O"), self)
        self._outline_shortcut.activated.connect(self._toggle_outline)

        self.outline = OutlinePanel()
        self.outline.setMinimumWidth(240)
        self.outline.line_selected.connect(self._go_to_line)
        self.outline.apply_theme(app.current_theme)

        self.stack = QStackedWidget()

        rlo.addWidget(self.tab_bar)
        rlo.addWidget(self.stack)


        self._splitter.addWidget(self.tree)
        self._splitter.addWidget(self.outline)
        self._splitter.addWidget(right)

        w = self.width()
        self._splitter.setSizes([
            int(w * 0.25),
            int(w * 0.25),
            int(w * 0.50),
        ])

        self._splitter.setStretchFactor(0, 0)
        self._splitter.setStretchFactor(1, 0)
        self._splitter.setStretchFactor(2, 1)
        lo.addWidget(self._splitter)
        lo.addWidget(self.status_bar)

        # Placeholder
        self._placeholder = QLabel(self.i18n.t("codEd.label.clickToOpenFile"))
        self._placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._placeholder.setStyleSheet(
            f"color:{get_editor_theme(app.current_theme)['placeholder_fg']};font-size:13px;"
        )
        self.stack.addWidget(self._placeholder)


        self._wired_editor: CodeEditor | None = None
        self.restore_session()


    # ──────────────────────────────────────────────────────────────────
    #  Helpers de stylesheet
    # ──────────────────────────────────────────────────────────────────

    def _apply_splitter_style(self, t: dict) -> None:
        self._splitter.setStyleSheet(
            f"QSplitter::handle{{background:{t['handle']};}}"
            f"QSplitter::handle:hover{{background:{t['hover']};}}"
            f"QSplitter::handle:pressed{{background:{t['hover']};}}"
        )

    def _apply_tree_style(self, t: dict) -> None:
        self.tree.setStyleSheet(
            f"QTreeView{{background:{t['bg']};border:none;outline:none;color:{t['fg']};}}"
            f"QTreeView::branch{{background:{t['bg']};}}"
        )

    # ──────────────────────────────────────────────────────────────────
    #  Gestion du thème
    # ──────────────────────────────────────────────────────────────────

    def _on_theme_changed(self, theme_name: str) -> None:
        et = get_editor_theme(theme_name)
        color = icon_color(theme_name)

        # Icône
        self.format_btn.setIcon(qta.icon("fa5s.broom",  color=color))
        self._undo_btn.setIcon(qta.icon("fa5s.undo",    color=color))
        self._redo_btn.setIcon(qta.icon("fa5s.redo",    color=color))
        self._outline_btn.setIcon(qta.icon("fa5s.stream", color=color))

        # Splitter / arbre
        self._apply_splitter_style(et["splitter"])
        self._apply_tree_style(et["tree"])

        # Delegate
        self._delegate.apply_theme(et["tree"])
        self.tree.viewport().update()

        # Barre d'onglets et statut
        self.tab_bar.apply_theme(et["tabs"])
        self.status_bar.apply_theme(et["status"])

        # Outline
        self.outline.apply_theme(theme_name)   

        # Placeholder
        self._placeholder.setStyleSheet(
            f"color:{et['placeholder_fg']};font-size:13px;"
        )

        # Tous les éditeurs ouverts
        for tab in self._tabs:
            tab.editor.apply_theme(et["editor"])

    # ──────────────────────────────────────────────────────────────────
    #  Ruff
    # ──────────────────────────────────────────────────────────────────

    def format_file_with_ruff(self):
        idx = self._current_index()
        if idx < 0:
            return
        tab = self._tabs[idx]
        if not tab.path or tab.path.startswith("__new__"):
            return
        try:
            result = subprocess.run(["ruff", "format", tab.path],
                                    capture_output=True, text=True)
            if result.returncode != 0:
                print("Ruff error:", result.stderr)
                return
            with open(tab.path, "r", encoding="utf-8") as f:
                content = f.read()
            cursor_pos = tab.editor.textCursor().position()
            tab.editor.setPlainText(content)
            cursor = tab.editor.textCursor()
            cursor.setPosition(min(cursor_pos, len(content)))
            tab.editor.setTextCursor(cursor)
            tab.editor.document().setModified(False)
        except Exception as e:
            print(f"Ruff error: {e}")

    # ──────────────────────────────────────────────────────────────────
    #  Menu
    # ──────────────────────────────────────────────────────────────────

    def _build_menu(self):
        fm = self.menu_bar.addMenu(self.i18n.t("codEd.menu.file"))
        for label, slot, sc in [
            (self.i18n.t("codEd.menu.file.new"),        self._on_new,           "Ctrl+N"),
            (self.i18n.t("codEd.menu.file.openFolder"), self._on_open_folder,   "Ctrl+Shift+O"),
            (self.i18n.t("codEd.menu.file.save"),       self._on_save,          "Ctrl+S"),
            (self.i18n.t("codEd.menu.file.closeTab"),   self._on_close_current, "Ctrl+W"),
        ]:
            a = QAction(label, self)
            a.setShortcut(sc)
            a.triggered.connect(slot)
            fm.addAction(a)

        em = self.menu_bar.addMenu(self.i18n.t("codEd.menu.edit"))
        for label, slot, sc in [
            (self.i18n.t("codEd.menu.edit.format"), self.format_file_with_ruff, "Ctrl+Shift+F"),
        ]:
            b = QAction(label, self)
            b.setShortcut(sc)
            b.triggered.connect(slot)
            em.addAction(b)

    def _rebuild_menu(self):
        self.menu_bar.clear()
        self._build_menu()

    # ──────────────────────────────────────────────────────────────────
    #  Gestion des onglets
    # ──────────────────────────────────────────────────────────────────

    def _open_file(self, path: str):
        if path in self._path_to_tab:
            self._activate_tab(self._tabs.index(self._path_to_tab[path]))
            return

        encoding = "UTF-8"
        try:
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
        except UnicodeDecodeError:
            try:
                with open(path, "r", encoding="latin-1") as f:
                    content = f.read()
                encoding = "Latin-1"
            except Exception as ex:
                content = f"Impossible d'ouvrir :\n{ex}"; encoding = "—"
        except Exception as ex:
            content = f"Impossible d'ouvrir :\n{ex}"; encoding = "—"

        tab          = EditorTab(self.app, path, content)
        tab.encoding = encoding
        tab.editor.document().modificationChanged.connect(
            lambda v, p=path: self._on_mod_changed(p, v)
        )
        tab.editor.cursor_moved.connect(
            lambda ln, col, p=path: self._on_cursor(p, ln, col)
        )
        tab.editor.textChanged.connect(
            lambda e=tab.editor: self._schedule_outline_update(e)
        )
        

        self.stack.addWidget(tab.editor)
        self._tabs.append(tab)
        self._path_to_tab[path] = tab
        self._open_paths.add(path)

        self.tab_bar.add_tab(tab.title)
        self._activate_tab(len(self._tabs) -1)
        self._sync()

    def _activate_tab(self, idx: int):
        if not (0 <= idx < len(self._tabs)):
            return
        tab = self._tabs[idx]
        self.stack.setCurrentWidget(tab.editor)
        self.tab_bar.set_active(idx)
        c = tab.editor.textCursor()
        self.status_bar.update_cursor(c.blockNumber() + 1, c.columnNumber() + 1)
        self.status_bar.update_language(tab.language)
        self.status_bar.update_encoding(tab.encoding)

        self.outline.update_outline(tab.editor.toPlainText())

        self._wire_undo_redo(tab.editor)

    def _close_tab(self, idx: int):
        if not (0 <= idx < len(self._tabs)):
            return
        tab = self._tabs[idx]

        if tab.editor.document().isModified():
            name = tab.title
            msg = QMessageBox(self)
            msg.setWindowTitle(self.i18n.t("codEd.dialog.unsaved.title"))
            msg.setText(self.i18n.t("codEd.dialog.unsaved.text").format(name=name))
            msg.setIcon(QMessageBox.Icon.Warning)

            save_btn    = msg.addButton(self.i18n.t("codEd.dialog.unsaved.save"),
                                        QMessageBox.ButtonRole.AcceptRole)
            discard_btn = msg.addButton(self.i18n.t("codEd.dialog.unsaved.discard"),  # noqa
                                        QMessageBox.ButtonRole.DestructiveRole)
            cancel_btn  = msg.addButton(self.i18n.t("codEd.dialog.unsaved.cancel"),
                                        QMessageBox.ButtonRole.RejectRole)
            msg.setDefaultButton(save_btn)
            msg.exec()

            clicked = msg.clickedButton()
            if clicked is cancel_btn:
                return
            if clicked is save_btn:
                self._activate_tab(idx)
                self._on_save()
                if self._tabs[idx].editor.document().isModified():
                    return

        self._path_to_tab.pop(tab.path, None)
        self._open_paths.discard(tab.path)
        self.stack.removeWidget(tab.editor)

        if self._wired_editor is tab.editor:
            self._wired_editor = None

        if self._pending_editor is tab.editor:
            self._pending_editor = None
            self._outline_timer.stop()

        tab.editor.deleteLater()
        self._tabs.pop(idx)

        self.tab_bar.remove_tab(idx)
        if self._tabs:
            self._activate_tab(min(idx, len(self._tabs) - 1))
        else:
            self._undo_btn.setEnabled(False)
            self._redo_btn.setEnabled(False)
            self.stack.setCurrentWidget(self._placeholder)
            self.status_bar.update_cursor(1, 1)
            self.status_bar.update_language("—")
            self._pending_editor = None
            self.outline.clear_outline()
        self._sync()


    # ───────────────────────────────────────────────────────
    # Outline toggle
    # ───────────────────────────────────────────────────────

    def _toggle_outline(self) -> None:
        # Stopper une animation en cours avant d'en relancer une
        if self._outline_anim.state() == QVariantAnimation.State.Running:
            self._outline_anim.stop()

        sizes    = self._splitter.sizes()   # [tree, outline, right]
        current  = sizes[1]

        if self._outline_visible:
            # Sauvegarder la largeur courante si elle est significative
            if current > 20:
                self._outline_last_width = current
            self._outline_anim.setStartValue(current)
            self._outline_anim.setEndValue(0)
        else:
            self._outline_anim.setStartValue(current)
            self._outline_anim.setEndValue(self._outline_last_width)

        self._outline_visible = not self._outline_visible
        self._outline_btn.setChecked(self._outline_visible)
        self._outline_anim.start()

    def _on_outline_anim(self, value: int) -> None:
        sizes     = self._splitter.sizes()
        tree_w    = sizes[0]
        right_w   = max(0, sizes[1] + sizes[2] - value)
        self._splitter.setSizes([tree_w, value, right_w])

    # ──────────────────────────────────────────────────────────────────
    #  Slots
    # ──────────────────────────────────────────────────────────────────

    def _on_tree_clicked(self, index: QModelIndex):
        if self.fs_model.isDir(index):
            if self.tree.isExpanded(index):
                self.tree.collapse(index)
            else:
                self.tree.expand(index)
        else:
            self._open_file(self.fs_model.filePath(index))

    def _on_tab_selected(self, idx: int):  self._activate_tab(idx)

    def _on_tab_closed(self, idx: int):    
        print(f"[DEBUG] _on_tab_closed idx={idx}")
        self._close_tab(idx)

    def _on_mod_changed(self, path: str, v: bool):
        tab = self._path_to_tab.get(path)
        if tab is None:
            return
        tab.modified = v
        self.tab_bar.set_modified(self._tabs.index(tab), v)

    def _on_cursor(self, path: str, line: int, col: int):
        cur = self._current_index()
        if cur >= 0 and self._tabs[cur].path == path:
            self.status_bar.update_cursor(line, col)

    def _on_new(self):
        tab = EditorTab(self.app, "", "")
        tab.editor.document().setModified(False)

        key = f"__new__{id(tab)}"   # id() garanti unique, pas d'index
        tab.path = key

        tab.editor.document().modificationChanged.connect(
            lambda v, t=tab: self._on_mod_changed(t.path, v)
        )
        tab.editor.cursor_moved.connect(
            lambda ln, col: self._on_cursor(key, ln, col)
        )

        self.stack.addWidget(tab.editor)
        self._tabs.append(tab)
        self._path_to_tab[key] = tab
        self.tab_bar.add_tab(self.i18n.t("codEd.untitled"))
        self._activate_tab(len(self._tabs) - 1)
        self._sync()

    def _on_save(self):
        idx = self._current_index()
        if idx < 0:
            return
        tab = self._tabs[idx]
        if tab.path.startswith("__new__"):
            path, _ = QFileDialog.getSaveFileName(self, self.i18n.t("codEd.saveAs"))
            if not path:
                return
            self._path_to_tab.pop(tab.path)
            self._open_paths.discard(tab.path)
            tab.path = path
            self._path_to_tab[path] = tab
            self._open_paths.add(path)
            self.tab_bar.update_title(idx, tab.title)
            if path.endswith(".py"):
                tab.editor.enable_python_highlight()
                tab.language = "Python"
                self.status_bar.update_language("Python")
        try:
            with open(tab.path, "w", encoding="utf-8") as f:
                f.write(tab.editor.toPlainText())
            tab.editor.document().setModified(False)
        except Exception as e:
            print(f"Erreur de sauvegarde : {e}")
            return
        self.format_file_with_ruff()

    def _on_open_folder(self):
        folder = QFileDialog.getExistingDirectory(
            self, self.i18n.t("codEd.menu.file.openFolder"))
        if folder:
            self.set_root(folder)

    def _on_close_current(self):
        idx = self._current_index()
        if idx >= 0:
            self._close_tab(idx)

    
    # ──────────────────────────────────────────────────────────────────
    #  Sauvegarde et restauration des sessions onglets
    # ──────────────────────────────────────────────────────────────────

    def save_session(self) -> None:
        data = {
            "root": self.fs_model.rootPath(),
            "paths":  [t.path for t in self._tabs if not t.path.startswith("__new__")],
            "active": self._current_index(),
        }
        try:
            self._SESSION_FILE.parent.mkdir(parents=True, exist_ok=True)
            self._SESSION_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception as e:
            print(f"Session save error: {e}")

    def restore_session(self) -> None:
        if not self._SESSION_FILE.exists():
            return
        try:
            data = json.loads(self._SESSION_FILE.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"Session restore error: {e}")
            return

        root = data.get("root")
        if root and Path(root).is_dir():
            self.set_root(root)

        for path in data.get("paths", []):
            if Path(path).is_file():
                self._open_file(path)
        active = data.get("active", 0)
        if 0 <= active < len(self._tabs):
            self._activate_tab(active)
    
    def closeEvent(self, event) -> None:
        for i in range(len(self._tabs) - 1, -1, -1):
            if self._tabs[i].modified:
                self._activate_tab(i)
                self._close_tab(i)
                # L'utilisateur a annulé : on bloque la fermeture
                if i < len(self._tabs) and self._tabs[i].editor.document().isModified():
                    event.ignore()
                    return
        self.save_session()
        super().closeEvent(event)


    # ─────────────────────────────────────────────────────────
    # Undo / Redo
    # ─────────────────────────────────────────────────────────

    def _on_undo(self):
        editor = self._current_editor()
        if editor:
            editor.undo()

    def _on_redo(self):
        editor = self._current_editor()
        if editor:
            editor.redo()

    def _current_editor(self) -> CodeEditor | None:
        idx = self._current_index()
        return self._tabs[idx].editor if idx >= 0 else None

    def _wire_undo_redo(self, editor: CodeEditor) -> None:
        """Débranche l'ancien éditeur (si différent) puis branche le nouveau."""
        if self._wired_editor is editor:
            return
        if self._wired_editor is not None:
            try:
                self._wired_editor.document().undoAvailable.disconnect(self._undo_btn.setEnabled)
                self._wired_editor.document().redoAvailable.disconnect(self._redo_btn.setEnabled)
            except (RuntimeError, TypeError):
                pass
            self._wired_editor = None

        editor.document().undoAvailable.connect(self._undo_btn.setEnabled)
        editor.document().redoAvailable.connect(self._redo_btn.setEnabled)
        self._undo_btn.setEnabled(editor.document().isUndoAvailable())
        self._redo_btn.setEnabled(editor.document().isRedoAvailable())
        self._wired_editor = editor

    # ──────────────────────────────────────────────────────────────────
    #  Utilitaires
    # ──────────────────────────────────────────────────────────────────

    def _go_to_line(self, line: int):
        idx = self._current_index()
        if idx < 0:
            return

        editor = self._tabs[idx].editor
        block = editor.document().findBlockByNumber(line - 1)

        if block.isValid():
            cursor = editor.textCursor()
            cursor.setPosition(block.position())
            editor.setTextCursor(cursor)
            editor.centerCursor()
            editor.setFocus()

    def _schedule_outline_update(self, editor):
        self._pending_editor = editor
        self._outline_timer.start(300)  # 300ms après frappe

    def _update_outline_delayed(self):
        if self._pending_editor is None:
            return
        try:
            self.outline.update_outline(
                self._pending_editor.toPlainText()
            )
        except RuntimeError:
            self._pending_editor = None

    def _current_index(self) -> int:
        cur = self.stack.currentWidget()
        for i, t in enumerate(self._tabs):
            if t.editor is cur:
                return i
        return -1

    def _sync(self):
        self.status_bar.update_tab_count(len(self._tabs))
        self.tree.viewport().update()

    def set_root(self, path: str):
        self.fs_model.setRootPath(path)
        idx = self.fs_model.index(path)
        self.tree.setRootIndex(idx)
        self.tree.expand(idx)