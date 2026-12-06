"""Lancer le jeu sur une scène (Sprint 8, ticket 8.8)."""

import logging
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from test_runtime_dialog import _projet, _tick

from orvyx.runtime import engine as engine_module
from orvyx.runtime.engine import START_SCENE_ENV, Engine
from orvyx.runtime.project import Project

DEMO = Path.home() / "Bureau" / "demo_rpg"


@pytest.fixture(autouse=True)
def _sans_variable(monkeypatch):
    monkeypatch.delenv(START_SCENE_ENV, raising=False)


# ── Moteur ──────────────────────────────────────────────────────────────────

def test_depart_sur_une_scene_sans_menu_titre(tmp_path):
    root = _projet(tmp_path, titre=True)
    engine = Engine(Project.load(str(root)), start_scene="scenes/maison.scene")
    engine.start()
    _tick(engine)
    assert engine.scene_path == root / "scenes" / "maison.scene"
    assert engine.screens.names == ["game"] and engine.screens.played
    assert not engine.paused


def test_sans_scene_choisie_rien_ne_change(tmp_path):
    root = _projet(tmp_path, titre=True)
    engine = Engine(Project.load(str(root)))
    engine.start()
    assert engine.start_scene is None
    assert engine.scene_path == root / "scenes" / "village.scene"
    assert engine.screens.names == ["game", "title"]


def test_variable_d_environnement(tmp_path, monkeypatch):
    root = _projet(tmp_path, titre=True)
    monkeypatch.setenv(START_SCENE_ENV, "scenes/maison.scene")
    engine = Engine(Project.load(str(root)))
    engine.start()
    assert engine.scene_path.name == "maison.scene" and engine.screens.names == ["game"]


def test_jeu_exporte_ignore_la_variable(tmp_path, monkeypatch):
    root = _projet(tmp_path)
    monkeypatch.setenv(START_SCENE_ENV, "scenes/maison.scene")
    monkeypatch.setattr(engine_module, "is_frozen", lambda: True)
    assert Engine(Project.load(str(root))).start_scene is None


def test_scene_introuvable_depart_au_debut(tmp_path, caplog):
    root = _projet(tmp_path, titre=True)
    engine = Engine(Project.load(str(root)), start_scene="scenes/disparue.scene")
    with caplog.at_level(logging.WARNING):
        engine.start()
    assert "disparue.scene" in caplog.text
    assert engine.scene_path.name == "village.scene"
    assert engine.screens.names == ["game", "title"]                  # départ normal


# ── Ligne de commande ───────────────────────────────────────────────────────

def test_orvyx_run_scene(monkeypatch):
    from orvyx.cli import main as cli
    appels = []
    monkeypatch.setattr("orvyx.runtime.launcher.launch_project",
                        lambda path, scene=None: appels.append((path, scene)))
    monkeypatch.setattr(sys, "argv", ["orvyx", "run", "jeu", "--scene", "scenes/maison.scene"])
    cli.main()
    monkeypatch.setattr(sys, "argv", ["orvyx", "run", "jeu"])
    cli.main()
    assert appels == [("jeu", "scenes/maison.scene"), ("jeu", None)]


# ── Éditeur ─────────────────────────────────────────────────────────────────

pytest.importorskip("PySide6")


@pytest.fixture
def app(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication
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


class FauxProcessus:
    def __init__(self, cmd, cwd, env):
        self.cmd, self.cwd, self.env = cmd, cwd, env

    def poll(self):
        return 0


@pytest.fixture
def lances(monkeypatch):
    processus = []
    monkeypatch.setattr(subprocess, "Popen",
                        lambda cmd, cwd, env, **_: processus.append(FauxProcessus(cmd, cwd, env))
                        or processus[-1])
    return processus


def test_play_controller_passe_la_scene(window, app, tmp_path, lances, monkeypatch):
    root = app.project_manager.create("Jeu", str(tmp_path / "jeux"), 320, 240, "Platformer")
    monkeypatch.setenv(START_SCENE_ENV, "reste/d/avant.scene")
    assert window.play_controller.play("scenes/autre.scene")
    assert window.play_controller.play()
    avec, sans = lances
    assert avec.env[START_SCENE_ENV] == "scenes/autre.scene" and avec.cwd == str(root)
    assert START_SCENE_ENV not in sans.env                         # F5 : depuis le début


def test_commande_sans_scene_ouverte(window, app, tmp_path, lances, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    app.project_manager.create("Jeu", str(tmp_path / "jeux"), 320, 240, "Platformer")
    window.scene_editor_tab._scene_path = None
    messages = []
    monkeypatch.setattr(QMessageBox, "information", lambda *a: messages.append(a[2]))
    window.commands.action("game.play_scene").trigger()
    assert messages == ["Open or save a scene in ScenEd first."] and not lances


def test_commande_dans_les_menus(window):
    action = window.commands.action("game.play_scene")
    assert action.shortcut().toString() == "Shift+F5"
    assert action.text() == "Run from this scene"
    entrees = window.scene_editor_tab.menu_bar.actions()          # wrappers gardés en vie
    menus = [a.menu() for a in entrees if a.menu()]
    assert action in menus[0].actions()                            # menu Scène de ScenEd
    principales = window.menuBar().actions()
    jeu = [a.menu() for a in principales if a.menu()][0]
    assert action in jeu.actions()


def test_scene_modifiee_enregistree_avant_de_lancer(window, app, tmp_path, lances):
    from orvyx.core.scene import EntityData
    root = app.project_manager.create("Jeu", str(tmp_path / "jeux"), 320, 240, "Platformer")
    scenes = window.scene_editor_tab
    assert scenes.scene_path is not None
    scenes._doc.add_entity(EntityData.create("Nouvelle"))
    assert scenes.has_unsaved_changes()
    window.commands.action("game.play_scene").trigger()
    assert not scenes.has_unsaved_changes()
    [processus] = lances
    assert processus.env[START_SCENE_ENV] == scenes.scene_path.relative_to(root).as_posix()


# ── Critère d'acceptation : la démo ─────────────────────────────────────────

def test_demo_maison_ouverte_dans_scened(window, app, tmp_path, lances):
    if not (DEMO / "demo_rpg.orvyx").is_file():
        pytest.skip("démo absente (~/Bureau/demo_rpg)")
    root = tmp_path / "demo_rpg"
    shutil.copytree(DEMO, root, ignore=shutil.ignore_patterns("__pycache__"))
    app.project_manager.open(str(root))
    window.scene_editor_tab._on_open_scene_path(str(root / "scenes" / "maison.scene"))
    assert window.scene_editor_tab.scene_path.name == "maison.scene"

    window.commands.action("game.play_scene").trigger()
    [processus] = lances
    assert processus.cmd[-1] == "main.py" and processus.cwd == str(root)
    scene = processus.env[START_SCENE_ENV]
    assert scene == "scenes/maison.scene"

    # Ce que fait le jeu lancé avec cette variable (son main.py crée l'Engine)
    engine = Engine(Project.load(str(root)), start_scene=scene)
    engine.start()
    _tick(engine)
    assert engine.scene_path == root / "scenes" / "maison.scene"
    assert engine.screens.names == ["game"]                         # titre sauté
    assert engine.entities.player is not None                       # le héros est dans la maison
