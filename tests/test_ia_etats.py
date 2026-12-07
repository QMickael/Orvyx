"""Ticket 9.6 : IA — le ``Brain`` en machine à états (transitions sous condition,
actions à l'entrée et à la sortie, éditeur graphique dans ScenEd, débogage)."""

import math
import shutil
from pathlib import Path

import pytest
from PySide6.QtCore import QPointF
from PySide6.QtCore import Qt
from test_ia_comportements import _aller, _bete, _distance, _engine, _entite, _projet, _tick

from orvyx.core import project as core_project
from orvyx.core.scene import EntityData, SceneDocument
from orvyx.runtime import brain as fmt

DEMO = Path.home() / "Bureau" / "demo_rpg"
GAUCHE = Qt.MouseButton.LeftButton


def _etat(nom, comportement="idle", vers=(), **reste):
    return {"name": nom, "behaviour": comportement,
            "transitions": [{"to": cible, "when": quand} for cible, quand in vers], **reste}


def _cerveau(nom, x, y, etats, **reglages):
    return _bete(nom, x, y, states=etats, **reglages)


# --- format ---------------------------------------------------------------------------

def test_format_des_etats():
    props = {}
    assert fmt.start(props) is None and fmt.unreachable(props) == []
    fmt.add_state(props, "Ronde", "patrol")
    fmt.add_state(props, "Halte")
    fmt.add_state(props, "Halte")                            # nom rendu unique
    assert fmt.names(props) == ["Ronde", "Halte", "Halte 2"] and props["start"] == "Ronde"
    fmt.add_transition(props, "Ronde", "Halte", {"check": "player_near", "distance": 40})
    fmt.add_transition(props, "Halte", "Ronde", {"check": "event", "event": "dialog.ended"})
    assert fmt.unreachable(props) == ["Halte 2"]
    assert fmt.events(props) == {"dialog.ended"}
    assert fmt.rename_state(props, "Halte", "Pause") == "Pause"
    assert fmt.transitions(fmt.find(props, "Ronde"))[0]["to"] == "Pause"
    assert fmt.validate(props) == []
    fmt.remove_state(props, "Ronde")
    assert fmt.start(props) == "Pause" and fmt.transitions(fmt.find(props, "Pause")) == []

    cassé = {"start": "X", "states": [_etat("A", "voler", [("B", {"check": "météo"})],
                                            enter=[{"action": "danser"}])]}
    problemes = fmt.validate(cassé)
    assert any("départ inconnu" in p for p in problemes)
    assert any("comportement inconnu" in p for p in problemes)
    assert any("état inconnu « B »" in p for p in problemes)
    assert any("test inconnu" in p for p in problemes)
    assert any("action inconnue" in p for p in problemes)


# --- moteur ---------------------------------------------------------------------------

def test_transitions_joueur_proche_et_loin_actions_d_entree_et_de_sortie(tmp_path):
    etats = [
        _etat("Ronde", "patrol", [("Halte", {"check": "player_near", "distance": 40})],
              path="Ronde", exit=[{"action": "add", "var": "sorties"}]),
        _etat("Halte", "idle", [("Ronde", {"check": "player_far", "distance": 60})],
              enter=[{"action": "set", "var": "halte", "value": True, "entity": "self"}]),
    ]
    engine = _engine(_projet(tmp_path, [_cerveau("Garde", 40, 200, etats, speed=50, pause=0.1)],
                             heros=(300, 30)))
    garde, heros = _entite(engine, "Garde"), _entite(engine, "Héros")
    brain = engine.ai.brain(garde)
    vus = []
    engine.events.subscribe("ai.state", lambda e, nom: vus.append(nom))
    _tick(engine, 1.5)
    assert vus == ["Ronde"] and garde.x > 60                  # il fait sa ronde
    _aller(engine, heros, garde.x + 20, garde.y)
    _tick(engine, 0.1)
    assert brain.state_name == "Halte" and vus == ["Ronde", "Halte"]
    assert engine.scripts.state_of(garde)["halte"] is True    # entrée
    assert engine.scripts.game["sorties"] == 1                # sortie de la ronde
    arret = (garde.x, garde.y)
    _tick(engine, 1)
    assert (garde.x, garde.y) == pytest.approx(arret, abs=0.01)   # il s'est arrêté
    _aller(engine, heros, 300, 30)
    _tick(engine, 0.1)
    assert brain.state_name == "Ronde"
    _tick(engine, 1)
    assert _distance(garde, _entite(engine, "Héros")) > 60 and (garde.x, garde.y) != arret


