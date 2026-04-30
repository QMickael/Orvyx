from __future__ import annotations

import re

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QMenuBar, QPlainTextEdit,
    QSplitter, QTreeView, QScrollArea, QLabel, QPushButton,
    QFileDialog, QStackedWidget, QSizePolicy, QStyle, QStyledItemDelegate,
    QStyleOptionViewItem, QTextEdit,
)
from PyQt6.QtGui import (
    QAction, QFont, QFileSystemModel, QWheelEvent,
    QPainter, QColor, QSyntaxHighlighter, QTextCharFormat,
    QTextCursor, QTextFormat,
)
from PyQt6.QtCore import Qt, QDir, QSize, pyqtSignal, QModelIndex, QRect


# ══════════════════════════════════════════════════════════════════════════════
#  COLORATION SYNTAXIQUE PYTHON
# ══════════════════════════════════════════════════════════════════════════════

class PythonHighlighter(QSyntaxHighlighter):
    """Highlighter regex pour Python. Gère les triple-quotes multi-lignes."""

    _C = {
        "keyword":   "#ff79c6",
        "builtin":   "#8be9fd",
        "decorator": "#50fa7b",
        "classname": "#f1fa8c",
        "funcname":  "#50fa7b",
        "method":    "#8be9fd",
        "string":    "#f1fa8c",
        "comment":   "#6272a4",
        "number":    "#bd93f9",
        "self_cls":  "#ffb86c",
    }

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

    def __init__(self, document):
        super().__init__(document)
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

    def _fmt(self, key: str, bold=False, italic=False) -> QTextCharFormat:
        f = QTextCharFormat()
        f.setForeground(QColor(self._C[key]))
        if bold:   f.setFontWeight(QFont.Weight.Bold)
        if italic: f.setFontItalic(True)
        return f

    def highlightBlock(self, text: str):
        # Règles mono-ligne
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

        # Mots-clés / builtins par token
        for m in re.finditer(r"\b\w+\b", text):
            word = m.group()
            if word in self.KEYWORDS:
                self.setFormat(m.start(), len(word),
                               self._fmt("keyword", bold=True))
            elif word in self.BUILTINS:
                self.setFormat(m.start(), len(word), self._fmt("builtin"))

        # Triple-quotes multi-lignes
        self._multiline(text, "'''", self._STATE_TRIPLE_SQ)
        self._multiline(text, '"""', self._STATE_TRIPLE_DQ)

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

    _BG            = QColor("#1e1e2e")
    _GUTTER_BG     = QColor("#181825")
    _GUTTER_FG     = QColor("#45475a")
    _GUTTER_FG_CUR = QColor("#cdd6f4")
    _LINE_HL       = QColor("#2a2a3d")
    _GUTTER_SEP    = QColor("#313244")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFont(QFont("Monospace", 11))
        self.setStyleSheet(f"""
            QPlainTextEdit {{
                background: {self._BG.name()};
                color: #cdd6f4;
                border: none;
                selection-background-color: #44475a;
            }}
        """)
        self._gutter      = LineNumberArea(self)
        self._highlighter : PythonHighlighter | None = None

        self.blockCountChanged.connect(self._update_gutter_width)
        self.updateRequest.connect(self._update_gutter)
        self.cursorPositionChanged.connect(self._highlight_current_line)
        self.cursorPositionChanged.connect(self._emit_cursor)

        self._update_gutter_width(0)
        self._highlight_current_line()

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
            self._highlighter = PythonHighlighter(self.document())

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

    def __init__(self, path: str, content: str):
        self.path     : str  = path
        self.modified : bool = False
        self.encoding : str  = "UTF-8"

        self.editor = CodeEditor()
        self.editor.setPlainText(content)
        self.editor.document().setModified(False)

        ext = ("." + path.rsplit(".", 1)[-1].lower()) if "." in path else ""
        self.language: str = self._LANG.get(ext, "Texte")
        if self.language == "Python":
            self.editor.enable_python_highlight()

    @property
    def title(self) -> str:
        return self.path.split("/")[-1] if self.path else "Sans titre"


# ══════════════════════════════════════════════════════════════════════════════
#  DELEGATE ARBORESCENCE
# ══════════════════════════════════════════════════════════════════════════════

