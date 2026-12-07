"""Nœuds pour les entrées et les zones (Sprint 11, ticket 11.10).

Événements ``pressed:dash`` / ``held:`` / ``released:``, ``enter`` / ``exit``
d'une zone ; graphe branché sur une entité (composant ``Logic``) ou sur une
zone (propriété ``graphe``) ; nœuds exécutés écrits dans le fichier d'état
et allumés dans LogicEd.
"""

import json
import shutil
import sys
from pathlib import Path

import pytest
from pyglet.window import key
from test_degats_contact import _fin_du_fondu
from test_runtime_scripts import _engine, _projet, _tick

from orvyx.core import graph as g
from orvyx.core.checks import check_project
from orvyx.core.scene import SceneDocument
from orvyx.core.tilemap import TilemapDocument, TilemapObject

DEMO = Path.home() / "Bureau" / "demo_rpg"


@pytest.fixture(autouse=True)
def _imports_propres(tmp_path):
    path = list(sys.path)
    yield
    sys.path[:] = path
    for name, module in list(sys.modules.items()):
        if str(getattr(module, "__file__", None) or "").startswith(str(tmp_path)):
            del sys.modules[name]


def _graphe(*chaines, liens_valeur=()):
    """Graphe : chaque chaîne est ``(événement, [réglages d'action ou ("wait", s)])``."""
    nodes, links = [], []
    for y, (event, actions) in enumerate(chaines):
        nid = f"n{len(nodes) + 1}"
        nodes.append({"id": nid, "type": "event", "x": 0, "y": y * 200, "params": {"event": event}})
        previous = nid
        for x, action in enumerate(actions, 1):
            nid = f"n{len(nodes) + 1}"
            if isinstance(action, tuple):
                node = {"type": "wait", "params": {"seconds": action[1]}}
            else:
                node = {"type": "action", "params": action}
            nodes.append({"id": nid, "x": x * 240, "y": y * 200, **node})
            links.append({"from": previous, "out": "out", "to": nid, "in": "in"})
            previous = nid
    return {"format": g.FORMAT, "version": g.VERSION, "nodes": nodes, "links": links,
            "comments": []}


def _ecrire(root, nom, graphe):
    (root / "logic").mkdir(exist_ok=True)
    (root / "logic" / nom).write_text(g.dumps(graphe), encoding="utf-8")
    return f"logic/{nom}"


def _brancher(root, chemin):
    """Composant Logic sur le héros des deux scènes."""
    for nom in ("village", "maison"):
        doc = SceneDocument.load(root / "scenes" / f"{nom}.scene")
        heros = next(e for e in doc.all_entities() if e.name == "Héros")
        heros.add_component("Logic").props["graph"] = chemin
        doc.save(root / "scenes" / f"{nom}.scene")


def _commandes(root, section):
    manifeste = next(root.glob("*.orvyx"))
    data = json.loads(manifeste.read_text())
    data["input"] = section
    manifeste.write_text(json.dumps(data))


def _zone(root, nom, x, y, props):
    carte = TilemapDocument.load(root / "maps" / "carte.tmj")
    calque = next(layer for layer in carte.layers if getattr(layer, "name", "") == "Événements")
    calque.add_object(TilemapObject(0, nom, "rect", x, y, 30, 30, properties=props))
    calque.add_object(TilemapObject(0, "Arrivée", "point", 260, 60))
    carte.save(root / "maps" / "carte.tmj")


def _aller(engine, x, y, n=3):
    from orvyx.runtime.tree import translate
    heros = engine.entities.player.entity
    translate(heros, x - heros.x, y - heros.y)
    _tick(engine, n)


# ── Format ──────────────────────────────────────────────────────────────────

def test_noms_d_evenements():
    assert g.split_event("pressed:dash") == ("pressed", "dash")
    assert g.split_event(" held : dash ") == ("held", "dash")
    assert g.split_event("enter") == ("enter", "")
    assert g.split_event("exit:Porte : maison") == ("exit", "Porte : maison")
    assert g.split_event("start") == ("", "start")
    assert g.split_event("ouvrir:coffre") == ("", "ouvrir:coffre")          # nom libre
    for nom in ("pressed:dash", "released:attack", "enter", "exit:Pont", "start"):
        assert g.join_event(*g.split_event(nom)) == nom
    assert g.join_event("pressed", "") == "pressed:"