def test_minuteur_et_variable_de_jeu(tmp_path):
    etats = [
        _etat("Dort", "idle", [("Debout", {"check": "timer", "seconds": 1})]),
        _etat("Debout", "wander", [("Dort", "nuit")], radius=20, pause=0),
    ]
    engine = _engine(_projet(tmp_path, [_cerveau("Chat", 100, 100, etats)]))
    brain = engine.ai.brain(_entite(engine, "Chat"))
    _tick(engine, 0.9)
    assert brain.state_name == "Dort"
    _tick(engine, 0.2)
    assert brain.state_name == "Debout"
    engine.actions.set("nuit", True)
    _tick(engine, 0.05)
    assert brain.state_name == "Dort" and brain.state_time < 0.1


def test_evenement_et_vie_basse(tmp_path):
    etats = [
        _etat("Calme", "idle", [("Peur", {"check": "health_below", "percent": 50}),
                                ("Parle", {"check": "event", "event": "dialog.started"})]),
        _etat("Parle", "idle", [("Calme", {"check": "event", "event": "dialog.ended"})]),
        _etat("Peur", "flee", calm="idle", sight=300, give_up=400),
    ]
    a = _cerveau("Paysan", 100, 100, etats)
    a.add_component("Health").props.update(maximum=10, current=10)
    b = _cerveau("Voisin", 200, 100, etats)
    engine = _engine(_projet(tmp_path, [a, b]))
    paysan, voisin = _entite(engine, "Paysan"), _entite(engine, "Voisin")
    _tick(engine, 0.1)
    engine.dialog.say("Bonjour", entity=voisin)                # ne concerne que le voisin
    _tick(engine, 0.1)
    assert engine.ai.brain(paysan).state_name == "Calme"
    assert engine.ai.brain(voisin).state_name == "Parle"
    engine.dialog.close()
    _tick(engine, 0.1)
    assert engine.ai.brain(voisin).state_name == "Calme"
    engine.events.emit("dialog.started", "cle", None)          # sans entité : pour tous
    _tick(engine, 0.05)
    assert engine.ai.brain(paysan).state_name == "Parle"
    engine.ai.set_state(paysan, "Calme")
    paysan.get_component("Health").props["current"] = 4
    _tick(engine, 0.05)
    assert engine.ai.brain(paysan).state_name == "Peur"
    assert engine.ai.brain(paysan).behaviour == "flee"         # comportement de l'état
    assert engine.ai.brain(voisin).behaviour == "idle"


def test_reglages_de_l_etat_et_regard(tmp_path):
    etats = [_etat("Garde", "idle", look=True, sight=200)]
    engine = _engine(_projet(tmp_path, [_cerveau("Statue", 100, 100, etats, sight=10)],
                             heros=(40, 100)))
    statue = _entite(engine, "Statue")
    brain = engine.ai.brain(statue)
    assert brain.state is None and brain.get("sight", 0) == 10    # pas encore d'état
    _tick(engine, 0.2)
    assert brain.get("sight", 0) == 200 and brain.get("speed", 0) == 30.0
    assert engine.entities.find(statue.uid).facing == "left"   # il regarde le héros
    assert (statue.x, statue.y) == pytest.approx((100, 100))


def test_option_de_debogage(tmp_path, monkeypatch):
    from orvyx.runtime.engine import DEBUG_ENV
    monkeypatch.setenv(DEBUG_ENV, "ai")
    etats = [_etat("Sieste")]
    engine = _engine(_projet(tmp_path, [_cerveau("Chat", 100, 100, etats),
                                        _bete("Loup", 200, 100, behaviour="chase", calm="idle")]))
    assert engine.debug == {"ai"} and engine.ai.debug
    _tick(engine, 0.1)
    textes = {uid: w.text for uid, w in engine.ai._labels.items()}
    chat, loup = _entite(engine, "Chat"), _entite(engine, "Loup")
    assert textes == {chat.uid: "Sieste", loup.uid: "idle"}
    monkeypatch.delenv(DEBUG_ENV)
    sans = _engine(_projet(tmp_path / "b", [_cerveau("Chat", 100, 100, etats)]))
    _tick(sans, 0.1)
    assert not sans.ai.debug and sans.ai._labels == {}


def test_sans_etats_rien_ne_change(tmp_path):
    engine = _engine(_projet(tmp_path, [_bete("Poule", 100, 100, behaviour="wander", radius=30)]))
    brain = engine.ai.brain(_entite(engine, "Poule"))
    _tick(engine, 0.5)
    assert brain.state is None and brain.state_name is None and brain.behaviour == "wander"


