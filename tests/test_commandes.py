"""Ticket 11.8 : commandes réglables — section ``input`` du manifeste, actions du
projet, page « Commandes » des options, tableau de l'éditeur, vérification."""

import json
import shutil
import types
from pathlib import Path

import pytest
from pyglet.window import key
from test_runtime_dialog import _engine, _projet, _tape, _tick

from orvyx.core import checks
from orvyx.core import controls as fmt
from orvyx.core import project as core_project
from orvyx.runtime.managers.preferences import SETTINGS_FILE
from orvyx.runtime.managers.screens import ControlsScreen
from orvyx.runtime.project import Project

DEMO = Path.home() / "Bureau" / "demo_rpg"


def _manifeste(root: Path) -> Path:
    return core_project.find_project_file(root)


def _section(root: Path, section) -> None:
    path = _manifeste(root)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["input"] = section
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


class Manette:
    """Manette factice : attributs comme celles de pyglet."""

    def __init__(self, **etat):
        for nom in fmt.BUTTONS:
            setattr(self, nom, False)
        self.lefttrigger = self.righttrigger = 0.0
        self.leftstick = self.rightstick = self.dpad = (0.0, 0.0)
        for nom, valeur in etat.items():
            setattr(self, nom, valeur)


# --- format (pur) -------------------------------------------------------------------

def test_commandes_du_moteur_par_defaut():
    controls = fmt.resolve()
    assert list(controls)[:4] == ["move_up", "move_down", "move_left", "move_right"]
    assert controls["attack"].keys == ["J", "C"] and controls["attack"].buttons == ["x"]
    assert "leftstick_left" in controls["move_left"].axes
    assert all(c.builtin for c in controls.values())
    assert fmt.conflicts(controls) == {}                      # le moteur n'a aucun conflit


def test_la_section_change_une_liste_et_ajoute_des_actions():
    controls = fmt.resolve({"attack": {"keys": ["k"]},
                            "dash": {"keys": ["LSHIFT"], "buttons": ["b"], "label": "Foncer"},
                            "mauvais nom": {"keys": ["A"]}})
    assert controls["attack"].keys == ["K"] and controls["attack"].buttons == ["x"]
    assert controls["dash"].keys == ["LSHIFT"] and controls["dash"].buttons == ["b"]
    assert controls["dash"].label == "Foncer" and not controls["dash"].builtin
    assert "mauvais nom" not in controls


def test_les_choix_du_joueur_passent_par_dessus_sans_creer_d_action():
    controls = fmt.resolve({"dash": {"keys": ["LSHIFT"]}},
                           {"dash": {"keys": ["V"]}, "triche": {"keys": ["T"]}})
    assert controls["dash"].keys == ["V"] and "triche" not in controls


def test_noms_des_touches():
    assert fmt.key_name("return") == "ENTER" and fmt.key_name("1") == "_1"
    assert fmt.key_name("Shift") == "LSHIFT" and fmt.key_name("pas une touche") is None
    assert fmt.key_label("LSHIFT") == "Shift" and fmt.key_label("_3") == "3"
    assert fmt.key_label("NUM_4") == "Num 4" and fmt.key_label("UP") == "↑"
    assert fmt.pad_label("b") == "B" and fmt.pad_label("leftstick_up") == "L ↑"


def test_section_ecrite_seulement_pour_ce_qui_change():
    controls = fmt.resolve()
    assert fmt.section_of(controls) == {}
    controls["attack"].keys = ["K"]
    controls["dash"] = fmt.Control("dash", keys=["LSHIFT"], buttons=["b"])
    section = fmt.section_of(controls)
    assert section == {"attack": {"keys": ["K"]},
                       "dash": {"keys": ["LSHIFT"], "buttons": ["b"], "axes": []}}
    assert fmt.resolve(section)["dash"].buttons == ["b"]                    # aller-retour


def test_conflits_entre_actions_du_jeu_seulement():
    # dash et cancel partagent B : cancel ne sert que dans les menus
    controls = fmt.resolve({"dash": {"keys": ["LSHIFT"], "buttons": ["b"]}})
    assert fmt.conflicts(controls) == {}
    controls = fmt.resolve({"dash": {"keys": ["J"], "buttons": ["x"]}})
    assert fmt.conflicts(controls) == {("keys", "J"): ["attack", "dash"],
                                       ("buttons", "x"): ["attack", "dash"]}


