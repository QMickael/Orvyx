"""Ticket 4.1 : CommandManager et commandes de base."""
import pytest

pytest.importorskip("PySide6")

from PySide6.QtGui import QKeySequence, QShortcut  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from orvyx.core.scene import EntityData  # noqa: E402

TICKET = ("file.open", "file.save", "app.save_all", "edit.undo", "edit.redo",
          "game.play", "game.build", "game.export")


@pytest.fixture
def app(tmp_path, monkeypatch):
    QApplication.instance() or QApplication([])
    from orvyx.editor.app import OrvyxApp
    from orvyx.editor.backend import paths
    monkeypatch.setattr(paths, "SETTINGS_FILE", tmp_path / "config" / "settings.json")
    a = OrvyxApp([])
    yield a
    a.set_language("en")


@pytest.fixture
def window(app):
    from orvyx.editor.ui.main_window import MainWindow
    w = MainWindow(app)
    yield w
    w.play_controller.stop()
    for tab in w.editor_tabs:
        tab.shutdown()
    w.deleteLater()


@pytest.fixture
def projet(app, tmp_path):
    return app.project_manager.create("Jeu", str(tmp_path / "jeux"), 320, 240, "Platformer")


def _executees(app):
    faites = []
    app.commands.executed.connect(faites.append)
    return faites


# ── Registre ──────────────────────────────────────────────────────────────────

def test_commandes_du_ticket(app):
    from orvyx.editor.commands import Command
    assert set(TICKET) <= set(app.commands.ids())
    with pytest.raises(KeyError):
        app.commands.command("inconnue")
    with pytest.raises(ValueError):
        app.commands.register(app.commands.command("file.save"))

    class SansId(Command):
        pass
    with pytest.raises(ValueError):
        app.commands.register(SansId())


def test_une_commande_indisponible_ne_s_execute_pas(app):
    faites = _executees(app)
    assert app.commands.run("game.play") is False          # pas de fenêtre, pas de projet
    assert app.commands.run("game.export") is False         # pas encore disponible
    assert faites == []


# ── Fenêtre principale : menus et barre latérale ──────────────────────────────

def test_chaque_action_du_menu_est_une_commande(window):
    actions = [a for menu_action in window.menuBar().actions()
               for a in menu_action.menu().actions() if not a.isSeparator()]
    assert len(actions) == 14
    for action in actions:
        assert action is window.commands.action(action.data())
    assert window.run_btn.defaultAction() is window.commands.action("game.play")
    assert window.save_btn.defaultAction() is window.commands.action("app.save_all")


def test_disponibilite_selon_le_projet(app, window, tmp_path):
    a = window.commands.action
    assert not a("game.play").isEnabled() and not a("game.build").isEnabled()
    assert not a("project.close").isEnabled()
    assert a("app.save_all").isEnabled() and a("app.quit").isEnabled()
    assert not a("game.export").isEnabled() and "Coming soon" in a("game.export").toolTip()
    app.project_manager.create("Jeu", str(tmp_path / "jeux"), 320, 240, "Empty")
    assert a("game.play").isEnabled() and a("game.build").isEnabled()
    assert a("project.close").isEnabled() and not a("game.export").isEnabled()
    app.project_manager.close()
    assert not a("game.play").isEnabled()


def test_jouer_et_arreter(window, projet, monkeypatch):
    action = window.commands.action("game.play")
    assert action.isEnabled() and action.text() == "Run game"
    lance = []
    monkeypatch.setattr(window.play_controller, "play", lambda: lance.append(1) or True)
    monkeypatch.setattr(window.play_controller, "is_running", lambda: bool(lance))
    action.trigger()
    assert lance == [1] and action.text() == "Stop game"
    arretes = []
    monkeypatch.setattr(window.play_controller, "stop", lambda: arretes.append(1) or lance.clear())
    window.run_btn.click()
    assert arretes == [1] and action.text() == "Run game"


def test_jouer_sans_main_py_previent(window, projet, monkeypatch):
    """Avant : un print dans le terminal, rien dans l'éditeur."""
    from PySide6.QtWidgets import QMessageBox
    (projet / "main.py").unlink()
    messages = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: messages.append(a[2]))
    window.commands.action("game.play").trigger()
    assert messages and "main.py" in messages[0]


def test_le_jeu_qui_s_arrete_seul_remet_le_bouton(window, projet, monkeypatch):
    en_cours = [True]
    monkeypatch.setattr(window.play_controller, "is_running", lambda: en_cours[0])
    window.play_controller._poll()
    assert window.commands.action("game.play").text() == "Stop game"
    en_cours[0] = False
    window.play_controller._poll()
    assert window.commands.action("game.play").text() == "Run game"


