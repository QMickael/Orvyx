"""L'IA visible dans ScenEd (Sprint 10, ticket 10.5) : portées, zone, ronde et
distances dessinées ; état courant surligné pendant que le jeu tourne."""

import json
import shutil
from pathlib import Path

import pytest

from orvyx.core.scene import SceneDocument
from orvyx.runtime import brain

DEMO = Path.home() / "Bureau" / "demo_rpg"
GARDE = "Garde du pont"

pytestmark = pytest.mark.skipif(not DEMO.is_dir(), reason="démo absente (~/Bureau/demo_rpg)")


@pytest.fixture
def demo(tmp_path):
    root = tmp_path / "demo_rpg"
    shutil.copytree(DEMO, root, ignore=shutil.ignore_patterns("__pycache__"))
    return root


def _brain(root, nom):
    doc = SceneDocument.load(root / "scenes" / "village.scene")
    entite = next(e for e in doc.all_entities() if e.name == nom)
    return doc, entite, entite.get_component("Brain").props


# ── Ce qu'il y a à dessiner ─────────────────────────────────────────────────

def test_le_garde_ronde_et_distances(demo):
    _doc, _garde, props = _brain(demo, GARDE)
    tout = brain.overlay(props)
    assert tout.paths == ["Ronde du garde"]
    assert [(d.source, d.target, d.check, d.distance) for d in tout.distances] == [
        ("Ronde", "Halte", "player_near", 40.0), ("Halte", "Ronde", "player_far", 56.0)]
    assert tout.sight is None and tout.give_up is None                # il ne poursuit personne
    ronde = brain.overlay(props, "Ronde")
    assert ronde.paths == ["Ronde du garde"] and [d.distance for d in ronde.distances] == [40.0]
    halte = brain.overlay(props, "Halte")
    assert halte.paths == [] and [d.distance for d in halte.distances] == [56.0]


def test_le_loup_vue_abandon_et_taniere(demo):
    _doc, _loup, props = _brain(demo, "Loup")
    loup = brain.overlay(props)
    assert loup.sight == 72.0 and loup.give_up == 150.0
    assert loup.zones == ["Tanière du loup"] and loup.radius is None


def test_errance_sans_zone_et_vue_d_une_transition():
    props = {"behaviour": "wander", "radius": 30.0}
    assert brain.overlay(props).radius == 30.0
    props = {"behaviour": "idle", "sight": 50, "states": [
        {"name": "Guet", "behaviour": "idle",
         "transitions": [{"to": "Guet", "when": {"not": {"check": "sees_player"}}}]}]}
    assert brain.overlay(props).sight == 50.0


def test_points_de_la_ronde_dans_le_monde(demo):
    from orvyx.editor.ui.tabs.scene_editor.ai_overlay import AIOverlay
    doc, _garde, _props = _brain(demo, GARDE)
    ia = AIOverlay()
    cartes = ia.placed_maps(doc, demo)
    assert len(cartes) == 1
    assert ia.path(cartes, "Ronde du garde") == [(468, 176), (400, 200), (328, 200)]
    taniere = ia.zone(cartes, "Tanière du loup")
    assert taniere[0] == (552, 248) and len(taniere) == 4
    assert ia.path(cartes, "Inconnue") == [] and ia.zone(cartes, "Inconnue") is None


# ── Jeu → éditeur ───────────────────────────────────────────────────────────

def _jeu(root, statut, monkeypatch):
    from orvyx.runtime.engine import STATUS_ENV, Engine
    from orvyx.runtime.project import Project
    monkeypatch.setenv(STATUS_ENV, str(statut))
    engine = Engine(Project.load(str(root)))
    engine.ai.rng.seed(3)
    engine.start()
    engine.screens.reset()
    return engine


def _tick(engine, secondes):
    for _ in range(round(secondes * 60)):
        engine.update(1 / 60)


def test_le_jeu_ecrit_l_etat_de_ses_ia(demo, tmp_path, monkeypatch):
    statut = tmp_path / "statut.json"
    engine = _jeu(demo, statut, monkeypatch)
    _tick(engine, 0.3)
    data = json.loads(statut.read_text(encoding="utf-8"))
    garde = next(e for e in engine.scene.all_entities() if e.name == GARDE)
    assert data["scene"] == "scenes/village.scene"
    assert data["ai"][garde.uid] == {"state": "Au poste", "mode": "calm"}
    avant = statut.stat().st_mtime_ns
    _tick(engine, 0.5)
    assert statut.stat().st_mtime_ns == avant                     # rien n'a changé : rien d'écrit


