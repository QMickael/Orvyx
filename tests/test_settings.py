"""SettingsManager, LanguageManager, dialogue des réglages (Sprint 2, ticket 2.1)."""
import json

import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication  # noqa: E402

from orvyx.editor.backend.settings import FORMAT_VERSION, LEGACY_KEYS, SettingsManager  # noqa: E402

# Fichier réel d'un utilisateur, au format d'avant le SettingsManager
FICHIER_V1 = {
    "language": "fr", "theme": "dracula", "ui_font_size": "normal", "project_dir": "",
    "autosave": True, "autosave_interval": 5, "tile_size": 32, "show_grid": True,
    "grid_color": "#444444", "codEd_font": "DejaVu Sans Mono", "codEd_font_size": 13,
    "codEd_tab_size": 4, "codEd_line_numbers": True, "codEd_syntax_highlight": True,
}


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def fichier(tmp_path):
    return tmp_path / "settings.json"


def _ecrire(path, data):
    path.write_text(json.dumps(data), encoding="utf-8")


# ── Valeurs par défaut, lecture, écriture ─────────────────────────────────────

def test_valeurs_par_defaut_sans_fichier(fichier):
    s = SettingsManager(fichier)
    assert s.get("ui.language") == "en"
    assert s.get("ui.theme") == "dracula"
    assert s.get("coded.font_size") == 11          # une seule valeur par défaut (11, pas 13)
    assert not fichier.exists()                    # lire ne crée pas le fichier


def test_set_enregistre_et_relit(fichier):
    s = SettingsManager(fichier)
    s.set("ui.theme", "nord")
    data = json.loads(fichier.read_text())
    assert data["ui.theme"] == "nord" and data["version"] == FORMAT_VERSION
    assert SettingsManager(fichier).get("ui.theme") == "nord"


def test_cle_inconnue(fichier):
    s = SettingsManager(fichier)
    with pytest.raises(KeyError):
        s.get("ui.themme")
    with pytest.raises(KeyError):
        s.set("ui.themme", "nord")


@pytest.mark.parametrize("cle, valeur", [
    ("ui.language", "xx"),                 # hors liste
    ("ui.theme", 3),                       # mauvais type
    ("coded.font_size", "12"),             # chaîne au lieu d'entier
    ("coded.font_size", True),             # bool n'est pas un entier ici
    ("coded.font_size", 200),              # hors bornes
    ("tilemap.tile_size", 48),             # hors liste
    ("coded.line_numbers", 1),             # entier au lieu de bool
])
def test_valeurs_invalides_refusees(fichier, cle, valeur):
    s = SettingsManager(fichier)
    avant = s.get(cle)
    with pytest.raises(ValueError):
        s.set(cle, valeur)
    assert s.get(cle) == avant


def test_ancien_nom_de_theme_normalise(fichier):
    s = SettingsManager(fichier)
    s.set("ui.theme", "light")
    assert s.get("ui.theme") == "github_light"


def test_update_tout_ou_rien(fichier):
    s = SettingsManager(fichier)
    with pytest.raises(ValueError):
        s.update({"ui.theme": "nord", "coded.font_size": -1})
    assert s.get("ui.theme") == "dracula"          # rien n'a changé
    assert not fichier.exists()


def test_update_une_seule_ecriture(fichier, monkeypatch):
    s = SettingsManager(fichier)
    ecritures = []
    monkeypatch.setattr(s, "save", lambda: ecritures.append(1))
    modifies = s.update({"ui.theme": "nord", "ui.language": "fr", "coded.font_size": 11})
    assert modifies == ["ui.theme", "ui.language"]  # font_size inchangé
    assert ecritures == [1]


def test_signal_seulement_si_la_valeur_change(fichier, qapp):
    s = SettingsManager(fichier)
    recus = []
    s.changed.connect(lambda k, v: recus.append((k, v)))
    s.set("ui.theme", "dracula")                    # inchangé
    s.set("ui.theme", "nord")
    s.update({"ui.theme": "nord", "coded.font": "Courier"})
    assert recus == [("ui.theme", "nord"), ("coded.font", "Courier")]


def test_reset(fichier):
    s = SettingsManager(fichier)
    s.set("coded.tab_size", 2)
    s.reset("coded.tab_size")
    assert s.get("coded.tab_size") == 4


# ── Fichier : migration, robustesse ───────────────────────────────────────────