# ── Tout enregistrer ──────────────────────────────────────────────────────────

def test_tout_enregistrer(window, projet, tmp_path):
    """Avant : le bouton disquette n'enregistrait que le fichier .orvyx."""
    from orvyx.core.scene import SceneDocument
    scened = window.scene_editor_tab
    scened._doc.add_entity(EntityData.create("Coffre"))
    code = tmp_path / "a.py"
    code.write_text("x = 1\n")
    coded = window.code_editor_tab
    coded._open_file(str(code))
    coded._tabs[0].editor.insertPlainText("# modif\n")
    window.save_btn.click()
    assert not scened._doc.modified
    assert "Coffre" in [e.name for e in SceneDocument.load(projet / "scenes" / "main.scene").entities]
    assert code.read_text().startswith("# modif")
    assert not coded.has_unsaved_changes()


def test_tout_enregistrer_s_arrete_si_on_annule(window, projet, monkeypatch):
    coded = window.code_editor_tab
    coded._on_new()
    coded._tabs[0].editor.insertPlainText("brouillon")
    monkeypatch.setattr(window.app.file_manager, "save_file", lambda *a, **k: None)  # « Annuler »
    sauves = []
    monkeypatch.setattr(window.app.project_manager, "save", lambda: sauves.append(1))
    window.commands.run("app.save_all")
    assert sauves == [] and coded.has_unsaved_changes()


# ── Construire ────────────────────────────────────────────────────────────────

def test_construire_enregistre_puis_lance(window, projet, monkeypatch):
    from orvyx.editor.ui.dialogs.build_dialog import BuildDialog
    ordre = []
    monkeypatch.setattr(BuildDialog, "build", lambda self, root: ordre.append(("build", root)))
    monkeypatch.setattr(window.app.project_manager, "save", lambda: ordre.append(("save",)))
    window.commands.action("game.build").trigger()
    assert ordre == [("save",), ("build", projet)]


def test_fenetre_de_construction_affiche_l_echec(app, tmp_path):
    """``orvyx build`` sortait avec le code 0 même en erreur : l'éditeur aurait annoncé une réussite."""
    from PySide6.QtTest import QSignalSpy
    from orvyx.editor.ui.dialogs.build_dialog import BuildDialog
    d = BuildDialog()
    fin = QSignalSpy(d.finished)
    d.build(tmp_path)                                         # pas de main.py
    assert fin.wait(30000)
    assert fin.at(0)[0] is False
    assert "main.py" in d.log.toPlainText() and "failed" in d.status.text()
    d.deleteLater()


# ── Éditeurs : ouvrir, enregistrer, annuler, rétablir passent par les commandes ─

def _action(tab, command_id):
    """Action de l'éditeur pour la commande (TileMapEd : ouvrir / enregistrer dans le menu)."""
    from orvyx.editor.ui.tabs.tilemap_editor.tilemap_editor_tab import TilemapEditorTab
    if isinstance(tab, TilemapEditorTab) and command_id.startswith("file."):
        touche = QKeySequence({"file.open": "Ctrl+O", "file.save": "Ctrl+S"}[command_id])
        return next(a for a in tab._menu_actions if a.shortcut() == touche)
    return tab._toolbar.action(command_id)


@pytest.mark.parametrize("onglet", ["scene_editor_tab", "tilemap_editor_tab",
                                    "sprite_editor_tab", "code_editor_tab"])
def test_les_editeurs_passent_par_les_commandes(window, onglet, monkeypatch):
    tab = getattr(window, onglet)
    appels = []
    for methode in ("open_document", "save_document", "undo_edit", "redo_edit"):
        monkeypatch.setattr(tab, methode, lambda m=methode: appels.append(m))
    faites = _executees(window.app)
    for command_id in ("file.open", "file.save", "edit.undo", "edit.redo"):
        action = _action(tab, command_id)
        action.setEnabled(True)
        action.trigger()
    assert faites == ["file.open", "file.save", "edit.undo", "edit.redo"]
    assert appels == ["open_document", "save_document", "undo_edit", "redo_edit"]


def test_annuler_dans_l_editeur_affiche(window, projet):
    scened = window.scene_editor_tab
    scened._toolbar.action("entity.add").trigger()
    assert len(scened._doc.entities) == 3
    scened._toolbar.action("edit.undo").trigger()
    assert len(scened._doc.entities) == 2


