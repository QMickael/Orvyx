"""Annulation commune dans ScenEd (Sprint 10, ticket 10.15) : l'inspecteur,
le panneau « États de l'IA » et la vue partagent une seule pile, avec des
libellés clairs ; une modification continue ne fait qu'une étape."""

import shutil
from pathlib import Path

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

from orvyx.runtime import brain as fmt  # noqa: E402

DEMO = Path.home() / "Bureau" / "demo_rpg"
GAUCHE = Qt.MouseButton.LeftButton
CTRL = Qt.KeyboardModifier.ControlModifier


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
def village(app, tmp_path):
    if not (DEMO / "demo_rpg.orvyx").is_file():
        pytest.skip("démo absente (~/Bureau/demo_rpg)")
    from PySide6.QtWidgets import QApplication

    from orvyx.editor.ui.tabs.scene_editor.scene_editor_tab import SceneEditorTab
    root = tmp_path / "demo_rpg"
    shutil.copytree(DEMO, root, ignore=shutil.ignore_patterns("__pycache__"))
    tab = SceneEditorTab(app)
    tab.resize(1400, 900)
    assert app.project_manager.open(str(root))
    tab._load_scene(str(root / "scenes" / "village.scene"))
    tab.show()
    QApplication.processEvents()
    yield tab
    tab.shutdown()
    tab.deleteLater()


def _garde(tab):
    return next(e for e in tab._doc.all_entities() if e.name == "Garde du pont")


def _brain(tab):
    return _garde(tab).get_component("Brain").props


def _champ(tab, type_id, cle):
    section = next(s for s in tab._inspector._sections if s.type_id == type_id)
    return section._field_widgets[cle]


def _ctrl(widget, touche):
    from PySide6.QtWidgets import QApplication
    widget.setFocus()
    QApplication.processEvents()
    QTest.keyClick(widget, touche, CTRL)
    QApplication.processEvents()


def test_trois_modifications_trois_annulations(village):
    """Critère : déplacer un état, changer une transition puis la vitesse du
    garde ; trois Ctrl+Z défont les trois actions dans l'ordre inverse, quel
    que soit le panneau qui a le focus."""
    tab = village
    tab.on_entity_selected(_garde(tab).uid)
    brain, graphe = tab._brain, tab._brain.graph
    depart = (fmt.find(_brain(tab), "Halte")["x"], fmt.find(_brain(tab), "Halte")["y"])

    # 1. Déplacer l'état « Halte » (glisser : plusieurs mouvements, une étape).
    rect = graphe.node_rect("Halte")                                   # par l'en-tête du nœud
    centre = graphe.mapFromScene(rect.topLeft() + QPointF(rect.width() / 2, 10))
    vue = graphe.viewport()
    QTest.mousePress(vue, GAUCHE, pos=centre)
    for dy in (10, 20, 30, 40):
        QTest.mouseMove(vue, centre + QPoint(0, dy))
    QTest.mouseRelease(vue, GAUCHE, pos=centre + QPoint(0, 40))
    deplace = (fmt.find(_brain(tab), "Halte")["x"], fmt.find(_brain(tab), "Halte")["y"])
    assert deplace != depart
    assert tab._doc.undo_text == "Move state Halte"

    # 2. Changer la transition de « Ronde » : elle mène à « Au poste ».
    graphe.select("Ronde")
    brain.transitions.setCurrentRow(0)
    i = brain.target.findData("Au poste")
    brain.target.setCurrentIndex(i)
    brain.target.activated.emit(i)                                     # choisi dans la liste
    assert fmt.transitions(fmt.find(_brain(tab), "Ronde"))[0]["to"] == "Au poste"
    assert tab._doc.undo_text == "Change transition of Ronde"

    # 3. Changer la vitesse du garde (frappe : plusieurs valeurs, une étape).
    vitesse = _champ(tab, "Brain", "speed")
    for v in (30, 35, 40):
        vitesse.setValue(v)
    assert _brain(tab)["speed"] == 40
    assert tab._doc.undo_text == "Change Speed"

    annuler = tab._toolbar.action("edit.undo")
    assert annuler.text() == "Undo: Change Speed"
    assert annuler.toolTip() == "Undo: Change Speed (Ctrl+Z)"

    # Trois Ctrl+Z, chacun depuis un panneau différent.
    _ctrl(_champ(tab, "Brain", "speed"), Qt.Key.Key_Z)                 # dans le champ lui-même
    assert _brain(tab)["speed"] == 26
    assert tab._status.currentMessage() == "Undone: Change Speed"
    _ctrl(tab._brain.graph, Qt.Key.Key_Z)
    assert fmt.transitions(fmt.find(_brain(tab), "Ronde"))[0]["to"] == "Halte"
    assert _brain(tab)["speed"] == 26
    _ctrl(tab._hierarchy, Qt.Key.Key_Z)
    halte = fmt.find(_brain(tab), "Halte")
    assert (halte["x"], halte["y"]) == depart
    # Et Ctrl+Y refait dans l'ordre.
    _ctrl(tab._canvas, Qt.Key.Key_Y)
    halte = fmt.find(_brain(tab), "Halte")
    assert (halte["x"], halte["y"]) == deplace


