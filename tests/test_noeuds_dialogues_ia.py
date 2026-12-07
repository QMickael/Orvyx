"""Sprint 11, ticket 11.11 : les dialogues et les états de l'IA en nœuds.

Critères : le dialogue du garde et sa machine à états s'éditent en nœuds et
donnent les mêmes fichiers qu'avant ; la démo se joue à l'identique (les
tests du garde et de la marchande, ailleurs, passent toujours).
"""

import copy
import json
import shutil
from pathlib import Path

import pytest

from orvyx.core import brain_graph
from orvyx.core import dialogue_graph as dg
from orvyx.core.language import LanguageDocument
from orvyx.runtime import brain as fmt

DEMO = Path.home() / "Bureau" / "demo_rpg"


def _demo(tmp_path) -> Path:
    if not (DEMO / "demo_rpg.orvyx").is_file():
        pytest.skip("démo absente (~/Bureau/demo_rpg)")
    root = tmp_path / "demo_rpg"
    shutil.copytree(DEMO, root, ignore=shutil.ignore_patterns("__pycache__"))
    return root


def _brains(scene: dict):
    def walk(entities):
        for e in entities:
            for c in e.get("components", []):
                if c.get("type_id") == "Brain":
                    yield e["name"], c["props"]
            yield from walk(e.get("children", []))
    yield from walk(scene.get("entities", []))


# --- dialogues : le format pur ---------------------------------------------------------

DIALOGUE = [
    "Bonjour.",
    {"if": "riche", "then": [{"text": "Tu es riche !", "end": True}], "else": []},
    {"text": "Que veux-tu ?", "speaker": "Marchande", "choices": [
        {"text": "Acheter", "if": "pieces", "then": ["Merci !"],
         "actions": [{"action": "set", "var": "achete"}]},
        {"text": "Partir"}]},
    {"actions": [{"action": "sound", "path": "a.wav"}], "goto": "fin"},
]


def test_un_dialogue_fait_l_aller_retour_sans_perte():
    graph = dg.to_graph(DIALOGUE)
    kinds = {n["id"]: n["type"] for n in graph["nodes"]}
    assert kinds["s0"] == "line" and kinds["s1"] == "branch" and kinds["s2"] == "choice"
    assert kinds["s2/choices/0"] == "option" and kinds["s3"] == "do"
    assert {"from": "s1", "out": "true", "to": "s1/then/0", "in": "in"} in graph["links"]
    assert {"from": "s2", "out": "o2", "to": "s2/choices/1", "in": "in"} in graph["links"]
    assert json.dumps(dg.from_graph(graph)) == json.dumps(DIALOGUE)
    xs = {(n["x"], n["y"]) for n in graph["nodes"]}
    assert len(xs) == len(graph["nodes"])                     # placés sans se chevaucher


def test_tous_les_dialogues_de_la_demo_font_l_aller_retour(tmp_path):
    root = _demo(tmp_path)
    for path in (root / "lang").glob("*.json"):
        dialogues = json.loads(path.read_text(encoding="utf-8"))["dialogues"]
        assert dialogues
        for key, steps in dialogues.items():
            back = dg.from_graph(dg.to_graph(steps))
            assert json.dumps(back, ensure_ascii=False) == json.dumps(steps, ensure_ascii=False), key


def test_deplacer_une_etape():
    steps = copy.deepcopy(DIALOGUE)
    assert dg.destination(steps, "s1", "true") == ((1, "then"), 0)
    assert dg.destination(steps, "s2", "o2") == ((2, "choices"), 1)
    assert dg.destination(steps, dg.START, "next") == ((), 0)
    assert dg.relocate(steps, (0,), (1, "else"), 0) == (0, "else", 0)
    assert steps[0]["else"] == ["Bonjour."]
    assert dg.relocate(steps, (0,), (0, "then"), 0) is None            # dans elle-même
    assert dg.relocate(steps, (1, "choices", 0), (), 0) is None         # un choix hors des choix
    assert dg.relocate(steps, (0,), (1, "choices"), 0) is None          # une étape dans les choix