# ── Raccourcis ────────────────────────────────────────────────────────────────

def _raccourcis(widget):
    from PySide6.QtWidgets import QWidget
    # QWidget.actions : MainWindow a un attribut « actions » (dict) qui masque la méthode
    touches = [a.shortcut() for a in QWidget.actions(widget) if not a.shortcut().isEmpty()]
    return touches + [s.key() for s in widget.findChildren(QShortcut)]


def test_raccourcis_de_fenetre_sans_conflit_avec_les_editeurs(window):
    """Ctrl+Maj+O ouvrait le lanceur ET basculait la structure de CodEd."""
    from PySide6.QtWidgets import QWidget
    fenetre = {a.shortcut().toString() for a in QWidget.actions(window) if not a.shortcut().isEmpty()}
    assert {"Ctrl+Alt+S", "F5", "Ctrl+Alt+O", "Ctrl+Q"} <= fenetre
    for tab in window.editor_tabs:
        commun = fenetre & {k.toString() for k in _raccourcis(tab)}
        assert commun == set(), (type(tab).__name__, commun)


def test_changer_de_langue_ne_double_pas_les_raccourcis(app, window):
    """TileMapEd recréait ses actions de menu sans retirer les anciennes."""
    app.set_language("fr")
    app.set_language("en")
    QApplication.processEvents()
    for tab in window.editor_tabs:
        touches = [k.toString() for k in _raccourcis(tab)]
        doublons = {k for k in touches if touches.count(k) > 1}
        assert doublons == set(), (type(tab).__name__, doublons)


def test_suit_la_langue(app, window):
    app.set_language("fr")
    QApplication.processEvents()
    a = window.commands.action
    assert a("app.save_all").text() == "Tout enregistrer"
    assert a("game.play").text() == "Lancer le jeu"
    assert a("game.export").toolTip() == "Bientôt disponible"
    assert a("app.save_all").toolTip().endswith("(Ctrl+Alt+S)")


# ── Ticket 4.3 : fenêtre principale réduite à l'assemblage ────────────────────

def test_le_controleur_de_jeu_previent_quand_le_jeu_s_arrete(app, tmp_path):
    """Avant : la fenêtre interrogeait le processus du jeu toutes les 500 ms."""
    from orvyx.editor.backend.play_controller import PlayController
    racine = app.project_manager.create("Jeu", str(tmp_path / "jeux"), 320, 240, "Empty")
    (racine / "main.py").write_text("import time\ntime.sleep(30)\n")
    pc = PlayController(app.project_manager)
    etats = []
    pc.running_changed.connect(etats.append)
    assert pc.play()
    pc._poll()
    assert etats == [True]
    pc._poll()
    assert etats == [True]                                   # pas de changement : rien
    pc._process.kill()
    pc._process.wait()
    pc._poll()
    assert etats == [True, False]


def test_la_fenetre_ne_fait_qu_assembler():
    """MainWindow : interface, menus, connexions. Dialogues, projet, session et
    jeu sont dans les commandes, window_session.py et PlayController."""
    from pathlib import Path
    src = (Path(__file__).resolve().parent.parent / "orvyx" / "editor" / "ui" / "main_window.py").read_text()
    for interdit in ("QMessageBox", "NewGameDialog", "ProjectLauncher", "OrvyxSettingsDialog",
                     "AboutDialog", "QTimer", "encode_bytes", "choose_dir"):
        assert interdit not in src, interdit
    assert len(src.splitlines()) <= 200


def test_cliquer_un_onglet_affiche_l_editeur(window):
    window.tab_bar.setCurrentIndex(3)
    assert window.current_editor() is window.code_editor_tab
    window.tab_bar.setCurrentIndex(0)
    assert window.current_editor() is window.scene_editor_tab


def test_importer_un_jeu(app, window, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    pm = app.project_manager
    autre = pm.create("Autre", str(tmp_path / "jeux"), 320, 240, "Empty")
    pm.create("Jeu", str(tmp_path / "jeux"), 320, 240, "Empty")
    monkeypatch.setattr(app.file_manager, "choose_dir", lambda *a, **k: str(autre))
    window.commands.run("project.open")
    assert pm.root == autre
    messages = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: messages.append(a[2]))
    monkeypatch.setattr(app.file_manager, "choose_dir", lambda *a, **k: str(tmp_path))
    window.commands.run("project.open")                      # pas de .orvyx dans ce dossier
    assert pm.root == autre and messages == ["No .orvyx file found in this folder."]
