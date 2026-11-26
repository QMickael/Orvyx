"""
code_editor_tab.py — Onglet CodEd : éditeur de code d'Orvyx.

Architecture (fenêtre interne, pour les panneaux ancrables) :
  ┌──────────────────────────────────────────────────────────────┐
  │ Menu bar : Fichier, Édition, Vue                             │
  │ OrvyxToolBar : fichier │ annuler │ rechercher, formater │ …  │
  ├────────────┬────────────┬────────────────────────────────────┤
  │ Explorateur│ Structure  │ onglets de fichiers                │
  │  (dock)    │  (dock)    │ barre de recherche                 │
  │            │            │ CodeEditor                         │
  ├────────────┴────────────┴────────────────────────────────────┤
  │ OrvyxStatusBar : position, langage, LSP, encodage, onglets   │
  └──────────────────────────────────────────────────────────────┘

L'explorateur montre le dossier du projet ouvert (ou un dossier choisi avec
« Ouvrir un dossier ») ; le serveur pyright (autocomplétion, diagnostics…)
travaille sur ce dossier. Sans projet ni dossier : pas de serveur.

Apparence : composants communs et rôles du ThemeManager (aucune couleur en
dur) ; textes traduits dans le contexte « CodEd ».
"""
from __future__ import annotations

import logging
import re
import sys

import shiboken6

from orvyx.editor.i18n import QT_TRANSLATE_NOOP, translate

from pathlib import Path

from PySide6.QtWidgets import (
    QFileSystemModel,
    QWidget, QHBoxLayout, QMenuBar, QMessageBox, QPlainTextEdit,
    QMainWindow, QToolButton, QTreeView, QScrollArea, QLabel, QPushButton,
    QStackedWidget, QSizePolicy, QStyle, QStyledItemDelegate,
    QStyleOptionViewItem, QTextEdit, QVBoxLayout, QCompleter,
    QToolTip, QLineEdit, QMenu, QInputDialog
)
from PySide6.QtGui import (
    QAction, QFont, QWheelEvent,
    QPainter, QColor, QSyntaxHighlighter, QTextCharFormat,
    QTextCursor, QTextFormat, QKeySequence, QShortcut,
)
from PySide6.QtCore import (
    Qt, QSize, Signal, QModelIndex, QRect, QTimer,
    QProcess, QStringListModel, QPoint
)
from orvyx.core.fileio import atomic_write_text
from orvyx.editor.backend.session import decode_bytes, encode_bytes
from orvyx.editor.ui.common.dock import OrvyxDockWidget
from orvyx.editor.ui.common.file_icons import icon_name_for
from orvyx.editor.ui.common.metrics import Metrics, Spacing
from orvyx.editor.ui.common.statusbar import OrvyxStatusBar
from orvyx.editor.ui.common.theme_manager import ThemeManager
from orvyx.editor.ui.common.toolbar import OrvyxToolBar
from orvyx.editor.ui.tabs.base import BaseEditorTab
from orvyx.editor.ui.tabs.code_editor.outline_panel import OutlinePanel
from orvyx.editor.ui.tabs.code_editor.lsp_client import LspClient

log = logging.getLogger(__name__)

#: Clé de coloration → rôle du ThemeManager
SYNTAX_ROLES = {
    "keyword": "syntax.keyword", "builtin": "syntax.builtin",
    "decorator": "syntax.decorator", "classname": "syntax.class",
    "funcname": "syntax.function", "method": "syntax.method",
    "string": "syntax.string", "comment": "syntax.comment",
    "number": "syntax.number", "self_cls": "syntax.self",
}


