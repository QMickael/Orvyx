"""Sprint 11, ticket 11.9 : LogicEd, l'éditeur de graphes de nœuds (septième onglet)."""

import json

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtTest import QTest
from test_runtime_scripts import _projet

from orvyx.core import graph as g
from orvyx.core.checks import check_project
from orvyx.editor.backend.graph_document import GraphDocument, graph_files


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
    from orvyx.editor.ui.tabs.logic_editor.logic_editor_tab import LogicEditorTab
    t = LogicEditorTab(app)
    t.resize(1300, 800)
    t.show()
    yield t
    t.shutdown()
    t.deleteLater()


@pytest.fixture
def projet(app, tab, tmp_path):
    root = _projet(tmp_path)
    assert app.project_manager.open(str(root))
    assert tab.document is None                     # pas encore de graphe
    assert tab.new_graph("porte")
    return root


def _node(tab, node_id):
    return tab.document.node(node_id)


# --- document -------------------------------------------------------------------------

def test_document_ajouter_relier_annuler(tmp_path):
    doc = GraphDocument.create(tmp_path, "essai")
    assert doc.modified and doc.path == tmp_path / "logic" / "essai.graph"
    a = doc.add_node("action", 200, 0, {"action": "save"}, link_from=("n1", "out"))
    assert doc.links == [{"from": "n1", "out": "out", "to": a, "in": "in"}]
    b = doc.add_node("action", 200, 100, {"action": "quit"})
    assert doc.connect("n1", "out", b, "in")                       # remplace l'ancien lien
    assert doc.links == [{"from": "n1", "out": "out", "to": b, "in": "in"}]
    assert not doc.connect("n1", "out", b, "in")                   # déjà fait
    assert not doc.connect(a, "out", b, "if")                      # port inconnu
    assert doc.undo() and doc.links[0]["to"] == a
    assert doc.redo() and doc.links[0]["to"] == b
    doc.save()
    assert not doc.modified
    assert GraphDocument.open(doc.path).data == doc.data
    assert graph_files(tmp_path) == ["logic/essai.graph"]
    with pytest.raises(ValueError):
        GraphDocument.create(tmp_path, "essai")
    with pytest.raises(ValueError):
        GraphDocument.create(tmp_path, "mauvais nom")


def test_document_copier_coller_garde_les_liens_internes(tmp_path):
    doc = GraphDocument(tmp_path / "a.graph")
    a = doc.add_node("action", 0, 0, {"action": "save"}, link_from=("n1", "out"))
    b = doc.add_node("action", 0, 0, {"action": "quit"}, link_from=(a, "out"))
    fragment = doc.copy([a, b])
    assert len(fragment["nodes"]) == 2 and len(fragment["links"]) == 1   # pas celui de n1
    added = doc.paste(json.loads(json.dumps(fragment)), 10, 20)
    assert len(added) == 2 and not set(added) & {a, b}
    assert {"from": added[0], "out": "out", "to": added[1], "in": "in"} in doc.links
    assert doc.node(added[0])["x"] == 10
    assert doc.undo() and len(doc.nodes) == 3


def test_document_sequence_reduite_perd_les_liens_des_sorties_retirees(tmp_path):
    doc = GraphDocument(tmp_path / "a.graph")
    s = doc.add_node("sequence", 0, 0, {"count": 3})
    c = doc.add_node("action", 0, 0, {"action": "save"})
    assert doc.connect(s, "3", c, "in")
    assert doc.set_params(s, {"count": 2})
    assert doc.links == []


# --- onglet ---------------------------------------------------------------------------