def test_validation_de_la_section():
    assert fmt.validate(None) == []
    assert fmt.validate([]) == [("", "la section « input » doit être un objet")]
    problems = fmt.validate({"dash": {"keys": ["LSHIFT", "TRUC"], "buttons": ["z"],
                                      "axes": ["stick"], "couleur": 1},
                             "vide": {}, "2x": {"keys": ["A"]}})
    messages = [m for _, m in problems]
    assert "touche inconnue « TRUC »" in messages
    assert "bouton de manette inconnu « z »" in messages
    assert "axe de manette inconnu « stick »" in messages
    assert "réglage inconnu « couleur »" in messages
    assert ("vide", "action liée à aucune touche ni bouton") in problems
    assert ("2x", "nom d'action invalide « 2x »") in problems


# --- moteur -------------------------------------------------------------------------

def test_action_dash_au_clavier_et_a_la_manette(tmp_path):
    root = _projet(tmp_path)
    _section(root, {"dash": {"keys": ["LSHIFT"], "buttons": ["b"]}})
    engine = _engine(root)
    engine.input.on_key_press(key.LSHIFT, 0)
    _tick(engine)
    assert engine.input.pressed("dash") and engine.input.is_down("dash")
    engine.input.on_key_release(key.LSHIFT, 0)
    _tick(engine)
    assert not engine.input.is_down("dash")
    engine.input.controllers.append(Manette(b=True))
    _tick(engine)
    assert engine.input.pressed("dash") and engine.input.is_down("cancel")


def test_axes_de_la_manette(tmp_path):
    root = _projet(tmp_path)
    _section(root, {"dash": {"axes": ["righttrigger"]}})
    engine = _engine(root)
    engine.input.controllers.append(Manette(leftstick=(-1.0, 0.0), righttrigger=0.9))
    _tick(engine)
    assert engine.input.is_down("move_left") and engine.input.is_down("dash")
    assert engine.input.axis()[0] == pytest.approx(-1.0)
    engine.input.controllers[0] = Manette(dpad=(0.0, 1.0))                 # croix vers le haut
    _tick(engine)
    assert engine.input.is_down("move_up") and engine.input.axis()[1] == pytest.approx(-1.0)


def test_les_scripts_lisent_les_actions(tmp_path):
    from orvyx.runtime.script import Behaviour
    root = _projet(tmp_path)
    _section(root, {"dash": {"keys": ["LSHIFT"]}})
    engine = _engine(root)
    behaviour = Behaviour(engine, next(iter(engine.scene.all_entities())))
    engine.input.on_key_press(key.LSHIFT, 0)
    _tick(engine)
    assert behaviour.pressed("dash") and behaviour.held("dash")
    _tick(engine)
    assert not behaviour.pressed("dash") and behaviour.held("dash")


# --- page « Commandes » des options ---------------------------------------------------

def _page_commandes(engine) -> ControlsScreen:
    engine.screens.open_menu("controls")
    _tick(engine)
    screen = engine.screens.top
    assert isinstance(screen, ControlsScreen)
    return screen


def _choisir(screen, action):
    ids = [screen.elements[i].get("id") for i in screen._item_index]
    screen.selected = ids.index(f"action:{action}")


def test_les_options_menent_aux_commandes(tmp_path):
    engine = _engine(_projet(tmp_path))
    engine.screens.open_menu("options")
    _tick(engine)
    ids = [e.get("id") for e in engine.screens.top.elements]
    assert "controls" in ids


def test_le_joueur_change_la_touche_d_attaque_et_la_garde(tmp_path):
    root = _projet(tmp_path)
    engine = _engine(root)
    screen = _page_commandes(engine)
    textes = [screen.label(i) for i in screen._item_index]
    assert "Attaque  :  J, C" in textes
    _choisir(screen, "attack")
    _tape(engine, key.RETURN)
    assert screen.waiting == "attack" and engine.input.capturing
    assert "Appuie sur une touche" in screen.label(screen.element_of(screen.selected))
    _tape(engine, key.K)                                  # la touche choisie ne fait rien d'autre
    assert screen.waiting is None and engine.input.key_names("attack") == ["K"]
    assert engine.screens.top is screen
    # gardé dans les préférences du joueur…
    fichier = Project.load(str(root)).user_dir / SETTINGS_FILE
    assert json.loads(fichier.read_text(encoding="utf-8"))["controls"] == \
        {"attack": {"keys": ["K"]}}
    engine.stop()
    # … et relu à la relance
    engine = _engine(root)
    assert engine.input.key_names("attack") == ["K"]
    engine.input.on_key_press(key.K, 0)
    _tick(engine)
    assert engine.input.pressed("attack")
    engine.input.on_key_release(key.K, 0)
    _tick(engine)
    engine.input.on_key_press(key.J, 0)
    _tick(engine)
    assert not engine.input.is_down("attack")


