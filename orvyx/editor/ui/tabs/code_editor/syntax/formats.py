"""
Coloration des fichiers de données et de texte de CodEd : JSON, YAML et
Markdown (expressions régulières, une ligne à la fois ; blocs de code
Markdown sur plusieurs lignes). Couleurs : rôles ``syntax.*`` du thème.

=========  ==========================================  ================
Langage    Éléments                                    Rôle
=========  ==========================================  ================
JSON       clés                                        syntax.method
           chaînes, nombres                            syntax.string / number
           ``true``, ``false``, ``null``                 syntax.keyword
YAML       clés, chaînes, nombres, booléens, ``null``  idem JSON
           commentaires                                syntax.comment
           tirets de liste, ``---``                    syntax.keyword
           ancres, alias, étiquettes (``&a *a !x``)    syntax.decorator
Markdown   titres                                      syntax.class
           code (en ligne et en bloc)                  syntax.string
           liens (texte, adresse)                      syntax.function / builtin
           listes, citations                           syntax.keyword / comment
           gras, italique                              texte en gras / italique
=========  ==========================================  ================
"""
from __future__ import annotations

import re

from PySide6.QtGui import QFont, QSyntaxHighlighter, QTextCharFormat

from orvyx.editor.ui.tabs.code_editor.syntax.python_highlighter import _syntax_colors


class FormatHighlighter(QSyntaxHighlighter):
    """Base : des règles ``(expression, clé de couleur, groupe)`` appliquées
    dans l'ordre (une règle plus loin l'emporte), et :meth:`update_theme`."""

    #: ``(expression, clé, groupe)`` : ``groupe`` 0 colore tout ce qui est trouvé.
    RULES: tuple[tuple[re.Pattern, str, int], ...] = ()

    def __init__(self, document, app=None):
        super().__init__(document)
        self.app = app
        self._C = _syntax_colors()

    def update_theme(self) -> None:
        """Relit les couleurs du thème courant."""
        self._C = _syntax_colors()
        self.rehighlight()

    def _fmt(self, key: str | None, bold: bool = False, italic: bool = False) -> QTextCharFormat:
        f = QTextCharFormat()
        if key is not None:
            f.setForeground(self._C[key])
        if bold:
            f.setFontWeight(QFont.Weight.Bold)
        if italic:
            f.setFontItalic(True)
        return f

    def _apply_rules(self, text: str, start: int = 0) -> None:
        for pattern, key, group in self.RULES:
            fmt = self._fmt(key, italic=key == "comment")
            for m in pattern.finditer(text, start):
                s, e = m.span(group)
                if s >= 0:
                    self.setFormat(s, e - s, fmt)

    def highlightBlock(self, text: str) -> None:  # noqa: N802 (API Qt)
        """Qt : colore une ligne."""
        self._apply_rules(text)


_STRING = r'"(?:[^"\\]|\\.)*"'
_NUMBER = r"-?\b\d+(?:\.\d+)?(?:[eE][+-]?\d+)?\b"


class JsonHighlighter(FormatHighlighter):
    """JSON : chaînes, clés (chaîne suivie de ``:``), nombres, mots réservés."""

    RULES = (
        (re.compile(_NUMBER), "number", 0),
        (re.compile(r"\b(?:true|false|null)\b"), "keyword", 0),
        (re.compile(_STRING), "string", 0),
        (re.compile(rf"({_STRING})\s*:"), "method", 1),
    )