def _syntax_colors() -> dict[str, QColor]:
    t = ThemeManager.instance()
    return {key: t.get_color(role) for key, role in SYNTAX_ROLES.items()}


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
        self._C: dict[str, QColor] = _syntax_colors()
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

    def update_theme(self) -> None:
        """Relit les couleurs du thème courant."""
        self._C = _syntax_colors()
        self.rehighlight()

    def _fmt(self, key: str, bold=False, italic=False) -> QTextCharFormat:
        f = QTextCharFormat()
        f.setForeground(self._C[key])
        if bold:   f.setFontWeight(QFont.Weight.Bold)
        if italic: f.setFontItalic(True)
        return f

    def highlightBlock(self, text: str):
        self.setCurrentBlockState(self._STATE_NONE)
        self._string_ranges: list[tuple[int, int]] = []

        for m in re.finditer(r"\b\w+\b", text):
            word = m.group()
            if word in self.KEYWORDS:
                self.setFormat(m.start(), len(word), self._fmt("keyword", bold=True))
            elif word in self.BUILTINS:
                self.setFormat(m.start(), len(word), self._fmt("builtin"))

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
            if self._in_string_range(idx):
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
    """QPlainTextEdit + gutter + ligne courante + Tab→4 espaces + LSP."""

    cursor_moved = Signal(int, int)   # (ligne 1-based, col 1-based)
    _OPEN_PAIRS  : dict[str, str] = {
        "(": ")", "[": "]", "{": "}",
        '"': '"', "'": "'", "`": "`",
    }
    _CLOSE_CHARS : frozenset[str] = frozenset(_OPEN_PAIRS.values())
    # Les guillemets ouvrent ET ferment : traitement spécial
    _QUOTE_CHARS : frozenset[str] = frozenset({'"', "'", "`"})

    def __init__(self, app, parent=None):
        super().__init__(parent)
        self.app = app
        # Police des réglages CodEd, suivie à chaud (ThemeManager → FontProvider)
        self.setFont(app.theme.get_font("code"))
        app.theme.fonts_changed.connect(self._on_fonts_changed)
        self.setMouseTracking(True)

        # Réglages CodEd (tabulation, numéros de ligne, coloration), suivis à chaud
        self._tab_size        = app.settings.get("coded.tab_size")
        self._show_numbers    = app.settings.get("coded.line_numbers")
        self._syntax_enabled  = app.settings.get("coded.syntax_highlight")
        self._wants_python    = False      # fichier Python : coloration si réglage actif
        app.settings.changed.connect(self._on_setting_changed)

        self._load_colors()

        self._gutter      = LineNumberArea(self)
        self._highlighter : PythonHighlighter | None = None

        # ── LSP ───────────────────────────────────────────────────────
        self._lsp_client             : LspClient | None = None
        self._lsp_path               : str | None       = None
        self._diag_selections        : list             = []
        self._pending_completion_id  : int | None       = None
        self._pending_hover_id       : int | None       = None
        self._pending_definition_id  : int | None       = None
        self._hover_global_pos       : QPoint           = QPoint()

        self._hover_timer = QTimer(self)
        self._hover_timer.setSingleShot(True)
        self._hover_timer.setInterval(600)
        self._hover_timer.timeout.connect(self._on_hover_timer)

        # ── Signaux éditeur ───────────────────────────────────────────
        self.blockCountChanged.connect(self._update_gutter_width)
        self.updateRequest.connect(self._update_gutter)
        self.cursorPositionChanged.connect(self._highlight_current_line)
        self.cursorPositionChanged.connect(self._emit_cursor)

        self._apply_tab_stop()
        self._gutter.setVisible(self._show_numbers)
        self._update_gutter_width(0)
        self._highlight_current_line()

        # ── Complétion ────────────────────────────────────────────────
        self._completion_model = QStringListModel()
        self._completer = QCompleter(self._completion_model, self)
        self._completer.setWidget(self)
        self._completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self._completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self._completer.activated.connect(self._insert_completion)

        self.project_root = None

    # ── LSP : connexion ───────────────────────────────────────────────────

    def set_lsp(self, client: LspClient, path: str) -> None:
        """Attache un LspClient à cet éditeur."""
        self._lsp_client = client
        self._lsp_path   = path

    def detach_lsp(self) -> None:
        self._lsp_client = None
        self._lsp_path   = None
        self._diag_selections = []
        self._merge_extra_selections()

    # ── LSP : diagnostics ─────────────────────────────────────────────────

    def apply_diagnostics(self, diagnostics: list) -> None:
        """Met à jour les soulignages d'erreur depuis les diagnostics LSP."""
        self._diag_selections = []
        doc = self.document()
        for diag in diagnostics:
            r        = diag.get("range", {})
            start    = r.get("start", {})
            end      = r.get("end", {})
            sl, sc   = start.get("line", 0), start.get("character", 0)
            el, ec   = end.get("line", 0),   end.get("character", 0)

            s_block = doc.findBlockByNumber(sl)
            if not s_block.isValid():
                continue

            cursor = QTextCursor(s_block)
            cursor.movePosition(QTextCursor.MoveOperation.StartOfBlock)
            cursor.movePosition(QTextCursor.MoveOperation.Right,
                                QTextCursor.MoveMode.MoveAnchor, sc)

            e_block = doc.findBlockByNumber(el)
            if e_block.isValid():
                end_cur = QTextCursor(e_block)
                end_cur.movePosition(QTextCursor.MoveOperation.StartOfBlock)
                end_cur.movePosition(QTextCursor.MoveOperation.Right,
                                     QTextCursor.MoveMode.MoveAnchor, ec)
                cursor.setPosition(end_cur.position(),
                                   QTextCursor.MoveMode.KeepAnchor)

            severity = diag.get("severity", 1)  # 1=Error 2=Warning 3=Info
            role = {1: "danger", 2: "warning"}.get(severity, "info")
            color = ThemeManager.instance().get_color(role)

            fmt = QTextCharFormat()
            fmt.setUnderlineColor(color)
            fmt.setUnderlineStyle(QTextCharFormat.UnderlineStyle.WaveUnderline)
            fmt.setToolTip(diag.get("message", ""))

            sel = QTextEdit.ExtraSelection()
            sel.format = fmt
            sel.cursor = cursor
            self._diag_selections.append(sel)

        self._merge_extra_selections()

    # ── LSP : hover ───────────────────────────────────────────────────────

    def mouseMoveEvent(self, event):
        super().mouseMoveEvent(event)

        if not (self._lsp_client and self._lsp_path):
            return

        cursor = self.cursorForPosition(event.position().toPoint())

        cursor.select(QTextCursor.SelectionType.WordUnderCursor)
        word = cursor.selectedText()

        if not word.strip():
            self._hover_timer.stop()
            QToolTip.hideText()
            return

        self._hover_request_data = (
            cursor.blockNumber(),
            cursor.columnNumber(),
            event.globalPosition().toPoint(),
        )

        self._hover_timer.start()

    def _on_hover_timer(self):
        if not (self._lsp_client and self._lsp_path):
            return

        if not hasattr(self, "_hover_request_data"):
            return

        line, col, global_pos = self._hover_request_data

        self._hover_global_pos = global_pos

        req_id = self._lsp_client.request_hover(
            self._lsp_path,
            line,
            col,
        )

        self._pending_hover_id = req_id

    def leaveEvent(self, event):
        QToolTip.hideText()
        self._hover_timer.stop()
        super().leaveEvent(event)

    def show_hover_result(self, text: str) -> None:
        if text.strip():
            QToolTip.showText(self._hover_global_pos, text, self)

    # ── LSP : go-to-definition ────────────────────────────────────────────

    def _request_definition(self):
        if not (self._lsp_client and self._lsp_path):
            return
        cursor = self.textCursor()
        req_id = self._lsp_client.request_definition(
            self._lsp_path,
            cursor.blockNumber(),
            cursor.columnNumber(),
        )
        self._pending_definition_id = req_id

    # ── Couleurs / thème ──────────────────────────────────────────────────

    def _load_colors(self) -> None:
        t = ThemeManager.instance()
        self._BG            = t.get_color("window.bg")
        self._FG            = t.get_color("text")
        self._SELECTION     = t.get_color("surface.selected")
        self._GUTTER_BG     = t.get_color("code.gutter.bg")
        self._GUTTER_FG     = t.get_color("code.gutter.fg")
        self._GUTTER_FG_CUR = t.get_color("text")
        self._GUTTER_SEP    = t.get_color("border")
        # Ligne courante : voile léger de l'encre du thème (un fond plein
        # masquait les mots-clés en thème clair)
        self._LINE_HL       = t.get_color("canvas.ink")
        self._LINE_HL.setAlpha(14 if t.is_dark else 12)

    def apply_theme(self, theme_name: str | None = None) -> None:
        """Relit les couleurs du thème courant (``theme_name`` : ignoré, compatibilité)."""
        self._load_colors()
        self._apply_stylesheet()
        self._highlight_current_line()
        self._gutter.update()
        if self._highlighter:
            self._highlighter.update_theme()

    def _apply_stylesheet(self) -> None:
        self.setStyleSheet(f"""
            QPlainTextEdit {{
                background: {self._BG.name()};
                color: {self._FG.name()};
                border: none;
                selection-background-color: {self._SELECTION.name()};
            }}
            QToolTip {{
                background-color: {self._GUTTER_BG.name()};
                color: {self._FG.name()};
                border: {Metrics.BORDER}px solid {self._GUTTER_SEP.name()};
                border-radius: {Metrics.RADIUS}px;
                padding: {Spacing.XS}px {Spacing.MD}px;
            }}
        """)

    def _on_fonts_changed(self) -> None:
        self.setFont(self.app.theme.get_font("code"))
        self._apply_tab_stop()
        self._update_gutter_width(0)
        self._gutter.update()

    def _on_setting_changed(self, key: str, value) -> None:
        if key == "coded.tab_size":
            self._tab_size = value
            self._apply_tab_stop()
        elif key == "coded.line_numbers":
            self._show_numbers = value
            self._apply_line_numbers()
        elif key == "coded.syntax_highlight":
            self._syntax_enabled = value
            self._apply_highlight()

    @property
    def indent_unit(self) -> str:
        """Texte inséré par Tab (espaces, selon le réglage « Tab Size »)."""
        return " " * self._tab_size

    def _apply_tab_stop(self) -> None:
        # Largeur d'un vrai caractère \t (fichiers indentés par tabulations)
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * self._tab_size)

    def _apply_line_numbers(self) -> None:
        self._gutter.setVisible(self._show_numbers)
        self._update_gutter_width(0)
        cr = self.contentsRect()
        self._gutter.setGeometry(
            QRect(cr.left(), cr.top(), self.line_number_area_width(), cr.height()))

    # ── Gutter ────────────────────────────────────────────────────────────

    def line_number_area_width(self) -> int:
        if not self._show_numbers:
            return 0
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

    # ── Ligne courante + diagnostics (sélections fusionnées) ──────────────

    def _highlight_current_line(self):
        self._merge_extra_selections()

    def _merge_extra_selections(self):
        """Fusionne le highlight de ligne courante et les diagnostics LSP."""
        sels: list[QTextEdit.ExtraSelection] = list(self._diag_selections)
        if not self.isReadOnly():
            sel = QTextEdit.ExtraSelection()
            sel.format.setBackground(self._LINE_HL)
            sel.format.setProperty(
                QTextFormat.Property.FullWidthSelection, True)
            sel.cursor = self.textCursor()
            sel.cursor.clearSelection()
            sels.append(sel)
        self.setExtraSelections(sels)

    # ── Signal curseur ────────────────────────────────────────────────────

    def _emit_cursor(self):
        c = self.textCursor()
        self.cursor_moved.emit(c.blockNumber() + 1, c.columnNumber() + 1)

    # ── Clavier ───────────────────────────────────────────────────────────

    def keyPressEvent(self, event):
        # Ctrl+S → sauvegarder
        if (event.key() == Qt.Key.Key_S and
                event.modifiers() == Qt.KeyboardModifier.ControlModifier):
            return

        # Popup complétion active
        if self._completer.popup().isVisible():
            if event.key() in (
                Qt.Key.Key_Enter, Qt.Key.Key_Return,
                Qt.Key.Key_Tab,   Qt.Key.Key_Backtab,
            ):
                event.ignore()
                return
            if event.key() == Qt.Key.Key_Escape:
                self._completer.popup().hide()
                event.accept()
                return

        # Go-to-definition F12
        if event.key() == Qt.Key.Key_F12:
            self._request_definition()
            return

        # Ctrl+/- : Commenter / décommenter
        if (event.key() == Qt.Key.Key_Slash and
                event.modifiers() == Qt.KeyboardModifier.ControlModifier):
            self._toggle_comment()
            return

        # Tab / Shift-Tab → indentation
        if event.key() == Qt.Key.Key_Tab:
            c = self.textCursor()
            if c.hasSelection():
                self._indent_lines(c, True)
            else:
                c.insertText(self.indent_unit)
            return
        if event.key() == Qt.Key.Key_Backtab:
            self._indent_lines(self.textCursor(), False)
            return

        # Ajouter les paires
        # ── 5. AUTO-CLOSING ───────────────────────────────────────────────
        typed  = event.text()
        cursor = self.textCursor()
        doc    = self.document()
 
        # ── 5a. Backspace : supprimer la paire si le curseur est entre eux ─
        if event.key() == Qt.Key.Key_Backspace and not cursor.hasSelection():
            pos = cursor.position()
            if pos > 0:
                prev_ch = doc.characterAt(pos - 1)
                next_ch = doc.characterAt(pos)
                if self._OPEN_PAIRS.get(prev_ch) == next_ch:
                    # Effacer les deux caractères en un seul geste
                    cursor.beginEditBlock()
                    cursor.deletePreviousChar()
                    cursor.deleteChar()
                    cursor.endEditBlock()
                    return
 
        # ── 5b. Frappe d'un caractère fermant : glisser sans dupliquer ────
        if (typed in self._CLOSE_CHARS
                and not cursor.hasSelection()
                and typed not in self._QUOTE_CHARS):
            next_ch = doc.characterAt(cursor.position())
            if next_ch == typed:
                cursor.movePosition(QTextCursor.MoveOperation.Right)
                self.setTextCursor(cursor)
                return
 
        # ── 5c. Frappe d'un caractère ouvrant : insérer + fermeture ───────
        if typed in self._OPEN_PAIRS and not cursor.hasSelection():
            closing = self._OPEN_PAIRS[typed]
 
            if typed in self._QUOTE_CHARS:
                # Logique guillemets :
                #   • si le caractère suivant EST déjà ce guillemet → glisser
                #   • si on est à l'intérieur d'un mot (ex. "it's") → pas de closing
                #   • sinon → insérer la paire
                next_ch = doc.characterAt(cursor.position())
                prev_ch = doc.characterAt(cursor.position() - 1) if cursor.position() > 0 else ""
 
                if next_ch == typed:
                    # Le curseur est déjà entre deux guillemets identiques → glisser
                    cursor.movePosition(QTextCursor.MoveOperation.Right)
                    self.setTextCursor(cursor)
                    return
 
                # Ne pas auto-closer si le caractère précédent est alphanumérique
                # (apostrophe dans un mot, etc.)
                if prev_ch.isalnum() or prev_ch == "_":
                    pass   # laisser Qt gérer normalement
                else:
                    cursor.insertText(typed + closing)
                    cursor.movePosition(QTextCursor.MoveOperation.Left)
                    self.setTextCursor(cursor)
                    return
            else:
                # Parenthèses / crochets / accolades : toujours auto-closer
                cursor.insertText(typed + closing)
                cursor.movePosition(QTextCursor.MoveOperation.Left)
                self.setTextCursor(cursor)
                return
 
        # ── 5d. Sélection + frappe d'un ouvrant → entourer la sélection ──
        if typed in self._OPEN_PAIRS and cursor.hasSelection():
            closing = self._OPEN_PAIRS[typed]
            selected = cursor.selectedText()
            cursor.beginEditBlock()
            cursor.removeSelectedText()
            cursor.insertText(typed + selected + closing)
            cursor.endEditBlock()
            # Replacer la sélection sur le texte interne (sans les délimiteurs)
            end_pos   = cursor.position()
            start_pos = end_pos - len(selected) - 1
            cursor.setPosition(start_pos)
            cursor.setPosition(end_pos - 1, QTextCursor.MoveMode.KeepAnchor)
            self.setTextCursor(cursor)
            return


        # Comportement par défaut
        super().keyPressEvent(event)

        text = event.text()
        if text.isalnum() or text in ("_", "."):
            self._show_completion()
        else:
            self._completer.popup().hide()

    def _indent_lines(self, cursor: QTextCursor, indent: bool):
        s = cursor.selectionStart()
        e = cursor.selectionEnd()
        cursor.setPosition(s)
        cursor.movePosition(QTextCursor.MoveOperation.StartOfBlock)
        cursor.beginEditBlock()
        while cursor.position() <= e:
            if indent:
                cursor.insertText(self.indent_unit)
                e += self._tab_size
            else:
                line   = cursor.block().text()
                spaces = min(self._tab_size, len(line) - len(line.lstrip(" ")))
                for _ in range(spaces):
                    cursor.deleteChar()
                e -= spaces
            if not cursor.movePosition(QTextCursor.MoveOperation.NextBlock):
                break
        cursor.endEditBlock()

    # ── Highlighting ──────────────────────────────────────────────────────

    def enable_python_highlight(self):
        """Le fichier est du Python : coloré si le réglage « coloration » est actif."""
        self._wants_python = True
        self._apply_highlight()

    def disable_highlight(self):
        self._wants_python = False
        self._apply_highlight()

    def _apply_highlight(self) -> None:
        active = self._wants_python and self._syntax_enabled
        if active and self._highlighter is None:
            self._highlighter = PythonHighlighter(self.document(), self.app)
        elif not active and self._highlighter is not None:
            self._highlighter.setDocument(None)
            self._highlighter = None

    # ── Autocomplétion LSP ────────────────────────────────────────────────

    def _insert_completion(self, completion: str):
        cursor = self.textCursor()
        cursor.select(QTextCursor.SelectionType.WordUnderCursor)
        cursor.removeSelectedText()
        cursor.insertText(completion)
        self.setTextCursor(cursor)

    def _show_completion(self):
        """Demande la complétion au serveur LSP."""
        if not (self._lsp_client and self._lsp_path and self._lsp_client.is_ready):
            self._completer.popup().hide()
            return
        cursor = self.textCursor()
        if self._pending_completion_id is not None:
            self._lsp_client.cancel_request(
                self._pending_completion_id
            )
        req_id = self._lsp_client.request_completion(
            self._lsp_path,
            cursor.blockNumber(),
            cursor.columnNumber(),
        )
        self._pending_completion_id = req_id

    def show_completion_result(self, items: list) -> None:
        """Appelé par CodeEditorTab quand la réponse LSP arrive."""
        # Dédupliquer en préservant l'ordre, trier par sortText si disponible
        seen  : set[str] = set()
        names : list[str] = []
        for item in items:
            label = item.get("label", "").strip()
            if label and label not in seen:
                seen.add(label)
                names.append(label)

        if not names:
            self._completer.popup().hide()
            return

        self._completion_model.setStringList(names)
        rect  = self.cursorRect()
        popup = self._completer.popup()
        rect.setWidth(
            popup.sizeHintForColumn(0)
            + popup.verticalScrollBar().sizeHint().width()
        )
        self._completer.complete(rect)

    # ── Comment LSP ──────────────────────────────────────────────────────
    def _toggle_comment(self) -> None:
        """
        Commente ou décommente les lignes sélectionnées (ou la ligne courante).

        Règle :
          - Si TOUTES les lignes non-vides commencent déjà par '#', on décommente.
          - Sinon on commente.

        Le préfixe ajouté est '# ' (hash + espace) ;
        la suppression retire '# ' ou '#' (sans espace) selon ce qui est présent.
        """
        cursor = self.textCursor()

        # Étendre la sélection aux lignes complètes
        sel_start = cursor.selectionStart()
        sel_end   = cursor.selectionEnd()

        cursor.setPosition(sel_start)
        cursor.movePosition(QTextCursor.MoveOperation.StartOfBlock)
        block_start = cursor.position()

        cursor.setPosition(sel_end)
        # Si la sélection se termine exactement au début d'une ligne
        # (l'utilisateur a sélectionné jusqu'au saut de ligne mais pas la ligne
        # suivante), on recule d'un bloc pour ne pas commenter une ligne vide.
        if cursor.atBlockStart() and sel_end > sel_start:
            cursor.movePosition(QTextCursor.MoveOperation.PreviousBlock)
        cursor.movePosition(QTextCursor.MoveOperation.EndOfBlock)
        block_end = cursor.position()

        # Collecter toutes les lignes concernées
        cursor.setPosition(block_start)
        lines: list[str] = []
        while cursor.position() <= block_end:
            lines.append(cursor.block().text())
            if not cursor.movePosition(QTextCursor.MoveOperation.NextBlock):
                break

        # Décider : décommenter si toutes les lignes non-vides sont commentées
        all_commented = all(
            l.lstrip().startswith("#")
            for l in lines
            if l.strip()
        )

        # Calculer l'indentation minimale des lignes non-vides
        # → on insère '#' au même niveau d'indentation, pas en colonne 0
        min_indent = min(
            (len(l) - len(l.lstrip()) for l in lines if l.strip()),
            default=0,
        )

        # Appliquer les modifications dans un seul bloc d'édition
        cursor.setPosition(block_start)
        cursor.beginEditBlock()

        for line in lines:
            cursor.movePosition(QTextCursor.MoveOperation.StartOfBlock)

            if all_commented:
                # ── Décommenter ──────────────────────────────────────────
                stripped = line.lstrip()
                if stripped.startswith("# "):
                    # Trouver la position du '#' dans la ligne
                    idx = len(line) - len(stripped)
                    cursor.movePosition(
                        QTextCursor.MoveOperation.Right,
                        QTextCursor.MoveMode.MoveAnchor, idx,
                    )
                    cursor.deleteChar()   # '#'
                    cursor.deleteChar()   # ' '
                elif stripped.startswith("#"):
                    idx = len(line) - len(stripped)
                    cursor.movePosition(
                        QTextCursor.MoveOperation.Right,
                        QTextCursor.MoveMode.MoveAnchor, idx,
                    )
                    cursor.deleteChar()   # '#' seul
            else:
                # ── Commenter ────────────────────────────────────────────
                if line.strip():   # ignorer les lignes vides
                    cursor.movePosition(
                        QTextCursor.MoveOperation.Right,
                        QTextCursor.MoveMode.MoveAnchor, min_indent,
                    )
                    cursor.insertText("# ")

            cursor.movePosition(QTextCursor.MoveOperation.NextBlock)

        cursor.endEditBlock()

