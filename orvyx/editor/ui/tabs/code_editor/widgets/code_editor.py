"""
Éditeur de code de CodEd : QPlainTextEdit avec numéros de ligne, ligne
courante, indentation, paires de caractères, commentaires, et le côté
éditeur du LSP (diagnostics, survol, complétion, aller à la définition).
"""
from __future__ import annotations

import logging




from PySide6.QtWidgets import (
    QWidget, QPlainTextEdit,
    QTextEdit, QCompleter,
    QToolTip
)
from PySide6.QtGui import (
    QPainter, QTextCharFormat,
    QTextCursor, QTextFormat, QTextOption,
)
from PySide6.QtCore import (
    Qt, QSize, Signal, QRect, QTimer,
    QStringListModel, QPoint
)
from orvyx.editor.ui.common.metrics import Metrics, Spacing
from orvyx.editor.ui.common.theme_manager import ThemeManager
from orvyx.editor.ui.tabs.code_editor.lsp.client import LspClient

from orvyx.editor.ui.tabs.code_editor import editing
from orvyx.editor.ui.tabs.code_editor.syntax.formats import (
    JsonHighlighter, MarkdownHighlighter, YamlHighlighter,
)
from orvyx.editor.ui.tabs.code_editor.syntax.python_highlighter import PythonHighlighter

log = logging.getLogger(__name__)

#: Langage (``EditorTab.language``) → coloration.
HIGHLIGHTERS = {
    "Python": PythonHighlighter, "JSON": JsonHighlighter,
    "YAML": YamlHighlighter, "Markdown": MarkdownHighlighter,
}
#: Délai avant de vérifier un JSON modifié (ms).
LINT_DELAY_MS = 400


# ══════════════════════════════════════════════════════════════════════════════
#  NUMÉROS DE LIGNE
# ══════════════════════════════════════════════════════════════════════════════

class LineNumberArea(QWidget):
    """Marge des numéros de ligne ; le dessin est fait par l'éditeur.

    Args:
        editor: l'éditeur qui la porte.
    """
    def __init__(self, editor: "CodeEditor"):
        super().__init__(editor)
        self._editor = editor

    def sizeHint(self) -> QSize:
        """Qt : largeur nécessaire aux numéros."""
        return QSize(self._editor.line_number_area_width(), 0)

    def paintEvent(self, event):
        """Qt : délègue le dessin à :meth:`CodeEditor.paint_line_numbers`."""
        self._editor.paint_line_numbers(event)


# ══════════════════════════════════════════════════════════════════════════════
#  ÉDITEUR AUGMENTÉ
# ══════════════════════════════════════════════════════════════════════════════

