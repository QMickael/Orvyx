"""Cohérence croisée des éditeurs (Sprint 6, ticket 6.1 ; LangEd : ticket 8.7).

Les règles communes (Design System, barres d'outils, menus) sont vérifiées
ici une fois pour toutes, sur tous les fichiers de chaque éditeur, y compris
ses sous-dossiers.
"""
import re
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

RACINE = Path(__file__).resolve().parent.parent
UI = RACINE / "orvyx" / "editor" / "ui"
EDITEURS = ("code_editor", "scene_editor", "sprite_editor", "tilemap_editor", "language_editor",
            "screen_editor", "logic_editor")


def _sources(dossier: Path) -> dict[str, str]:
    return {str(p.relative_to(dossier)): p.read_text(encoding="utf-8")
            for p in sorted(dossier.rglob("*.py"))}


def _ecarts(motif: re.Pattern, dossier: Path) -> dict[str, list[str]]:
    return {nom: motif.findall(src) for nom, src in _sources(dossier).items() if motif.search(src)}


COULEUR_EN_DUR = re.compile(r"""["']#[0-9a-fA-F]{3,8}\b|QColor\(\s*\d|rgba?\(\s*\d""")
ANCIENNE_API = re.compile(r"orvyx\.editor\.ui\.theme\b|get_editor_theme|get_outline_theme|"
                          r"get_sprited_theme|get_chrome_colors|icon_color|text_color\(|"
                          r"is_dark_theme|current_theme|import qtawesome|qta\.")
#: Composants que le Design System fournit déjà (common/)
COMPOSANT_RECREE = re.compile(r"\bQ(ToolBar|StatusBar|DockWidget)\(")
#: Tailles, marges, espacements et icônes : Metrics et Spacing (les largeurs
#: minimales des panneaux et des textes, propres à leur contenu, restent libres)
TAILLE_EN_DUR = re.compile(r"setFixed(?:Size|Height)\(\s*\d|setContentsMargins\([^)]*\b[1-9]|"
                           r"setSpacing\(\s*[1-9]|setIconSize\(QSize\(\s*\d")
#: Actions de menu : BaseEditorTab.add_menu_action, ou les actions de la barre
ACTION_DIRECTE = re.compile(r"\bQAction\(")


# ── Sources : tous les fichiers, sous-dossiers compris ───────────────────────

@pytest.mark.parametrize("editeur", EDITEURS)
def test_aucune_couleur_en_dur(editeur):
    assert _ecarts(COULEUR_EN_DUR, UI / "tabs" / editeur) == {}


@pytest.mark.parametrize("editeur", EDITEURS)
def test_ni_ancienne_api_de_theme_ni_qtawesome_direct(editeur):
    assert _ecarts(ANCIENNE_API, UI / "tabs" / editeur) == {}


@pytest.mark.parametrize("editeur", EDITEURS)
def test_composants_du_design_system(editeur):
    assert _ecarts(COMPOSANT_RECREE, UI / "tabs" / editeur) == {}


@pytest.mark.parametrize("editeur", EDITEURS)
def test_tailles_par_metrics_et_spacing(editeur):
    assert _ecarts(TAILLE_EN_DUR, UI / "tabs" / editeur) == {}


@pytest.mark.parametrize("editeur", EDITEURS)
def test_actions_de_menu_par_base_editor_tab(editeur):
    assert _ecarts(ACTION_DIRECTE, UI / "tabs" / editeur) == {}


def test_hors_editeurs_ni_couleur_en_dur_ni_ancienne_api():
    """Fenêtre, lanceur et dialogues suivent les mêmes règles."""
    for dossier in (UI / "dialogs", UI / "launcher"):
        assert _ecarts(COULEUR_EN_DUR, dossier) == {}
        assert _ecarts(ANCIENNE_API, dossier) == {}
    for fichier in ("main_window.py", "sidebar.py", "window_session.py", "theme.py"):
        src = (UI / fichier).read_text(encoding="utf-8")
        assert not COULEUR_EN_DUR.findall(src), fichier


