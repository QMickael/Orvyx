"""Sprint 11, ticket 11.9 : graphes de nœuds — format, vérification, traduction
(sans Qt) et actions ``wait`` / ``graph`` du moteur."""

import json
import logging

import pytest
from test_runtime_scripts import _engine, _projet, _tick

from orvyx.core import graph as g
from orvyx.core.checks import check_project
from orvyx.runtime import actions as fmt


def _graphe(nodes, links=(), comments=()):
    data = {"format": g.FORMAT, "version": g.VERSION, "nodes": [], "links": [],
            "comments": list(comments)}
    for node_id, kind, params in nodes:
        data["nodes"].append(g.new_node(kind, node_id, 0, len(data["nodes"]) * 10, params))
    for source, out, target, port in links:
        data["links"].append({"from": source, "out": out, "to": target, "in": port})
    return data


#: La porte de la maison, en nœuds : un événement, une condition, deux actions.
PORTE = _graphe(
    [("n1", "event", {"event": "start"}),
     ("n2", "branch", {"if": "porte_ouverte"}),
     ("n3", "action", {"action": "goto", "scene": "scenes/maison.scene", "spawn": "Entrée"}),
     ("n4", "action", {"action": "dialog", "key": "porte_fermee"}),
     ("n5", "action", {"action": "sound", "path": "assets/sounds/porte.wav"})],
    [("n1", "out", "n2", "in"), ("n2", "true", "n5", "in"), ("n5", "out", "n3", "in"),
     ("n2", "false", "n4", "in")])


# --- format ---------------------------------------------------------------------------

def test_un_nouveau_graphe_a_un_evenement_start_et_aucun_probleme_bloquant():
    graph = g.new_graph()
    assert g.events(graph) == ["start"]
    assert not [p for p in g.validate(graph) if p.is_error]
    assert g.translate(graph) == {"start": []}


def test_lecture_ecriture_aller_retour():
    text = g.dumps(PORTE)
    assert g.read(text) == PORTE
    assert json.loads(text)["format"] == "orvyx.graph"


@pytest.mark.parametrize("texte", ["{cassé", "[]", '{"format": "autre"}',
                                   '{"version": 99}', '{"nodes": 3}'])
def test_un_fichier_qui_n_est_pas_un_graphe_est_refuse(texte):
    with pytest.raises(ValueError):
        g.read(texte)


def test_les_listes_absentes_sont_completees():
    graph = g.read('{"nodes": [{"id": "n1", "type": "event"}]}')
    assert graph["links"] == [] and graph["comments"] == []
    assert graph["nodes"][0]["params"] == {}


def test_ports_typés_et_séquence_à_nombre_de_sorties_réglable():
    entrees, sorties = g.node_ports(g.new_node("branch", "n1"))
    assert [(p.name, p.kind) for p in entrees] == [("in", g.EXEC), ("if", g.VALUE)]
    assert [p.name for p in sorties] == ["true", "false"]
    sequence = g.new_node("sequence", "n2", params={"count": 4})
    assert [p.name for p in g.node_ports(sequence)[1]] == ["1", "2", "3", "4"]
    assert g.node_ports({"type": "inconnu"}) == ((), ())


def test_next_id_ne_reprend_jamais_un_identifiant():
    assert g.next_id(PORTE) == "n6"
    assert g.next_id({"nodes": [], "comments": [{"id": "c3"}]}, "c") == "c4"


def test_can_connect_refuse_les_sortes_differentes_et_le_meme_noeud():
    graph = _graphe([("n1", "event", None), ("n2", "branch", None), ("n3", "condition", None)])
    assert g.can_connect(graph, "n1", "out", "n2", "in")
    assert g.can_connect(graph, "n3", "value", "n2", "if")
    assert not g.can_connect(graph, "n1", "out", "n2", "if")        # exécution → valeur
    assert not g.can_connect(graph, "n2", "true", "n2", "in")       # sur lui-même
    assert not g.can_connect(graph, "n1", "nulle", "n2", "in")


# --- traduction -----------------------------------------------------------------------

def test_le_graphe_de_la_porte_donne_les_actions_ecrites_a_la_main():
    a_la_main = [{"if": "porte_ouverte",
                  "then": [{"action": "sound", "path": "assets/sounds/porte.wav"},
                           {"action": "goto", "scene": "scenes/maison.scene", "spawn": "Entrée"}],
                  "else": [{"action": "dialog", "key": "porte_fermee"}]}]
    assert g.translate(PORTE) == {"start": a_la_main}
    assert fmt.validate(a_la_main) == []