class CodeEditor(QPlainTextEdit):
    """QPlainTextEdit + gutter + ligne courante + Tab→4 espaces + LSP."""

    cursor_moved = Signal(int, int)   # (ligne 1-based, col 1-based)
    #: Erreur du fichier (JSON invalide…) : message, ou ``""`` quand il n'y en a plus.
    problem_changed = Signal(str)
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
        self.ruler_column     = app.settings.get("coded.ruler")
        self._language: str | None = None  # langage du fichier (coloration, indentation)
        self._data_indent     = ""         # cran d'un JSON / YAML (celui du fichier)
        self._lint_selections: list = []   # erreur d'un JSON, soulignée
        self.problem = ""
        self._lint_timer = QTimer(self)
        self._lint_timer.setSingleShot(True)
        self._lint_timer.setInterval(LINT_DELAY_MS)
        self._lint_timer.timeout.connect(self.check_problems)
        self.textChanged.connect(self._on_text_changed)
        app.settings.changed.connect(self._on_setting_changed)
        self.apply_view_settings()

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
        """Se détache du serveur (plus de requêtes, diagnostics effacés)."""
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
        """Qt : programme l'aide au survol du mot sous le curseur."""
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
        """Qt : cache l'aide au survol."""
        QToolTip.hideText()
        self._hover_timer.stop()
        super().leaveEvent(event)

    def show_hover_result(self, text: str) -> None:
        """Affiche l'aide au survol reçue du serveur (texte vide : rien)."""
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
        if key in ("coded.word_wrap", "coded.show_whitespace", "coded.ruler"):
            self.apply_view_settings()
        elif key == "coded.tab_size":
            self._tab_size = value
            self._apply_tab_stop()
        elif key == "coded.line_numbers":
            self._show_numbers = value
            self._apply_line_numbers()
        elif key == "coded.syntax_highlight":
            self._syntax_enabled = value
            self._apply_highlight()

    def apply_view_settings(self) -> None:
        """Retour à la ligne, espaces visibles et règle (réglages de CodEd)."""
        settings = self.app.settings
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth if settings.get("coded.word_wrap")
                             else QPlainTextEdit.LineWrapMode.NoWrap)
        option = self.document().defaultTextOption()
        flags = option.flags()
        flag = QTextOption.Flag.ShowTabsAndSpaces
        option.setFlags(flags | flag if settings.get("coded.show_whitespace") else flags & ~flag)
        self.document().setDefaultTextOption(option)
        self.ruler_column = settings.get("coded.ruler")
        self.viewport().update()

    def paintEvent(self, event):
        """Qt : le texte, puis la règle verticale (réglage « Colonne de la règle »)."""
        super().paintEvent(event)
        if self.ruler_column <= 0:
            return
        x = (self.contentOffset().x() + self.document().documentMargin()
             + self.ruler_column * self.fontMetrics().horizontalAdvance(" "))
        painter = QPainter(self.viewport())
        painter.setPen(self.app.theme.get_color("border"))
        painter.drawLine(int(x), 0, int(x), self.viewport().height())
        painter.end()

    @property
    def indent_unit(self) -> str:
        """Texte inséré par Tab : le cran du fichier en JSON et YAML (2 espaces
        par défaut), sinon des espaces selon le réglage « Tab Size »."""
        if self._language in editing.DATA_LANGUAGES and self._data_indent:
            return self._data_indent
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
        """Largeur de la marge des numéros (0 si masqués)."""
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
        """Qt : la marge des numéros suit la hauteur de l'éditeur."""
        super().resizeEvent(event)
        cr = self.contentsRect()
        self._gutter.setGeometry(
            QRect(cr.left(), cr.top(),
                  self.line_number_area_width(), cr.height())
        )

    def paint_line_numbers(self, event):
        """Dessine les numéros de ligne visibles (ligne courante en gras)."""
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
        sels: list[QTextEdit.ExtraSelection] = [*self._diag_selections, *self._lint_selections]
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
        """Qt : complétion (Entrée, Tab, Échap), aller à la définition (F12),
        commenter (Ctrl+/), indentation (Tab, Maj+Tab) et paires de caractères
        (fermeture automatique, suppression, sélection entourée).
        """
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

        # Entrée → nouvelle ligne indentée selon le langage
        if (event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
                and not event.modifiers() & ~Qt.KeyboardModifier.KeypadModifier):
            self._smart_newline()
            return

        # } ou ] au début d'une ligne : un cran de moins
        cursor = self.textCursor()
        if not cursor.hasSelection():
            before = cursor.block().text()[:cursor.positionInBlock()]
            remove = editing.closer_dedent(self._language, before, event.text(), self.indent_unit)
            if remove and cursor.document().characterAt(cursor.position()) != event.text():
                cursor.movePosition(QTextCursor.MoveOperation.Left,
                                    QTextCursor.MoveMode.KeepAnchor, remove)
                cursor.removeSelectedText()
                self.setTextCursor(cursor)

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

    # ── Langage : coloration, indentation, erreurs ────────────────────────

    @property
    def language(self) -> str | None:
        """Langage du fichier (``"Python"``, ``"JSON"``, ``"YAML"``, ``"Markdown"``…)."""
        return self._language

    def set_language(self, language: str | None) -> None:
        """Le fichier est en ``language`` : sa coloration (si le réglage
        « coloration » est actif), son cran d'indentation, sa vérification."""
        self._language = language
        self._data_indent = editing.detect_indent(self.toPlainText(), language, self._tab_size)
        self._apply_highlight()
        self.check_problems()

    def enable_python_highlight(self):
        """Le fichier est du Python (voir :meth:`set_language`)."""
        self.set_language("Python")

    def disable_highlight(self):
        """Retire la coloration syntaxique (fichier sans langage reconnu)."""
        self.set_language(None)

    def _apply_highlight(self) -> None:
        cls = HIGHLIGHTERS.get(self._language or "") if self._syntax_enabled else None
        if self._highlighter is not None and type(self._highlighter) is not cls:
            self._highlighter.setDocument(None)
            self._highlighter = None
        if cls is not None and self._highlighter is None:
            self._highlighter = cls(self.document(), self.app)

    def _on_text_changed(self) -> None:
        if self._language == "JSON" or self._lint_selections:
            self._lint_timer.start()

    def check_problems(self) -> None:
        """Vérifie le fichier (un JSON doit se lire) : l'erreur est soulignée,
        et annoncée par :attr:`problem_changed`."""
        self._lint_timer.stop()
        found = editing.json_problem(self.toPlainText()) if self._language == "JSON" else None
        self._lint_selections = []
        message = ""
        if found is not None:
            line, column, length, text = found
            message = f"{line + 1}:{column + 1} {text}"
            self._lint_selections = self._underline(line, column, length, text)
        self._merge_extra_selections()
        if message != self.problem:
            self.problem = message
            self.problem_changed.emit(message)

    def _underline(self, line: int, column: int, length: int, message: str) -> list:
        block = self.document().findBlockByNumber(line)
        if not block.isValid():
            return []
        cursor = QTextCursor(block)
        cursor.movePosition(QTextCursor.MoveOperation.Right, QTextCursor.MoveMode.MoveAnchor, column)
        cursor.movePosition(QTextCursor.MoveOperation.Right, QTextCursor.MoveMode.KeepAnchor,
                            max(1, length))
        fmt = QTextCharFormat()
        fmt.setUnderlineColor(ThemeManager.instance().get_color("danger"))
        fmt.setUnderlineStyle(QTextCharFormat.UnderlineStyle.WaveUnderline)
        fmt.setToolTip(message)
        selection = QTextEdit.ExtraSelection()
        selection.format = fmt
        selection.cursor = cursor
        return [selection]

    def _smart_newline(self) -> None:
        """Entrée : indentation selon le langage (voir :func:`editing.smart_newline`)."""
        cursor = self.textCursor()
        cursor.beginEditBlock()
        cursor.removeSelectedText()
        block_text = cursor.block().text()
        column = cursor.positionInBlock()
        plan = editing.smart_newline(self._language, block_text[:column], block_text[column:],
                                     self.indent_unit)
        if plan.clear_line:
            cursor.movePosition(QTextCursor.MoveOperation.StartOfBlock)
            cursor.movePosition(QTextCursor.MoveOperation.EndOfBlock, QTextCursor.MoveMode.KeepAnchor)
            cursor.removeSelectedText()
        else:
            cursor.insertText(plan.text)
            if plan.back:
                cursor.movePosition(QTextCursor.MoveOperation.Left,
                                    QTextCursor.MoveMode.MoveAnchor, plan.back)
        cursor.endEditBlock()
        self.setTextCursor(cursor)
        self.ensureCursorVisible()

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
            line.lstrip().startswith("#")
            for line in lines
            if line.strip()
        )

        # Calculer l'indentation minimale des lignes non-vides
        # → on insère '#' au même niveau d'indentation, pas en colonne 0
        min_indent = min(
            (len(line) - len(line.lstrip()) for line in lines if line.strip()),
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