# --- critère d'acceptation : le garde de la démo ----------------------------------------

def _repondre(engine, garde, choix):
    """Parle au garde et prend le choix ``choix`` (lit tout le reste)."""
    engine.dialog.start("garde", "Garde du pont", garde)
    for _ in range(40):
        if not engine.dialog.active:
            return
        while not engine.dialog.complete:
            _tick(engine, 0.1)
        if engine.dialog.choices:
            engine.dialog.choose(choix)
        else:
            engine.dialog.advance()
        _tick(engine, 0.02)


def test_demo_le_garde_patrouille_s_arrete_pour_parler_puis_reprend(tmp_path):
    """Le garde patrouille, s'arrête pour parler quand on l'approche, puis
    reprend sa ronde."""
    if not (DEMO / "demo_rpg.orvyx").is_file():
        pytest.skip("démo absente (~/Bureau/demo_rpg)")
    root = tmp_path / "demo_rpg"
    shutil.copytree(DEMO, root, ignore=shutil.ignore_patterns("__pycache__"))
    engine = _engine(root)
    engine.screens.reset()
    garde, heros = _entite(engine, "Garde du pont"), _entite(engine, "Héros")
    brain = engine.ai.brain(garde)
    _tick(engine, 1)
    assert brain.state_name == "Au poste" and (garde.x, garde.y) == (472, 200)   # il garde le pont

    # La quête : l'ancien envoie le héros, le garde s'écarte… et part en ronde.
    engine.scripts.game["vu_ancien"] = True
    _aller(engine, heros, garde.x, garde.y + 20)
    _repondre(engine, garde, 0)
    assert engine.scripts.state_of(garde)["ecarte"] is True
    _aller(engine, heros, 150, 150)                            # le héros s'en va
    points = brain.path
    assert len(points) == 3
    passages = []
    for _ in range(300):
        _tick(engine, 0.1)
        for i, p in enumerate(points):
            if math.hypot(garde.x - p[0], garde.y - p[1]) < 6 and (not passages or passages[-1] != i):
                passages.append(i)
        if len(passages) >= 4:
            break
    assert brain.state_name == "Ronde" and passages[:4] == [0, 1, 2, 0]

    # On l'approche : il s'arrête, se tourne vers le héros, et on peut lui parler.
    _tick(engine, 1.2)
    _aller(engine, heros, garde.x - 28, garde.y)
    _tick(engine, 0.1)
    assert brain.state_name == "Halte"
    arret = (garde.x, garde.y)
    _tick(engine, 1.5)
    assert (garde.x, garde.y) == pytest.approx(arret, abs=0.01)
    assert engine.entities.find(garde.uid).facing == "left"
    lignes = []
    engine.events.subscribe("dialog.line", lignes.append)
    _repondre(engine, garde, 0)
    assert lignes == ["Bonne route, et méfie-toi des loups."]
    assert (garde.x, garde.y) == pytest.approx(arret, abs=0.01)

    # Le héros repart : le garde reprend sa ronde.
    _aller(engine, heros, 150, 150)
    _tick(engine, 0.1)
    assert brain.state_name == "Ronde"
    _tick(engine, 3)
    assert math.dist((garde.x, garde.y), arret) > 20


# --- éditeur ----------------------------------------------------------------------------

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
def panneau(app):
    from orvyx.editor.ui.tabs.scene_editor.brain_panel import BrainPanel
    doc = SceneDocument.blank("essai", 320, 240)
    loup = EntityData.create("Loup", 10, 10)
    loup.add_component("Brain")
    doc.add_entity(loup)
    p = BrainPanel()
    p.resize(900, 400)
    p.set_document(doc)
    p.set_entity(loup)
    p.show()
    yield p, doc, loup
    p.close()
    p.deleteLater()


def test_panneau_sans_brain(app):
    from orvyx.editor.ui.tabs.scene_editor.brain_panel import BrainPanel
    p = BrainPanel()
    p.set_entity(EntityData.create("Rocher"))
    assert p._pages.currentIndex() == 0 and p.props is None
    p.add_state("A")                                           # rien à faire
    p.deleteLater()


