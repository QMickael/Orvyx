"""Ticket 9.4 : éditeur de dialogues dans LangEd (étapes, choix, conditions et
actions choisies dans des listes ; « jouer le dialogue » ; branches impossibles
à atteindre signalées)."""

import json
import shutil
from pathlib import Path

import pytest
from pyglet.window import key
from test_langed import _projet
from test_runtime_dialog import _tape, _tick

from orvyx.core import dialogue as fmt
from orvyx.core.language import LanguageDocument

DEMO = Path.home() / "Bureau" / "demo_rpg"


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
def tab(app):
    from orvyx.editor.ui.tabs.language_editor.language_editor_tab import LanguageEditorTab
    t = LanguageEditorTab(app)
    t.resize(1200, 800)
    yield t
    t.shutdown()
    t.deleteLater()


def _lire(root, code):
    return json.loads((root / "lang" / f"{code}.json").read_text(encoding="utf-8"))


def _nouveau(tab, root, cle="marchand"):
    tab.load_project(str(root))
    tab.show_page(1)
    assert tab.add_key(cle)
    return tab._dialogue


# --- modèle -------------------------------------------------------------------------

def test_la_structure_est_commune_a_toutes_les_langues(tmp_path):
    doc = LanguageDocument.load(_projet(tmp_path))
    doc.add_dialogue("marchand")
    path = doc.insert_step("marchand", (), 0, {"text": "Une potion ?", "choices": [
        {"text": "Acheter"}, {"text": "Partir"}]})
    assert path == (0,)
    doc.set_step_field("marchand", (0, "choices", 0), "actions",
                       [{"action": "set", "var": "achete"}])
    doc.set_step_text("en", "marchand", (0, "choices", 0), "Buy")
    en = doc._files["en"]["dialogues"]["marchand"]
    assert en[0]["choices"][0] == {"text": "Buy", "actions": [{"action": "set", "var": "achete"}]}
    assert en[0]["text"] == "" and doc.step_text("fr", "marchand", (0,)) == "Une potion ?"
    assert doc.move_step("marchand", (0, "choices", 1), -1) == (0, "choices", 0)
    assert doc.lines("en", "marchand") == ["", "", "Buy"]                # Partir, puis Buy
    assert doc.move_step("marchand", (0, "choices", 0), -1) is None     # déjà en haut
    doc.remove_step("marchand", (0, "choices", 1))
    assert fmt.texts(doc.structure("marchand")) == ["Une potion ?", "Partir"]
    assert doc.undo() and doc.undo()
    assert fmt.texts(doc.structure("marchand")) == ["Une potion ?", "Acheter", "Partir"]


def test_un_dialogue_simple_garde_ses_traductions_en_devenant_un_dialogue_a_choix(tmp_path):
    doc = LanguageDocument.load(_projet(tmp_path))
    avant_en = doc.lines("en", "garde")
    doc.set_step_field("garde", (0,), "if", "!vu_ancien")              # une condition
    assert doc.is_branched("garde")
    assert doc.lines("en", "garde") == avant_en
    assert doc._files["fr"]["dialogues"]["garde"][0] == {"text": "Halte !", "if": "!vu_ancien"}


def test_branches_impossibles_a_atteindre():
    steps = [
        {"if": "vu", "then": [{"text": "Re !", "if": "!vu"}, "Encore toi."],
         "else": ["Bonjour."]},
        {"text": "Achète !", "choices": [{"text": "Oui", "end": True},
                                         {"text": "Non", "goto": "adieu"}]},
        "Jamais dit.",
    ]
    assert fmt.unreachable(steps) == {(0, "then", 0): "never", (2,): "after_end"}
    assert fmt.unreachable([{"actions": [{"action": "set", "var": "x", "value": True}]},
                            {"if": "x", "then": ["a"], "else": ["b"]}]) == {(1, "else"): "branch_never"}
    assert fmt.unreachable([{"text": "a", "if": "p", "end": True}, "b"]) == {}   # « if » : peut-être


# --- conditions et actions --------------------------------------------------------

@pytest.mark.parametrize("condition", [
    None, "vu", "!vu", {"if": "vu", "entity": "self"}, {"not": {"if": "vu", "entity": "self"}},
    {"if": "pieces", "ge": 10}, {"if": "pv", "lt": 3, "entity": "self"},
    {"check": "scene", "scene": "scenes/maison.scene"}, {"check": "in_zone", "zone": "Pont"},
    {"check": "saved"}, {"any": ["a", "b"]},
])
def test_editeur_de_condition_aller_retour(app, condition):
    from orvyx.editor.ui.tabs.language_editor.dialogue_editor import ConditionEditor
    editor = ConditionEditor()
    editor.set_condition(condition)
    assert editor.condition() == condition