def test_une_suite_de_modifications_d_un_panneau_a_l_autre(village):
    """Le regroupement est commun : changer la vitesse, déplacer un état, puis
    rechanger la vitesse fait trois étapes (pas deux)."""
    tab = village
    tab.on_entity_selected(_garde(tab).uid)
    vitesse = _champ(tab, "Brain", "speed")
    vitesse.setValue(30)
    tab._brain._on_dragged("Halte", 400, 200)
    tab._brain.graph.drag_finished.emit()
    vitesse = _champ(tab, "Brain", "speed")
    vitesse.setValue(50)
    tab._on_undo()
    assert _brain(tab)["speed"] == 30                                   # seulement la dernière
    tab._on_undo()
    assert fmt.find(_brain(tab), "Halte")["x"] != 400
    tab._on_undo()
    assert _brain(tab)["speed"] == 26


def test_supprimer_ou_dupliquer_plusieurs_entites_en_une_etape(village):
    tab = village
    noms = ("Garde du pont", "Ancien")
    uids = [next(e.uid for e in tab._doc.all_entities() if e.name == n) for n in noms]
    avant = len(tab._doc.all_entities())
    tab.on_selection_changed(uids)
    tab._on_duplicate_entity()
    assert tab._doc.undo_text == "Duplicate 2 entities"
    tab._on_undo()
    assert len(tab._doc.all_entities()) == avant
    tab.on_selection_changed(uids)
    tab._on_delete_entity()
    assert tab._doc.undo_text == "Delete 2 entities"
    tab._on_undo()
    assert len(tab._doc.all_entities()) == avant


def test_glisser_une_entite_dans_la_vue(village):
    tab = village
    from PySide6.QtWidgets import QApplication
    garde = _garde(tab)
    garde.locked = False
    tab.on_entity_selected(garde.uid)
    canvas = tab._canvas
    x, y = garde.x, garde.y
    depart = canvas.world_to_screen(x, y).toPoint()
    QTest.mousePress(canvas, GAUCHE, pos=depart)
    for d in (5, 10, 15, 20):
        QTest.mouseMove(canvas, depart + QPoint(d, 0))
    QTest.mouseRelease(canvas, GAUCHE, pos=depart + QPoint(20, 0))
    QApplication.processEvents()
    assert _garde(tab).x != x
    assert tab._doc.undo_text == "Move Garde du pont"
    tab._on_undo()
    assert (_garde(tab).x, _garde(tab).y) == (x, y)                     # une seule étape


def test_libelles_traduits(village, app):
    app.set_language("fr")
    tab = village
    tab.on_entity_selected(_garde(tab).uid)
    tab._brain._on_dragged("Halte", 400, 200)
    assert tab._doc.undo_text == "Déplacer l'état Halte"
    _champ(tab, "Brain", "speed").setValue(30)
    assert tab._doc.undo_text == "Modifier « Vitesse »"
    tab._refresh_toolbar_state()
    assert tab._toolbar.action("edit.undo").text() == "Annuler : Modifier « Vitesse »"