def test_une_touche_deja_prise_est_refusee(tmp_path):
    engine = _engine(_projet(tmp_path))
    screen = _page_commandes(engine)
    _choisir(screen, "attack")
    _tape(engine, key.RETURN)
    _tape(engine, key.I)                                    # inventaire
    assert engine.input.key_names("attack") == ["J", "C"]
    assert screen.message == "« I » sert déjà à : Inventaire"


def test_echap_annule_et_le_bouton_reset_rend_les_commandes(tmp_path):
    root = _projet(tmp_path)
    engine = _engine(root)
    screen = _page_commandes(engine)
    _choisir(screen, "attack")
    _tape(engine, key.RETURN)
    _tape(engine, key.ESCAPE)
    assert screen.waiting is None and engine.input.key_names("attack") == ["J", "C"]
    assert engine.screens.top is screen                     # Échap n'a pas fermé la page
    _choisir(screen, "attack")
    _tape(engine, key.RETURN)
    _tape(engine, key.K)
    reset = next(i for i, index in enumerate(screen._item_index)
                 if screen.elements[index].get("id") == "reset")
    screen.selected = reset
    _tape(engine, key.RETURN)
    assert engine.input.key_names("attack") == ["J", "C"]
    assert screen.message == "Commandes par défaut rétablies."
    fichier = Project.load(str(root)).user_dir / SETTINGS_FILE
    assert "controls" not in json.loads(fichier.read_text(encoding="utf-8"))


def test_nom_des_actions_du_projet(tmp_path):
    root = _projet(tmp_path)
    _section(root, {"dash": {"keys": ["LSHIFT"], "label": "Foncer"},
                    "interact": {"keys": ["E"]}})
    screen = _page_commandes(_engine(root))
    textes = [screen.label(i) for i in screen._item_index]
    assert "Foncer  :  Maj" in textes and "Interact  :  E" in textes


# --- vérification du projet ---------------------------------------------------------

def test_la_verification_signale_les_commandes(tmp_path):
    root = _projet(tmp_path)
    _section(root, {"dash": {"keys": ["LSHIFT", "J", "TRUC"]}})
    (root / "scripts").mkdir(exist_ok=True)
    (root / "scripts" / "heros.py").write_text(
        "from orvyx.runtime.script import Behaviour\n\n"
        "class Heros(Behaviour):\n"
        "    def update(self, dt):\n"
        "        if self.pressed('dash') or self.held(\"sauter\"):\n"
        "            pass\n", encoding="utf-8")
    problems = checks.check_project(root)
    messages = {(p.severity, p.where, p.message) for p in problems}
    assert (checks.ERROR, "input, dash", "touche inconnue « TRUC »") in messages
    assert (checks.WARNING, "input", "touche « J » liée à plusieurs actions : attack, dash") \
        in messages
    script = [p for p in problems if p.file == "scripts/heros.py"]
    assert [(p.where, p.ref) for p in script] == [("ligne 5", ("line", 5))]
    assert "« sauter »" in script[0].message


# --- éditeur ------------------------------------------------------------------------

@pytest.fixture
def qapp():
    """Application Qt pour les widgets de l'éditeur."""
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_noms_des_touches_de_qt():
    from PySide6.QtCore import Qt

    from orvyx.editor.ui.dialogs.controls_editor import qt_key_name
    assert qt_key_name(Qt.Key.Key_K) == "K"
    assert qt_key_name(Qt.Key.Key_3) == "_3"
    assert qt_key_name(Qt.Key.Key_3, Qt.KeyboardModifier.KeypadModifier) == "NUM_3"
    assert qt_key_name(Qt.Key.Key_Shift) == "LSHIFT"
    assert qt_key_name(Qt.Key.Key_Return) == "ENTER"
    assert qt_key_name(Qt.Key.Key_F5) == "F5"
    assert qt_key_name(Qt.Key.Key_Minus, Qt.KeyboardModifier.KeypadModifier) == "NUM_SUBTRACT"
    assert qt_key_name(Qt.Key.Key_VolumeUp) is None