def test_migration_du_format_1(fichier):
    _ecrire(fichier, FICHIER_V1)
    s = SettingsManager(fichier)
    assert s.get("ui.language") == "fr"
    assert s.get("coded.font") == "DejaVu Sans Mono"
    assert s.get("coded.font_size") == 13
    assert s.get("project.autosave_min") == 5
    s.save()
    data = json.loads(fichier.read_text())
    assert not set(LEGACY_KEYS) & set(data)         # plus d'anciens noms
    assert data["coded.font_size"] == 13


def test_toutes_les_anciennes_cles_ont_une_destination():
    s = SettingsManager("/nonexistent/settings.json")
    assert set(LEGACY_KEYS.values()) <= set(s.keys())
    assert set(LEGACY_KEYS) == set(FICHIER_V1)


def test_cles_inconnues_conservees(fichier):
    _ecrire(fichier, {"ui.theme": "nord", "plugin.truc": [1, 2]})
    s = SettingsManager(fichier)
    s.set("ui.language", "fr")
    data = json.loads(fichier.read_text())
    assert data["plugin.truc"] == [1, 2] and data["ui.theme"] == "nord"


def test_valeur_invalide_dans_le_fichier_remplacee_par_defaut(fichier):
    _ecrire(fichier, {"ui.language": "klingon", "coded.font_size": "grand", "ui.theme": "nord"})
    s = SettingsManager(fichier)
    assert s.get("ui.language") == "en"
    assert s.get("coded.font_size") == 11
    assert s.get("ui.theme") == "nord"


@pytest.mark.parametrize("contenu", ["{pas du json", "[1, 2]", ""])
def test_fichier_corrompu(fichier, contenu):
    fichier.write_text(contenu)
    s = SettingsManager(fichier)
    assert s.get("ui.theme") == "dracula"


def test_ecriture_atomique_sans_fichier_temporaire(fichier):
    s = SettingsManager(fichier)
    s.set("ui.theme", "nord")
    assert [p.name for p in fichier.parent.iterdir()] == ["settings.json"]


def test_ecriture_echouee_garde_l_ancien_fichier(fichier, monkeypatch):
    s = SettingsManager(fichier)
    s.set("ui.theme", "nord")
    def plante(*a, **k):
        raise OSError("disque plein")
    # Échec en plein milieu de l'écriture : le fichier temporaire existe déjà
    monkeypatch.setattr("orvyx.core.fileio.os.fsync", plante)
    with pytest.raises(OSError):
        s.set("ui.theme", "monokai")
    assert json.loads(fichier.read_text())["ui.theme"] == "nord"
    assert [p.name for p in fichier.parent.iterdir()] == ["settings.json"]


# ── Application : un réglage modifié est appliqué ─────────────────────────────

@pytest.fixture
def app(qapp, fichier, monkeypatch):
    from orvyx.editor.app import OrvyxApp
    from orvyx.editor.backend import paths
    monkeypatch.setattr(paths, "SETTINGS_FILE", fichier)
    _ecrire(fichier, FICHIER_V1)
    a = OrvyxApp([])
    yield a
    a.language.set_language("en")
    a.theme.set_theme("dracula")
    a.theme.set_code_font("Monospace", 11)


def test_app_demarre_avec_les_reglages_du_fichier(app):
    assert app.language.language == "fr"
    assert app.theme.get_font("code").pointSize() == 13


def test_app_applique_les_reglages_modifies(app):
    recus = []
    app.signals.theme_changed.connect(recus.append)
    app.signals.language_changed.connect(recus.append)
    app.settings.update({"ui.theme": "nord", "ui.language": "en", "coded.font_size": 20})
    assert app.current_theme == "nord"
    assert app.language.language == "en"
    assert app.theme.get_font("code").pointSize() == 20
    assert recus == ["nord", "en"]


def test_raccourcis_de_l_app_enregistrent(app, fichier):
    app.set_theme("light")
    app.set_language("en")
    app.set_ui_font_size("big")
    data = json.loads(fichier.read_text())
    assert (data["ui.theme"], data["ui.language"], data["ui.font_size"]) == \
        ("github_light", "en", "big")
    assert app.theme.get_font("ui").pointSize() == 13
    app.set_ui_font_size("normal")


# ── Dialogue des réglages ─────────────────────────────────────────────────────

