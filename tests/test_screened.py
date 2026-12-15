"""Ticket 9.8 : ScreenEd, l'éditeur visuel des menus (sixième onglet)."""

import json
import shutil
from pathlib import Path

import pytest
from pyglet.window import key
from test_runtime_dialog import _engine, _projet, _tape, _tick

from orvyx.editor.backend.menu_document import MenuDocument, menu_names
from orvyx.runtime import menus

DEMO = Path.home() / "Bureau" / "demo_rpg"


@pytest.fixture
def app(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from orvyx.editor.app import OrvyxApp
    from orvyx.editor.backend import paths
    monkeypatch.setattr(paths, "SETTINGS_FILE", tmp_path / "config" / "settings.json")
    a = OrvyxApp([])
    yield a
    a.project_manager.close() if a.project_manager.is_open else None
    a.set_language("en")


@pytest.fixture
def tab(app):
    from orvyx.editor.ui.tabs.screen_editor.screen_editor_tab import ScreenEditorTab
    t = ScreenEditorTab(app)
    t.resize(1300, 800)
    yield t
    t.shutdown()
    t.deleteLater()


def _ouvrir(app, tab, root):
    assert app.project_manager.open(str(root))
    assert tab.document is not None and tab.document.name == "title"
    return tab.document


# --- document -------------------------------------------------------------------------

def test_document_d_un_menu(tmp_path):
    root = _projet(tmp_path)
    assert menu_names(root) == ["title", "pause", "options", "controls", "inventory", "quests", "scores", "shop",
                               "build", "defeat"]
    doc = MenuDocument.open(root, "pause")
    assert doc.is_default and doc.data == menus.DEFAULT_MENUS["pause"] and not doc.modified
    with pytest.raises(ValueError):
        MenuDocument.open(root, "../hors")
    i = doc.add_element("button", 0, text="Aide")
    assert i == 1 and doc.elements[1]["text"] == "Aide" and doc.modified
    assert doc.duplicate_element(1) == 2 and "id" not in doc.elements[2]
    assert doc.move_element(2, -2) == 0
    doc.remove_element(0)
    for x in (10, 20, 30):                                 # un glissement : une annulation
        doc.set_position(1, "top", x, 5, merge=True)
    doc.end_merge()
    assert doc.elements[1] == {**doc.elements[1], "anchor": "top", "x": 30, "y": 5}
    assert doc.undo() and "anchor" not in doc.elements[1]
    assert doc.redo() and doc.elements[1]["x"] == 30
    doc.save()
    assert not doc.is_default and not doc.modified
    assert menu_names(root) == ["title", "pause", "options", "controls", "inventory", "quests", "scores", "shop",
                               "build", "defeat"]
    assert json.loads((root / "menus" / "pause.json").read_text())["elements"][1]["x"] == 30
    assert MenuDocument.open(root, "pause").data == doc.data


def test_ordre_de_navigation(tmp_path):
    doc = MenuDocument.open(_projet(tmp_path), "options")
    nav = doc.navigation()
    assert nav == [1, 2, 3, 4, 5, 6, 7]
    doc.move_in_navigation(7, -6)                          # « Retour » en premier
    assert doc.navigation() == [7, 1, 2, 3, 4, 5, 6]
    assert [doc.elements[i].get("order") for i in (7, 1, 2)] == [1, 2, 3]
    doc.move_in_navigation(7, 6)                           # à sa place : plus de « order »
    assert doc.navigation() == nav and all("order" not in e for e in doc.elements)


# --- moteur : aperçu d'un menu ----------------------------------------------------------

def test_le_jeu_peut_demarrer_sur_un_menu(tmp_path, monkeypatch):
    from orvyx.runtime.engine import START_MENU_ENV
    root = _projet(tmp_path, titre=True)
    monkeypatch.setenv(START_MENU_ENV, "options")
    engine = _engine(root)
    _tick(engine)
    assert engine.screens.names == ["game", "options"]
    assert engine.ui.menu_lines[-1] == "Retour"
    _tape(engine, key.BACKSPACE)
    assert engine.screens.names == ["game"]                 # pas de menu titre derrière


# --- onglet -------------------------------------------------------------------------

def test_l_onglet_est_le_sixieme(app):
    from orvyx.editor.ui.main_window import TAB_TITLES
    assert TAB_TITLES[5] == "ScreenEd"


def test_palette_inspecteur_et_zone_de_placement(app, tab, tmp_path):
    root = _projet(tmp_path, titre=True)
    doc = _ouvrir(app, tab, root)
    assert [tab.menus_list.item(i).text() for i in range(10)] == [
        "title (engine)", "pause (engine)", "options (engine)", "controls (engine)",
        "inventory (engine)",
        "quests (engine)", "scores (engine)", "shop (engine)", "build (engine)",
        "defeat (engine)"]
    # Tout est montré, même « Continuer » (affiché en jeu s'il y a une sauvegarde).
    assert [p.label for p in tab.canvas.placed][:3] == ["Jeu", "Continuer", "Nouvelle partie"]
    tab.select(2)                                            # « Nouvelle partie »
    i = tab.add_element("text")
    assert i == 3 and tab.current == 3
    texte = tab.inspector.fields["text"]
    texte.setText("Bonjour")
    texte.editingFinished.emit()
    assert doc.elements[3]["text"] == "Bonjour"
    tab.inspector.fields["size"].setText("28")
    tab.inspector.fields["size"].editingFinished.emit()
    tab.inspector.fields["color"].changed.emit("#ff0000")
    assert doc.elements[3]["size"] == 28 and doc.elements[3]["color"] == "#ff0000"
    ancre = tab.inspector.fields["anchor"]
    ancre.setCurrentIndex(ancre.findData("bottom_right"))
    ancre.activated.emit(ancre.currentIndex())
    tab.inspector.fields["x"].setText("-10")
    tab.inspector.fields["x"].editingFinished.emit()
    tab.inspector.fields["y"].setText("-5%")
    tab.inspector.fields["y"].editingFinished.emit()
    assert doc.elements[3] | {} == {"type": "text", "text": "Bonjour", "size": 28,
                                    "color": "#ff0000", "anchor": "bottom_right", "x": -10,
                                    "y": "-5%"}
    w, h = tab._view_size()
    bonjour = next(p for p in tab.canvas.placed if p.index == 3)
    assert bonjour.x + bonjour.width == pytest.approx(w - 10)
    assert bonjour.y + bonjour.height == pytest.approx(h * 0.95)
    # Glisser à la souris : garde l'ancrage, une seule annulation.
    for dx in (5, 10, 20):
        tab.canvas.drag_to(3, bonjour, bonjour.x - dx, bonjour.y - dx)
    tab.canvas.drag_finished.emit()
    assert doc.elements[3]["anchor"] == "bottom_right" and doc.elements[3]["x"] == -30
    tab.undo_edit()
    assert doc.elements[3]["x"] == -10
    # Retour dans la colonne : plus de position.
    ancre = tab.inspector.fields["anchor"]
    ancre.setCurrentIndex(ancre.findData(""))
    ancre.activated.emit(ancre.currentIndex())
    assert not {"anchor", "x", "y"} & set(doc.elements[3])
    assert tab._status._fields["menu"].text() == "menus/title.json •"
    tab.save_document()
    assert (root / "menus" / "title.json").is_file()
    assert tab.menus_list.item(0).text() == "title"


def test_clic_dans_la_zone_choisit_un_element(app, tab, tmp_path):
    from PySide6.QtCore import QPointF
    _ouvrir(app, tab, _projet(tmp_path, titre=True))
    tab.canvas.resize(800, 500)
    tab.canvas.zoom_to_fit()
    cible = next(p for p in tab.canvas.placed if p.element.get("id") == "options")
    o = tab.canvas._origin()
    x, y = cible.center
    point = QPointF(o.x() + x * tab.canvas.zoom, o.y() + y * tab.canvas.zoom)
    assert tab.canvas.element_at(*tab.canvas.to_game(point)) == cible.index
    tab.canvas.selected.emit(cible.index)
    assert tab.current == cible.index and tab.inspector.fields["text"].text() == "menu.options"
    tab.canvas.selected.emit(-1)                             # le fond : le menu
    assert tab.current == -1 and "background.color" in tab.inspector.fields


def test_reglages_du_menu(app, tab, tmp_path):
    doc = _ouvrir(app, tab, _projet(tmp_path, titre=True))
    tab.select(-1)
    tab.inspector.fields["background.color"].changed.emit("#102030")
    tab.inspector.fields["background.image"].changed.emit("assets/ui/fond.png")
    tab.inspector.fields["flow.y"].setText("40%")
    tab.inspector.fields["flow.y"].editingFinished.emit()
    opaque = tab.inspector.fields["opaque"]
    opaque.setCurrentIndex(opaque.findData("inherit"))
    opaque.activated.emit(opaque.currentIndex())
    assert doc.data["background"] == {"color": "#102030", "image": "assets/ui/fond.png"}
    assert doc.data["flow"] == {"y": "40%"} and doc.data["opaque"] is None
    tab.inspector.fields["background.color"].changed.emit(None)
    assert doc.data["background"] == {"image": "assets/ui/fond.png"}


def test_navigation_et_apercu_dans_le_jeu(app, tab, tmp_path, monkeypatch):
    root = _projet(tmp_path, titre=True)
    doc = _ouvrir(app, tab, root)
    assert [tab.navigation.item(i).text() for i in range(tab.navigation.count())] == [
        "Continuer", "Nouvelle partie", "Meilleurs scores", "Options", "Quitter"]
    tab.select(5)                                           # Quitter
    tab.move_in_navigation(-1)
    assert [tab.navigation.item(i).text() for i in range(5)][3:] == ["Quitter", "Options"]
    assert doc.navigation() == [1, 2, 3, 5, 4]

    lances = []

    class Fenetre:
        class play_controller:                              # noqa: N801
            @staticmethod
            def play(scene=None, menu=None):
                lances.append(menu)
                return True
    monkeypatch.setattr(tab, "window", lambda: Fenetre)
    assert tab.preview_in_game()
    assert lances == ["title"] and (root / "menus" / "title.json").is_file()   # enregistré


def test_maj_f5_dans_screened_montre_le_menu(app, tmp_path, monkeypatch):
    from orvyx.editor.ui.main_window import MainWindow
    win = MainWindow(app)
    try:
        root = _projet(tmp_path, titre=True)
        app.project_manager.open(str(root))
        win.tab_bar.setCurrentIndex(5)
        vus = []
        monkeypatch.setattr(win.play_controller, "play",
                            lambda scene=None, menu=None: vus.append((scene, menu)) or True)
        app.commands.action("game.play_scene").trigger()
        assert vus == [(None, "title")]
    finally:
        win.close()
        win.deleteLater()


# --- critère d'acceptation ----------------------------------------------------------

def test_demo_menu_credits_cree_dans_l_editeur(app, tab, tmp_path):
    """Créer un menu « Crédits », ouvert depuis le titre, entièrement depuis l'éditeur."""
    if not (DEMO / "demo_rpg.orvyx").is_file():
        pytest.skip("démo absente (~/Bureau/demo_rpg)")
    root = tmp_path / "demo_rpg"
    shutil.copytree(DEMO, root, ignore=shutil.ignore_patterns("__pycache__"))
    _ouvrir(app, tab, root)

    def regler(nom, texte):
        champ = tab.inspector.fields[nom]
        champ.setText(texte)
        champ.editingFinished.emit()

    # Le menu « credits » : un titre, une ligne, un bouton Retour.
    assert tab.new_menu("credits") and tab.document.name == "credits"
    tab.add_element("text")
    regler("text", "Crédits")
    regler("size", "32")
    regler("margin", "20")
    tab.add_element("text")
    regler("text", "Une démo faite avec Orvyx")
    tab.add_element("button")                               # action par défaut : close_menu
    regler("text", "menu.back")
    assert tab.document.elements[2]["action"] == {"action": "close_menu"}
    tab.save_document()

    # Le titre : un bouton « Crédits » après « Options », qui ouvre ce menu.
    tab.menus_list.itemActivated.emit(tab.menus_list.item(0))
    titre = tab.document
    assert titre.name == "title"
    options = next(i for i, e in enumerate(titre.elements) if e.get("id") == "options")
    tab.select(options)
    position = tab.add_element("button")
    regler("text", "Crédits")
    actions = tab.inspector.fields["action"]
    actions.list.setCurrentRow(0)
    actions.remove_action()
    actions = tab.inspector.fields["action"]
    actions.add_action("open_menu")
    actions = tab.inspector.fields["action"]
    actions.list.setCurrentRow(0)
    actions._show_params(0)
    actions.set_param("menu", "credits")
    assert titre.elements[position]["action"] == {"action": "open_menu", "menu": "credits"}
    assert tab._status._fields["problems"].text() == "No problem"
    tab.save_document()

    engine = _engine(root)
    _tick(engine)
    assert engine.ui.menu_lines == ["Nouvelle partie", "Options", "Crédits", "Quitter"]
    _tape(engine, key.DOWN)
    _tape(engine, key.DOWN)
    _tape(engine, key.RETURN)
    assert engine.screens.names == ["game", "title", "credits"]
    textes = [p.label for p in engine.ui.placed]
    assert textes == ["Crédits", "Une démo faite avec Orvyx", "Retour"]
    _tape(engine, key.RETURN)                                # Retour
    assert engine.screens.names == ["game", "title"]
