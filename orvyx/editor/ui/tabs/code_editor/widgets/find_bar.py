"""
Barre de recherche / remplacement de CodEd.
"""
from __future__ import annotations

import logging
from typing import TYPE_CHECKING
import re


from orvyx.editor.i18n import translate


from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QToolButton, QLabel, QPushButton,
    QTextEdit, QLineEdit
)
from PySide6.QtGui import (
    QTextCharFormat,
    QTextCursor, QKeySequence, QShortcut,
)
from PySide6.QtCore import (
    Qt, Signal
)
from orvyx.editor.ui.common.metrics import Metrics, Spacing
from orvyx.editor.ui.common.theme_manager import ThemeManager


if TYPE_CHECKING:
    from orvyx.editor.ui.tabs.code_editor.widgets.code_editor import CodeEditor

log = logging.getLogger(__name__)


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
        self.setFixedHeight(Metrics.ROW_HEIGHT)
        self._editor     : "CodeEditor | None" = None
        self._matches    : list[int]            = []   # positions des occurrences
        self._cur_idx    : int                  = -1

 
        lo = QHBoxLayout(self)
        lo.setContentsMargins(Spacing.MD, Spacing.SM, Spacing.MD, Spacing.SM)
        lo.setSpacing(Spacing.SM)
 
        # ── Champ recherche ───────────────────────────────────────────────
        self._search = QLineEdit()
        self._search.setFixedHeight(Metrics.INPUT_HEIGHT)
        self._search.setMinimumWidth(180)
        self._search.textChanged.connect(self._on_search_changed)
        self._search.returnPressed.connect(self._next)
 
        # ── Champ remplacement ────────────────────────────────────────────
        self._replace = QLineEdit()
        self._replace.setFixedHeight(Metrics.INPUT_HEIGHT)
        self._replace.setMinimumWidth(160)
 
        # ── Options ───────────────────────────────────────────────────────
        self._case_btn  = self._make_toggle("Aa")
        self._regex_btn = self._make_toggle(".*")
 
        # ── Naviguation ───────────────────────────────────────────────────
        self._prev_btn = QPushButton()
        self._next_btn = QPushButton()
        for b in (self._prev_btn, self._next_btn):
            b.setFixedSize(Metrics.BUTTON_MD, Metrics.BUTTON_MD)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
        self._prev_btn.clicked.connect(self._prev)
        self._next_btn.clicked.connect(self._next)
 
        # ── Remplacement ──────────────────────────────────────────────────
        self._rep_one_btn = QPushButton()
        self._rep_all_btn = QPushButton()
        for b in (self._rep_one_btn, self._rep_all_btn):
            b.setFixedHeight(Metrics.BUTTON_MD)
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
        self._close_btn.setFixedSize(Metrics.BUTTON_SM, Metrics.BUTTON_SM)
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
        """Retraduit les textes et infobulles."""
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
        btn.setFixedSize(Metrics.BUTTON_MD + Spacing.XS, Metrics.BUTTON_MD)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        return btn
 
    def apply_theme(self, theme_name: str | None = None) -> None:
        """Couleurs de la barre et des surlignages selon le thème."""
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
        """Qt : Échap ferme la barre (surlignages effacés)."""
        if event.key() == Qt.Key.Key_Escape:
            self._close()
        else:
            super().keyPressEvent(event)
