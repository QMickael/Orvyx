"""IconProvider, FontProvider, et règles du Design System (ticket 1.3)."""
import re
from pathlib import Path

import pytest

pytest.importorskip("PySide6")

from PySide6.QtGui import QFont, QIcon  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from orvyx.editor.ui.common import ICONS, FontProvider, IconProvider, ThemeManager  # noqa: E402
from orvyx.editor.ui.common.icons import resolve_icon_name  # noqa: E402

COMMON = Path(__file__).parent.parent / "orvyx" / "editor" / "ui" / "common"


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


# ── IconProvider ──────────────────────────────────────────────────────────────

def test_toutes_les_icones_semantiques_existent(qapp):
    import qtawesome as qta
    for name, qta_name in ICONS.items():
        assert not qta.icon(qta_name).isNull(), (name, qta_name)


def test_noms_d_icone():
    assert resolve_icon_name("file.save") == "fa5s.save"
    assert resolve_icon_name("fa5s.anchor") == "fa5s.anchor"     # nom brut toléré
    with pytest.raises(KeyError):
        resolve_icon_name("file.sauve")                           # faute de frappe


def test_icone_coloree_par_role_et_mise_en_cache(qapp):
    couleurs = {"text": "#ffffff", "accent": "#ff0000", "text.dim": "#808080"}
    icons = IconProvider(lambda role: couleurs[role])
    a = icons.get("file.save")
    assert isinstance(a, QIcon) and not a.isNull()
    assert icons.get("file.save") is a                            # cache
    assert icons.get("file.save", "accent") is not a              # autre couleur
    couleurs["text"] = "#000000"                                  # thème changé
    assert icons.get("file.save") is not a
    px = icons.pixmap("run", 16)
    assert px.width() == 16 * px.devicePixelRatio() or px.width() == 16


def test_icone_suit_le_theme(qapp):
    tm = ThemeManager()
    tm.set_theme("dracula")
    sombre = tm.get_icon("file.save").pixmap(16, 16).toImage()
    tm.set_theme("github_light")
    clair = tm.get_icon("file.save").pixmap(16, 16).toImage()
    assert sombre != clair


# ── FontProvider ──────────────────────────────────────────────────────────────

def test_polices_par_role(qapp):
    fonts = FontProvider()
    fonts.set_ui_size("very_big")
    assert fonts.get("ui").pointSize() == 16 == fonts.ui_size
    assert fonts.get("ui.small").pointSize() == 14
    assert fonts.get("title").bold() and fonts.get("title").pointSize() == 19
    fonts.set_code_font("DejaVu Sans Mono", 13)
    code = fonts.get("code")
    assert (code.family(), code.pointSize(), code.fixedPitch()) == ("DejaVu Sans Mono", 13, True)
    assert code.styleHint() == QFont.StyleHint.TypeWriter
    fonts.set_code_font(None, None)                                # réglages absents
    assert (fonts.get("code").family(), fonts.get("code").pointSize()) == ("Monospace", 11)
    with pytest.raises(KeyError):
        fonts.get("titre")
    fonts.set_ui_size("normal")


def test_police_renvoyee_est_une_copie(qapp):
    fonts = FontProvider()
    f = fonts.get("code")
    f.setPointSize(40)
    assert fonts.get("code").pointSize() == 11


def test_theme_manager_relaie_les_providers(qapp):
    tm = ThemeManager()
    recus = []
    tm.fonts_changed.connect(lambda: recus.append(1))
    tm.set_code_font("Courier", 12)
    tm.fonts.set_ui_size("normal")
    assert len(recus) == 2
    assert tm.get_font("code").family() == "Courier"
    tm.set_ui_font_size("normal")


# ── Règles du Design System ───────────────────────────────────────────────────

# Seul theme_manager.py manipule des couleurs concrètes.
_COULEUR_EN_DUR = re.compile(r"QColor\(|#[0-9a-fA-F]{6}\b|\brgba?\(\s*\d")
_QTAWESOME_DIRECT = re.compile(r"\bqta\.icon\(|import qtawesome")


@pytest.mark.parametrize("path", sorted(p.name for p in COMMON.glob("*.py")))
def test_aucune_couleur_en_dur_dans_le_design_system(path):
    if path == "theme_manager.py":
        pytest.skip("source des couleurs")
    code = (COMMON / path).read_text()
    assert not _COULEUR_EN_DUR.findall(code), path


@pytest.mark.parametrize("path", sorted(p.name for p in COMMON.glob("*.py")))
def test_icones_uniquement_via_icon_provider(path):
    if path == "icons.py":
        pytest.skip("le provider lui-même")
    assert not _QTAWESOME_DIRECT.findall((COMMON / path).read_text()), path


# ── CodEd applique la police des réglages ─────────────────────────────────────

def test_coded_suit_la_police_des_reglages(qapp, tmp_path, monkeypatch):
    import json
    from orvyx.editor.app import OrvyxApp
    from orvyx.editor.backend import paths
    from orvyx.editor.ui.tabs.code_editor.widgets.code_editor import CodeEditor
    fichier = tmp_path / "settings.json"
    monkeypatch.setattr(paths, "SETTINGS_FILE", fichier)
    # ancien format de fichier (avant SettingsManager) : migré à la lecture
    fichier.write_text(json.dumps({"codEd_font": "DejaVu Sans Mono", "codEd_font_size": 15}))
    app = OrvyxApp([])
    editor = CodeEditor(app)
    assert (editor.font().family(), editor.font().pointSize()) == ("DejaVu Sans Mono", 15)
    marge = editor.line_number_area_width()
    app.set_code_font("DejaVu Sans Mono", 24)                    # bouton Enregistrer des réglages
    assert editor.font().pointSize() == 24
    assert editor.line_number_area_width() > marge               # gouttière recalculée
    assert json.loads(fichier.read_text())["coded.font_size"] == 24
    app.set_code_font("Monospace", 11)