class YamlHighlighter(FormatHighlighter):
    """YAML : clés, valeurs, listes, commentaires, ancres et étiquettes."""

    RULES = (
        (re.compile(rf"(?::\s+|^\s*-\s+|[\[,]\s*)({_NUMBER})\s*(?=$|#|,|\])"), "number", 1),
        (re.compile(r"(?::\s+|^\s*-\s+|[\[,]\s*)"
                    r"(true|false|yes|no|on|off|null|~|True|False|Null|NULL)\s*(?=$|#|,|\])"),
         "keyword", 1),
        (re.compile(r"^\s*(-)(?=\s|$)"), "keyword", 1),
        (re.compile(r"^(---|\.\.\.)\s*$"), "keyword", 1),
        (re.compile(r"[&*][\w-]+|![\w!/-]*"), "decorator", 0),
        (re.compile(r"^\s*(?:-\s+)?([^\s#'\"\-][^:#]*?|" + _STRING + r"|'[^']*')\s*:(?=\s|$)"),
         "method", 1),
        (re.compile(_STRING + r"|'(?:[^']|'')*'"), "string", 0),
    )

    _COMMENT = re.compile(r"(?:^|\s)(#.*)$")
    _QUOTED = re.compile(_STRING + r"|'(?:[^']|'')*'")

    def highlightBlock(self, text: str) -> None:  # noqa: N802 (API Qt)
        """Qt : colore une ligne ; un ``#`` dans une chaîne n'est pas un commentaire."""
        self._apply_rules(text)
        quoted = [m.span() for m in self._QUOTED.finditer(text)]
        for m in self._COMMENT.finditer(text):
            s = m.start(1)
            if not any(a <= s < b for a, b in quoted):
                self.setFormat(s, len(text) - s, self._fmt("comment", italic=True))
                break


class MarkdownHighlighter(FormatHighlighter):
    """Markdown : titres, emphase, code, liens, listes et citations ; un bloc
    de code entre ``\\`\\`\\``` reste coloré sur toutes ses lignes."""

    _IN_CODE = 1
    _FENCE = re.compile(r"^\s*(```|~~~)")
    _HEADING = re.compile(r"^\s{0,3}#{1,6}(\s.*|$)")
    _LIST = re.compile(r"^\s*([-*+]|\d+[.)])(?=\s)")
    _QUOTE = re.compile(r"^\s*>.*$")
    _BOLD = re.compile(r"(\*\*|__)(?=\S)(.+?)(?<=\S)\1")
    _ITALIC = re.compile(r"(?<![*_\w])([*_])(?=\S)(.+?)(?<=\S)\1(?![*_\w])")
    _CODE = re.compile(r"`[^`]+`")
    _LINK = re.compile(r"!?\[([^\]]*)\]\(([^)]*)\)")

    def highlightBlock(self, text: str) -> None:  # noqa: N802 (API Qt)
        """Qt : colore une ligne (dans un bloc de code : tout en code)."""
        in_code = self.previousBlockState() == self._IN_CODE
        if self._FENCE.match(text):
            self.setFormat(0, len(text), self._fmt("string"))
            self.setCurrentBlockState(-1 if in_code else self._IN_CODE)
            return
        if in_code:
            self.setFormat(0, len(text), self._fmt("string"))
            self.setCurrentBlockState(self._IN_CODE)
            return
        self.setCurrentBlockState(-1)
        if self._HEADING.match(text):
            self.setFormat(0, len(text), self._fmt("classname", bold=True))
            return
        if self._QUOTE.match(text):
            self.setFormat(0, len(text), self._fmt("comment", italic=True))
        m = self._LIST.match(text)
        if m:
            self.setFormat(m.start(1), len(m.group(1)), self._fmt("keyword", bold=True))
        for m in self._BOLD.finditer(text):
            self.setFormat(m.start(), m.end() - m.start(), self._fmt(None, bold=True))
        for m in self._ITALIC.finditer(text):
            self.setFormat(m.start(), m.end() - m.start(), self._fmt(None, italic=True))
        for m in self._LINK.finditer(text):
            self.setFormat(m.start(1), len(m.group(1)), self._fmt("funcname"))
            self.setFormat(m.start(2), len(m.group(2)), self._fmt("builtin"))
        for m in self._CODE.finditer(text):
            self.setFormat(m.start(), m.end() - m.start(), self._fmt("string"))