def test_deplacer_une_etape_dans_toutes_les_langues(tmp_path):
    root = _demo(tmp_path)
    doc = LanguageDocument.load(root)
    before = {c: doc.step_text(c, "garde", (2, "choices", 1, "then", 0)) for c in ("fr", "en")}
    where = doc.relocate_step("garde", (2, "choices", 1, "then", 0), (2, "choices", 0, "then"), 1)
    assert where == (2, "choices", 0, "then", 1)
    for code, text in before.items():
        assert doc.step_text(code, "garde", where) == text
        assert doc._files[code]["dialogues"]["garde"][2]["choices"][1]["then"] == []
    assert doc.relocate_step("garde", (2,), (2, "choices", 0, "then"), 0) is None


# --- dialogues : la vue de LangEd ------------------------------------------------------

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
def langed(app):
    from orvyx.editor.ui.tabs.language_editor.language_editor_tab import LanguageEditorTab
    t = LanguageEditorTab(app)
    t.resize(1200, 800)
    yield t
    t.shutdown()
    t.deleteLater()


def test_le_dialogue_du_garde_en_noeuds_donne_les_memes_fichiers(langed, tmp_path):
    root = _demo(tmp_path)
    avant = {p.name: p.read_bytes() for p in (root / "lang").glob("*.json")}
    langed.load_project(str(root))
    langed.show_page(1)
    langed.select_dialogue("garde")
    ed = langed._dialogue
    ed.show_graph()
    g = ed.graph
    assert ed.views.currentWidget() is g and ed.toolbar.action("view.graph").isChecked()
    assert {"s0", "s1", "s2", "s2/choices/0", "s2/choices/1/then/0"} <= set(g.nodes)
    assert ("s2", "o1", "s2/choices/0", "in") in g.links
    assert not g.nodes["s0"].flags() & g.nodes["s0"].GraphicsItemFlag.ItemIsMovable

    # Un clic sur un nœud : l'étape choisie dans le formulaire (et l'arbre).
    from orvyx.editor.ui.common.node_graph import GraphView
    GraphView.select(g, ["s2/choices/0/then/0"])
    assert ed.current_path() == (2, "choices", 0, "then", 0)
    assert ed.text_edit.text().startswith("L'ancien t'envoie")
    ed.select_path((2,))                                       # et l'inverse
    assert g.selected_nodes() == ["s2"]

    # Tirer « Alors circule. » à la suite de l'autre choix, puis le remettre.
    g.connect_requested.emit("s2/choices/0/then/0", "next", "s2/choices/1/then/0", "in")
    assert ed.current_path() == (2, "choices", 0, "then", 1)
    assert ("s2/choices/0/then/0", "next", "s2/choices/0/then/1", "in") in g.links
    g.connect_requested.emit("s2/choices/1", "then", "s2/choices/0/then/1", "in")
    assert ed.current_path() == (2, "choices", 1, "then", 0)

    # Un réglage changé dans le formulaire, puis remis.
    ed.select_path((0,))
    ed._set_field("goto", "ancien")
    assert "ancien" in " ".join(g.nodes["s0"].view.lines)
    ed._set_field("goto", None)
    langed.save_document()
    apres = {p.name: p.read_bytes() for p in (root / "lang").glob("*.json")}
    assert apres == avant
    ed.show_graph(False)
    assert ed.views.currentWidget() is ed.tree


# --- IA : le format pur ----------------------------------------------------------------

def test_les_etats_de_la_demo_font_l_aller_retour(tmp_path):
    root = _demo(tmp_path)
    scene = json.loads((root / "scenes" / "village.scene").read_text(encoding="utf-8"))
    noms = []
    for name, props in _brains(scene):
        noms.append(name)
        for scale in (1.0, 2.0):
            back = brain_graph.from_graph(brain_graph.to_graph(props, scale))
            assert json.dumps(back) == json.dumps(props), name
    assert "Garde du pont" in noms