def test_editeur_de_condition_choisi_dans_la_liste(app):
    from orvyx.editor.ui.tabs.language_editor.dialogue_editor import ConditionEditor
    editor = ConditionEditor()
    vu = []
    editor.changed.connect(vu.append)
    editor.var.setCurrentText("pieces")
    editor.kind.setCurrentIndex(editor.kind.findData("compare"))
    editor.op.setCurrentIndex(editor.op.findData("ge"))
    editor.value.setText("10")
    editor.value.editingFinished.emit()
    assert vu[-1] == {"if": "pieces", "ge": 10}
    editor.owner.setCurrentIndex(1)
    assert vu[-1] == {"if": "pieces", "ge": 10, "entity": "self"}


def test_editeur_d_actions(app):
    from orvyx.editor.ui.tabs.language_editor.dialogue_editor import ActionListEditor
    editor = ActionListEditor()
    vu = []
    editor.changed.connect(vu.append)
    names = [a.data() for a in editor.menu.actions()]
    assert names[:3] == ["set", "add", "toggle"] and "goto" in names
    editor.add_action("set")
    editor.set_param("var", "achete")
    editor.add_action("add")
    editor.set_param("var", "pieces")
    editor.set_param("value", "-10")
    assert vu[-1] == [{"action": "set", "var": "achete"},
                      {"action": "add", "var": "pieces", "value": -10}]
    assert editor.list.item(1).text() == "pieces += -10"
    editor._move(-1)
    assert vu[-1][0]["action"] == "add"
    editor.remove_action()
    assert vu[-1] == [{"action": "set", "var": "achete"}]


# --- onglet ---------------------------------------------------------------------------

def test_construire_un_dialogue_dans_l_arbre(tab, tmp_path):
    root = _projet(tmp_path)
    ed = _nouveau(tab, root)
    manques = tab.document.missing_count()
    ed.add_line("Bonjour !")
    ed.add_choices("Que veux-tu ?", ("Acheter", "Partir"))
    assert ed.current_path() == (1,)
    ed.select_path((1, "choices", 1))
    ed.add_choice("Discuter")                                   # après « Partir »
    ed.select_path((1, "choices", 0))
    ed.add_line("Merci !")                                      # à la suite de « Acheter »
    assert ed.current_path() == (1, "choices", 0, "then", 0)
    ed.select_path((1,))
    ed.add_branch("riche")
    ed.select_path((2, "then"))
    ed.add_line("Tu es riche !")
    labels = [label for _p, label, _t in ed.items()]
    assert labels[:4] == ["« Bonjour ! »", "Choices : Que veux-tu ?", "→ Acheter", "« Merci ! »"]
    assert "If riche" in labels and "« Tu es riche ! »" in labels
    # Le tableau des traductions suit : les nouveaux textes manquent en anglais.
    assert tab._lines.rowCount() == 7
    assert tab.document.missing_count() == manques + 1           # « marchand » en anglais
    assert "marchand" in tab.document.missing("en").dialogues
    ed.select_path((0,))
    ed.move(1)
    assert ed.current_path() == (1,)
    ed.remove()
    assert len(tab.document.structure("marchand")) == 2
    tab.undo_edit()
    assert len(tab.document.structure("marchand")) == 3


def test_reglages_d_une_etape_depuis_le_formulaire(tab, tmp_path):
    root = _projet(tmp_path)
    ed = _nouveau(tab, root)
    ed.add_line("Salut")
    ed.text_edit.setText("Salut, voyageur")
    ed.text_edit.editingFinished.emit()
    ed.speaker_edit.setText("Marchand")
    ed.speaker_edit.editingFinished.emit()
    ed.condition.kind.setCurrentIndex(ed.condition.kind.findData("false"))
    ed.condition.var.setCurrentText("fache")
    ed.condition.var.lineEdit().editingFinished.emit()
    ed.actions.add_action("toggle")
    ed.actions.set_param("var", "salue")
    ed.end_check.setChecked(True)
    assert tab.document.structure("marchand") == [{
        "text": "Salut, voyageur", "speaker": "Marchand", "if": "!fache",
        "actions": [{"action": "toggle", "var": "salue"}], "end": True}]
    ed.end_check.setChecked(False)
    assert "end" not in tab.document.structure("marchand")[0]
    labels = [label for _p, label, _t in ed.items()]
    assert labels == ["« Salut, voyageur »   [if not fache · toggle (var: salue)]"]


def test_les_etapes_inatteignables_sont_signalees(tab, tmp_path):
    root = _projet(tmp_path)
    ed = _nouveau(tab, root)
    ed.add_line("Adieu.")
    ed.end_check.setChecked(True)
    ed.add_line("Personne ne lira ceci.")
    items = ed.items()
    assert items[0][2] == "" and items[1][2] == "Never reached: the dialogue has ended before"
    ed.select_path((1,))
    assert ed.hint.text() == "Never reached: the dialogue has ended before"