class OpenFilesDelegate(QStyledItemDelegate):

    _BG_OPEN  = QColor("#1e3a5f")
    _FG_OPEN  = QColor("#7aa2f7")
    _BG_HOVER = QColor("#252d3d")
    _RADIUS   = 4

    def __init__(self, open_paths: set[str], model: QFileSystemModel,
                 parent=None):
        super().__init__(parent)
        self._open_paths = open_paths
        self._model      = model

    def paint(self, painter: QPainter, option: QStyleOptionViewItem,
              index: QModelIndex):
        path    = self._model.filePath(index)
        is_open = path in self._open_paths
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = option.rect

        if is_open:
            bg = self._BG_OPEN
        elif option.state & QStyle.State_MouseOver:    # type: ignore
            bg = self._BG_HOVER
        else:
            bg = QColor(0, 0, 0, 0)
        if option.state & QStyle.StateFlag.State_Selected:       # type: ignore
            bg = bg.lighter(140) if is_open else QColor("#2a3f6f")

        painter.setPen(Qt.PenStyle.NoPen)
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
        painter.setPen(self._FG_OPEN if is_open else QColor("#cdd6f4"))
        f = painter.font(); f.setBold(is_open); painter.setFont(f)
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

    _ACT = """QWidget#tab_btn{background:#2d2d2d;
              border-top:2px solid #7aa2f7;border-right:1px solid #444;}"""
    _INA = """QWidget#tab_btn{background:#1e1e1e;
              border-top:2px solid transparent;border-right:1px solid #444;}
              QWidget#tab_btn:hover{background:#252525;}"""

    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.setObjectName("tab_btn")
        self.setFixedHeight(34)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        lo = QHBoxLayout(self)
        lo.setContentsMargins(10, 0, 4, 0)
        lo.setSpacing(4)

        self._dot = QLabel("●")
        self._dot.setFixedWidth(12)
        self._dot.setStyleSheet("color:#e0af68;font-size:10px;")
        self._dot.hide()

        self._label = QLabel(title)
        self._label.setStyleSheet("color:#cdd6f4;font-size:12px;")
        self._label.setMinimumWidth(60)
        self._label.setMaximumWidth(180)

        btn = QPushButton("✕")
        btn.setFixedSize(18, 18)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setStyleSheet("""QPushButton{background:transparent;color:#6c7086;
            border:none;font-size:11px;padding:0;}
            QPushButton:hover{color:#f38ba8;}""")
        btn.clicked.connect(self.close_requested.emit)

        lo.addWidget(self._dot)
        lo.addWidget(self._label)
        lo.addWidget(btn)
        self.set_active(False)

    def set_title(self, t: str):
        self._label.setText(t)
        w = self._label.fontMetrics().horizontalAdvance(t) + 60
        self.setFixedWidth(max(100, min(w, 240)))

    def set_modified(self, v: bool): self._dot.setVisible(v)
    def set_active(self, v: bool):
        self.setStyleSheet(self._ACT if v else self._INA)
    def mousePressEvent(self, e):
        self.clicked.emit(); super().mousePressEvent(e)


# ══════════════════════════════════════════════════════════════════════════════
#  BARRE D'ONGLETS SCROLLABLE
# ══════════════════════════════════════════════════════════════════════════════

class TabBar(QScrollArea):
    tab_selected = pyqtSignal(int)
    tab_closed   = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(36)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setWidgetResizable(True)
        self.setFrameShape(self.Shape.NoFrame)
        self.setStyleSheet("background:#1e1e1e;border-bottom:1px solid #444;")
        self._container = QWidget()
        self._container.setStyleSheet("background:#1e1e1e;")
        self._lo = QHBoxLayout(self._container)
        self._lo.setContentsMargins(0, 0, 0, 0)
        self._lo.setSpacing(0)
        self._lo.addStretch()
        self.setWidget(self._container)
        self._btns: list[TabButton] = []

    def add_tab(self, title: str) -> int:
        btn = TabButton(title)
        btn.set_title(title)
        idx = len(self._btns)
        btn.clicked.connect(lambda i=idx: self._click(i))
        btn.close_requested.connect(lambda i=idx: self.tab_closed.emit(i))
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

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("status_bar")
        self.setFixedHeight(24)
        self.setStyleSheet("""
            QWidget#status_bar { background:#181825; border-top:1px solid #313244; }
            QLabel { color:#6c7086; font-size:11px; padding:0 8px; }
            QLabel#hi { color:#cdd6f4; }
        """)
        lo = QHBoxLayout(self)
        lo.setContentsMargins(4, 0, 4, 0)
        lo.setSpacing(0)

        def lbl(text="", hi=True):
            l = QLabel(text)
            l.setObjectName("hi" if hi else "")
            return l

        self._pos   = lbl()
        self._lang  = lbl()
        self._enc   = lbl("UTF-8")
        self._tabs  = lbl()

        lo.addWidget(self._pos)
        lo.addWidget(lbl("│", hi=False))
        lo.addWidget(self._lang)
        lo.addStretch()
        lo.addWidget(self._enc)
        lo.addWidget(lbl("│", hi=False))
        lo.addWidget(self._tabs)

        self.update_cursor(1, 1)
        self.update_language("—")
        self.update_tab_count(0)

    def update_cursor(self, line: int, col: int):
        self._pos.setText(f"Ln {line},  Col {col}")

    def update_language(self, lang: str):
        self._lang.setText(lang)

    def update_encoding(self, enc: str):
        self._enc.setText(enc)

    def update_tab_count(self, n: int):
        self._tabs.setText(f"{n} {'onglet' if n <= 1 else 'onglets'}")