def test_construire_la_porte_a_la_souris_donne_les_actions_ecrites_a_la_main(tab, projet):
    """Le critère du ticket : un graphe d'une dizaine de nœuds construit dans
    l'éditeur se traduit en actions identiques à celles écrites à la main, et
    chaque modification se défait par Ctrl+Z."""
    tab.view.select(["n1"])
    branch = tab.add_node("branch")                     # relié à l'événement
    tab.inspector.condition.set_condition("porte_ouverte")
    tab.inspector.condition._emit()
    tab.view.select([branch])
    son = tab.add_node("action:sound")                  # relié à « vrai »
    tab.inspector.action_params.set_param("path", "assets/sounds/porte.wav")
    tab.view.select([son])
    goto = tab.add_node("action:goto")
    tab.inspector.action_params.set_param("scene", "scenes/maison.scene")
    tab.view.select([branch])
    tab.add_node("action:dialog")                       # relié à « faux » (seule sortie libre)
    tab.inspector.action_params.set_param("key", "porte_fermee")
    tab.view.select([goto])
    sequence = tab.add_node("sequence")
    tab.view.select([sequence])
    wait = tab.add_node("wait")
    tab.inspector.seconds.setValue(0.5)
    tab.inspector.seconds.editingFinished.emit()
    tab.view.select([wait])
    tab.add_node("action:camera_shake")
    tab.view.select([sequence])
    tab.add_node("action:save")
    test = tab.add_node("condition", QPointF(0, 300))
    tab.inspector.condition.set_condition({"check": "has_item", "item": "clé"})
    tab.inspector.condition._emit()
    non = tab.add_node("not", QPointF(200, 300))
    assert tab.connect_ports(test, "value", non, "a")
    assert tab.connect_ports(non, "value", branch, "if")
    assert len(tab.document.nodes) == 11
    a_la_main = [{"if": {"not": {"check": "has_item", "item": "clé"}},
                  "then": [{"action": "sound", "path": "assets/sounds/porte.wav"},
                           {"action": "goto", "scene": "scenes/maison.scene"},
                           {"action": "wait", "seconds": 0.5},
                           {"action": "camera_shake"},
                           {"action": "save"}],
                  "else": [{"action": "dialog", "key": "porte_fermee"}]}]
    assert tab.document.translation() == {"start": a_la_main}
    assert not [p for p in tab.document.problems() if p.is_error]
    # Ctrl+Z défait chaque geste, jusqu'au graphe neuf
    gestes = 0
    while tab.document.can_undo:
        tab._toolbar.action("edit.undo").trigger()        # Ctrl+Z : commande edit.undo
        gestes += 1
        assert gestes < 40
    assert tab.document.data == g.new_graph()
    assert gestes == 18          # 10 nœuds, 6 réglages, 2 liens
    tab._toolbar.action("edit.redo").trigger()
    assert len(tab.document.nodes) == 2


def test_un_noeud_invalide_est_rouge_avec_une_infobulle(tab, projet):
    tab.view.select(["n1"])
    node_id = tab.add_node("action:goto")
    item = tab.view.nodes[node_id]
    assert item.view.problems == ["(goto) : réglage manquant : scene"]
    assert "réglage manquant" in item.toolTip()
    tab.inspector.action_params.set_param("scene", "scenes/main.scene")
    assert tab.view.nodes[node_id].view.problems == []


def test_glisser_un_lien_entre_deux_ports(tab, projet):
    tab.view.select([])
    node_id = tab.add_node("action:save", QPointF(300, 0))
    tab.view.set_zoom(1.0)
    tab.view.centerOn(250, 50)
    item = tab.view.nodes["n1"]
    sortie = tab.view.mapFromScene(item.ports[("out", True)].scene_center())
    entree = tab.view.mapFromScene(tab.view.nodes[node_id].ports[("in", False)].scene_center())
    viewport = tab.view.viewport()
    QTest.mousePress(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, sortie)
    QTest.mouseMove(viewport, (sortie + entree) / 2)
    QTest.mouseMove(viewport, entree)
    QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, entree)
    assert tab.document.links == [{"from": "n1", "out": "out", "to": node_id, "in": "in"}]


def test_glisser_un_noeud_le_deplace_en_un_geste(tab, projet):
    tab.view.set_zoom(1.0)
    tab.view.centerOn(100, 30)
    item = tab.view.nodes["n1"]
    depart = tab.view.mapFromScene(item.pos() + QPointF(60, 10))
    viewport = tab.view.viewport()
    QTest.mousePress(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, depart)
    for i in range(1, 6):
        QTest.mouseMove(viewport, depart + QPoint(20 * i, 10 * i))
    QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                       depart + QPoint(100, 50))
    assert (_node(tab, "n1")["x"], _node(tab, "n1")["y"]) == (100, 50)
    assert tab.document.undo() and _node(tab, "n1")["x"] == 0


def test_copier_coller_dupliquer_supprimer(tab, projet):
    tab.view.select(["n1"])
    a = tab.add_node("action:save")
    tab.view.select(["n1", a])
    assert tab.copy()
    collés = tab.paste()
    assert len(collés) == 2 and len(tab.document.nodes) == 4
    assert set(tab.view.selected_nodes()) == set(collés)
    assert len(tab.document.links) == 2                 # le lien copié avec ses nœuds
    doubles = tab.duplicate()
    assert len(doubles) == 2 and len(tab.document.nodes) == 6
    assert tab.delete_selection() and len(tab.document.nodes) == 4
    tab.view.select([a])
    assert tab.cut() and tab.document.node(a) is None
    assert g.translate_event(tab.document.data) == [{"action": "save"}]   # la copie collée
    lien = ("n1", "out", a, "in")
    assert lien not in [tuple(x.values()) for x in tab.document.links]