def test_etats_actions_et_transitions_en_noeuds():
    props = {"behaviour": "idle", "start": "A", "states": [
        {"name": "A", "x": 10, "y": 20, "enter": [{"action": "set", "var": "a"}],
         "exit": [{"action": "sound", "path": "s.wav"}, {"action": "quit"}],
         "transitions": [{"to": "B", "when": {"check": "timer", "seconds": 2}}]},
        {"name": "B", "behaviour": "wander"}]}
    graph = brain_graph.to_graph(props)
    ids = [n["id"] for n in graph["nodes"]]
    assert ids == ["state:A", "action:A:enter:0", "action:A:exit:0", "action:A:exit:1", "state:B"]
    links = {(lk["from"], lk["out"], lk["to"]) for lk in graph["links"]}
    assert ("state:A", "t1", "state:B") in links
    assert ("action:A:exit:0", "next", "action:A:exit:1") in links
    assert brain_graph.parse_id("action:Au poste:exit:3") == ("action", "Au poste", "exit", 3)
    # Une transition redirigée et un état déplacé dans le graphe : relus.
    for link in graph["links"]:
        if link["out"] == "t1":
            link["to"] = "state:A"
    graph["nodes"][0]["x"] = 50
    back = brain_graph.from_graph(graph)
    assert fmt.find(back, "A")["transitions"][0]["to"] == "A"
    assert fmt.find(back, "A")["x"] == 50 and fmt.find(back, "A")["y"] == 20


# --- IA : le panneau de ScenEd --------------------------------------------------------

def test_la_machine_du_garde_en_noeuds_donne_le_meme_fichier(app, tmp_path):
    from PySide6.QtWidgets import QApplication

    from orvyx.editor.ui.tabs.scene_editor.brain_panel import VIEW_SCALE
    from orvyx.editor.ui.tabs.scene_editor.scene_editor_tab import SceneEditorTab
    root = _demo(tmp_path)
    fichier = root / "scenes" / "village.scene"
    avant = fichier.read_bytes()
    tab = SceneEditorTab(app)
    tab.resize(1400, 900)
    assert app.project_manager.open(str(root))
    tab._load_scene(str(fichier))
    tab.show()
    QApplication.processEvents()
    garde = next(e for e in tab._doc.all_entities() if e.name == "Garde du pont")
    tab.on_entity_selected(garde.uid)
    panel = tab._brain
    g = panel.graph
    props = lambda: garde_props(tab)                            # noqa: E731
    assert {"state:Au poste", "state:Ronde", "state:Halte"} <= set(g.nodes)
    assert ("state:Ronde", "t1", "state:Halte", "in") in g.links
    assert g.nodes["state:Au poste"].view.title.startswith("▶")

    # Déplacer « Halte » puis la remettre.
    halte = fmt.find(props(), "Halte")
    x, y = halte["x"], halte["y"]
    g.moved.emit({"state:Halte": ((x + 40) * VIEW_SCALE, y * VIEW_SCALE)})
    assert fmt.find(props(), "Halte")["x"] == x + 40
    assert tab._doc.undo_text == "Move state Halte"
    g.moved.emit({"state:Halte": (x * VIEW_SCALE, y * VIEW_SCALE)})
    # Rediriger la transition de « Ronde » puis la remettre.
    g.connect_requested.emit("state:Ronde", "t1", "state:Au poste", "in")
    assert fmt.transitions(fmt.find(props(), "Ronde"))[0]["to"] == "Au poste"
    g.connect_requested.emit("state:Ronde", "t1", "state:Halte", "in")
    # Une transition tirée du « + » : ajoutée (puis retirée).
    g.connect_requested.emit("state:Halte", brain_graph.NEW_PORT, "state:Au poste", "in")
    assert [t["to"] for t in fmt.transitions(fmt.find(props(), "Halte"))] == ["Ronde", "Au poste"]
    tab._on_undo()
    assert len(fmt.transitions(fmt.find(props(), "Halte"))) == 1

    # L'état en cours dans le jeu lancé : un halo.
    g.live = "Ronde"
    g.refresh()
    assert g.nodes["state:Ronde"].view.live and not g.nodes["state:Halte"].view.live

    tab._save_scene(str(fichier))
    a, b = json.loads(avant), json.loads(fichier.read_bytes())
    assert [p for _n, p in _brains(a)] == [p for _n, p in _brains(b)]
    tab.shutdown()
    tab.deleteLater()


def garde_props(tab) -> dict:
    garde = next(e for e in tab._doc.all_entities() if e.name == "Garde du pont")
    return garde.get_component("Brain").props