def test_creer_des_etats_et_des_transitions(panneau):
    p, doc, loup = panneau
    props = loup.get_component("Brain").props
    changes = []
    p.changed.connect(changes.append)
    assert p.add_state("Errer") == "Errer"
    assert fmt.find(props, "Errer")["behaviour"] == "wander"    # le comportement du composant
    p.add_state("Chasse", "chase")
    assert fmt.start(props) == "Errer" and changes == [loup.uid, loup.uid]
    p.add_transition("Errer", "Chasse")
    assert fmt.transitions(fmt.find(props, "Errer")) == [
        {"to": "Chasse", "when": {"check": "player_near", "distance": 40}}]
    assert p.graph.current_transition == ("Errer", 0)

    # La condition se choisit dans la liste, avec celles de l'IA.
    cond = p.condition
    cond.kind.setCurrentIndex(cond.kind.findData("timer"))
    cond.value.setText("3")
    cond.value.editingFinished.emit()
    assert fmt.transitions(fmt.find(props, "Errer"))[0]["when"] == {"check": "timer", "seconds": 3}
    assert "3" in p.transitions.item(0).text()

    # Réglages de l'état : vides, ceux du composant.
    p.graph.select("Chasse")
    p.settings["sight"].setText("120")
    p.settings["sight"].editingFinished.emit()
    p.look.setChecked(True)
    assert fmt.find(props, "Chasse")["sight"] == 120.0 and fmt.find(props, "Chasse")["look"]
    p.settings["sight"].setText("")
    p.settings["sight"].editingFinished.emit()
    assert "sight" not in fmt.find(props, "Chasse")
    assert p.settings["sight"].placeholderText() == "80.0"

    # Actions à l'entrée.
    p.enter.add_action("sound")
    p.enter.set_param("path", "assets/sounds/grogne.wav")
    assert fmt.find(props, "Chasse")["enter"] == [{"action": "sound",
                                                   "path": "assets/sounds/grogne.wav"}]

    # Renommer suit les transitions ; l'état de départ change.
    p.name.setText("Poursuite")
    p.name.editingFinished.emit()
    assert fmt.transitions(fmt.find(props, "Errer"))[0]["to"] == "Poursuite"
    p.make_start()
    assert props["start"] == "Poursuite"
    assert "Errer" in p.problems.text()                       # plus atteignable


def test_graphe_a_la_souris(panneau, app):
    """Le graphe des états est la vue de nœuds générique (Sprint 11, ticket 11.11)."""
    from PySide6.QtCore import QPoint
    from PySide6.QtTest import QTest

    from orvyx.core import brain_graph
    p, doc, loup = panneau
    props = loup.get_component("Brain").props
    p.add_state("A")
    p.add_state("B")
    g = p.graph
    vue = g.viewport()

    def ecran(point):
        return g.mapFromScene(point)

    # Glisser l'état B plus bas (par son en-tête).
    b = g.node_rect("B")
    depart = ecran(b.topLeft() + QPointF(60, 10))
    QTest.mousePress(vue, GAUCHE, pos=depart)
    for dy in range(0, 61, 10):
        QTest.mouseMove(vue, depart + QPoint(0, dy))
    QTest.mouseRelease(vue, GAUCHE, pos=depart + QPoint(0, 60))
    from orvyx.editor.ui.tabs.scene_editor.brain_panel import VIEW_SCALE
    assert fmt.find(props, "B")["y"] == pytest.approx((b.top() + 60 / g.zoom) / VIEW_SCALE, abs=2)
    assert g.current == "B"
    # Tirer une transition depuis le « + » de A jusqu'à l'entrée de B.
    plus = g.nodes[brain_graph.state_id("A")].ports[(brain_graph.NEW_PORT, True)]
    entree = g.nodes[brain_graph.state_id("B")].ports[("in", False)]
    QTest.mousePress(vue, GAUCHE, pos=ecran(plus.scene_center()))
    QTest.mouseMove(vue, ecran(entree.scene_center()))
    QTest.mouseRelease(vue, GAUCHE, pos=ecran(entree.scene_center()))
    assert fmt.transitions(fmt.find(props, "A"))[0]["to"] == "B"
    # Un clic sur le lien choisit la transition.
    (_s, _i, _debut, _fin), = g.arrows()
    lien = next(iter(g.links.values()))
    g.select("")
    QTest.mouseClick(vue, GAUCHE, pos=ecran(lien.path().pointAtPercent(0.5)))
    assert g.current_transition == ("A", 0) and p.transitions.currentRow() == 0
    # Tirer la transition vers un autre état la redirige.
    p.add_state("C")
    sortie = g.nodes[brain_graph.state_id("A")].ports[("t1", True)]
    vers_c = g.nodes[brain_graph.state_id("C")].ports[("in", False)]
    QTest.mousePress(vue, GAUCHE, pos=ecran(sortie.scene_center()))
    QTest.mouseMove(vue, ecran(vers_c.scene_center()))
    QTest.mouseRelease(vue, GAUCHE, pos=ecran(vers_c.scene_center()))
    assert fmt.transitions(fmt.find(props, "A")) == [
        {"to": "C", "when": {"check": "player_near", "distance": 40}}]