def test_dialogue_affiche_les_reglages(app):
    from orvyx.editor.ui.dialogs.settings_dialog import OrvyxSettingsDialog
    dlg = OrvyxSettingsDialog(app)
    valeurs = dlg.values()
    for cle, valeur in valeurs.items():
        if cle != "coded.font":                     # QFontComboBox peut substituer la famille
            assert valeur == app.settings.get(cle), cle
    assert dlg.fields["coded.font_size"].widget.suffix() == " pt"
    assert "files.last_dirs" not in valeurs and "project.recent" not in valeurs  # internes


def test_dialogue_enregistrer(app, fichier):
    from orvyx.editor.ui.dialogs.settings_dialog import OrvyxSettingsDialog
    dlg = OrvyxSettingsDialog(app)
    dlg.fields["ui.theme"].set_value("nord")
    dlg.fields["ui.language"].set_value("en")
    dlg.fields["coded.font_size"].set_value(17)
    dlg.fields["coded.tab_size"].set_value(2)
    dlg._on_save()
    assert app.current_theme == "nord" and app.language.language == "en"
    assert app.theme.get_font("code").pointSize() == 17
    data = json.loads(fichier.read_text())
    assert data["coded.tab_size"] == 2 and data["ui.theme"] == "nord"


def test_dialogue_annuler_ne_change_rien(app, fichier):
    from orvyx.editor.ui.dialogs.settings_dialog import OrvyxSettingsDialog
    avant = fichier.read_text()
    dlg = OrvyxSettingsDialog(app)
    dlg.fields["ui.theme"].set_value("nord")
    dlg.reject()
    assert app.current_theme == "dracula" and fichier.read_text() == avant


# ── Réglages branchés : CodEd, TileMapEd ──────────────────────────────────────

def _taper_tab(editor):
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtCore import QEvent
    editor.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Tab, Qt.KeyboardModifier.NoModifier))


def test_coded_taille_de_tabulation(app):
    from PySide6.QtGui import QTextCursor
    from orvyx.editor.ui.tabs.code_editor.widgets.code_editor import CodeEditor
    app.settings.set("coded.tab_size", 2)
    ed = CodeEditor(app)
    _taper_tab(ed)
    assert ed.toPlainText() == "  "
    app.settings.set("coded.tab_size", 3)                        # à chaud
    _taper_tab(ed)
    assert ed.toPlainText() == "     "
    assert ed.tabStopDistance() == ed.fontMetrics().horizontalAdvance(" ") * 3
    # Indentation / désindentation d'un bloc
    ed.setPlainText("a\nb")
    c = ed.textCursor()
    c.select(QTextCursor.SelectionType.Document)
    ed.setTextCursor(c)
    _taper_tab(ed)
    assert ed.toPlainText() == "   a\n   b"
    ed._indent_lines(ed.textCursor(), False)
    assert ed.toPlainText() == "a\nb"


def test_coded_numeros_de_ligne(app):
    from orvyx.editor.ui.tabs.code_editor.widgets.code_editor import CodeEditor
    ed = CodeEditor(app)
    assert ed.line_number_area_width() > 0 and not ed._gutter.isHidden()
    app.settings.set("coded.line_numbers", False)
    assert ed.line_number_area_width() == 0 and ed._gutter.isHidden()
    assert ed.viewportMargins().left() == 0
    app.settings.set("coded.line_numbers", True)
    assert ed.line_number_area_width() > 0 and not ed._gutter.isHidden()


def test_coded_coloration_syntaxique(app):
    from orvyx.editor.ui.tabs.code_editor.widgets.code_editor import CodeEditor
    ed = CodeEditor(app)
    ed.enable_python_highlight()
    assert ed._highlighter is not None
    app.settings.set("coded.syntax_highlight", False)
    assert ed._highlighter is None
    app.settings.set("coded.syntax_highlight", True)
    assert ed._highlighter is not None
    ed.disable_highlight()                                       # fichier non Python
    assert ed._highlighter is None
    app.settings.set("coded.syntax_highlight", False)
    app.settings.set("coded.syntax_highlight", True)
    assert ed._highlighter is None                               # reste non coloré


def test_coded_coloration_desactivee_des_l_ouverture(app):
    from orvyx.editor.ui.tabs.code_editor.widgets.code_editor import CodeEditor
    app.settings.set("coded.syntax_highlight", False)
    ed = CodeEditor(app)
    ed.enable_python_highlight()
    assert ed._highlighter is None
    app.settings.set("coded.syntax_highlight", True)