def test_evenement_d_entree_sans_action():
    noeud = g.new_node("event", "n1", params={"event": "pressed:"})
    assert g.node_problems(noeud) == ["action d'entrée manquante (pressed:dash…)"]
    assert g.node_problems(g.new_node("event", "n1", params={"event": "enter"})) == []


def test_traduction_tracee():
    graphe = _graphe(("start", [{"action": "set", "var": "a"}, ("wait", 1)]))
    graphe["nodes"].append({"id": "n9", "type": "sequence", "x": 0, "y": 500,
                            "params": {"count": 2}})
    graphe["links"].append({"from": "n3", "out": "out", "to": "n9", "in": "in"})
    assert g.translate(graphe) == {"start": [{"action": "set", "var": "a"},
                                             {"action": "wait", "seconds": 1}]}
    trace = g.translate(graphe, trace=True)["start"]
    assert trace == [{"_node": "n1"}, {"action": "set", "var": "a", "_node": "n2"},
                     {"action": "wait", "seconds": 1, "_node": "n3"}, {"_node": "n9"}]
    assert [g.is_mark(a) for a in trace] == [True, False, False, True]


# ── Moteur ──────────────────────────────────────────────────────────────────

def test_dash_appuye_tenu_relache(tmp_path):
    root = _projet(tmp_path)
    _commandes(root, {"dash": {"keys": ["LSHIFT"]}})
    chemin = _ecrire(root, "heros.graph", _graphe(
        ("start", [{"action": "set", "var": "debut"}]),
        ("pressed:dash", [{"action": "add", "var": "appuye"}]),
        ("held:dash", [{"action": "add", "var": "tenu"}]),
        ("released:dash", [{"action": "add", "var": "relache"}])))
    _brancher(root, chemin)
    engine = _engine(root)
    assert engine.scripts.game.get("debut") is True                   # la scène est chargée
    assert [(a.path, [e for _k, _a, e in a.inputs]) for a in engine.logic.attached] == [
        (chemin, ["pressed:dash", "held:dash", "released:dash"])]
    engine.input.on_key_press(key.LSHIFT, 0)
    _tick(engine, 5)
    engine.input.on_key_release(key.LSHIFT, 0)
    _tick(engine, 2)
    game = engine.scripts.game
    assert (game["appuye"], game["tenu"], game["relache"]) == (1, 5, 1)


def test_pas_d_entree_pendant_un_dialogue_ni_en_pause(tmp_path):
    root = _projet(tmp_path)
    _commandes(root, {"dash": {"keys": ["LSHIFT"]}})
    _brancher(root, _ecrire(root, "heros.graph", _graphe(
        ("pressed:dash", [{"action": "add", "var": "appuye"}]))))
    engine = _engine(root)
    assert engine.dialog.start("garde", "Garde")
    engine.input.on_key_press(key.LSHIFT, 0)
    _tick(engine)
    engine.input.on_key_release(key.LSHIFT, 0)
    _tick(engine)
    assert "appuye" not in engine.scripts.game


def test_boost_accelere_le_joueur_un_instant(tmp_path):
    root = _projet(tmp_path)
    engine = _engine(root)
    acteur = engine.entities.player
    assert engine.actions.run({"action": "boost", "factor": 3, "duration": 0.1})
    assert (acteur.boost, acteur.boost_time) == (3.0, 0.1)
    engine.input.on_key_press(key.RIGHT, 0)
    _tick(engine, 2)                       # une image pour l'entrée, une pour la physique
    x = acteur.entity.x
    _tick(engine, 3)
    rapide = acteur.entity.x - x
    _tick(engine, 10)
    x = acteur.entity.x
    _tick(engine, 3)
    assert rapide == pytest.approx(3 * (acteur.entity.x - x), rel=0.05)
    assert acteur.boost_time == 0.0