# ── Onglets : mêmes actions, mêmes raccourcis ────────────────────────────────

@pytest.fixture
def app(tmp_path, monkeypatch):
    QApplication.instance() or QApplication([])
    from orvyx.editor.app import OrvyxApp
    from orvyx.editor.backend import paths
    monkeypatch.setattr(paths, "SETTINGS_FILE", tmp_path / "config" / "settings.json")
    a = OrvyxApp([])
    yield a
    a.set_language("en")


def _onglet(app, editeur):
    from orvyx.editor.ui.tabs.code_editor.code_editor_tab import CodeEditorTab
    from orvyx.editor.ui.tabs.language_editor.language_editor_tab import LanguageEditorTab
    from orvyx.editor.ui.tabs.logic_editor.logic_editor_tab import LogicEditorTab
    from orvyx.editor.ui.tabs.scene_editor.scene_editor_tab import SceneEditorTab
    from orvyx.editor.ui.tabs.screen_editor.screen_editor_tab import ScreenEditorTab
    from orvyx.editor.ui.tabs.sprite_editor.sprite_editor_tab import SpriteEditorTab
    from orvyx.editor.ui.tabs.tilemap_editor.tilemap_editor_tab import TilemapEditorTab
    classe = {"code_editor": CodeEditorTab, "scene_editor": SceneEditorTab,
              "sprite_editor": SpriteEditorTab, "tilemap_editor": TilemapEditorTab,
              "language_editor": LanguageEditorTab, "screen_editor": ScreenEditorTab,
              "logic_editor": LogicEditorTab}[editeur]
    return classe(app)


@pytest.fixture(params=EDITEURS)
def onglet(request, app):
    t = _onglet(app, request.param)
    yield request.param, t
    if hasattr(t, "_preview_win"):
        t._preview_win.hide()
    t.shutdown()
    t.deleteLater()


ACTIONS_COMMUNES = {"file.new": "Ctrl+N", "file.open": "Ctrl+O", "file.save": "Ctrl+S",
                    "edit.undo": "Ctrl+Z", "edit.redo": "Ctrl+Y"}
#: Éditeurs à canevas : zoom 1:1 et ajusté dans la barre, ± au menu Vue
ZOOM = {"zoom.actual": "Ctrl+1", "zoom.fit": "Ctrl+0"}


def test_actions_communes_de_la_barre(onglet):
    editeur, t = onglet
    attendues = dict(ACTIONS_COMMUNES)
    if editeur not in ("code_editor", "language_editor"):      # sans canevas
        attendues.update(ZOOM)
    ids = set(t._toolbar.action_ids())
    assert set(attendues) <= ids
    for action_id, raccourci in attendues.items():
        assert t._toolbar.action(action_id).shortcut().toString() == raccourci, action_id
    assert not {"zoom.in", "zoom.out"} & ids


def test_menus_fichier_et_edition(onglet):
    _, t = onglet
    entrees = t.menu_bar.actions()            # garder la liste en vie (wrappers PySide)
    menus = [a.menu() for a in entrees if a.menu()]
    premier, actions = menus[0].actions(), {a for m in menus for a in m.actions()}
    for action_id in ("file.new", "file.open", "file.save"):
        assert t._toolbar.action(action_id) in premier, action_id
    for action_id in ("edit.undo", "edit.redo"):
        assert t._toolbar.action(action_id) in actions, action_id


def test_changer_de_langue_ne_double_pas_les_raccourcis(app, onglet):
    _, t = onglet
    avant = len(t.actions())
    app.set_language("fr")
    app.set_language("en")
    assert len(t.actions()) == avant
    raccourcis = [a.shortcut().toString() for a in t.actions() if not a.shortcut().isEmpty()]
    assert len(raccourcis) == len(set(raccourcis)), sorted(raccourcis)


# ── « Enregistrer sous » : commande standard des quatre éditeurs ─────────────