# ══════════════════════════════════════════════════════════════════════════════
#  ONGLET ÉDITEUR
# ══════════════════════════════════════════════════════════════════════════════

class EditorTab:
    _LANG = {
        ".py": "Python",    ".js": "JavaScript", ".ts": "TypeScript",
        ".html": "HTML",    ".css": "CSS",        ".json": "JSON",
        ".md": "Markdown",  ".txt": "Text",       ".sh": "Shell",
        ".c": "C",          ".cpp": "C++",        ".h": "C/C++ Header",
        ".rs": "Rust",      ".go": "Go",          ".java": "Java",
        ".lua": "Lua",      ".xml": "XML",        ".yaml": "YAML",
        ".yml": "YAML",     ".toml": "TOML",      ".csv": "CSV",
    }

    def __init__(self, app, path: str, content: str):
        self.app = app
        self.path     : str  = path
        self.modified : bool = False
        self.encoding : str  = "UTF-8"

        self.editor = CodeEditor(self.app)
        self.editor._apply_stylesheet()
        self.editor.setPlainText(content)
        self.editor.document().setModified(False)

        ext = ("." + path.rsplit(".", 1)[-1].lower()) if "." in path else ""
        lang = self._LANG.get(ext, "Text")
        self.language: str = translate("CodEd", "Text") if lang == "Text" else lang
        if self.language == "Python":
            self.editor.enable_python_highlight()

    @property
    def title(self) -> str:
        return self.path.split("/")[-1] if self.path else translate("CodEd", "Untitled")


# ══════════════════════════════════════════════════════════════════════════════
#  DELEGATE ARBORESCENCE
# ══════════════════════════════════════════════════════════════════════════════

class OpenFilesDelegate(QStyledItemDelegate):
    """Ligne de l'explorateur : icône du type de fichier, fichiers ouverts
    en couleur d'accent et en gras."""

    def __init__(self, open_paths: set[str], model: QFileSystemModel, parent=None):
        super().__init__(parent)
        self._open_paths = open_paths
        self._model      = model
        self._load_colors()

    def _load_colors(self) -> None:
        t = ThemeManager.instance()
        self._BG_OPEN    = t.get_color("accent.soft")
        self._FG_OPEN    = t.get_color("accent")
        self._BG_HOVER   = t.get_color("surface.hover")
        self._FG         = t.get_color("text")
        self._BG_SELECT  = t.get_color("surface.selected")

    def apply_theme(self, theme_name: str | None = None) -> None:
        self._load_colors()

    def paint(self, painter: QPainter, option: QStyleOptionViewItem,
              index: QModelIndex):
        path    = self._model.filePath(index)
        is_open = path in self._open_paths
        is_selected = bool(option.state & QStyle.StateFlag.State_Selected)
        is_hover    = bool(option.state & QStyle.StateFlag.State_MouseOver)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = option.rect

        bg = (self._BG_SELECT if is_selected else self._BG_OPEN if is_open
              else self._BG_HOVER if is_hover else None)
        if bg is not None:
            painter.setPen(Qt.PenStyle.NoPen)          # fond seul, sans contour
            painter.setBrush(bg)
            painter.drawRoundedRect(rect.adjusted(2, 1, -2, -1), Metrics.RADIUS, Metrics.RADIUS)

        icon_rect = QRect(rect.left() + Spacing.XS, rect.top(), Metrics.ICON_SM, rect.height())
        is_dir = self._model.isDir(index)
        icon = ThemeManager.instance().get_icon(
            icon_name_for(Path(path), is_dir),
            "accent" if is_open else "text.secondary" if is_dir else "text")
        icon.paint(painter, icon_rect, Qt.AlignmentFlag.AlignCenter)

        text      = index.data(Qt.ItemDataRole.DisplayRole) or ""
        text_rect = rect.adjusted(icon_rect.width() + Spacing.SM + Spacing.XS, 0, -Spacing.XS, 0)
        painter.setPen(self._FG_OPEN if is_open else self._FG)
        f = painter.font()
        f.setBold(is_open)
        painter.setFont(f)
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter, text)
        painter.restore()

    def sizeHint(self, option: QStyleOptionViewItem,
                 index: QModelIndex) -> QSize:
        return QSize(super().sizeHint(option, index).width(), 24)


# ══════════════════════════════════════════════════════════════════════════════
#  BOUTON D'ONGLET
# ══════════════════════════════════════════════════════════════════════════════

class TabButton(QWidget):
    """Onglet de fichier : point « modifié », titre, bouton fermer."""

    clicked         = Signal()
    close_requested = Signal()

    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.setObjectName("tab_btn")
        self.setFixedHeight(34)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        lo = QHBoxLayout(self)
        lo.setContentsMargins(Spacing.MD, 0, Spacing.XS, 0)
        lo.setSpacing(Spacing.XS)

        self._dot = QLabel("●")
        self._dot.setObjectName("tab_dot")
        self._dot.setFixedWidth(12)
        self._dot.hide()

        self._label = QLabel(title)
        self._label.setObjectName("tab_label")
        self._label.setMinimumWidth(60)
        self._label.setMaximumWidth(180)

        self._close_btn = QToolButton()
        self._close_btn.setObjectName("tab_close")
        self._close_btn.setAutoRaise(True)
        self._close_btn.setFixedSize(18, 18)
        self._close_btn.setIconSize(QSize(10, 10))
        self._close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._close_btn.setToolTip(translate("CodEd", "Close tab") + "  Ctrl+W")
        self._close_btn.clicked.connect(self.close_requested.emit)

        lo.addWidget(self._dot)
        lo.addWidget(self._label)
        lo.addWidget(self._close_btn)

        self._is_active = False
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.apply_theme()

    def apply_theme(self, theme_name: str | None = None) -> None:
        t = ThemeManager.instance()
        self._close_btn.setIcon(t.get_icon("nav.close", "text.dim"))
        self.setStyleSheet(f"""
            QWidget#tab_btn {{
                background: {t.get_css("surface")};
                border-top: 2px solid transparent;
                border-right: {Metrics.BORDER}px solid {t.get_css("border")};
            }}
            QWidget#tab_btn:hover {{ background: {t.get_css("surface.hover")}; }}
            QWidget#tab_btn[active="true"] {{
                background: {t.get_css("window.bg")};
                border-top: 2px solid {t.get_css("accent")};
            }}
            QLabel {{ background: transparent; }}
            QLabel#tab_dot {{ color: {t.get_css("text.modified")}; font-size: 10px; }}
            QLabel#tab_label {{ color: {t.get_css("text.secondary")}; }}
            QWidget#tab_btn[active="true"] QLabel#tab_label {{ color: {t.get_css("text")}; font-weight: 600; }}
            QToolButton#tab_close {{ border: none; border-radius: 3px; }}
            QToolButton#tab_close:hover {{ background: {t.get_css("surface.selected")}; }}
        """)

    def set_title(self, t: str):
        self._label.setText(t)
        w = self._label.fontMetrics().horizontalAdvance(t) + 60
        self.setFixedWidth(max(100, min(w, 240)))

    def set_modified(self, v: bool):
        self._dot.setVisible(v)

    def set_active(self, v: bool):
        self._is_active = v
        self.setProperty("active", "true" if v else "false")
        for w in (self, self._label):
            w.style().unpolish(w)
            w.style().polish(w)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.MiddleButton:   # clic molette : fermer
            self.close_requested.emit()
            return
        self.clicked.emit()
        super().mousePressEvent(e)


# ══════════════════════════════════════════════════════════════════════════════
#  BARRE D'ONGLETS SCROLLABLE
# ══════════════════════════════════════════════════════════════════════════════

