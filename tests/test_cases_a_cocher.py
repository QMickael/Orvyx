"""Cases à cocher lisibles (Sprint 11, ticket 11.0) : un seul dessin, tiré du
thème, avec une vraie coche, dans tout l'éditeur et dans tous les thèmes."""

from pathlib import Path

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QRectF  # noqa: E402
from PySide6.QtGui import QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication, QCheckBox, QStyle  # noqa: E402

from orvyx.editor.ui.common.check_box import (  # noqa: E402
    OrvyxStyle, indicator_state, paint_indicator,
)
from orvyx.editor.ui.common.theme_manager import THEME_DISPLAY_NAMES, ThemeManager, contrast  # noqa: E402

RACINE = Path(__file__).resolve().parents[1] / "orvyx"


@pytest.fixture
def app(tmp_path, monkeypatch):
    QApplication.instance() or QApplication([])
    from orvyx.editor.app import OrvyxApp
    from orvyx.editor.backend import paths
    monkeypatch.setattr(paths, "SETTINGS_FILE", tmp_path / "config" / "settings.json")
    a = OrvyxApp([])
    yield a
    a.set_theme("dracula")


def _case(colors, mark, hot=False, enabled=True, side=32):
    image = QImage(side, side, QImage.Format.Format_ARGB32)
    image.fill(colors["box"])
    painter = QPainter(image)
    paint_indicator(painter, QRectF(0, 0, side, side), mark, hot, enabled, colors)
    painter.end()
    return image


def _couleurs(image):
    return {image.pixelColor(x, y).name() for x in range(image.width()) for y in range(image.height())}


def test_etat_d_une_case():
    f = QStyle.StateFlag
    assert indicator_state(f.State_On | f.State_Enabled) == ("checked", False, True)
    assert indicator_state(f.State_NoChange | f.State_Enabled | f.State_MouseOver) == ("partial", True, True)
    assert indicator_state(f.State_Off | f.State_HasFocus) == ("unchecked", True, False)


@pytest.mark.parametrize("theme", sorted(THEME_DISPLAY_NAMES))
def test_lisible_dans_chaque_theme(app, theme):
    app.set_theme(theme)
    colors = ThemeManager.instance().check_box_colors()
    fond = ThemeManager.instance().get_color("window.bg")
    assert contrast(colors["edge"], fond) >= 3.0 or colors["edge"] == \
        ThemeManager.instance().get_color("text.secondary")        # une case vide se voit
    assert contrast(colors["mark"], colors["accent"]) >= 2.5        # la coche se voit
    cochee = _case(colors, "checked")
    assert colors["mark"].name() in _couleurs(cochee)               # une vraie coche
    assert colors["accent"].name() in _couleurs(cochee)
    assert colors["mark"].name() not in _couleurs(_case(colors, "unchecked"))


def test_survol_et_desactivee(app):
    colors = ThemeManager.instance().check_box_colors()
    assert colors["accent"].name() in _couleurs(_case(colors, "unchecked", hot=True))
    assert colors["accent"].name() not in _couleurs(_case(colors, "unchecked"))
    assert colors["accent"].name() not in _couleurs(_case(colors, "checked", enabled=False))


def test_le_style_de_l_application_dessine_les_cases(app):
    qapp = QApplication.instance()
    assert isinstance(qapp.style(), OrvyxStyle)
    app.set_theme("github_light")
    assert isinstance(qapp.style(), OrvyxStyle)                      # gardé au changement de thème
    from orvyx.editor.ui.tabs.scene_editor.inspector_panel import _input_css
    colors = ThemeManager.instance().check_box_colors()
    for feuille in ("", _input_css(ThemeManager.instance())):        # même dans l'inspecteur
        case = QCheckBox("Visible")
        case.setStyleSheet(feuille)
        case.setChecked(True)
        case.resize(120, 24)
        image = case.grab().toImage()
        assert colors["mark"].name() in _couleurs(image), feuille[:20]
        case.deleteLater()


def test_aucun_autre_style_de_case():
    """Une feuille de style locale qui touche à ``QCheckBox::indicator``
    remplacerait le dessin commun (le « carré bleu » de l'inspecteur)."""
    fautifs = [str(p.relative_to(RACINE)) for p in RACINE.rglob("*.py")
               if p.name != "check_box.py" and "QCheckBox::indicator" in p.read_text(encoding="utf-8")]
    assert fautifs == []
