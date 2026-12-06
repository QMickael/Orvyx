"""
Barre d'état de CodEd : position, langage, état du LSP, encodage, onglets.
"""
from __future__ import annotations

import logging


from orvyx.editor.i18n import QT_TRANSLATE_NOOP, translate


from orvyx.editor.ui.common.statusbar import OrvyxStatusBar


log = logging.getLogger(__name__)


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
        self.add_field("problem", "", tooltip=QT_TRANSLATE_NOOP("CodEd", "Error in the file"))
        self.add_field("tabs", "")
        self._problem = ""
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
            QStatusBar QLabel#field_problem {{ color: {t.get_css("danger")}; }}
        """)

    def _retranslate(self) -> None:
        super()._retranslate()
        if not getattr(self, "_fields", None) or "tabs" not in self._fields:
            return                                   # constructeur pas fini
        self.update_cursor(*self._cursor)
        self.update_tab_count(self._tab_count)
        self.set_lsp_state(*self._lsp)
        self.update_problem(self._problem)

    def update_cursor(self, line: int, col: int):
        """Affiche la position du curseur (« Ln 3, Col 7 »)."""
        self._cursor = (line, col)
        self.set_field("cursor", translate("CodEd", "Ln {line}, Col {col}").format(line=line, col=col))

    def update_language(self, lang: str):
        """Affiche le langage du fichier."""
        self.set_field("language", lang)

    def update_problem(self, message: str) -> None:
        """Affiche l'erreur du fichier (« Erreur 4:12 … ») ; vide : aucune."""
        self._problem = message
        text = translate("CodEd", "Error {where}").format(where=message) if message else ""
        self.set_field("problem", text)

    def update_encoding(self, enc: str):
        """Affiche l'encodage du fichier."""
        self.set_field("encoding", enc)

    def update_tab_count(self, n: int):
        """Affiche le nombre de fichiers ouverts."""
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