def test_zone_avec_graphe_et_evenement_de_zone_nommee(tmp_path):
    root = _projet(tmp_path)
    porte = _ecrire(root, "porte.graph", _graphe(
        ("enter", [{"action": "add", "var": "entrees"}]),
        ("exit", [{"action": "add", "var": "sorties"}])))
    _zone(root, "Pont", 100, 20, {"graphe": porte, "action": json.dumps(
        {"action": "add", "var": "action_aussi"})})
    _brancher(root, _ecrire(root, "heros.graph", _graphe(
        ("enter:Pont", [{"action": "set", "var": "sur_le_pont"}]),
        ("exit:Pont", [{"action": "set", "var": "sur_le_pont", "value": False}]))))
    engine = _engine(root)
    _aller(engine, 115, 35)
    game = engine.scripts.game
    assert (game["entrees"], game["action_aussi"], game["sur_le_pont"]) == (1, 1, True)
    _aller(engine, 200, 150)
    assert (game["sorties"], game["sur_le_pont"]) == (1, False)


def test_porte_en_graphe(tmp_path):
    root = _projet(tmp_path)
    porte = _ecrire(root, "porte.graph", _graphe(
        ("enter", [{"action": "goto", "scene": "scenes/maison.scene", "spawn": "Arrivée"}])))
    _zone(root, "Porte", 100, 20, {"graphe": porte})
    engine = _engine(root)
    _aller(engine, 115, 35)
    _fin_du_fondu(engine)
    assert engine.scene_path.name == "maison.scene"
    _aller(engine, 115, 35, n=1)                       # arrivée sur la porte : pas d'aller-retour
    assert engine.level.arriving and engine.level.pending is None


def test_graphe_absent_ou_illisible_ne_casse_rien(tmp_path, caplog):
    root = _projet(tmp_path)
    (root / "logic").mkdir()
    (root / "logic" / "casse.graph").write_text("{pas du json", encoding="utf-8")
    _zone(root, "Pont", 100, 20, {"graphe": "logic/absent.graph"})
    _brancher(root, "logic/casse.graph")
    engine = _engine(root)
    _aller(engine, 115, 35)
    assert engine.logic.attached == []
    messages = " ".join(r.getMessage() for r in caplog.records)
    assert "casse.graph illisible" in messages and "absent.graph illisible" in messages


def test_les_noeuds_executes_vont_dans_le_fichier_d_etat(tmp_path, monkeypatch):
    from orvyx.runtime.engine import STATUS_ENV
    root = _projet(tmp_path)
    _commandes(root, {"dash": {"keys": ["LSHIFT"]}})
    graphe = _graphe(("pressed:dash", [{"action": "add", "var": "n"}, ("wait", 0.5),
                                       {"action": "add", "var": "n"}]))
    _brancher(root, _ecrire(root, "heros.graph", graphe))
    statut = tmp_path / "statut.json"
    monkeypatch.setenv(STATUS_ENV, str(statut))
    engine = _engine(root)
    _tick(engine, 15)
    assert json.loads(statut.read_text())["logic"] == {}
    engine.input.on_key_press(key.LSHIFT, 0)
    _tick(engine)
    engine.input.on_key_release(key.LSHIFT, 0)
    _tick(engine, 14)
    data = json.loads(statut.read_text())
    assert data["logic"]["logic/heros.graph"]["nodes"] == ["n1", "n2", "n3"]
    _tick(engine, 30)                                  # l'attente finie : le dernier nœud
    lus = json.loads(statut.read_text())["logic"]
    assert engine.scripts.game["n"] == 2
    assert lus in ({}, {"logic/heros.graph": {"nodes": ["n4"], "runs": 4}})
    # Sans éditeur : aucune trace.
    monkeypatch.delenv(STATUS_ENV)
    engine = _engine(root)
    assert not engine.actions.tracing
    assert "_node" not in json.dumps(engine.actions.graph_events("logic/heros.graph"))


# ── Vérification du projet ──────────────────────────────────────────────────