def test_sequence_attente_et_conditions_en_valeurs():
    graph = _graphe(
        [("e", "event", {"event": "dash"}), ("s", "sequence", {"count": 2}),
         ("a", "action", {"action": "set", "var": "vite", "value": True}),
         ("w", "wait", {"seconds": 0.5}),
         ("b", "action", {"action": "set", "var": "vite", "value": False}),
         ("br", "branch", {"if": None}), ("c1", "condition", {"if": "fatigue"}),
         ("c2", "condition", {"if": {"check": "in_zone", "zone": "Eau"}}),
         ("ou", "any", {}), ("non", "not", {}),
         ("d", "action", {"action": "camera_shake"})],
        [("e", "out", "s", "in"), ("s", "1", "a", "in"), ("a", "out", "w", "in"),
         ("w", "out", "b", "in"), ("s", "2", "br", "in"), ("c1", "value", "ou", "items"),
         ("c2", "value", "ou", "items"), ("ou", "value", "non", "a"), ("non", "value", "br", "if"),
         ("br", "true", "d", "in")])
    assert g.translate(graph)["dash"] == [
        {"action": "set", "var": "vite", "value": True},
        {"action": "wait", "seconds": 0.5},
        {"action": "set", "var": "vite", "value": False},
        {"if": {"not": {"any": ["fatigue", {"check": "in_zone", "zone": "Eau"}]}},
         "then": [{"action": "camera_shake"}]}]
    assert not [p for p in g.validate(graph) if p.is_error]


def test_deux_evenements_du_meme_nom_se_suivent_de_haut_en_bas():
    graph = _graphe([("e1", "event", None), ("a", "action", {"action": "quit"}),
                     ("e2", "event", None), ("b", "action", {"action": "save"})],
                    [("e1", "out", "a", "in"), ("e2", "out", "b", "in")])
    assert g.translate_event(graph) == [{"action": "quit"}, {"action": "save"}]
    assert g.translate_event(graph, "inconnu") == []


def test_un_noeud_atteint_par_deux_chemins_est_traduit_deux_fois():
    graph = _graphe([("e", "event", None), ("br", "branch", {"if": "x"}),
                     ("a", "action", {"action": "save"})],
                    [("e", "out", "br", "in"), ("br", "true", "a", "in"),
                     ("br", "false", "a", "in")])
    assert g.translate_event(graph) == [{"if": "x", "then": [{"action": "save"}],
                                         "else": [{"action": "save"}]}]


def test_une_boucle_est_coupee_et_signalee():
    graph = _graphe([("e", "event", None), ("a", "action", {"action": "save"}),
                     ("b", "action", {"action": "quit"})],
                    [("e", "out", "a", "in"), ("a", "out", "b", "in"), ("b", "out", "a", "in")])
    assert g.translate_event(graph) == [{"action": "save"}, {"action": "quit"}]
    boucles = {p.node for p in g.validate(graph) if "boucle" in p.message}
    assert boucles == {"a", "b"}


# --- vérification ---------------------------------------------------------------------

def _messages(graph):
    return {(p.node, p.message) for p in g.validate(graph)}


def test_les_noeuds_invalides_sont_signales_sur_le_bon_noeud():
    graph = _graphe(
        [("e", "event", {"event": ""}), ("a", "action", {"action": "voler"}),
         ("b", "action", {"action": "goto"}), ("c", "branch", {"if": None}),
         ("w", "wait", {"seconds": -1}), ("x", "event", {}),
         ("f", "action", {"action": "save", "if": "x"}),
         ("t", "condition", {"if": {"check": "inconnu"}})])
    graph["nodes"][5] = {"id": "x", "type": "inexistant", "params": {}}
    messages = _messages(graph)
    assert ("e", "nom d'événement vide") in messages
    assert ("a", "action inconnue « voler »") in messages
    assert ("b", "(goto) : réglage manquant : scene") in messages
    assert ("c", "condition manquante") in messages
    assert ("w", "durée invalide (un nombre de secondes, positif)") in messages
    assert ("x", "type de nœud inconnu « inexistant »") in messages
    assert any(n == "f" and "clé réservée" in m for n, m in messages)
    assert ("t", "test inconnu « inconnu »") in messages


def test_liens_invalides():
    graph = _graphe([("e", "event", None), ("a", "action", {"action": "save"}),
                     ("b", "action", {"action": "quit"}), ("c", "condition", {"if": "x"}),
                     ("n", "not", {})],
                    [("e", "out", "a", "in"), ("e", "out", "b", "in"),   # deux liens sur « out »
                     ("e", "out", "n", "a"),                             # exécution → valeur
                     ("a", "rien", "b", "in"), ("a", "out", "z", "in")])
    messages = _messages(graph)
    assert ("e", "plusieurs liens sur le port « out »") in messages
    assert ("n", "lien entre une exécution et une valeur (out → a)") in messages
    assert ("a", "sortie inconnue « rien »") in messages
    assert (None, "lien vers un nœud inconnu (a → z)") in messages
    assert ("n", "entrée manquante") not in messages               # elle est reliée (mal)


def test_un_noeud_que_rien_n_execute_est_un_avertissement():
    graph = _graphe([("e", "event", None), ("a", "action", {"action": "save"})])
    (probleme,) = g.validate(graph)
    assert probleme.node == "a" and not probleme.is_error
    sans_evenement = _graphe([("c", "condition", {"if": "x"})])
    assert [p.message for p in g.validate(sans_evenement)] == [
        "aucun événement : le graphe ne fait rien"]


# --- moteur ---------------------------------------------------------------------------

