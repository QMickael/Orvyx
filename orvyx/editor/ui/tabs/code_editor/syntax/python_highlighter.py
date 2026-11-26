"""
Coloration syntaxique Python de CodEd (expressions régulières, chaînes
triple-guillemets sur plusieurs lignes). Couleurs : rôles ``syntax.*``.
"""
from __future__ import annotations

import logging
import re




from PySide6.QtGui import (
    QFont, QColor, QSyntaxHighlighter, QTextCharFormat,
)
from orvyx.editor.ui.common.theme_manager import ThemeManager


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
        if bold:
            f.setFontWeight(QFont.Weight.Bold)
        if italic:
            f.setFontItalic(True)
        return f

    def highlightBlock(self, text: str):
        """Qt : colore une ligne (règles, puis chaînes triple-guillemets multilignes)."""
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
