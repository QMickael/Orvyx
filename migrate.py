#!/usr/bin/env python3
"""
migrate_to_pyside6.py — Migration PyQt6 → PySide6 pour OrvyxEd.

Usage:
    python migrate_to_pyside6.py /chemin/vers/orvyx          # dry-run (affiche les changements)
    python migrate_to_pyside6.py /chemin/vers/orvyx --apply  # applique les changements
    python migrate_to_pyside6.py /chemin/vers/orvyx --apply --backup  # + crée des .bak

Ce script gère :
    - Remplacement des imports PyQt6 → PySide6
    - Signal → Signal
    - Slot → Slot
    - Property → Property
    - Suppression de .value sur les enums (PyQt6 les wrappait, PySide6 non)
    - QAction qui était dans QtWidgets en PyQt6, dans QtGui en PySide6
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

# ── Règles de remplacement ────────────────────────────────────────────────────

# Ordre important : du plus spécifique au plus général

SIMPLE_REPLACEMENTS = [
    # Imports de modules
    ("from PySide6.QtWidgets import", "from PySide6.QtWidgets import"),
    ("from PySide6.QtCore import",    "from PySide6.QtCore import"),
    ("from PySide6.QtGui import",     "from PySide6.QtGui import"),
    ("from PySide6.QtOpenGL import",  "from PySide6.QtOpenGL import"),
    ("from PySide6.QtNetwork import", "from PySide6.QtNetwork import"),
    ("from PySide6.QtSvg import",     "from PySide6.QtSvg import"),
    ("from PySide6.QtPrintSupport import", "from PySide6.QtPrintSupport import"),
    ("from PySide6 import",           "from PySide6 import"),
    ("import PySide6.QtWidgets",      "import PySide6.QtWidgets"),
    ("import PySide6.QtCore",         "import PySide6.QtCore"),
    ("import PySide6.QtGui",          "import PySide6.QtGui"),
    ("import PySide6",                "import PySide6"),

    # Signaux / slots / propriétés
    ("Signal",    "Signal"),
    ("Slot",      "Slot"),
    ("Property",  "Property"),

    # QAction a changé de module entre PyQt6 et PySide6
    # PyQt6 : QtWidgets.QAction  →  PySide6 : QtGui.QAction
    # On gère ça dans les imports regex plus bas

    # exec_() était l'ancienne API Qt5 ; PyQt6 et PySide6 utilisent tous les deux exec()
    # mais au cas où il resterait des .exec()
    (".exec()", ".exec()"),
]

# Remplacements regex (pattern, replacement)
REGEX_REPLACEMENTS = [
    # QAction dans un import QtWidgets → déplacer vers QtGui
    # "from PySide6.QtWidgets import ..., ..." → retire QAction de là
    # et ajoute "from PySide6.QtGui import QAction, QAction" séparément
    # (géré dans la fonction dédiée ci-dessous)
]

# Patterns d'enum .value à supprimer (PyQt6 forçait .value sur les enums IntEnum)
# PySide6 expose directement la valeur entière sans .value
# Exemples courants dans Qt :
ENUM_VALUE_PATTERNS = [
    # Qt.AlignmentFlag.AlignLeft → Qt.AlignmentFlag.AlignLeft
    (r'(Qt\.\w+\.\w+)\.value\b', r'\1'),
    # QPalette.ColorRole.Window → QPalette.ColorRole.Window
    (r'(Q\w+\.\w+\.\w+)\.value\b', r'\1'),
]


# ── Traitement QAction ────────────────────────────────────────────────────────

def _fix_qaction_imports(content: str) -> str:
    """
    En PyQt6, QAction était dans QtWidgets.
    En PySide6, QAction est dans QtGui.
    Ce fixeur déplace QAction dans l'import correct.
    """
    # Cherche "from PySide6.QtWidgets import ... QAction ..."
    pattern = re.compile(
        r'(from PySide6\.QtWidgets import\s+)([^\n]+)',
        re.MULTILINE
    )

    modified = False

    def replace_widgets(m):
        nonlocal modified
        prefix = m.group(1)
        names_str = m.group(2)

        # Parse les noms importés
        names = [n.strip().rstrip(',') for n in names_str.split(',')]
        names = [n for n in names if n]

        if 'QAction' not in names:
            return m.group(0)

        modified = True
        names.remove('QAction')

        result = prefix + ', '.join(names) if names else ''

        # Vérifie si QtGui import existe déjà
        if 'from PySide6.QtGui import' in content:
            # On ajoutera QAction à la ligne QtGui existante dans un second pass
            return result if result.strip() != prefix.strip() else ''
        else:
            gui_import = 'from PySide6.QtGui import QAction, QAction'
            return (result + '\n' + gui_import) if result else gui_import

    new_content = pattern.sub(replace_widgets, content)

    # Si QtGui import existe déjà, y ajouter QAction s'il n'y est pas
    if modified:
        gui_pattern = re.compile(
            r'(from PySide6\.QtGui import\s+)([^\n]+)',
            re.MULTILINE
        )
        def add_to_gui(m):
            prefix = m.group(1)
            names_str = m.group(2)
            names = [n.strip().rstrip(',') for n in names_str.split(',')]
            names = [n for n in names if n]
            if 'QAction' not in names:
                names.append('QAction')
                names.sort()
            return prefix + ', '.join(names)
        new_content = gui_pattern.sub(add_to_gui, new_content)

    return new_content


# ── Traitement principal d'un fichier ─────────────────────────────────────────

def migrate_content(content: str) -> tuple[str, list[str]]:
    """
    Applique toutes les migrations sur le contenu d'un fichier.
    Retourne (nouveau_contenu, liste_des_changements).
    """
    original = content
    changes = []

    # 1. Remplacements simples
    for old, new in SIMPLE_REPLACEMENTS:
        if old in content:
            count = content.count(old)
            content = content.replace(old, new)
            changes.append(f"  {count}× '{old}' → '{new}'")

    # 2. Remplacements regex enums .value
    for pattern, replacement in ENUM_VALUE_PATTERNS:
        new_content, n = re.subn(pattern, replacement, content)
        if n:
            content = new_content
            changes.append(f"  {n}× enum .value supprimé (pattern: {pattern})")

    # 3. Fix QAction import
    new_content = _fix_qaction_imports(content)
    if new_content != content:
        content = new_content
        changes.append("  QAction déplacé de QtWidgets → QtGui")

    return content, changes


def migrate_file(path: Path, apply: bool, backup: bool) -> bool:
    """
    Migre un fichier. Retourne True si des changements ont été détectés.
    """
    try:
        content = path.read_text(encoding="utf-8")
    except Exception as e:
        print(f"  ⚠ Impossible de lire {path}: {e}")
        return False

    if "PyQt6" not in content and "Signal" not in content and "Slot" not in content:
        return False

    new_content, changes = migrate_content(content)

    if not changes:
        return False

    print(f"\n{'[DRY-RUN] ' if not apply else ''}📄 {path}")
    for c in changes:
        print(c)

    if apply:
        if backup:
            path.with_suffix(path.suffix + ".bak").write_text(content, encoding="utf-8")
        path.write_text(new_content, encoding="utf-8")
        print("  ✅ Fichier mis à jour")

    return True


# ── Point d'entrée ────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Migrate PyQt6 → PySide6 dans un projet Python."
    )
    parser.add_argument("root", help="Répertoire racine du projet")
    parser.add_argument(
        "--apply", action="store_true",
        help="Applique les changements (sans ce flag : dry-run)"
    )
    parser.add_argument(
        "--backup", action="store_true",
        help="Crée des fichiers .bak avant modification"
    )
    parser.add_argument(
        "--exclude", nargs="*", default=[],
        help="Dossiers à exclure (ex: --exclude .venv __pycache__)"
    )
    args = parser.parse_args()

    root = Path(args.root).resolve()
    if not root.exists():
        print(f"❌ Répertoire introuvable : {root}")
        sys.exit(1)

    exclude = set(args.exclude or []) | {
        ".venv", "venv", "__pycache__", ".git",
        "node_modules", "dist", "build", ".eggs",
    }

    print(f"🔍 Scan de : {root}")
    print(f"Mode : {'APPLY' if args.apply else 'DRY-RUN (--apply pour appliquer)'}")
    if args.backup:
        print("Backup : activé (.bak)")
    print()

    files = [
        p for p in root.rglob("*.py")
        if not any(ex in p.parts for ex in exclude)
    ]

    changed = 0
    for f in sorted(files):
        if migrate_file(f, apply=args.apply, backup=args.backup):
            changed += 1

    print(f"\n{'─' * 50}")
    print(f"{'Modifiés' if args.apply else 'À modifier'} : {changed} fichier(s) sur {len(files)} scannés")
    if not args.apply and changed:
        print("👉 Relance avec --apply pour appliquer les changements.")


if __name__ == "__main__":
    main()