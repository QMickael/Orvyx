"""
orvyx.editor.i18n
═════════════════
Traduction de l'éditeur avec le système de Qt.

Dans le code, les textes sont écrits en anglais (langue source) :

    translate("TileMapEd", "Add layer")              # traduit maintenant
    QT_TRANSLATE_NOOP("TileMapEd", "Add layer")      # marque seulement (dicts, listes) ;
                                                     # traduire plus tard avec translate()

Le contexte (1er argument) regroupe les textes par éditeur : MainWindow, SceneEd,
TileMapEd, SpritEd, CodEd, Components, Settings, About.

Mettre à jour les traductions : voir orvyx/editor/i18n/README.md
"""
from PySide6.QtCore import QT_TRANSLATE_NOOP, QCoreApplication

# Alias reconnu par pyside6-lupdate (qui n'extrait pas une fonction maison nommée tr()).
translate = QCoreApplication.translate

__all__ = ["translate", "QT_TRANSLATE_NOOP"]