def test_cadre_de_commentaire_autour_de_la_selection(tab, projet):
    tab.view.select(["n1"])
    comment_id = tab.add_comment_around_selection()
    frame = tab.document.comment(comment_id)
    node = _node(tab, "n1")
    assert frame["x"] < node["x"] and frame["y"] < node["y"]
    assert tab.inspector.page == "comment"
    tab.inspector.comment_text.setText("La porte")
    tab.inspector.comment_text.editingFinished.emit()
    assert tab.document.comment(comment_id)["text"] == "La porte"
    tab.view.select([])
    assert tab.inspector.page == "graph"


def test_palette_recherche_et_entree(tab, projet):
    tab.search.setText("shake")
    shown = [tab.palette.topLevelItem(i) for i in range(tab.palette.topLevelItemCount())
             if not tab.palette.topLevelItem(i).isHidden()]
    assert len(shown) == 1
    tab.view.select([])
    tab.search.returnPressed.emit()
    assert any(n["params"].get("action") == "camera_shake" for n in tab.document.nodes)


def test_enregistrer_puis_rouvrir_et_verification_du_projet(tab, projet, app):
    tab.view.select(["n1"])
    node_id = tab.add_node("action:goto")
    tab.inspector.action_params.set_param("scene", "scenes/absente.scene")
    tab.save_document()
    assert (projet / "logic" / "porte.graph").is_file() and not tab.has_unsaved_changes()
    problemes = [p for p in check_project(projet) if p.file == "logic/porte.graph"]
    assert [p.ref for p in problemes] == [("node", node_id)]
    tab.view.select([])
    assert tab.reveal(projet / problemes[0].file, problemes[0].ref)
    assert tab.view.selected_nodes() == [node_id]
    state = tab.session_state()
    assert state["graph"] == "logic/porte.graph"


def test_la_fenetre_ouvre_un_graphe_signale_dans_logiced(app, tmp_path):
    from orvyx.editor.commands.project import editor_for
    from orvyx.editor.ui.main_window import MainWindow
    root = _projet(tmp_path)
    window = MainWindow(app)
    try:
        assert editor_for(window, root / "logic" / "x.graph") is window.logic_editor_tab
    finally:
        for t in window.editor_tabs:
            t.shutdown()
        window.deleteLater()


# --- entrées, zones et jeu lancé (ticket 11.10) -------------------------------------------

def test_inspecteur_evenement_d_entree_et_de_zone(tab, projet):
    insp = tab.inspector
    tab.view.select(["n1"])
    assert insp.page == "event"
    assert insp.event_kind.currentData() == "" and insp.event.text() == "start"
    insp.event_kind.setCurrentIndex(insp.event_kind.findData("pressed"))
    assert _node(tab, "n1")["params"]["event"] == "pressed:"       # l'action reste à choisir
    assert "attack" in [insp.event.itemText(i) for i in range(insp.event.count())]
    insp.event.setText("attack")
    insp.event.editingFinished.emit()
    assert _node(tab, "n1")["params"]["event"] == "pressed:attack"
    insp.event_kind.setCurrentIndex(insp.event_kind.findData("held"))  # même famille : gardée
    assert _node(tab, "n1")["params"]["event"] == "held:attack"
    insp.event_kind.setCurrentIndex(insp.event_kind.findData("enter"))
    assert _node(tab, "n1")["params"]["event"] == "enter"            # la zone qui porte le graphe
    insp.event_kind.setCurrentIndex(insp.event_kind.findData(""))
    assert _node(tab, "n1")["params"]["event"] == "start"
    for attendu in ("enter", "held:attack", "pressed:attack", "pressed:", "start"):
        tab.undo_edit()                                   # un geste par changement
        assert _node(tab, "n1")["params"]["event"] == attendu


def test_palette_propose_les_evenements_du_moteur(tab, projet):
    tab.view.select()
    node = tab.add_node("event:released")
    assert _node(tab, node)["params"] == {"event": "released:"}
    tab.view.select([node])
    assert tab.view.nodes[node].view.problems == ["action d'entrée manquante (pressed:dash…)"]
    from orvyx.editor.ui.tabs.logic_editor.node_views import describe_event
    assert describe_event("pressed:dash") == "Input pressed: dash"
    assert describe_event("exit") == "Player leaves this zone"


def test_les_noeuds_du_jeu_lance_s_allument(tab, projet):
    tab.save_document()
    action = tab.add_node("action:save")
    tab.on_game_status({"scene": "", "logic": {"logic/autre.graph": {"nodes": ["n1"]}}})
    assert tab.view.lit_nodes == []
    tab.on_game_status({"scene": "", "logic": {"logic/porte.graph": {"nodes": ["n1", action]}}})
    assert sorted(tab.view.lit_nodes) == sorted(["n1", action])
    assert tab.view.nodes["n1"].glow == 1.0
    tab.refresh()                                         # redessiné : toujours allumé
    assert tab.view.nodes["n1"].glow == 1.0
    for _ in range(40):
        tab.view._fade()
    assert tab.view.lit_nodes == [] and tab.view.nodes["n1"].glow == 0.0
