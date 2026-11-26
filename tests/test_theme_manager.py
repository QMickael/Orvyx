"""ThemeManager : rôles de couleur, polices, icônes, et non-régression de l'ancienne API."""
import json
from pathlib import Path

import pytest

pytest.importorskip("PySide6")

from PySide6.QtGui import QColor, QFont, QIcon  # noqa: E402

from orvyx.editor.ui import theme as legacy  # noqa: E402
from orvyx.editor.ui.common.theme_manager import (  # noqa: E402
    ROLES, SPACING, THEME_DISPLAY_NAMES, ThemeManager, get_palette, resolve_roles,
    to_css, to_qcolor,
)

REFERENCE = json.loads((Path(__file__).parent / "data" / "theme_reference.json").read_text())


@pytest.fixture
def tm(qapp):
    """Un ThemeManager neuf (l'instance partagée n'est pas touchée)."""
    return ThemeManager()


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


# ── Non-régression : l'ancienne API renvoie exactement les mêmes valeurs ──────

@pytest.mark.parametrize("name", sorted(REFERENCE["themes"]))
def test_ancienne_api_identique_a_la_reference(qapp, name):
    actuel = {
        "editor": legacy.get_editor_theme(name), "outline": legacy.get_outline_theme(name),
        "sprited": legacy.get_sprited_theme(name), "chrome": legacy.get_chrome_colors(name),
        "icon_color": legacy.icon_color(name), "text_color": legacy.text_color(name),
        "is_dark": legacy.is_dark_theme(name),
    }
    assert json.loads(json.dumps(actuel)) == REFERENCE["themes"][name]


def test_noms_et_normalisation_inchanges():
    assert REFERENCE["display_names"] == THEME_DISPLAY_NAMES
    for ancien, attendu in REFERENCE["normalize"].items():
        assert legacy.normalize_theme_name(ancien) == attendu


# ── Rôles ─────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("name", sorted(THEME_DISPLAY_NAMES))
def test_tous_les_roles_donnent_une_couleur_valide(qapp, name):
    for role, spec in resolve_roles(name).items():
        assert to_qcolor(spec).isValid(), (name, role, spec)
        assert to_qcolor(to_css(spec)).isValid(), (name, role, spec)


def test_sombre_ou_clair_vient_de_la_palette_pas_du_nom():
    assert get_palette("dracula").is_dark
    assert not get_palette("github_light").is_dark
    assert not get_palette("catppuccin_latte").is_dark   # pas de « light » dans le nom


def test_conversions_de_couleur():
    assert to_qcolor((10, 20, 30, 51)).getRgb() == (10, 20, 30, 51)
    assert to_qcolor("rgba(10,20,30,0.2)").getRgb() == (10, 20, 30, 51)
    assert to_css((10, 20, 30)) == "#0a141e"
    assert to_css((255, 255, 255, 51)) == "rgba(255,255,255,0.2)"
    assert to_css("#abcdef") == "#abcdef"


def test_get_color_et_get_css(tm):
    tm.set_theme("nord")
    p = get_palette("nord")
    assert tm.get_color("accent") == QColor(p.primary)
    assert tm.get_css("canvas.bg") == p.base
    assert tm.get_css("accent", theme_name="dracula") == get_palette("dracula").primary
    with pytest.raises(KeyError):
        tm.get_color("acent")


def test_roles_suivent_le_theme(tm):
    tm.set_theme("dracula")
    sombre = tm.get_color("canvas.grid")
    tm.set_theme("github_light")
    assert tm.get_color("canvas.grid") != sombre
    assert tm.get_color("canvas.grid").red() == 0          # encre noire sur fond clair


# ── Changement de thème ───────────────────────────────────────────────────────

def test_set_theme_normalise_et_emet(tm):
    recus = []
    tm.theme_changed.connect(recus.append)
    assert tm.set_theme("light") == "github_light"
    assert tm.set_theme("inconnu") == "dracula"
    assert recus == ["github_light", "dracula"]
    assert tm.name == "dracula" and tm.is_dark


def test_instance_partagee():
    assert ThemeManager.instance() is ThemeManager.instance()


# ── Polices, icônes, espacements ──────────────────────────────────────────────

def test_polices(tm):
    tm.set_ui_font_size("big")
    assert tm.get_font("ui").pointSize() == 13
    assert tm.get_font("ui.small").pointSize() == 11
    assert tm.get_font("ui.bold").bold()
    assert tm.get_font("title").pointSize() > 13
    tm.set_code_font("DejaVu Sans Mono", 14)
    code = tm.get_font("code")
    assert (code.family(), code.pointSize()) == ("DejaVu Sans Mono", 14)
    assert code.styleHint() == QFont.StyleHint.TypeWriter
    with pytest.raises(KeyError):
        tm.get_font("inconnu")
    tm.set_ui_font_size("normal")


def test_polices_emettent_fonts_changed(tm):
    recus = []
    tm.fonts_changed.connect(lambda: recus.append(1))
    tm.set_ui_font_size("normal")
    tm.set_code_font("Monospace", 11)
    assert len(recus) == 2


def test_icone(tm):
    icone = tm.get_icon("fa5s.play", "accent")
    assert isinstance(icone, QIcon) and not icone.isNull()


def test_espacements(tm):
    assert tm.get_spacing("md") == SPACING["md"] == 8
    assert list(SPACING.values()) == sorted(SPACING.values())


def test_tous_les_roles_sont_documentes_dans_roles():
    assert ThemeManager.roles() == list(ROLES)


def _contraste(a, b):
    def lum(c):
        def ch(v):
            v /= 255
            return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
        return 0.2126 * ch(c.red()) + 0.7152 * ch(c.green()) + 0.0722 * ch(c.blue())
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


@pytest.mark.parametrize("name", sorted(THEME_DISPLAY_NAMES))
def test_texte_secondaire_lisible(tm, name):
    """« text.secondary » reste lisible partout, au seuil AA du WCAG (text.dim, lui, tombe à 1,7)."""
    for fond in ("surface", "window.bg"):
        assert _contraste(tm.get_color("text.secondary", name), tm.get_color(fond, name)) >= 4.5, fond