def test_l_editeur_ajoute_dash_sur_maj_et_b(qapp):
    from PySide6.QtCore import Qt

    from orvyx.editor.ui.dialogs.controls_editor import COL_KEYS, ControlsEditor
    editor = ControlsEditor()
    sections = []
    editor.changed.connect(sections.append)
    editor.set_section(None)
    assert editor.table.rowCount() == len(fmt.DEFAULT_CONTROLS)
    assert editor.add_action("dash") and not editor.add_action("dash")
    assert not editor.add_action("2 mots")
    assert editor.current() == "dash"
    editor.key_button.start()
    assert editor.key_button.press(Qt.Key.Key_Shift) == "LSHIFT"           # touche appuyée
    assert editor.set_pad("dash", "buttons", "b", True)
    assert sections[-1] == {"dash": {"keys": ["LSHIFT"], "buttons": ["b"], "axes": []}}
    assert editor.conflicts() == {}
    # Échap annule l'attente
    editor.key_button.start()
    assert editor.key_button.press(Qt.Key.Key_Escape) is None and not editor.key_button.waiting
    # une touche en double est signalée en rouge
    editor.add_key("dash", "J")
    assert editor.conflicts() == {("keys", "J"): ["attack", "dash"]}
    row = list(editor.controls).index("dash")
    assert editor.table.item(row, COL_KEYS).toolTip()
    assert "attack, dash" in editor.conflict_label.text()
    editor.remove_key("dash", "J")
    assert editor.conflict_label.text() == ""
    # une action du moteur ne se retire pas, mais retrouve ses touches
    assert not editor.remove_action("attack")
    editor.add_key("attack", "K")
    assert editor.reset_action("attack") and editor.controls["attack"].keys == ["J", "C"]
    assert editor.remove_action("dash") and sections[-1] == {}


def test_parametres_du_jeu_enregistrent_le_manifeste(qapp, tmp_path):
    from orvyx.editor.backend.project_manager import ProjectManager
    from orvyx.editor.ui.dialogs.game_settings_dialog import GameSettingsDialog
    manager = ProjectManager()
    root, _ = core_project.create_project("Jeu", tmp_path)
    assert manager.open(str(root))
    dialog = GameSettingsDialog(types.SimpleNamespace(project_manager=manager))
    dialog.open()
    dialog.controls.add_action("dash")
    dialog.controls.add_key("dash", "LSHIFT")
    data = json.loads(_manifeste(root).read_text(encoding="utf-8"))
    assert data["input"] == {"dash": {"keys": ["LSHIFT"], "buttons": [], "axes": []}}
    assert manager.data["input"] == data["input"]
    dialog.controls.remove_action("dash")
    assert "input" not in json.loads(_manifeste(root).read_text(encoding="utf-8"))
    assert all("input" not in p.where for p in checks.check_project(root))


def test_la_commande_parametres_du_jeu(tmp_path):
    from PySide6.QtWidgets import QApplication

    from orvyx.editor.app import OrvyxApp
    from orvyx.editor.commands.project import game_settings_dialog
    from orvyx.editor.ui.main_window import MainWindow
    root, _ = core_project.create_project("Jeu", tmp_path)
    app = QApplication.instance()
    app = app if isinstance(app, OrvyxApp) else OrvyxApp([])
    assert app.project_manager.open(str(root))
    w = MainWindow(app)
    try:
        assert w.actions["project.settings"].isEnabled()
        w.commands.run("project.settings")
        dialog = game_settings_dialog(w)
        assert dialog.isVisible() and dialog.controls.table.rowCount() == len(fmt.DEFAULT_CONTROLS)
        dialog.hide()
    finally:
        app.project_manager.close()
        w.close()
        w.deleteLater()


# --- démo -----------------------------------------------------------------------------

def test_demo_attaque_changee_depuis_les_options(tmp_path):
    if not (DEMO / "demo_rpg.orvyx").is_file():
        pytest.skip("démo absente (~/Bureau/demo_rpg)")
    root = tmp_path / "demo_rpg"
    shutil.copytree(DEMO, root, ignore=shutil.ignore_patterns("__pycache__", "saves"))
    engine = _engine(root)
    screen = _page_commandes(engine)
    _choisir(screen, "attack")
    _tape(engine, key.RETURN)
    _tape(engine, key.K)
    engine.stop()
    engine = _engine(root)
    assert engine.input.key_names("attack") == ["K"]
    assert checks.count(p for p in checks.check_project(root)
                        if p.where.startswith("input"))[0] == 0