def test_tilemap_nouvelle_carte_preremplie_avec_la_taille_de_tuile(app):
    from orvyx.editor.ui.tabs.tilemap_editor.tilemap_editor_tab import NewMapDialog
    assert app.settings.get("tilemap.tile_size") == 32            # fichier de l'utilisateur
    data = NewMapDialog(tile_size=app.settings.get("tilemap.tile_size")).get_data()
    assert (data["tile_width"], data["tile_height"]) == (32, 32)
    assert NewMapDialog().get_data()["tile_width"] == 16


def test_taille_de_tuile_par_defaut_inchangee(fichier):
    assert SettingsManager(fichier).get("tilemap.tile_size") == 16


def test_sauvegarde_auto_reglable_et_desactivee_par_defaut(app, fichier):
    from orvyx.editor.ui.dialogs.settings_dialog import OrvyxSettingsDialog
    assert app.settings.default("project.autosave") is False
    dlg = OrvyxSettingsDialog(app)
    intervalle = dlg.fields["project.autosave_min"].widget
    dlg.fields["project.autosave"].set_value(False)
    assert not intervalle.isEnabled()                         # grisé : dépend de la case
    dlg.fields["project.autosave"].set_value(True)
    dlg.fields["project.autosave_min"].set_value(12)
    assert intervalle.isEnabled()
    dlg._on_save()
    data = json.loads(fichier.read_text())
    assert (data["project.autosave"], data["project.autosave_min"]) == (True, 12)


def test_ancienne_sauvegarde_auto_par_defaut_oubliee(tmp_path):
    """Avant le format 4, « project.autosave » valait vrai sans jamais avoir été choisi."""
    f = tmp_path / "settings.json"
    f.write_text(json.dumps({"version": 3, "project.autosave": True, "project.autosave_min": 9}))
    s = SettingsManager(f)
    assert s.get("project.autosave") is False and s.get("project.autosave_min") == 9


def test_valeurs_par_defaut_d_une_section(app):
    from orvyx.editor.ui.dialogs.settings_dialog import OrvyxSettingsDialog
    dlg = OrvyxSettingsDialog(app)
    dlg.fields["coded.tab_size"].set_value(2)
    dlg.fields["ui.theme"].set_value("nord")
    dlg.show_section("coded")
    dlg.restore_defaults()
    assert dlg.values()["coded.tab_size"] == 4 and dlg.values()["ui.theme"] == "nord"


def test_chaque_reglage_affiche_a_un_libelle_traduit(app):
    from orvyx.editor.backend.settings import SECTIONS
    from orvyx.editor.i18n import translate
    app.set_language("fr")
    try:
        for cle, reglage in app.settings.schema.items():
            if not reglage.section:
                continue
            assert reglage.section in SECTIONS and reglage.label, cle
            assert translate("Settings", reglage.label) != reglage.label, cle
            if reglage.tooltip:
                assert translate("Settings", reglage.tooltip) != reglage.tooltip, cle
            if reglage.requires:
                assert app.settings.schema[reglage.requires].section == reglage.section, cle
    finally:
        app.set_language("en")


# ── Langue du système ─────────────────────────────────────────────────────────

@pytest.mark.parametrize("env, attendu", [
    ({"LANGUAGE": "", "LANG": "de_DE.UTF-8"}, "de"),
    ({"LANGUAGE": "it:en", "LANG": "fr_FR.UTF-8"}, "it"),         # LANGUAGE d'abord
    ({"LANGUAGE": "pt_BR:es", "LANG": ""}, "es"),                 # la première proposée
    ({"LANGUAGE": "", "LC_ALL": "es_ES.UTF-8", "LANG": "fr_FR"}, "es"),
    ({"LANGUAGE": "", "LANG": "ja_JP.UTF-8"}, "en"),              # non proposée : anglais
    ({"LANGUAGE": "", "LANG": "C.UTF-8"}, "en"),
])
def test_langue_du_systeme_au_premier_lancement(fichier, monkeypatch, env, attendu):
    for nom in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        monkeypatch.delenv(nom, raising=False)
    for nom, valeur in env.items():
        monkeypatch.setenv(nom, valeur)
    s = SettingsManager(fichier)
    assert s.get("ui.language") == attendu
    assert s.default("ui.language") == attendu                     # « Valeurs par défaut » aussi


def test_la_langue_choisie_l_emporte_sur_le_systeme(fichier, monkeypatch):
    _ecrire(fichier, {"ui.language": "fr"})
    monkeypatch.setenv("LANGUAGE", "de")
    assert SettingsManager(fichier).get("ui.language") == "fr"