class TabBar(QScrollArea):
    tab_selected = Signal(int)
    tab_closed   = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("code_tab_bar")
        self.setFixedHeight(36)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setWidgetResizable(True)
        self.setFrameShape(self.Shape.NoFrame)
        self._container = QWidget()
        self._container.setObjectName("code_tab_bar_strip")
        self._lo = QHBoxLayout(self._container)
        self._lo.setContentsMargins(0, 0, 0, 0)
        self._lo.setSpacing(0)
        self._lo.addStretch()
        self.setWidget(self._container)
        self._btns: list[TabButton] = []
        self.apply_theme()

    def apply_theme(self, theme_name: str | None = None) -> None:
        t = ThemeManager.instance()
        self.setStyleSheet(f"""
            QScrollArea#code_tab_bar {{
                background: {t.get_css("surface")};
                border-bottom: {Metrics.BORDER}px solid {t.get_css("border")};
            }}
            QWidget#code_tab_bar_strip {{ background: {t.get_css("surface")}; }}
        """)
        for btn in self._btns:
            btn.apply_theme()

    def add_tab(self, title: str) -> int:
        btn = TabButton(title)
        btn.set_title(title)
        idx = len(self._btns)
        btn.clicked.connect(lambda b=btn: self._click(self._btns.index(b)))
        btn.close_requested.connect(lambda b=btn: self.tab_closed.emit(self._btns.index(b)))
        self._btns.append(btn)
        self._lo.insertWidget(self._lo.count() - 1, btn)
        return idx

    def remove_tab(self, idx: int):
        if 0 <= idx < len(self._btns):
            btn = self._btns.pop(idx)
            self._lo.removeWidget(btn)
            btn.hide()                       # sinon visible jusqu'à sa destruction différée
            btn.deleteLater()

    def set_active(self, idx: int):
        for i, b in enumerate(self._btns):
            b.set_active(i == idx)
        if 0 <= idx < len(self._btns):
            self.ensureWidgetVisible(self._btns[idx])

    def set_modified(self, idx: int, v: bool):
        if 0 <= idx < len(self._btns):
            self._btns[idx].set_modified(v)

    def update_title(self, idx: int, t: str):
        if 0 <= idx < len(self._btns):
            self._btns[idx].set_title(t)

    def count(self) -> int:
        return len(self._btns)

    def _click(self, idx: int):
        self.set_active(idx)
        self.tab_selected.emit(idx)

    def wheelEvent(self, e: QWheelEvent):
        self.horizontalScrollBar().setValue(
            self.horizontalScrollBar().value() - e.angleDelta().y() // 2)
        e.accept()


# ══════════════════════════════════════════════════════════════════════════════
#  BARRE DE STATUT
# ══════════════════════════════════════════════════════════════════════════════

class CodeStatusBar(OrvyxStatusBar):
    """Barre d'état commune, avec les champs de CodEd."""

    def __init__(self, parent=None):
        super().__init__("CodEd", parent)
        self.add_field("cursor", "", min_width=110,
                       tooltip=QT_TRANSLATE_NOOP("CodEd", "Cursor position"))
        self.add_field("language", "—", tooltip=QT_TRANSLATE_NOOP("CodEd", "Language"))
        self.add_field("lsp", "", tooltip=QT_TRANSLATE_NOOP(
            "CodEd", "Code analysis server (completion, errors, go to definition)"))
        self.add_field("encoding", "UTF-8", tooltip=QT_TRANSLATE_NOOP("CodEd", "Encoding"))
        self.add_field("tabs", "")
        self._cursor = (1, 1)
        self._tab_count = 0
        self._lsp: tuple[str, str] = ("off", "")
        self.update_cursor(1, 1)
        self.update_tab_count(0)
        self.set_lsp_state("off")

    def _apply_theme(self) -> None:
        super()._apply_theme()
        t = self.theme
        # État du serveur : couleur selon la propriété « state » du champ
        self.setStyleSheet(self.styleSheet() + f"""
            QStatusBar QLabel#field_lsp[state="ok"] {{ color: {t.get_css("success")}; }}
            QStatusBar QLabel#field_lsp[state="error"] {{ color: {t.get_css("danger")}; }}
        """)

    def _retranslate(self) -> None:
        super()._retranslate()
        if not getattr(self, "_fields", None) or "tabs" not in self._fields:
            return                                   # constructeur pas fini
        self.update_cursor(*self._cursor)
        self.update_tab_count(self._tab_count)
        self.set_lsp_state(*self._lsp)

    def update_cursor(self, line: int, col: int):
        self._cursor = (line, col)
        self.set_field("cursor", translate("CodEd", "Ln {line}, Col {col}").format(line=line, col=col))

    def update_language(self, lang: str):
        self.set_field("language", lang)

    def update_encoding(self, enc: str):
        self.set_field("encoding", enc)

    def update_tab_count(self, n: int):
        self._tab_count = n
        text = (translate("CodEd", "{n} tab") if n <= 1 else translate("CodEd", "{n} tabs"))
        self.set_field("tabs", text.format(n=n))

    def set_lsp_state(self, state: str, detail: str = "") -> None:
        """``state`` : ``off`` (pas de dossier), ``starting``, ``ok`` ou ``error``."""
        self._lsp = (state, detail)
        text = {
            "off":      translate("CodEd", "LSP: no folder"),
            "starting": translate("CodEd", "LSP: starting…"),
            "ok":       translate("CodEd", "LSP ✓ pyright"),
            "error":    translate("CodEd", "LSP ✗ {detail}").format(detail=detail),
        }[state]
        label = self.field("lsp")
        label.setText(text)
        label.setProperty("state", state)
        label.style().unpolish(label)
        label.style().polish(label)


# ══════════════════════════════════════════════════════════════════════════════
#  WIDGET PRINCIPAL
# ══════════════════════════════════════════════════════════════════════════════

class ExplorerPanel(OrvyxDockWidget):
    """Panneau Explorateur : arborescence du dossier de travail (le projet).

    Sans dossier : un message et un bouton « Ouvrir un dossier ».
    """

    def __init__(self, parent=None):
        self._content: QWidget | None = None
        super().__init__("code.explorer", QT_TRANSLATE_NOOP("CodEd", "Explorer"), parent,
                         tr_context="CodEd", floatable=True, movable=True)
        self.tree = QTreeView()
        self.tree.setMouseTracking(True)
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(16)
        self.tree.setAnimated(True)
        self.tree.setExpandsOnDoubleClick(False)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)

        self.empty = QWidget()
        el = QVBoxLayout(self.empty)
        el.setContentsMargins(Spacing.LG, Spacing.LG, Spacing.LG, Spacing.LG)
        el.addStretch()
        self.empty_label = QLabel()
        self.empty_label.setObjectName("code_explorer_hint")
        self.empty_label.setWordWrap(True)
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.open_button = QPushButton()
        self.open_button.setObjectName("code_explorer_open")
        el.addWidget(self.empty_label)
        el.addWidget(self.open_button, 0, Qt.AlignmentFlag.AlignCenter)
        el.addStretch()

        self.stack = QStackedWidget()
        self.stack.addWidget(self.empty)
        self.stack.addWidget(self.tree)
        self._content = QWidget()
        self._content.setObjectName("code_explorer_content")
        lay = QVBoxLayout(self._content)
        lay.setContentsMargins(0, Spacing.XS, 0, 0)
        lay.addWidget(self.stack)
        self.setWidget(self._content)
        self._retranslate()
        self._apply_theme()

    def show_tree(self, visible: bool) -> None:
        self.stack.setCurrentWidget(self.tree if visible else self.empty)

    def _apply_theme(self) -> None:
        super()._apply_theme()
        if self._content is None:               # appelé par le constructeur parent
            return
        t = self.theme
        self._content.setStyleSheet(f"""
            QWidget#code_explorer_content, QStackedWidget > QWidget {{ background: {t.get_css("window.bg")}; }}
            QTreeView {{ background: {t.get_css("window.bg")}; color: {t.get_css("text")};
                         border: none; outline: none; }}
            QTreeView::branch {{ background: {t.get_css("window.bg")}; }}
            QLabel#code_explorer_hint {{ color: {t.get_css("text.dim")}; }}
            QPushButton#code_explorer_open {{
                background: {t.get_css("surface")}; color: {t.get_css("text")};
                border: {Metrics.BORDER}px solid {t.get_css("border")};
                border-radius: {Metrics.RADIUS}px; padding: {Spacing.XS}px {Spacing.MD}px;
            }}
            QPushButton#code_explorer_open:hover {{ background: {t.get_css("surface.hover")}; }}
        """)
        self.open_button.setIcon(t.get_icon("file.open"))
        self.tree.viewport().update()

    def _retranslate(self) -> None:
        super()._retranslate()
        if self._content is not None:
            self.empty_label.setText(translate("CodEd", "No project or folder open."))
            self.open_button.setText(translate("CodEd", "Open folder…"))