def test_actions_d_entree_et_de_sortie_en_noeuds(panneau):
    from orvyx.core import brain_graph
    p, doc, loup = panneau
    p.add_state("A")
    p.enter.add_action("sound")
    p.enter.set_param("path", "assets/sounds/grogne.wav")
    p.exit.add_action("set")
    p.exit.set_param("var", "parti")
    g = p.graph
    entree, sortie = brain_graph.action_id("A", "enter", 0), brain_graph.action_id("A", "exit", 0)
    assert entree in g.nodes and sortie in g.nodes
    assert (brain_graph.state_id("A"), "enter", entree, "in") in g.links
    assert not g.nodes[entree].flags() & g.nodes[entree].GraphicsItemFlag.ItemIsMovable
    from orvyx.editor.ui.common.node_graph import GraphView
    GraphView.select(g, [sortie])                     # un clic sur l'action de sortie
    assert g.current == "A" and p.exit.list.currentRow() == 0


def test_annuler_une_modification_des_etats(panneau):
    p, doc, loup = panneau
    p.add_state("A")
    p.add_state("B")
    assert doc.undo()
    loup = doc.find_entity(loup.uid)
    p.set_entity(loup)
    assert fmt.names(loup.get_component("Brain").props) == ["A"]
    assert doc.redo()
    p.set_entity(doc.find_entity(loup.uid))
    assert fmt.names(p.props) == ["A", "B"]


def test_scened_montre_les_etats_de_l_entite_choisie(app, tmp_path):
    if not (DEMO / "demo_rpg.orvyx").is_file():
        pytest.skip("démo absente (~/Bureau/demo_rpg)")
    from orvyx.editor.ui.tabs.scene_editor.scene_editor_tab import SceneEditorTab
    root = tmp_path / "demo_rpg"
    shutil.copytree(DEMO, root, ignore=shutil.ignore_patterns("__pycache__"))
    tab = SceneEditorTab(app)
    assert app.project_manager.open(str(root))
    tab._load_scene(str(root / "scenes" / "village.scene"))
    garde = next(e for e in tab._doc.all_entities() if e.name == "Garde du pont")
    tab.on_entity_selected(garde.uid)
    assert fmt.names(tab._brain.props) == ["Au poste", "Ronde", "Halte"]
    assert tab._brain.graph.arrows() and tab._brain.problems.text() == ""
    tab._brain.graph.select("Halte")
    tab._brain.add_transition("Halte", "Au poste")
    assert tab.has_unsaved_changes()
    tab._on_undo()
    assert len(fmt.transitions(fmt.find(tab._brain.props, "Halte"))) == 1
    tab.on_entity_selected(next(e.uid for e in tab._doc.all_entities() if e.name == "Ancien"))
    assert tab._brain.props is None

    # Vue → « Afficher l'état des IA en jeu » : l'option est passée au jeu.
    class Controleur:
        debug: set = set()

        def set_debug(self, option, on):
            self.debug = {option} if on else set()
    controleur = Controleur()
    tab.window = lambda: type("W", (), {"play_controller": controleur})()
    tab._act_debug_ai.trigger()
    assert controleur.debug == {"ai"}
    tab.shutdown()
    tab.deleteLater()


def test_le_jeu_lance_recoit_l_option_de_debogage(app, tmp_path, monkeypatch):
    import subprocess

    from orvyx.editor.backend.play_controller import PlayController
    from orvyx.runtime.engine import DEBUG_ENV
    (tmp_path / "jeu").mkdir()
    root, _ = core_project.create_project("Jeu", tmp_path / "jeu", template="Empty")
    assert app.project_manager.open(str(root))
    lances = []
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: lances.append(k["env"]) or
                        type("P", (), {"poll": lambda self: 0})())
    controleur = PlayController(app.project_manager)
    controleur.set_debug("ai", True)
    assert controleur.play()
    assert lances[-1][DEBUG_ENV] == "ai"
    controleur.set_debug("ai", False)
    assert controleur.play()
    assert DEBUG_ENV not in lances[-1]