def test_sans_variable_rien_n_est_ecrit(demo, tmp_path, monkeypatch):
    from orvyx.runtime.engine import STATUS_ENV
    monkeypatch.delenv(STATUS_ENV, raising=False)
    from orvyx.runtime.engine import Engine
    from orvyx.runtime.project import Project
    engine = Engine(Project.load(str(demo)))
    assert engine.status_file is None


@pytest.fixture
def fenetre(demo):
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from orvyx.editor.app import OrvyxApp
    from orvyx.editor.ui.main_window import MainWindow
    app = QApplication.instance()
    app = app if isinstance(app, OrvyxApp) else OrvyxApp([])
    assert app.project_manager.open(str(demo))
    w = MainWindow(app)
    w.scene_editor_tab.reveal(demo / "scenes" / "village.scene")
    yield w
    w.play_controller._clear_status()
    for tab in w.editor_tabs:
        tab.shutdown()
    w.deleteLater()


def test_la_vue_dessine_l_ia_du_garde(fenetre):
    scenes = fenetre.scene_editor_tab
    garde = next(e for e in scenes._doc.all_entities() if e.name == GARDE)
    dessins = []
    ia = scenes._canvas._ai_overlay
    original = ia.draw
    ia.draw = lambda painter, canvas, doc, entity, root, state="": (
        dessins.append((entity.name, state)), original(painter, canvas, doc, entity, root, state))
    scenes.on_selection_changed([garde.uid])
    scenes._canvas.grab()
    assert dessins[-1] == (GARDE, "")
    scenes._brain.graph.select("Halte")                              # un état choisi : lui seul
    scenes._canvas.grab()
    assert dessins[-1] == (GARDE, "Halte")
    loup = next(e for e in scenes._doc.all_entities() if e.name == "Feu bleu")
    scenes.on_selection_changed([loup.uid])                          # sans Brain : rien
    n = len(dessins)
    scenes._canvas.grab()
    assert len(dessins) == n


def test_en_jeu_l_etat_courant_est_surligne(fenetre, demo, tmp_path, monkeypatch):
    """Critère : en jeu, s'approcher du garde fait passer l'état surligné de
    « Ronde » à « Halte » dans l'éditeur."""
    from test_ia_etats import _aller, _repondre
    controleur = fenetre.play_controller
    scenes = fenetre.scene_editor_tab
    recus = []
    controleur.status_changed.connect(recus.append)
    engine = _jeu(demo, controleur.status_file, monkeypatch)       # le jeu « lancé par F5 »
    garde = next(e for e in engine.scene.all_entities() if e.name == GARDE)
    heros = next(e for e in engine.scene.all_entities() if e.name == "Héros")
    scenes.on_selection_changed([garde.uid])                       # même uid dans l'éditeur
    graphe = scenes._brain.graph

    def lire():
        controleur._status_stamp = None                            # comme le minuteur, sans attendre
        controleur._read_status()

    _tick(engine, 0.3)
    lire()
    assert graphe.live == "Au poste"
    engine.scripts.game["vu_ancien"] = True                        # la quête : il part en ronde
    _aller(engine, heros, garde.x, garde.y + 20)
    _repondre(engine, garde, 0)
    _aller(engine, heros, 150, 150)
    _tick(engine, 1.0)
    lire()
    assert graphe.live == "Ronde"
    _aller(engine, heros, garde.x - 28, garde.y)                   # on l'approche
    _tick(engine, 0.3)
    lire()
    assert graphe.live == "Halte"
    assert recus[-1]["ai"][garde.uid]["state"] == "Halte"

    # Une autre scène ouverte dans l'éditeur : rien n'est surligné.
    scenes.reveal(demo / "scenes" / "maison.scene")
    assert scenes._brain.live_states == {}
    # Le jeu s'arrête : plus rien non plus.
    scenes.reveal(demo / "scenes" / "village.scene")
    scenes.on_selection_changed([garde.uid])
    assert graphe.live == "Halte"
    controleur._clear_status()
    assert graphe.live == "" and not controleur.status_file.exists()