class CodeEditorTab(BaseEditorTab):
    session_key = "coded"

    def __init__(self, app):
        super().__init__(app)
        lo = QVBoxLayout(self)
        lo.setContentsMargins(0, 0, 0, 0)
        lo.setSpacing(0)

        # État interne
        self._tabs         : list[EditorTab]       = []
        self._path_to_tab  : dict[str, EditorTab]  = {}
        self._open_paths   : set[str]              = set()

        # Dossier de travail : celui du projet ouvert, ou un dossier choisi
        # (« Ouvrir un dossier »). Sans dossier : explorateur vide, pas de LSP.
        self.project_root: str | None = None
        self._root_source: str | None = None       # "project" | "folder" | None

        # ── LSP ───────────────────────────────────────────────────────
        self._lsp       : LspClient | None = None
        self._lsp_ready : bool             = False

        # Debounce textChanged → did_change
        self._lsp_change_timer = QTimer(self)
        self._lsp_change_timer.setSingleShot(True)
        self._lsp_change_timer.setInterval(300)
        self._lsp_change_timer.timeout.connect(self._do_lsp_change)
        self._lsp_pending_change: tuple[str, "CodeEditor"] | None = None

        # ── Menus + fenêtre interne (barre d'outils, panneaux, barre d'état) ─
        self.menu_bar = QMenuBar()
        self.menu_bar.setNativeMenuBar(False)
        lo.addWidget(self.menu_bar)

        self._window = QMainWindow()
        self._window.setWindowFlags(Qt.WindowType.Widget)
        self._window.setDockOptions(QMainWindow.DockOption.AnimatedDocks |
                                    QMainWindow.DockOption.AllowTabbedDocks)
        lo.addWidget(self._window, 1)

        self._toolbar = self._build_toolbar()
        self._window.addToolBar(Qt.ToolBarArea.TopToolBarArea, self._toolbar)

        # ── Explorateur ───────────────────────────────────────────────
        self._explorer = ExplorerPanel(self._window)
        self._explorer.setMinimumWidth(160)
        self.tree = self._explorer.tree
        self._explorer.open_button.clicked.connect(self._on_open_folder)

        self.fs_model = QFileSystemModel(self)
        self.fs_model.setReadOnly(False)           # renommer / déplacer depuis le menu
        self.tree.setModel(self.fs_model)
        for col in range(1, 4):
            self.tree.hideColumn(col)
        self.fs_model.sort(0)

        self._delegate = OpenFilesDelegate(self._open_paths, self.fs_model, self.tree)
        self.tree.setItemDelegate(self._delegate)
        self.tree.clicked.connect(self._on_tree_clicked)
        self.tree.customContextMenuRequested.connect(self._on_tree_context_menu)
        self._window.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self._explorer)

        # ── Structure du fichier ──────────────────────────────────────
        self.outline = OutlinePanel(app, self._window)
        self.outline.setMinimumWidth(140)
        self.outline.line_selected.connect(self._go_to_line)
        self._window.splitDockWidget(self._explorer, self.outline, Qt.Orientation.Horizontal)
        self._window.resizeDocks([self._explorer, self.outline], [240, 200], Qt.Orientation.Horizontal)
        self.outline.visibilityChanged.connect(
            lambda _v: self._toolbar.action("view.outline").setChecked(not self.outline.isHidden()))

        self._outline_timer = QTimer(self)
        self._outline_timer.setSingleShot(True)
        self._outline_timer.timeout.connect(self._update_outline_delayed)
        self._pending_editor = None

        # ── Zone centrale : onglets, recherche, éditeurs ──────────────
        right = QWidget()
        rlo   = QVBoxLayout(right)
        rlo.setContentsMargins(0, 0, 0, 0)
        rlo.setSpacing(0)

        self.tab_bar = TabBar()
        self.tab_bar.tab_selected.connect(self._on_tab_selected)
        self.tab_bar.tab_closed.connect(self._on_tab_closed)

        self.stack = QStackedWidget()
        self._find_bar = FindReplaceBar()
        self._find_bar.hide()
        self._find_bar.closed.connect(lambda: self._current_editor() and
                                      self._current_editor().setFocus())

        rlo.addWidget(self.tab_bar)
        rlo.addWidget(self._find_bar)
        rlo.addWidget(self.stack)
        self._window.setCentralWidget(right)

        self.status_bar = CodeStatusBar()
        self._window.setStatusBar(self.status_bar)

        # Message tant qu'aucun fichier n'est ouvert
        self._placeholder = QLabel(translate("CodEd", "Click on a file in the explorer to open it."))
        self._placeholder.setObjectName("code_placeholder")
        self._placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.stack.addWidget(self._placeholder)

        self._wired_editor: CodeEditor | None = None
        self._build_menu()

        # ── Projet : l'explorateur et le LSP suivent le projet ouvert ──
        pm = app.project_manager
        pm.project_opened.connect(self._on_project_opened)
        pm.project_closed.connect(self._on_project_closed)
        if pm.is_open:
            self._on_project_opened(str(pm.root))
        else:
            self._show_root(None)
        self._refresh_actions()
        self.apply_theme()

    # ── Construction ──────────────────────────────────────────────────────

    def _build_toolbar(self) -> OrvyxToolBar:
        """Barre d'outils commune ; ses actions servent aussi aux menus."""
        tb = OrvyxToolBar("CodEd", self._window)
        tb.setObjectName("code.toolbar")
        tb.add_action("file.new", QT_TRANSLATE_NOOP("CodEd", "New file"), "file.new",
                      self._on_new, shortcut="Ctrl+N")
        cmd = self.app.commands                  # ouvrir, enregistrer, annuler : commandes
        tb.add_action("file.open", QT_TRANSLATE_NOOP("CodEd", "Open file…"), "file.open",
                      cmd.slot("file.open", self), shortcut="Ctrl+O")
        tb.add_action("file.save", QT_TRANSLATE_NOOP("CodEd", "Save"), "file.save",
                      cmd.slot("file.save", self), shortcut="Ctrl+S")
        tb.add_separator()
        tb.add_action("edit.undo", QT_TRANSLATE_NOOP("CodEd", "Undo"), "edit.undo",
                      cmd.slot("edit.undo", self), shortcut="Ctrl+Z")
        tb.add_action("edit.redo", QT_TRANSLATE_NOOP("CodEd", "Redo"), "edit.redo",
                      cmd.slot("edit.redo", self), shortcut="Ctrl+Y")
        tb.add_separator()
        tb.add_action("edit.find", QT_TRANSLATE_NOOP("CodEd", "Find / Replace"), "edit.find",
                      self._on_find, shortcut="Ctrl+F")
        tb.add_action("edit.format", QT_TRANSLATE_NOOP("CodEd", "Format file"), "edit.format",
                      self.format_file_with_ruff, shortcut="Ctrl+Shift+F")
        tb.add_stretch()
        tb.add_action("view.outline", QT_TRANSLATE_NOOP("CodEd", "File structure"), "view.outline",
                      self._toggle_outline, shortcut="Ctrl+Shift+O", checkable=True, checked=True)
        # Raccourcis valables dans tout l'onglet, pas seulement dans la barre
        for action_id in tb.action_ids():
            self.addAction(tb.action(action_id))
        return tb

    def _menu_action(self, text: str, slot, shortcut: str | None = None) -> QAction:
        """Action de menu seule (absente de la barre d'outils)."""
        a = QAction(translate("CodEd", text), self)
        if shortcut:
            a.setShortcut(QKeySequence(shortcut))
            a.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        a.triggered.connect(slot)
        self.addAction(a)
        self._menu_actions.append(a)
        return a

    def _build_menu(self) -> None:
        # Actions propres aux menus : recréées à chaque traduction
        for a in getattr(self, "_menu_actions", []):
            self.removeAction(a)
            a.deleteLater()
        self._menu_actions: list[QAction] = []
        tb, mb = self._toolbar, self.menu_bar

        fm = mb.addMenu(translate("CodEd", "File"))
        for action_id in ("file.new", "file.open", "file.save"):
            fm.addAction(tb.action(action_id))
        fm.addSeparator()
        fm.addAction(self._menu_action(QT_TRANSLATE_NOOP("CodEd", "Open folder…"),
                                       self._on_open_folder, "Ctrl+K, Ctrl+O"))
        self._act_close_folder = self._menu_action(QT_TRANSLATE_NOOP("CodEd", "Close folder"),
                                                   self._on_close_folder)
        fm.addAction(self._act_close_folder)
        fm.addSeparator()
        fm.addAction(self._menu_action(QT_TRANSLATE_NOOP("CodEd", "Close tab"),
                                       self._on_close_current, "Ctrl+W"))

        em = mb.addMenu(translate("CodEd", "Edit"))
        em.addAction(tb.action("edit.undo"))
        em.addAction(tb.action("edit.redo"))
        em.addSeparator()
        em.addAction(tb.action("edit.find"))
        em.addAction(tb.action("edit.format"))

        vm = mb.addMenu(translate("CodEd", "View"))
        vm.addAction(self._explorer.toggleViewAction())
        vm.addAction(tb.action("view.outline"))
        self._refresh_actions()

    def _refresh_actions(self) -> None:
        """Actions disponibles selon l'état (fichier ouvert, dossier…)."""
        if not hasattr(self, "stack"):
            return
        has_file = self._current_index() >= 0
        tb = self._toolbar
        for action_id in ("file.save", "edit.find", "edit.format"):
            tb.action(action_id).setEnabled(has_file)
        if not has_file:
            tb.action("edit.undo").setEnabled(False)
            tb.action("edit.redo").setEnabled(False)
        if hasattr(self, "_act_close_folder"):
            self._act_close_folder.setEnabled(self._root_source == "folder")

    def __del__(self):
        try:
            if self._lsp:
                self._lsp.stop()
        except Exception:
            pass

    # ── Interface BaseEditorTab ───────────────────────────────────────────

    def apply_theme(self, theme_name: str | None = None) -> None:
        """Barre d'outils, barre d'état et panneaux suivent le ThemeManager
        d'eux-mêmes ; restent les éditeurs, les onglets, la recherche, les menus."""
        if not shiboken6.isValid(self):
            return
        t = self.app.theme
        self.menu_bar.setStyleSheet(f"""
            QMenuBar {{ background: {t.get_css("surface")}; color: {t.get_css("text")}; }}
            QMenuBar::item:selected {{ background: {t.get_css("surface.hover")}; }}
        """)
        self._window.setStyleSheet(f"""
            QMainWindow::separator {{ background: {t.get_css("border")}; width: 1px; height: 1px; }}
            QMainWindow::separator:hover {{ background: {t.get_css("accent")}; }}
            QLabel#code_placeholder {{ color: {t.get_css("text.dim")}; background: {t.get_css("window.bg")}; }}
            QStackedWidget {{ background: {t.get_css("window.bg")}; }}
        """)
        self._delegate.apply_theme()
        self.tree.viewport().update()
        self.tab_bar.apply_theme()
        self._find_bar.apply_theme()
        for tab in self._tabs:
            tab.editor.apply_theme()

    def retranslate(self, lang: str) -> None:
        # Barre d'outils, barre d'état et panneaux se retraduisent seuls
        self.menu_bar.clear()
        self._build_menu()
        self._placeholder.setText(translate("CodEd", "Click on a file in the explorer to open it."))
        self._find_bar.retranslate()

    def can_close(self) -> bool:
        """Propose d'enregistrer chaque fichier modifié. Les onglets restent
        ouverts, pour que la session les retrouve au prochain lancement."""
        for i in range(len(self._tabs)):
            if not self._confirm_unsaved(i):
                return False
        return True

    def shutdown(self):
        ruff = getattr(self, "_ruff_process", None)
        if ruff is not None and shiboken6.isValid(ruff) \
                and ruff.state() != QProcess.ProcessState.NotRunning:
            ruff.finished.disconnect()
            ruff.kill()
            ruff.waitForFinished(1000)
        if self._lsp:
            self._lsp.stop()
            self._lsp.deleteLater()
            self._lsp = None

    # ──────────────────────────────────────────────────────────────────
    #  LSP — gestion du serveur
    # ──────────────────────────────────────────────────────────────────

    def _start_lsp(self, root: str) -> None:
        """Démarre (ou redémarre) pyright-langserver sur root."""
        # Arrêt propre du client précédent
        if self._lsp:
            self._lsp.stop()
            try:
                self._lsp.initialized.disconnect()
                self._lsp.diagnostics_ready.disconnect()
                self._lsp.completion_ready.disconnect()
                self._lsp.hover_ready.disconnect()
                self._lsp.definition_ready.disconnect()
                self._lsp.server_error.disconnect()
            except (RuntimeError, TypeError):
                pass
             
            self._lsp.deleteLater()
            self._lsp = None
            self._lsp_ready = False

        client = LspClient(root, parent=self)
        client.initialized.connect(self._on_lsp_initialized)
        client.diagnostics_ready.connect(self._on_lsp_diagnostics)
        client.completion_ready.connect(self._on_lsp_completion)
        client.hover_ready.connect(self._on_lsp_hover)
        client.definition_ready.connect(self._on_lsp_definition)
        client.server_error.connect(lambda msg: self.status_bar.set_lsp_state("error", msg))

        self._lsp = client
        self.status_bar.set_lsp_state("starting")
        client.start()                       # échec : signalé par server_error

    def _on_lsp_initialized(self) -> None:
        self._lsp_ready = True
        self.status_bar.set_lsp_state("ok")
        # Notifier tous les fichiers .py déjà ouverts
        for tab in self._tabs:
            if tab.path.endswith(".py") and not tab.path.startswith("__new__"):
                self._lsp.did_open(tab.path, tab.editor.toPlainText())
                tab.editor.set_lsp(self._lsp, tab.path)

    def _on_lsp_diagnostics(self, uri: str, diags: list) -> None:
        path = LspClient.uri_to_path(uri)
        tab  = self._path_to_tab.get(path)
        if tab:
            tab.editor.apply_diagnostics(diags)

    def _on_lsp_completion(self, req_id: int, items: list) -> None:
        for tab in self._tabs:
            if tab.editor._pending_completion_id == req_id:
                tab.editor.show_completion_result(items)
                break

    def _on_lsp_hover(self, req_id: int, result) -> None:
        for tab in self._tabs:
            if tab.editor._pending_hover_id == req_id:
                text = ""
                if isinstance(result, dict):
                    contents = result.get("contents", "")
                    if isinstance(contents, str):
                        text = contents
                    elif isinstance(contents, dict):
                        text = contents.get("value", "")
                    elif isinstance(contents, list):
                        parts = []
                        for c in contents:
                            parts.append(c.get("value", "") if isinstance(c, dict) else str(c))
                        text = "\n".join(parts)
                tab.editor.show_hover_result(text)
                break

    def _on_lsp_definition(self, req_id: int, locs: list) -> None:
        requesting_editor: CodeEditor | None = None
        for tab in self._tabs:
            if tab.editor._pending_definition_id == req_id:
                requesting_editor = tab.editor
                break
        if not locs:
            return
        loc  = locs[0]
        uri  = loc.get("uri", "")
        path = LspClient.uri_to_path(uri)
        line = loc.get("range", {}).get("start", {}).get("line", 0)
        col  = loc.get("range", {}).get("start", {}).get("character", 0)

        if Path(path).is_file():
            self._open_file(path)
            idx = self._current_index()
            if idx >= 0:
                editor = self._tabs[idx].editor
                block  = editor.document().findBlockByNumber(line)
                if block.isValid():
                    cursor = editor.textCursor()
                    cursor.setPosition(block.position())
                    cursor.movePosition(
                        QTextCursor.MoveOperation.Right,
                        QTextCursor.MoveMode.MoveAnchor, col
                    )
                    editor.setTextCursor(cursor)
                    editor.centerCursor()
                    editor.setFocus()

    # ── Debounce did_change ────────────────────────────────────────────────

    def _schedule_lsp_change(self, path: str, editor: "CodeEditor") -> None:
        if path.startswith("__new__") or not path.endswith(".py"):
            return
        self._lsp_pending_change = (path, editor)
        self._lsp_change_timer.start()

    def _do_lsp_change(self) -> None:
        if self._lsp_pending_change and self._lsp and self._lsp_ready:
            path, editor = self._lsp_pending_change
            self._lsp.did_change(path, editor.toPlainText())

    # ──────────────────────────────────────────────────────────────────
    #  Ruff
    # ──────────────────────────────────────────────────────────────────

    def format_file_with_ruff(self):
        if hasattr(self, "_ruff_process") and \
                self._ruff_process.state() != QProcess.ProcessState.NotRunning:
            return
        idx = self._current_index()
        if idx < 0:
            return
        tab = self._tabs[idx]
        if not tab.path or tab.path.startswith("__new__"):
            return
        self._ruff_process = QProcess(self)
        self._ruff_process.finished.connect(
            lambda *_: self._on_ruff_finished(tab)
        )
        # Via l'interpréteur courant, pour ne pas dépendre du PATH
        self._ruff_process.start(sys.executable, ["-m", "ruff", "format", tab.path])

    def _on_ruff_finished(self, tab):
        # Onglet (ou CodEd) fermé pendant le formatage : plus rien à recharger
        if not (shiboken6.isValid(self) and shiboken6.isValid(self._ruff_process)
                and shiboken6.isValid(tab.editor)):
            return
        if self._ruff_process.exitStatus() != QProcess.ExitStatus.NormalExit:
            return
        if self._ruff_process.exitCode() != 0:
            err = bytes(self._ruff_process.readAllStandardError()).decode()
            log.warning("ruff format a échoué (%s) : %s", tab.path, err)
            return
        try:
            with open(tab.path, "r", encoding="utf-8") as f:
                content = f.read()
            cursor_pos = tab.editor.textCursor().position()
            tab.editor.blockSignals(True)
            tab.editor.setPlainText(content)
            tab.editor.blockSignals(False)
            cursor = tab.editor.textCursor()
            cursor.setPosition(min(cursor_pos, len(content)))
            tab.editor.setTextCursor(cursor)
            tab.editor.document().setModified(False)
        except Exception as e:
            log.warning("Fichier formaté illisible (%s) : %s", tab.path, e)

    # ──────────────────────────────────────────────────────────────────
    #  Gestion recherche / remplace
    # ──────────────────────────────────────────────────────────────────

    def _on_find(self) -> None:
        """Ctrl+F : afficher/masquer la barre de recherche."""
        visible = self._find_bar.isVisible()
        self._find_bar.setVisible(not visible)
        if not visible:
            # Pré-remplir avec le mot sous le curseur si rien n'est tapé
            editor = self._current_editor()
            if editor:
                self._find_bar.set_editor(editor)
                sel = editor.textCursor().selectedText().strip()
                if sel:
                    self._find_bar._search.setText(sel)
            self._find_bar.focus_search()
        else:
            # Fermeture via Ctrl+F : nettoyer les highlights
            self._find_bar._close()
 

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
                content = translate("CodEd", "Cannot open the file:\n{error}").format(error=ex)
                encoding = "—"
        except Exception as ex:
            content = translate("CodEd", "Cannot open the file:\n{error}").format(error=ex)
            encoding = "—"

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
        tab.editor.textChanged.connect(
            lambda p=path, e=tab.editor: self._schedule_lsp_change(p, e)
        )
        tab.editor.project_root = self.project_root

        # Attacher LSP si prêt et fichier Python
        if self._lsp and self._lsp_ready and path.endswith(".py"):
            self._lsp.did_open(path, content)
            tab.editor.set_lsp(self._lsp, path)

        self.stack.addWidget(tab.editor)
        self._tabs.append(tab)
        self._path_to_tab[path] = tab
        self._open_paths.add(path)

        self.tab_bar.add_tab(tab.title)
        self._activate_tab(len(self._tabs) - 1)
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
        self._find_bar.set_editor(tab.editor)
        self._refresh_actions()

    def _close_tab(self, idx: int):
        if not (0 <= idx < len(self._tabs)):
            return
        if not self._confirm_unsaved(idx):
            return
        self._close_tab_now(idx)

    def _confirm_unsaved(self, idx: int) -> bool:
        """Si l'onglet ``idx`` est modifié, propose Enregistrer / Ignorer / Annuler.
        Renvoie ``False`` si l'utilisateur annule (ou si l'enregistrement échoue)."""
        tab = self._tabs[idx]
        if tab.editor.document().isModified():
            name = tab.title
            msg  = QMessageBox(self)
            msg.setWindowTitle(translate("CodEd", "Unsaved modifications"))
            msg.setText(translate("CodEd", "« {name} » content unsaved modifications.").format(name=name))
            msg.setIcon(QMessageBox.Icon.Warning)
            save_btn    = msg.addButton(translate("CodEd", "Save"),
                                        QMessageBox.ButtonRole.AcceptRole)
            msg.addButton(translate("CodEd", "Discard"),
                          QMessageBox.ButtonRole.DestructiveRole)
            cancel_btn  = msg.addButton(translate("CodEd", "Cancel"),
                                        QMessageBox.ButtonRole.RejectRole)
            msg.setDefaultButton(save_btn)
            msg.exec()
            clicked = msg.clickedButton()
            if clicked is cancel_btn:
                return False
            if clicked is save_btn:
                self._activate_tab(idx)
                self._on_save()
                return not self._tabs[idx].editor.document().isModified()
        return True

    def _close_tab_now(self, idx: int) -> None:
        tab = self._tabs[idx]
        if self._lsp and not tab.path.startswith("__new__") and tab.path.endswith(".py"):
            self._lsp.did_close(tab.path)
        tab.editor.detach_lsp()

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
            self.stack.setCurrentWidget(self._placeholder)
            self.status_bar.update_cursor(1, 1)
            self.status_bar.update_language("—")
            self._pending_editor = None
            self.outline.clear_outline()
            self._refresh_actions()
        self._sync()

    # ── Structure du fichier ──────────────────────────────────────────────

    def _toggle_outline(self, checked: bool | None = None) -> None:
        """Affiche ou masque le panneau « Structure du fichier »."""
        show = self.outline.isHidden() if checked is None else bool(checked)
        self.outline.setVisible(show)
        self._toolbar.action("view.outline").setChecked(show)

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
        key = f"__new__{id(tab)}"
        tab.path = key
        tab.editor.document().modificationChanged.connect(
            lambda v, t=tab: self._on_mod_changed(t.path, v)
        )
        tab.editor.cursor_moved.connect(
            lambda ln, col: self._on_cursor(key, ln, col)
        )
        tab.editor.project_root = self.project_root
        self.stack.addWidget(tab.editor)
        self._tabs.append(tab)
        self._path_to_tab[key] = tab
        self.tab_bar.add_tab(translate("CodEd", "Untitled"))
        self._activate_tab(len(self._tabs) - 1)
        self._sync()

    def _on_open_file(self):
        file = self.app.file_manager.open_file(
            self, translate("CodEd", "Open file"), kind="code")
        if file:
            self._open_file(file)


    def _on_save(self):
        idx = self._current_index()
        if idx < 0:
            return
        tab = self._tabs[idx]
        if tab.path.startswith("__new__"):
            path = self.app.file_manager.save_file(self, translate("CodEd", "Save as"), kind="code")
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
                # Ouvrir dans LSP maintenant qu'on a un vrai chemin
                if self._lsp and self._lsp_ready:
                    self._lsp.did_open(path, tab.editor.toPlainText())
                    tab.editor.set_lsp(self._lsp, path)
        try:
            atomic_write_text(tab.path, tab.editor.toPlainText())
            tab.editor.document().setModified(False)
        except Exception as e:
            QMessageBox.warning(self, translate("CodEd", "Error"),
                                translate("CodEd", "Could not save the file:\n{error}").format(error=e))
            return
        self.format_file_with_ruff()

    def _on_open_folder(self):
        folder = self.app.file_manager.choose_dir(
            self, translate("CodEd", "Open folder"), kind="code.folder")
        if folder:
            self.set_root(folder)

    def _on_close_folder(self):
        """Ferme le dossier choisi : retour au projet ouvert, ou à aucun dossier."""
        # Onglets modifiés : proposer d'enregistrer (Annuler : on garde le dossier)
        for i in range(len(self._tabs) - 1, -1, -1):
            if not self._confirm_unsaved(i):
                return
        while self._tabs:
            self._close_tab_now(0)
        pm = self.app.project_manager
        if pm.is_open:
            self._set_root(str(pm.root), source="project")
        else:
            self._set_root(None, source=None)

    # ── Dossier de travail ────────────────────────────────────────────────

    def _on_project_opened(self, root: str) -> None:
        """Un projet s'ouvre : l'explorateur et le LSP passent sur son dossier."""
        self._set_root(root, source="project")

    def _on_project_closed(self) -> None:
        """Projet fermé : on quitte son dossier (pas un dossier choisi à la main)."""
        if self._root_source == "project":
            self._set_root(None, source=None)

    def set_root(self, path: str) -> None:
        """Dossier choisi par l'utilisateur (« Ouvrir un dossier »)."""
        self._set_root(path, source="folder")

    def _set_root(self, path: str | None, *, source: str | None) -> None:
        same = path is not None and path == self.project_root and self._lsp is not None
        self.project_root = path
        self._root_source = source if path else None
        self._show_root(path)
        if not same:
            self._stop_lsp()
            if path:
                self._start_lsp(path)
        for tab in self._tabs:
            tab.editor.project_root = path
        self._refresh_actions()

    def _show_root(self, path: str | None) -> None:
        if path:
            self.fs_model.setRootPath(path)
            idx = self.fs_model.index(path)
            self.tree.setRootIndex(idx)
            self.tree.expand(idx)
        else:
            self.fs_model.setRootPath("")
            self.status_bar.set_lsp_state("off")
        self._explorer.show_tree(bool(path))

    def _stop_lsp(self) -> None:
        if self._lsp is None:
            return
        for tab in self._tabs:
            tab.editor.detach_lsp()
        self._lsp.stop()
        self._lsp.deleteLater()
        self._lsp = None
        self._lsp_ready = False

    def _on_close_current(self):
        idx = self._current_index()
        if idx >= 0:
            self._close_tab(idx)

    def _on_tree_context_menu(self, pos: QPoint) -> None:
        index = self.tree.indexAt(pos)

        if index.isValid():
            clicked_path = self.fs_model.filePath(index)
            if self.fs_model.isDir(index):
                target_dir  = clicked_path
                target_file = None
            else:
                target_dir  = str(Path(clicked_path).parent)
                target_file = clicked_path
        else:
            target_dir  = self.fs_model.rootPath()
            target_file = None

        t = self.app.theme
        menu = QMenu(self)
        menu.setObjectName("tree_context_menu")
        menu.setStyleSheet(f"""
            QMenu {{
                background: {t.get_css("surface")}; color: {t.get_css("text")};
                border: {Metrics.BORDER}px solid {t.get_css("border")};
                border-radius: {Metrics.RADIUS}px; padding: {Spacing.XS}px 0;
            }}
            QMenu::item {{ padding: 5px 24px 5px 12px; border-radius: {Metrics.RADIUS}px; }}
            QMenu::item:selected {{ background: {t.get_css("accent.soft")}; color: {t.get_css("text")}; }}
            QMenu::item:disabled {{ color: {t.get_css("text.dim")}; }}
            QMenu::separator {{ height: 1px; background: {t.get_css("separator")}; margin: 3px 8px; }}
        """)

        # ── Actions ───────────────────────────────────────────────────
        act_new_file   = menu.addAction(t.get_icon("file.new"), translate("CodEd", "New file"))
        act_new_folder = menu.addAction(t.get_icon("file.new_folder"), translate("CodEd", "New folder"))
        menu.addSeparator()

        act_rename = menu.addAction(t.get_icon("item.rename"), translate("CodEd", "Rename"))
        act_rename.setEnabled(index.isValid())

        act_delete = menu.addAction(t.get_icon("edit.delete", "danger"), translate("CodEd", "Delete"))
        act_delete.setEnabled(index.isValid())

        if target_file:
            menu.addSeparator()
            act_copy_path = menu.addAction(t.get_icon("file.copy_path"), translate("CodEd", "Copy path"))
        else:
            act_copy_path = None

        # ── Exécution ─────────────────────────────────────────────────
        action = menu.exec(self.tree.viewport().mapToGlobal(pos))
 
        if action is None:
            return
        if action is act_new_file:
            self._tree_new_file(target_dir)
        elif action is act_new_folder:
            self._tree_new_folder(target_dir)
        elif action is act_rename and index.isValid():
            path = clicked_path   # type: ignore[possibly-undefined]
            self._tree_rename(path)
        elif action is act_delete and index.isValid():
            path = clicked_path   # type: ignore[possibly-undefined]
            self._tree_delete(path)
        elif action is act_copy_path and target_file:
            from PySide6.QtWidgets import QApplication
            QApplication.clipboard().setText(target_file)
 
    # ── Helpers ───────────────────────────────────────────────────────────
 
    def _tree_new_file(self, dir_path: str) -> None:
        """Crée un nouveau fichier dans dir_path après saisie du nom."""
        name, ok = QInputDialog.getText(
            self,
            translate("CodEd", "New file"),
            translate("CodEd", "File name:"),
        )
        if not ok or not name.strip():
            return
        name = name.strip()
 
        full_path = str(Path(dir_path) / name)
 
        if Path(full_path).exists():
            QMessageBox.warning(
                self,
                translate("CodEd", "Error"),
                translate("CodEd", "\"{name}\" already exists.").format(name=name),
            )
            return
 
        try:
            Path(full_path).touch()
        except OSError as e:
            QMessageBox.critical(self, translate("CodEd", "Error"), str(e))
            return
 
        # Révéler dans l'arborescence et ouvrir
        self.tree.expand(self.fs_model.index(dir_path))
        self._open_file(full_path)
 
    def _tree_new_folder(self, dir_path: str) -> None:
        """Crée un sous-dossier dans dir_path après saisie du nom."""
        name, ok = QInputDialog.getText(
            self,
            translate("CodEd", "New folder"),
            translate("CodEd", "Folder name:"),
        )
        if not ok or not name.strip():
            return
        name = name.strip()
 
        full_path = Path(dir_path) / name
 
        if full_path.exists():
            QMessageBox.warning(self, translate("CodEd", "Error"),
                                translate("CodEd", "\"{name}\" already exists.").format(name=name))
            return
 
        try:
            full_path.mkdir(parents=False)
        except OSError as e:
            QMessageBox.critical(self, translate("CodEd", "Error"), str(e))
            return
 
        # Révéler et développer le nouveau dossier
        new_idx = self.fs_model.index(str(full_path))
        self.tree.expand(self.fs_model.index(dir_path))
        self.tree.setCurrentIndex(new_idx)
 
    def _tree_rename(self, path: str) -> None:
        """Renomme un fichier ou dossier."""
        old_name = Path(path).name
        new_name, ok = QInputDialog.getText(
            self,
            translate("CodEd", "Rename"),
            translate("CodEd", "New name:"),
            text=old_name,
        )
        if not ok or not new_name.strip() or new_name.strip() == old_name:
            return
        new_name  = new_name.strip()
        new_path  = str(Path(path).parent / new_name)
 
        if Path(new_path).exists():
            QMessageBox.warning(self, translate("CodEd", "Error"),
                                translate("CodEd", "\"{name}\" already exists.").format(name=new_name))
            return
 
        # Si le fichier est ouvert, fermer l'onglet d'abord
        if path in self._path_to_tab:
            tab = self._path_to_tab[path]
            idx = self._tabs.index(tab)
            self._close_tab(idx)
            # L'utilisateur a peut-être annulé (fichier modifié)
            if path in self._path_to_tab:
                return
 
        try:
            Path(path).rename(new_path)
        except OSError as e:
            QMessageBox.critical(self, translate("CodEd", "Error"), str(e))
            return
 
        # Si c'était un fichier, le rouvrir sous le nouveau nom
        if Path(new_path).is_file():
            self._open_file(new_path)
 
    def _tree_delete(self, path: str) -> None:
        """Supprime un fichier ou dossier (avec confirmation)."""
        is_dir  = Path(path).is_dir()
        name    = Path(path).name
        kind    = (translate("CodEd", "the folder") if is_dir
                   else translate("CodEd", "the file"))
 
        reply = QMessageBox.question(
            self,
            translate("CodEd", "Confirm deletion"),
            translate("CodEd", "Delete {kind} \"{name}\"?").format(kind=kind, name=name),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
 
        # Fermer les onglets concernés avant suppression
        paths_to_close = [
            p for p in list(self._path_to_tab.keys())
            if p == path or p.startswith(path + "/")
        ]
        for p in paths_to_close:
            if p in self._path_to_tab:
                tab = self._path_to_tab[p]
                idx = self._tabs.index(tab)
                self._close_tab(idx)
                if p in self._path_to_tab:
                    # L'utilisateur a annulé la fermeture
                    return
 
        try:
            if is_dir:
                import shutil
                shutil.rmtree(path)
            else:
                Path(path).unlink()
        except OSError as e:
            QMessageBox.critical(self, translate("CodEd", "Error"), str(e))
 

    # ──────────────────────────────────────────────────────────────────
    #  Session
    # ──────────────────────────────────────────────────────────────────

    def session_state(self) -> dict:
        """Dossier, fichiers ouverts (curseur, défilement), onglet actif.
        Les onglets jamais enregistrés (« Sans titre ») ne sont pas retenus."""
        files, active = [], -1
        current = self._current_index()
        for i, tab in enumerate(self._tabs):
            if tab.path.startswith("__new__"):
                continue
            if i == current:
                active = len(files)
            files.append({
                "path":   tab.path,
                "cursor": tab.editor.textCursor().position(),
                "scroll": tab.editor.verticalScrollBar().value(),
            })
        # Seul un dossier choisi à la main est retenu : celui du projet revient avec le projet
        return {**super().session_state(),
                "root": self.project_root if self._root_source == "folder" else "",
                "files": files, "active": active,
                "docks": encode_bytes(self._window.saveState())}

    def restore_session_state(self, state: dict) -> None:
        super().restore_session_state(state)
        docks = decode_bytes(state.get("docks"))
        if not docks.isEmpty():
            self._window.restoreState(docks)
            self._toolbar.action("view.outline").setChecked(not self.outline.isHidden())
        root = state.get("root")
        if isinstance(root, str) and root and Path(root).is_dir():
            self.set_root(root)
        restored = []
        for entry in state.get("files", []):
            path = entry.get("path") if isinstance(entry, dict) else None
            if not isinstance(path, str) or not Path(path).is_file():
                continue                      # fichier supprimé ou déplacé depuis
            self._open_file(path)
            restored.append((self._path_to_tab[path], entry))
        for tab, entry in restored:
            editor = tab.editor
            cursor = editor.textCursor()
            pos = entry.get("cursor", 0)
            if isinstance(pos, int):
                cursor.setPosition(max(0, min(pos, editor.document().characterCount() - 1)))
                editor.setTextCursor(cursor)
            scroll = entry.get("scroll")
            if isinstance(scroll, int):
                # Le défilement n'est possible qu'une fois le texte mis en page
                QTimer.singleShot(0, lambda e=editor, v=scroll: _restore_scroll(e, v))
        active = state.get("active", -1)
        if isinstance(active, int) and 0 <= active < len(restored):
            self._activate_tab(self._tabs.index(restored[active][0]))


    # ──────────────────────────────────────────────────────────────────
    #  Undo / Redo
    # ──────────────────────────────────────────────────────────────────

    # ── Commandes standard (BaseEditorTab ; voir orvyx.editor.commands) ──

    def open_document(self) -> None:
        self._on_open_file()

    def save_document(self) -> None:
        self._on_save()

    def has_unsaved_changes(self) -> bool:
        return any(t.editor.document().isModified() for t in self._tabs)

    def save_all_documents(self) -> bool:
        """Enregistre chaque fichier modifié (« Sans titre » : dialogue
        « Enregistrer sous », que l'utilisateur peut annuler)."""
        current = self._current_index()
        for i, tab in enumerate(list(self._tabs)):
            if tab.editor.document().isModified():
                self._activate_tab(i)
                self._on_save()
                if tab.editor.document().isModified():
                    return False                 # annulé ou échec
        if 0 <= current < len(self._tabs):
            self._activate_tab(current)
        return True

    def undo_edit(self) -> None:
        self._on_undo()

    def redo_edit(self) -> None:
        self._on_redo()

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
        if self._wired_editor is editor:
            return
        undo, redo = self._toolbar.action("edit.undo"), self._toolbar.action("edit.redo")
        if self._wired_editor is not None:
            try:
                self._wired_editor.document().undoAvailable.disconnect(undo.setEnabled)
                self._wired_editor.document().redoAvailable.disconnect(redo.setEnabled)
            except (RuntimeError, TypeError):
                pass
            self._wired_editor = None
        editor.document().undoAvailable.connect(undo.setEnabled)
        editor.document().redoAvailable.connect(redo.setEnabled)
        undo.setEnabled(editor.document().isUndoAvailable())
        redo.setEnabled(editor.document().isRedoAvailable())
        self._wired_editor = editor

    # ──────────────────────────────────────────────────────────────────
    #  Utilitaires
    # ──────────────────────────────────────────────────────────────────

    def _go_to_line(self, line: int):
        idx = self._current_index()
        if idx < 0:
            return
        editor = self._tabs[idx].editor
        block  = editor.document().findBlockByNumber(line - 1)
        if block.isValid():
            cursor = editor.textCursor()
            cursor.setPosition(block.position())
            editor.setTextCursor(cursor)
            editor.centerCursor()
            editor.setFocus()

    def _schedule_outline_update(self, editor):
        self._pending_editor = editor
        self._outline_timer.start(300)

    def _update_outline_delayed(self):
        editor, self._pending_editor = self._pending_editor, None
        # Seul l'éditeur affiché compte : un fichier ouvert en arrière-plan
        # remplaçait la structure du fichier courant
        if editor is None or editor is not self._current_editor():
            return
        try:
            self.outline.update_outline(editor.toPlainText())
        except RuntimeError:
            pass

    def _current_index(self) -> int:
        cur = self.stack.currentWidget()
        for i, t in enumerate(self._tabs):
            if t.editor is cur:
                return i
        return -1

    def _sync(self):
        self.status_bar.update_tab_count(len(self._tabs))
        self.tree.viewport().update()


# ══════════════════════════════════════════════════════════════════════════════
#  RECHERCHE / REMPLACEMENT
# ══════════════════════════════════════════════════════════════════════════════

class FindReplaceBar(QWidget):
    """
    Barre de recherche / remplacement flottante sous la tab-bar.
 
    Fonctionnalités :
      • Recherche instantanée (highlight + navigation)
      • Sensible à la casse (toggle)
      • Regex (toggle)
      • Remplacer occurrence / toutes les occurrences
      • Échap ferme la barre et efface les surlignages
      • Entrée / Shift+Entrée navigue suivant / précédent
    """
 
    closed = Signal()
 
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("find_bar")
        self.setFixedHeight(40)
        self._editor     : "CodeEditor | None" = None
        self._matches    : list[int]            = []   # positions des occurrences
        self._cur_idx    : int                  = -1

 
        lo = QHBoxLayout(self)
        lo.setContentsMargins(8, 4, 8, 4)
        lo.setSpacing(4)
 
        # ── Champ recherche ───────────────────────────────────────────────
        self._search = QLineEdit()
        self._search.setFixedHeight(28)
        self._search.setMinimumWidth(180)
        self._search.textChanged.connect(self._on_search_changed)
        self._search.returnPressed.connect(self._next)
 
        # ── Champ remplacement ────────────────────────────────────────────
        self._replace = QLineEdit()
        self._replace.setFixedHeight(28)
        self._replace.setMinimumWidth(160)
 
        # ── Options ───────────────────────────────────────────────────────
        self._case_btn  = self._make_toggle("Aa")
        self._regex_btn = self._make_toggle(".*")
 
        # ── Naviguation ───────────────────────────────────────────────────
        self._prev_btn = QPushButton()
        self._next_btn = QPushButton()
        for b in (self._prev_btn, self._next_btn):
            b.setFixedSize(26, 26)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
        self._prev_btn.clicked.connect(self._prev)
        self._next_btn.clicked.connect(self._next)
 
        # ── Remplacement ──────────────────────────────────────────────────
        self._rep_one_btn = QPushButton()
        self._rep_all_btn = QPushButton()
        for b in (self._rep_one_btn, self._rep_all_btn):
            b.setFixedHeight(26)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
        self._rep_one_btn.clicked.connect(self._replace_one)
        self._rep_all_btn.clicked.connect(self._replace_all)
 
        # ── Compteur ──────────────────────────────────────────────────────
        self._count_lbl = QLabel("")
        self._count_lbl.setFixedWidth(70)
        self._count_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
 
        # ── Fermer ────────────────────────────────────────────────────────
        self._close_btn = QToolButton()
        self._close_btn.setAutoRaise(True)
        self._close_btn.setFixedSize(22, 22)
        self._close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._close_btn.clicked.connect(self._close)
 
        # ── Layout ────────────────────────────────────────────────────────
        lo.addWidget(self._search)
        lo.addWidget(self._prev_btn)
        lo.addWidget(self._next_btn)
        lo.addWidget(self._case_btn)
        lo.addWidget(self._regex_btn)
        lo.addWidget(self._count_lbl)
        lo.addWidget(self._replace)
        lo.addWidget(self._rep_one_btn)
        lo.addWidget(self._rep_all_btn)
        lo.addStretch()
        lo.addWidget(self._close_btn)

 
        # Raccourci Échap
        esc = QShortcut(QKeySequence("Escape"), self)
        esc.activated.connect(self._close)
 
        # Shift+Entrée → précédent
        shift_enter = QShortcut(QKeySequence("Shift+Return"), self._search)
        shift_enter.activated.connect(self._prev)
 
        # Relier les toggles à la mise à jour
        self._case_btn.toggled.connect(lambda _: self._on_search_changed())
        self._regex_btn.toggled.connect(lambda _: self._on_search_changed())
        self.apply_theme()
        self.retranslate()

    def retranslate(self) -> None:
        self._search.setPlaceholderText(translate("CodEd", "Find…"))
        self._replace.setPlaceholderText(translate("CodEd", "Replace with…"))
        self._case_btn.setToolTip(translate("CodEd", "Match case"))
        self._regex_btn.setToolTip(translate("CodEd", "Regular expression"))
        self._prev_btn.setToolTip(translate("CodEd", "Previous") + "  Shift+Enter")
        self._next_btn.setToolTip(translate("CodEd", "Next") + "  Enter")
        self._rep_one_btn.setText(translate("CodEd", "Replace"))
        self._rep_all_btn.setText(translate("CodEd", "Replace all"))
        self._close_btn.setToolTip(translate("CodEd", "Close") + "  Esc")
        self._update_count()
 
    # ── Construction ──────────────────────────────────────────────────────
 
    @staticmethod
    def _make_toggle(label: str) -> QPushButton:
        btn = QPushButton(label)
        btn.setCheckable(True)
        btn.setFixedSize(28, 26)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        return btn
 
    def apply_theme(self, theme_name: str | None = None) -> None:
        t = ThemeManager.instance()
        self._MATCH_BG = t.get_color("palette.green")
        self._MATCH_BG.setAlpha(70)
        self._MATCH_FG = t.get_color("text")
        self._CUR_BG   = t.get_color("palette.yellow")
        self._CUR_FG   = t.get_color("window.bg")
        self._count_ok_color  = t.get_css("text.dim")
        self._count_err_color = t.get_css("danger")
        self._prev_btn.setIcon(t.get_icon("fa5s.chevron-up"))
        self._next_btn.setIcon(t.get_icon("fa5s.chevron-down"))
        self._close_btn.setIcon(t.get_icon("nav.close", "text.dim"))

        self.setStyleSheet(f"""
            QWidget#find_bar {{
                background: {t.get_css("surface")};
                border-bottom: {Metrics.BORDER}px solid {t.get_css("border")};
            }}
            QLineEdit {{
                background: {t.get_css("window.bg")}; color: {t.get_css("text")};
                border: {Metrics.BORDER}px solid {t.get_css("border")};
                border-radius: {Metrics.RADIUS}px; padding: 0 {Spacing.SM}px;
            }}
            QLineEdit:focus {{ border-color: {t.get_css("accent")}; }}
            QPushButton {{
                background: {t.get_css("window.bg")}; color: {t.get_css("text")};
                border: {Metrics.BORDER}px solid {t.get_css("border")};
                border-radius: {Metrics.RADIUS}px; padding: 0 {Spacing.SM}px;
            }}
            QPushButton:hover   {{ background: {t.get_css("surface.hover")}; }}
            QPushButton:pressed {{ background: {t.get_css("surface.selected")}; }}
            QPushButton:checked {{
                background: {t.get_css("accent.soft")};
                border-color: {t.get_css("accent")}; color: {t.get_css("accent")};
            }}
            QToolButton {{ border: none; border-radius: 3px; }}
            QToolButton:hover {{ background: {t.get_css("surface.hover")}; }}
            QLabel {{ color: {t.get_css("text.dim")}; }}
        """)
        self._update_count()
        if self._editor:
            self._apply_highlights()

    # ── API publique ──────────────────────────────────────────────────────
    def set_editor(self, editor: "CodeEditor | None") -> None:
        """Attache la barre à l'éditeur actif."""
        if self._editor is editor:
            return
        if self._editor is not None:
            try:
                self._clear_highlights(self._editor)
            except RuntimeError:
                pass  # objet C++ Qt déjà détruit
        self._editor  = editor
        self._matches = []
        self._cur_idx = -1
        if self.isVisible() and editor:
            self._on_search_changed()
 
    def focus_search(self) -> None:
        """Met le focus dans le champ recherche et sélectionne tout."""
        self._search.setFocus()
        self._search.selectAll()
 
    # ── Slots internes ────────────────────────────────────────────────────
 
    def _close(self) -> None:
        if self._editor:
            self._clear_highlights(self._editor)
        self._matches = []
        self._cur_idx = -1
        self._count_lbl.setText("")
        self.hide()
        if self._editor:
            self._editor.setFocus()
        self.closed.emit()
 
    def _on_search_changed(self) -> None:
        if not self._editor:
            return
        self._run_search()
        self._apply_highlights()
        self._update_count()
        if self._matches:
            self._cur_idx = 0
            self._jump_to(0)
 
    def _next(self) -> None:
        if not self._matches:
            return
        self._cur_idx = (self._cur_idx + 1) % len(self._matches)
        self._jump_to(self._cur_idx)
        self._update_count()
 
    def _prev(self) -> None:
        if not self._matches:
            return
        self._cur_idx = (self._cur_idx - 1) % len(self._matches)
        self._jump_to(self._cur_idx)
        self._update_count()
 
    def _replace_one(self) -> None:
        if not self._editor or not self._matches or self._cur_idx < 0:
            return
        repl    = self._replace.text()
        pattern = self._build_pattern()
        if pattern is None:
            return
 
        pos    = self._matches[self._cur_idx]
        length = self._match_length_at(pos, pattern)
        if length < 0:
            return
 
        # Calculer le texte de remplacement (en tenant compte des groupes regex)
        import re
        text    = self._editor.toPlainText()
        segment = text[pos:pos + length]
        try:
            replaced = re.sub(pattern, repl, segment, count=1)
        except re.error:
            return
 
        cursor = self._editor.textCursor()
        cursor.beginEditBlock()
        cursor.setPosition(pos)
        cursor.setPosition(pos + length, QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText(replaced)
        cursor.endEditBlock()
 
        self._on_search_changed()
 
    def _replace_all(self) -> None:
        if not self._editor or not self._matches:
            return
        import re
        pattern = self._build_pattern()
        if pattern is None:
            return
        repl = self._replace.text()
        text = self._editor.toPlainText()
        try:
            new_text, count = re.subn(pattern, repl, text)
        except re.error:
            return
        if count == 0:
            return
        cursor = self._editor.textCursor()
        cursor.beginEditBlock()
        cursor.select(QTextCursor.SelectionType.Document)
        cursor.insertText(new_text)
        cursor.endEditBlock()
        self._on_search_changed()
 
    # ── Moteur de recherche ───────────────────────────────────────────────
 
    def _build_pattern(self) -> "re.Pattern | None":
        import re
        term = self._search.text()
        if not term:
            return None
        flags = 0 if self._case_btn.isChecked() else re.IGNORECASE
        try:
            if self._regex_btn.isChecked():
                return re.compile(term, flags)
            else:
                return re.compile(re.escape(term), flags)
        except re.error:
            return None
 
    def _run_search(self) -> None:
        self._matches = []
        pattern = self._build_pattern()
        if pattern is None or not self._editor:
            return
        text = self._editor.toPlainText()
        self._matches = [m.start() for m in pattern.finditer(text)]
 
    def _match_length_at(self, pos: int, pattern: "re.Pattern") -> int:
        text = self._editor.toPlainText()
        m    = pattern.match(text, pos)
        return (m.end() - m.start()) if m else -1
 
    # ── Highlights ────────────────────────────────────────────────────────
 
    def _clear_highlights(self, editor: "CodeEditor") -> None:
        """Retire tous les ExtraSelections de recherche."""
        # On conserve les diagnostics LSP (qui sont dans _diag_selections)
        editor.setExtraSelections(editor._diag_selections)
 
    def _apply_highlights(self) -> None:
        if not self._editor:
            return
        pattern = self._build_pattern()
        sels    = list(self._editor._diag_selections)
 
        if pattern and self._matches:
            text  = self._editor.toPlainText()
            doc   = self._editor.document()
            for m in pattern.finditer(text):
                fmt = QTextCharFormat()
                fmt.setBackground(self._MATCH_BG)
                fmt.setForeground(self._MATCH_FG)
                sel          = QTextEdit.ExtraSelection()
                sel.format   = fmt
                cursor       = QTextCursor(doc)
                cursor.setPosition(m.start())
                cursor.setPosition(m.end(), QTextCursor.MoveMode.KeepAnchor)
                sel.cursor   = cursor
                sels.append(sel)
 
        self._editor.setExtraSelections(sels)
 
    def _jump_to(self, idx: int) -> None:
        """Scrolle jusqu'à l'occurrence idx et la met en avant."""
        if not self._editor or idx < 0 or idx >= len(self._matches):
            return
 
        pattern = self._build_pattern()
        if pattern is None:
            return
 
        pos    = self._matches[idx]
        length = self._match_length_at(pos, pattern)
        if length < 0:
            return
 
        # Mettre à jour le highlight courant (orange) sans re-parcourir tout
        sels  = list(self._editor._diag_selections)
        doc   = self._editor.document()
        text  = self._editor.toPlainText()
 
        for i, m in enumerate(pattern.finditer(text)):
            is_cur = (m.start() == pos)
            fmt    = QTextCharFormat()
            fmt.setBackground(self._CUR_BG  if is_cur else self._MATCH_BG)
            fmt.setForeground(self._CUR_FG  if is_cur else self._MATCH_FG)
            sel        = QTextEdit.ExtraSelection()
            sel.format = fmt
            cursor     = QTextCursor(doc)
            cursor.setPosition(m.start())
            cursor.setPosition(m.end(), QTextCursor.MoveMode.KeepAnchor)
            sel.cursor = cursor
            sels.append(sel)
 
        self._editor.setExtraSelections(sels)
 
        # Déplacer le curseur texte sur l'occurrence et centrer
        cursor = self._editor.textCursor()
        cursor.setPosition(pos)
        cursor.setPosition(pos + length, QTextCursor.MoveMode.KeepAnchor)
        self._editor.setTextCursor(cursor)
        self._editor.centerCursor()
 
    def _update_count(self) -> None:
        n = len(self._matches)
        if n == 0:
            # Rien de saisi : pas de compteur ; sinon « aucun résultat » en rouge
            self._count_lbl.setText(translate("CodEd", "No results") if self._search.text() else "")
            self._count_lbl.setStyleSheet(f"color:{self._count_err_color};font-size:11px;")
        else:
            cur = self._cur_idx + 1 if self._cur_idx >= 0 else "?"
            self._count_lbl.setText(f"{cur} / {n}")
            self._count_lbl.setStyleSheet(f"color:{self._count_ok_color};font-size:11px;")
 
    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self._close()
        else:
            super().keyPressEvent(event)

# ── Utils ────────────────────────────────────────────────────────
def _is_valid_widget(self, widget):
    """Vérifie qu'un objet QObject/QWidget C++ est encore valide."""
    if widget is None:
        return False
    try:
        # Accéder à n'importe quelle propriété force la vérification C++
        widget.objectName()
        return True
    except RuntimeError:
        return False

def _restore_scroll(editor, value: int) -> None:
    if shiboken6.isValid(editor):
        editor.verticalScrollBar().setValue(value)