def test_verification_des_graphes_branches(tmp_path):
    root = _projet(tmp_path)
    _ecrire(root, "heros.graph", _graphe(
        ("pressed:foncer", [{"action": "set", "var": "a"}]),
        ("enter:Pont fantôme", [{"action": "set", "var": "b"}]),
        ("enter", [{"action": "set", "var": "c"}])))
    _ecrire(root, "rien.graph", _graphe(("start", [{"action": "set", "var": "d"}])))
    _brancher(root, "logic/heros.graph")
    _zone(root, "Pont", 100, 20, {"graphe": "logic/rien.graph"})
    _zone(root, "Gué", 160, 20, {"graphe": "logic/absent.graph"})
    messages = [(p.file, p.message) for p in check_project(root)]
    assert ("logic/heros.graph", "action d'entrée inconnue « foncer » (section « input » "
            "du manifeste)") in messages
    assert ("scenes/village.scene", "logic/heros.graph : zone introuvable dans les cartes : "
            "« Pont fantôme »") in messages
    assert any(m.startswith("événement « enter » sans zone") for _f, m in messages)
    assert ("maps/carte.tmj", "le graphe logic/rien.graph n'a ni événement « enter » ni "
            "« exit » : il ne fait rien ici") in messages
    assert ("maps/carte.tmj", "graphe absent : logic/absent.graph") in messages


# ── Critères d'acceptation, dans la démo ────────────────────────────────────

@pytest.fixture
def demo(tmp_path):
    if not (DEMO / "logic" / "heros.graph").is_file():
        pytest.skip("démo absente ou sans graphes (~/Bureau/demo_rpg)")
    root = tmp_path / "demo_rpg"
    shutil.copytree(DEMO, root, ignore=shutil.ignore_patterns("__pycache__"))
    return root


def test_demo_dash_fait_foncer_le_heros_sans_script(demo):
    engine = _engine(demo)
    engine.screens.reset()
    _tick(engine, 2)
    acteur = engine.entities.player
    assert acteur.entity.get_component("Logic") is not None
    assert "dash" not in (demo / "scripts" / "heros.py").read_text(encoding="utf-8")

    def pas(n=6):
        x = acteur.entity.x
        _tick(engine, n)
        return acteur.entity.x - x

    engine.input.on_key_press(key.RIGHT, 0)
    _tick(engine, 2)
    normal = pas()
    engine.input.on_key_press(key.LSHIFT, 0)
    _tick(engine)
    engine.input.on_key_release(key.LSHIFT, 0)
    vite = pas()
    assert vite > 2 * normal
    _tick(engine, 20)
    assert pas() == pytest.approx(normal, rel=0.05)              # un court instant seulement
    # Pas de nouvel élan avant la fin de la pause (variable « fonce » du héros).
    engine.input.on_key_press(key.LSHIFT, 0)
    _tick(engine)
    engine.input.on_key_release(key.LSHIFT, 0)
    assert engine.entities.player.boost_time == 0.0
    _tick(engine, 40)
    engine.input.on_key_press(key.LSHIFT, 0)
    _tick(engine)
    assert engine.entities.player.boost_time > 0.0


def test_demo_porte_de_la_maison_en_graphe(demo):
    carte = json.loads((demo / "maps" / "village.tmj").read_text(encoding="utf-8"))
    porte = next(o for layer in carte["layers"] for o in layer.get("objects", ())
                 if o["name"] == "Porte : maison du héros")
    assert porte["properties"] == {"graphe": "logic/porte_maison.graph"}
    engine = _engine(demo)
    engine.screens.reset()
    _tick(engine, 2)
    assert engine.scene_path.name == "village.scene"
    _aller(engine, porte["x"] + porte["width"] / 2, porte["y"] + porte["height"] / 2)
    _fin_du_fondu(engine)
    assert engine.scene_path.name == "maison.scene"
    entree = engine.level.spawn_point("Entrée")
    heros = engine.entities.player.entity
    assert entree is not None and (heros.x, heros.y) == pytest.approx(entree)


def test_demo_verifiee_sans_nouveau_probleme(demo):
    problemes = [p for p in check_project(demo) if "logic" in p.file or "graphe" in p.message]
    assert problemes == []