# ══════════════════════════════════════════════════════════════════════════════
#  WIDGET PRINCIPAL
# ══════════════════════════════════════════════════════════════════════════════

class CodeEditorTab(QWidget):

    def __init__(self):
        super().__init__()
        lo = QVBoxLayout(self)
        lo.setContentsMargins(0, 0, 0, 0)
        lo.setSpacing(0)

        # État interne (avant le delegate qui a besoin de _open_paths)
        self._tabs           : list[EditorTab]      = []
        self._path_to_index  : dict[str, int]       = {}
        self._open_paths     : set[str]             = set()

        # Menu
        self.menu_bar = QMenuBar()
        self.menu_bar.setMaximumHeight(30)
        self._build_menu()
        lo.addWidget(self.menu_bar)

        # Splitter explorateur | éditeur (draggable)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(4)
        splitter.setStyleSheet("""
            QSplitter::handle            { background:#313244; }
            QSplitter::handle:hover      { background:#7aa2f7; }
            QSplitter::handle:pressed    { background:#7aa2f7; }
        """)

        # ── Explorateur ───────────────────────────────────────────────
        self.tree = QTreeView()
        self.tree.setMouseTracking(True)
        self.tree.setMinimumWidth(100)
        self.tree.setStyleSheet("""
            QTreeView           { background:#181825; border:none;
                                  outline:none; color:#cdd6f4; }
            QTreeView::branch   { background:#181825; }
        """)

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
        self.tree.setItemDelegate(
            OpenFilesDelegate(self._open_paths, self.fs_model, self.tree)
        )
        self.tree.clicked.connect(self._on_tree_clicked)

        # ── Zone droite ───────────────────────────────────────────────
        right = QWidget()
        rlo   = QVBoxLayout(right)
        rlo.setContentsMargins(0, 0, 0, 0)
        rlo.setSpacing(0)

        self.tab_bar = TabBar()
        self.tab_bar.tab_selected.connect(self._on_tab_selected)
        self.tab_bar.tab_closed.connect(self._on_tab_closed)

        self.stack = QStackedWidget()

        rlo.addWidget(self.tab_bar)
        rlo.addWidget(self.stack)

        splitter.addWidget(self.tree)
        splitter.addWidget(right)
        splitter.setSizes([220, 800])
        splitter.setStretchFactor(1, 1)
        lo.addWidget(splitter)

        # Barre de statut
        self.status_bar = StatusBar()
        lo.addWidget(self.status_bar)

        # Placeholder
        self._placeholder = QLabel(
            "Cliquez sur un fichier dans l'explorateur pour l'ouvrir"
        )
        self._placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._placeholder.setStyleSheet("color:#6c7086;font-size:13px;")
        self.stack.addWidget(self._placeholder)

    # ──────────────────────────────────────────────────────────────────
    #  Menu
    # ──────────────────────────────────────────────────────────────────

    def _build_menu(self):
        fm = self.menu_bar.addMenu("Fichier")
        for label, slot, sc in [
            ("Nouveau",         self._on_new,           "Ctrl+N"),
            ("Ouvrir dossier",  self._on_open_folder,   "Ctrl+Shift+O"),
            ("Enregistrer",     self._on_save,          "Ctrl+S"),
            ("Fermer l'onglet", self._on_close_current, "Ctrl+W"),
        ]:
            a = QAction(label, self)
            a.setShortcut(sc)
            a.triggered.connect(slot)
            fm.addAction(a)

    # ──────────────────────────────────────────────────────────────────
    #  Gestion des onglets
    # ──────────────────────────────────────────────────────────────────

    def _open_file(self, path: str):
        if path in self._path_to_index:
            self._activate_tab(self._path_to_index[path])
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

        tab          = EditorTab(path, content)
        tab.encoding = encoding
        tab.editor.document().modificationChanged.connect(
            lambda v, p=path: self._on_mod_changed(p, v)
        )
        tab.editor.cursor_moved.connect(
            lambda ln, col, p=path: self._on_cursor(p, ln, col)
        )

        self.stack.addWidget(tab.editor)
        idx = len(self._tabs)
        self._tabs.append(tab)
        self._path_to_index[path] = idx
        self._open_paths.add(path)

        self.tab_bar.add_tab(tab.title)
        self._activate_tab(idx)
        self._sync()

    def _activate_tab(self, idx: int):
        if not (0 <= idx < len(self._tabs)):
            return
        tab = self._tabs[idx]
        self.stack.setCurrentWidget(tab.editor)
        self.tab_bar.set_active(idx)
        c = tab.editor.textCursor()
        self.status_bar.update_cursor(c.blockNumber() + 1,
                                      c.columnNumber() + 1)
        self.status_bar.update_language(tab.language)
        self.status_bar.update_encoding(tab.encoding)

    def _close_tab(self, idx: int):
        if not (0 <= idx < len(self._tabs)):
            return
        tab = self._tabs[idx]
        self._path_to_index.pop(tab.path, None)
        self._open_paths.discard(tab.path)
        self.stack.removeWidget(tab.editor)
        tab.editor.deleteLater()
        self._tabs.pop(idx)
        self._path_to_index = {
            p: (i if i < idx else i - 1)
            for p, i in self._path_to_index.items() if i != idx
        }
        self.tab_bar.remove_tab(idx)
        if self._tabs:
            self._activate_tab(min(idx, len(self._tabs) - 1))
        else:
            self.stack.setCurrentWidget(self._placeholder)
            self.status_bar.update_cursor(1, 1)
            self.status_bar.update_language("—")
        self._sync()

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
    def _on_tab_closed(self, idx: int):    self._close_tab(idx)

    def _on_mod_changed(self, path: str, v: bool):
        if path in self._path_to_index:
            idx = self._path_to_index[path]
            self._tabs[idx].modified = v
            self.tab_bar.set_modified(idx, v)

    def _on_cursor(self, path: str, line: int, col: int):
        cur = self._current_index()
        if cur >= 0 and self._tabs[cur].path == path:
            self.status_bar.update_cursor(line, col)

    def _on_new(self):
        tab = EditorTab("", "")
        tab.editor.document().setModified(False)
        tab.editor.document().modificationChanged.connect(
            lambda v, t=tab: (
                setattr(t, "modified", v),
                self.tab_bar.set_modified(self._path_to_index.get(t.path, -1), v)
                if t.path in self._path_to_index else None,
            )
        )
        tab.editor.cursor_moved.connect(
            lambda ln, col: self._on_cursor("", ln, col)
        )
        self.stack.addWidget(tab.editor)
        idx = len(self._tabs)
        key = f"__new__{idx}"
        tab.path = key
        self._tabs.append(tab)
        self._path_to_index[key] = idx
        self.tab_bar.add_tab("Sans titre")
        self._activate_tab(idx)
        self._sync()

    def _on_save(self):
        idx = self._current_index()
        if idx < 0:
            return
        tab = self._tabs[idx]
        if tab.path.startswith("__new__"):
            path, _ = QFileDialog.getSaveFileName(self, "Enregistrer sous")
            if not path:
                return
            self._path_to_index.pop(tab.path)
            tab.path = path
            self._path_to_index[path] = idx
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

    def _on_open_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Ouvrir un dossier")
        if folder:
            self.set_root(folder)

    def _on_close_current(self):
        idx = self._current_index()
        if idx >= 0:
            self._close_tab(idx)

    # ──────────────────────────────────────────────────────────────────
    #  Utilitaires
    # ──────────────────────────────────────────────────────────────────

    def _current_index(self) -> int:
        cur = self.stack.currentWidget()
        for i, t in enumerate(self._tabs):
            if t.editor is cur:
                return i
        return -1

    def _sync(self):
        """Met à jour le compteur d'onglets et force le repaint de l'arbre."""
        self.status_bar.update_tab_count(len(self._tabs))
        self.tree.viewport().update()

    def set_root(self, path: str):
        self.fs_model.setRootPath(path)
        idx = self.fs_model.index(path)
        self.tree.setRootIndex(idx)
        self.tree.expand(idx)