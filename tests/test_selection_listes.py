"""La sélection des listes se lit dans tous les thèmes, avec ou sans le focus
(qt_themes laissait un texte sombre sur fond gris dans une liste sans le focus)."""

import pytest
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QApplication

from orvyx.editor.ui.common.theme_manager import ThemeManager, contrast

THEMES = list(ThemeManager.available_themes())


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.mark.parametrize("theme", THEMES)
def test_selection_lisible(app, theme):
    t = ThemeManager.instance()
    before = t.name
    try:
        t.set_theme(theme)
        p = app.palette()
        role = QPalette.ColorRole
        for group, minimum in ((QPalette.ColorGroup.Inactive, 3.5),
                               (QPalette.ColorGroup.Active, 4.0)):
            ratio = contrast(p.color(group, role.Highlight), p.color(group, role.HighlightedText))
            assert ratio >= minimum, (theme, group.name, round(ratio, 1))
    finally:
        t.set_theme(before)