def _enregistrer_sous(t):
    from PySide6.QtGui import QKeySequence
    entrees = t.menu_bar.actions()
    premier = [a.menu() for a in entrees if a.menu()][0].actions()
    return next(a for a in premier if a.shortcut() == QKeySequence("Ctrl+Shift+S"))


def test_enregistrer_sous_passe_par_la_commande(app, onglet, monkeypatch):
    _, t = onglet
    appels = []
    monkeypatch.setattr(t, "save_document_as", lambda: appels.append("save_as"))
    _enregistrer_sous(t).trigger()
    assert appels == ["save_as"]


def _choisir(app, monkeypatch, chemin):
    monkeypatch.setattr(app.file_manager, "save_file", lambda *a, **k: str(chemin))


def test_scened_enregistrer_sous_puis_enregistrer(app, tmp_path, monkeypatch):
    from orvyx.core.scene import SceneDocument
    t = _onglet(app, "scene_editor")
    t._doc = SceneDocument.from_template("Empty", width=64, height=64)
    _choisir(app, monkeypatch, tmp_path / "niveau2.scene")
    t.save_document_as()
    assert (tmp_path / "niveau2.scene").is_file() and t._doc.name == "niveau2"
    monkeypatch.setattr(app.file_manager, "save_file", lambda *a, **k: pytest.fail("dialogue"))
    t._doc.name = "autre"                    # le fichier ne suit pas le nom affiché
    t.save_document()
    assert SceneDocument.load(tmp_path / "niveau2.scene").name == "autre"
    assert not (tmp_path / "autre.scene").exists()
    t.shutdown()
    t.deleteLater()


def test_sprited_enregistrer_n_ouvre_le_dialogue_qu_une_fois(app, tmp_path, monkeypatch):
    t = _onglet(app, "sprite_editor")
    _choisir(app, monkeypatch, tmp_path / "a.png")
    t.save_document()
    assert (tmp_path / "a.png").is_file()
    monkeypatch.setattr(app.file_manager, "save_file", lambda *a, **k: pytest.fail("dialogue"))
    t.save_document()
    _choisir(app, monkeypatch, tmp_path / "b.png")
    t.save_document_as()
    assert (tmp_path / "b.png").is_file() and t._current_path == str(tmp_path / "b.png")
    t._preview_win.hide()
    t.shutdown()
    t.deleteLater()


def test_tilemaped_enregistrer_sous(app, tmp_path, monkeypatch):
    from orvyx.core.tilemap import TilemapDocument
    t = _onglet(app, "tilemap_editor")
    t._load_doc(TilemapDocument(width=4, height=4, tile_width=16, tile_height=16))
    _choisir(app, monkeypatch, tmp_path / "carte")
    t.save_document_as()
    assert (tmp_path / "carte.tmj").is_file() and t._doc.path == tmp_path / "carte.tmj"
    t.shutdown()
    t.deleteLater()


def test_coded_enregistrer_sous_deplace_l_onglet(app, tmp_path, monkeypatch):
    t = _onglet(app, "code_editor")
    ancien = tmp_path / "a.py"
    ancien.write_text("x = 1\n")
    t.docs.open(str(ancien))
    _choisir(app, monkeypatch, tmp_path / "b.py")
    t.save_document_as()
    assert (tmp_path / "b.py").read_text() == "x = 1\n"
    assert str(tmp_path / "b.py") in t.docs.path_to_tab and str(ancien) not in t.docs.path_to_tab
    # un fichier déjà ouvert dans un autre onglet n'est pas écrasé
    monkeypatch.setattr("orvyx.editor.ui.tabs.code_editor.documents.QMessageBox.warning",
                        lambda *a, **k: None)
    autre = tmp_path / "c.py"
    autre.write_text("y = 2\n")
    t.docs.open(str(autre))
    t.save_document_as()                     # vers b.py, déjà ouvert
    assert (tmp_path / "b.py").read_text() == "x = 1\n"
    t.shutdown()
    t.deleteLater()