def test_jouer_le_dialogue_en_suivant_les_choix(tab, tmp_path):
    root = _projet(tmp_path)
    ed = _nouveau(tab, root)
    ed.add_choices("Une potion ?", ("Acheter", "Partir"))
    ed.select_path((0,))
    ed.condition.kind.setCurrentIndex(ed.condition.kind.findData("false"))
    ed.condition.var.setCurrentText("achete")
    ed.condition.var.lineEdit().editingFinished.emit()
    ed.select_path((0, "choices", 0))
    ed.actions.add_action("set")
    ed.actions.set_param("var", "achete")
    ed.add_line("Merci !")

    player = ed.play()
    assert player.text.text() == "Une potion ?"
    assert [player.choices.item(i).text() for i in range(2)] == ["Acheter", "Partir"]
    player.choose(1)                                            # Partir
    assert player.text.text() == "(end of the dialogue)"
    player.restart()
    player.choose(0)                                            # Acheter
    assert player.text.text() == "Merci !" and player.memory[""]["achete"] is True
    player.next()
    assert "→ Acheter" in player.history and "achete = true" in player.history
    player.restart()                                            # après l'achat : plus rien
    assert player.text.text() == "(end of the dialogue)"
    player.set_variable("achete", False)
    player.language.setCurrentIndex(1)                          # en anglais : textes manquants
    assert player.text.text() == "Une potion ?"                 # → langue par défaut
    player.close()


# --- critère d'acceptation ----------------------------------------------------------

def test_demo_un_marchand_cree_dans_l_editeur(tab, tmp_path):
    """Créer depuis l'éditeur un marchand qui propose « Acheter / Partir » et ne
    parle plus après l'achat."""
    if not (DEMO / "demo_rpg.orvyx").is_file():
        pytest.skip("démo absente (~/Bureau/demo_rpg)")
    root = tmp_path / "demo_rpg"
    shutil.copytree(DEMO, root, ignore=shutil.ignore_patterns("__pycache__"))

    ed = _nouveau(tab, root, "marchand")
    ed.add_choices("Une potion pour la route ?", ("Acheter", "Partir"))
    ed.condition.kind.setCurrentIndex(ed.condition.kind.findData("false"))   # si pas acheté
    ed.condition.var.setCurrentText("potion_achetee")
    ed.condition.var.lineEdit().editingFinished.emit()
    ed.select_path((0, "choices", 0))                                        # Acheter
    ed.actions.add_action("set")
    ed.actions.set_param("var", "potion_achetee")
    ed.add_line("Merci ! Bonne route.")
    ed.select_path((0, "choices", 1))                                        # Partir
    ed.add_line("Reviens quand tu veux.")
    for row, texte in enumerate(("A potion for the road?", "Buy", "Thank you! Safe travels.",
                                 "Leave", "Come back any time.")):
        tab._lines.item(row, 1).setText(texte)
    assert tab._status._fields["missing"].text() == "All translated"
    assert all(not tip for _p, _l, tip in ed.items())                         # tout est atteignable
    tab.save_document()
    assert _lire(root, "en")["dialogues"]["marchand"][0]["choices"][0]["text"] == "Buy"

    # La marchande de la démo prend ce dialogue (ScenEd : étiquette dialogue:marchand).
    from orvyx.core.scene import SceneDocument
    path = root / "scenes" / "village.scene"
    scene = SceneDocument.load(path)
    marchande = next(e for e in scene.all_entities() if e.name == "Marchande")
    marchande.tags = [t for t in marchande.tags if not t.startswith("dialogue:")] + [
        "dialogue:marchand"]
    scene.save(path)

    from test_runtime_saves import _aller, _entite
    from test_runtime_scripts import _engine
    engine = _engine(root)
    engine.screens.reset()
    _tick(engine)
    cible = _entite(engine, "Marchande")

    def parler():
        _aller(engine, cible.x, cible.y + 20)
        _tape(engine, key.RETURN)

    parler()                                                    # Partir : elle reparlera
    _tick(engine, 120)
    assert engine.dialog.choices == ["Acheter", "Partir"]
    _tape(engine, key.DOWN)
    _tape(engine, key.RETURN)
    assert engine.dialog.line == "Reviens quand tu veux."
    _tick(engine, 120)
    _tape(engine, key.RETURN)
    assert not engine.dialog.active
    parler()
    _tick(engine, 120)
    _tape(engine, key.RETURN)                                   # Acheter
    assert engine.dialog.line == "Merci ! Bonne route."
    _tick(engine, 120)
    _tape(engine, key.RETURN)
    assert engine.scripts.game["potion_achetee"] is True and not engine.dialog.active
    parler()                                                    # après l'achat : plus un mot
    assert not engine.dialog.active
