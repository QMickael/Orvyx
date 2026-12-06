"""
editing.py — Règles d'écriture de CodEd selon le langage, sans Qt.

* :func:`smart_newline` : ce qu'Entrée insère. La nouvelle ligne garde
  l'indentation de la ligne courante, et en ajoute un cran après ``{`` ou
  ``[`` (JSON), après ``:`` (Python, et YAML : une clé sans valeur, ``|``,
  ``>``) ; entre deux accolades (ou crochets), la fermante passe sur sa propre
  ligne. En Markdown, une liste continue (``- ``, ``* ``, ``1. `` → ``2. ``) ;
  Entrée sur un élément vide termine la liste.
* :func:`closer_dedent` : taper ``}`` ou ``]`` au début d'une ligne retire un cran.
* :func:`detect_indent` : le cran d'un fichier (2 espaces par défaut en JSON
  et YAML).
* :func:`json_problem` : la première erreur d'un JSON, à la bonne place.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

#: Langages dont le cran par défaut est de 2 espaces.
DATA_LANGUAGES = ("JSON", "YAML")
#: Cran par défaut des fichiers de données.
DATA_INDENT = 2

_PAIRS = {"{": "}", "[": "]", "(": ")"}
_LIST_ITEM = re.compile(r"^(\s*)([-*+]|(\d+)([.)]))(\s+)(.*)$")
_YAML_OPENS = re.compile(r"(:|:\s*[|>][-+]?\d*|^\s*-)\s*$")


@dataclass
class NewLine:
    """Ce qu'Entrée fait.

    Attributes:
        text: texte inséré à la place du curseur.
        back: le curseur recule de ``back`` caractères après l'insertion
            (fermante passée sur sa propre ligne).
        clear_line: au lieu d'insérer, vider la ligne (fin d'une liste
            Markdown).
    """

    text: str = "\n"
    back: int = 0
    clear_line: bool = False


def leading(line: str) -> str:
    """Espaces et tabulations du début de ``line``."""
    return line[:len(line) - len(line.lstrip(" \t"))]


def smart_newline(language: str | None, before: str, after: str, unit: str) -> NewLine:
    """Ce qu'Entrée insère.

    Args:
        language: ``"Python"``, ``"JSON"``, ``"YAML"``, ``"Markdown"`` ou autre.
        before: texte de la ligne avant le curseur.
        after: texte de la ligne après le curseur.
        unit: un cran d'indentation.
    """
    base = leading(before)
    head = before.rstrip()
    if language == "Markdown":
        item = _LIST_ITEM.match(before + after)
        if item and len(before) >= len(item.group(1)) + len(item.group(2)):
            indent, marker, number, dot, space, rest = item.groups()
            if not rest.strip():
                return NewLine(clear_line=True)               # élément vide : fin de la liste
            following = f"{int(number) + 1}{dot}" if number else marker
            return NewLine("\n" + indent + following + space)
        return NewLine("\n" + base)
    opens = False
    if language == "JSON":
        opens = head.endswith(("{", "["))
    elif language == "Python":
        opens = head.endswith(("{", "[", "(", ":"))
    elif language == "YAML":
        opens = bool(_YAML_OPENS.search(head)) and not head.lstrip().startswith("#")
    if not opens:
        return NewLine("\n" + base)
    inner = base + unit
    closer = _PAIRS.get(head[-1:] if head else "")
    if closer and after.lstrip().startswith(closer):          # {|} → fermante sur sa ligne
        return NewLine("\n" + inner + "\n" + base, back=len(base) + 1)
    return NewLine("\n" + inner)


def closer_dedent(language: str | None, before: str, typed: str, unit: str) -> int:
    """Caractères à retirer avant d'écrire ``typed`` : un cran si c'est ``}``
    ou ``]`` (ou ``)`` en Python) tapé sur une ligne encore vide."""
    closers = {"JSON": "}]", "Python": "}])"}.get(language or "", "")
    if not typed or typed not in closers or before.strip() or not before.endswith(unit):
        return 0
    return len(unit)


def detect_indent(text: str, language: str | None, default: int) -> str:
    """Cran d'indentation : celui du fichier (le plus petit retrait en espaces
    d'au moins une ligne) pour JSON et YAML, sinon ``default`` espaces ;
    un fichier de données sans retrait prend :data:`DATA_INDENT`."""
    if language not in DATA_LANGUAGES:
        return " " * default
    widths = [len(leading(line)) for line in text.splitlines()[:500]
              if line.strip() and line.startswith(" ") and "\t" not in leading(line)]
    width = min(widths) if widths else DATA_INDENT
    return " " * max(1, min(width, 8))


def json_problem(text: str) -> tuple[int, int, int, str] | None:
    """Première erreur d'un JSON : ``(ligne, colonne, longueur, message)``
    (lignes et colonnes à partir de 0) ; ``None`` s'il est valide ou vide.

    Une virgule (ou un deux-points) manquante est signalée à la fin de
    l'élément qui la précède, et non au début du suivant."""
    if not text.strip():
        return None
    try:
        json.loads(text)
    except json.JSONDecodeError as e:
        pos = min(e.pos, len(text))
        if e.msg.startswith(("Expecting ',' delimiter", "Expecting ':' delimiter")):
            back = pos
            while back > 0 and text[back - 1].isspace():
                back -= 1
            if back > 0:
                pos = back - 1                                 # dernier caractère de l'élément
        line = text.count("\n", 0, pos)
        column = pos - (text.rfind("\n", 0, pos) + 1)
        end_of_line = text.find("\n", pos)
        end_of_line = len(text) if end_of_line < 0 else end_of_line
        length = 1 if pos < end_of_line else 0
        if length == 0 and column > 0:                         # fin de ligne : le dernier caractère
            column, length = column - 1, 1
        return line, column, length, e.msg
    return None
