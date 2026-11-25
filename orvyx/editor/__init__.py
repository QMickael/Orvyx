"""OrvyxEd — éditeur Qt (PySide6) d'Orvyx."""
import os

# qtawesome et qt-themes passent par QtPy, qui choisit sa liaison Qt tout seul
# (PyQt6 en priorité s'il est installé). Mélanger PyQt6 et PySide6 dans le même
# processus fait planter l'import de PySide6 : on impose donc PySide6, avant
# que QtPy ne soit importé.
os.environ.setdefault("QT_API", "pyside6")