def _ecrire(root, nom, graph):
    dossier = root / g.FOLDER
    dossier.mkdir(exist_ok=True)
    (dossier / f"{nom}{g.EXTENSION}").write_text(g.dumps(graph), encoding="utf-8")


def test_wait_reprend_la_suite_apres_le_delai_et_s_arrete_en_pause(tmp_path):
    engine = _engine(_projet(tmp_path))
    actions = [{"action": "set", "var": "a", "value": 1},
               {"if": True, "then": [{"action": "wait", "seconds": 0.1},
                                     {"action": "set", "var": "b", "value": 2}]},
               {"action": "set", "var": "c", "value": 3}]
    assert engine.actions.run(actions)
    game = engine.scripts.game
    assert game.get("a") == 1 and "b" not in game and "c" not in game
    assert engine.actions.waiting == 1
    engine.screens.open_menu("pause")
    _tick(engine, 12)
    assert engine.paused and "b" not in game
    engine.screens.pop()
    _tick(engine, 12)
    assert game.get("b") == 2 and game.get("c") == 3          # la suite de la liste aussi
    assert engine.actions.waiting == 0


def test_wait_invalide_est_signale_et_ignore(tmp_path, caplog):
    engine = _engine(_projet(tmp_path))
    with caplog.at_level(logging.WARNING):
        ok = engine.actions.run([{"action": "wait", "seconds": "bientôt"},
                                 {"action": "set", "var": "x"}])
    assert not ok and engine.scripts.game.get("x") is True
    assert "durée invalide" in caplog.text


def test_l_action_graph_execute_l_evenement_du_graphe(tmp_path, caplog):
    root = _projet(tmp_path)
    graph = _graphe([("e", "event", {"event": "ouvrir"}),
                     ("a", "action", {"action": "set", "var": "ouvert", "value": True}),
                     ("w", "wait", {"seconds": 0.05}),
                     ("b", "action", {"action": "add", "var": "fois"})],
                    [("e", "out", "a", "in"), ("a", "out", "w", "in"), ("w", "out", "b", "in")])
    _ecrire(root, "porte", graph)
    engine = _engine(root)
    engine.actions.run([{"action": "graph", "path": "logic/porte.graph", "event": "ouvrir"},
                        {"action": "set", "var": "apres"}])
    game = engine.scripts.game
    assert game.get("ouvert") is True and "apres" not in game      # attend avec le graphe
    _tick(engine, 6)
    assert game.get("fois") == 1 and game.get("apres") is True
    with caplog.at_level(logging.WARNING):
        assert not engine.actions.run({"action": "graph", "path": "logic/porte.graph"})
        assert not engine.actions.run({"action": "graph", "path": "logic/absent.graph"})
    assert "pas d'événement « start »" in caplog.text and "illisible" in caplog.text


def test_un_graphe_qui_s_appelle_lui_meme_ne_bloque_pas_le_jeu(tmp_path, caplog):
    root = _projet(tmp_path)
    graph = _graphe([("e", "event", None),
                     ("a", "action", {"action": "graph", "path": "logic/boucle.graph"})],
                    [("e", "out", "a", "in")])
    _ecrire(root, "boucle", graph)
    engine = _engine(root)
    with caplog.at_level(logging.WARNING):
        assert not engine.actions.run({"action": "graph", "path": "logic/boucle.graph"})
    assert "trop d'actions imbriquées" in caplog.text


# --- vérification du projet -----------------------------------------------------------

def test_la_verification_du_projet_lit_les_graphes(tmp_path):
    root = _projet(tmp_path)
    graph = _graphe([("e", "event", None),
                     ("a", "action", {"action": "goto", "scene": "scenes/absente.scene"}),
                     ("b", "branch", {"if": {"check": "has_item", "item": "épée"}}),
                     ("c", "action", {"action": "graph", "path": "logic/autre.graph"}),
                     ("d", "action", {"action": "graph", "path": "logic/ok.graph",
                                      "event": "rien"}),
                     ("x", "action", {"action": "voler"})],
                    [("e", "out", "a", "in"), ("a", "out", "b", "in"), ("b", "true", "c", "in"),
                     ("b", "false", "d", "in"), ("d", "out", "x", "in")])
    _ecrire(root, "ok", graph)
    (root / "logic" / "casse.graph").write_text("{cassé", encoding="utf-8")
    problemes = [p for p in check_project(root) if p.file.startswith("logic/")]
    vus = {(p.file, p.ref, p.message) for p in problemes}
    assert ("logic/ok.graph", ("node", "a"), "(goto) : scène absente : scenes/absente.scene") in vus
    assert ("logic/ok.graph", ("node", "b"), "test has_item : objet inconnu « épée »") in vus
    assert ("logic/ok.graph", ("node", "c"), "(graph) : graphe absent : logic/autre.graph") in vus
    assert ("logic/ok.graph", ("node", "d"),
            "(graph) : pas d'événement « rien » dans logic/ok.graph") in vus
    assert ("logic/ok.graph", ("node", "x"), "action inconnue « voler »") in vus
    assert any(p.file == "logic/casse.graph" and "illisible" in p.message for p in problemes)
    assert all(p.is_error for p in problemes)
