"""LangEd et LanguageDocument (Sprint 8, ticket 8.7)."""

import json
import shutil
from pathlib import Path

import pytest

from orvyx.core import project as core_project
from orvyx.core.language import LanguageDocument

DEMO = Path.home() / "Bureau" / "demo_rpg"

FR = {"language": "Français", "texts": {"Ancien": "Ancien", "Coffre": "Coffre"},
      "dialogues": {"garde": ["Halte !", "Personne ne passe."], "panneau": "← Forêt"},
      "notes": "gardé tel quel"}
EN = {"texts": {"Ancien": "Elder"}, "dialogues": {"garde": ["Halt!"]}}


def _projet(tmp_path):
    root, _ = core_project.create_project("Jeu", tmp_path, template="Empty",
                                          languages=["fr", "en"], default_lang="fr")
    (root / "lang").mkdir(exist_ok=True)
    (root / "lang" / "fr.json").write_text(json.dumps(FR), encoding="utf-8")
    (root / "lang" / "en.json").write_text(json.dumps(EN), encoding="utf-8")
    return root


def _lire(root, code):
    return json.loads((root / "lang" / f"{code}.json").read_text(encoding="utf-8"))


# ── Cœur ────────────────────────────────────────────────────────────────────

def test_lecture_et_manques(tmp_path):
    doc = LanguageDocument.load(_projet(tmp_path))
    assert doc.languages == ["fr", "en"] and doc.default == "fr"
    assert doc.name_of("fr") == "Français" and doc.name_of("en") == "English"
    assert doc.text_keys() == ["Ancien", "Coffre"]
    assert doc.lines("fr", "panneau") == ["← Forêt"]                  # une chaîne : une réplique
    assert doc.missing("en").texts == ["Coffre"]
    assert doc.missing("en").dialogues == ["garde", "panneau"]        # 1 réplique sur 2 ; absent
    assert doc.missing("fr").count == 0
    assert doc.missing_count() == 3 and not doc.modified


def test_modifier_annuler_retablir(tmp_path):
    doc = LanguageDocument.load(_projet(tmp_path))
    doc.set_text("en", "Coffre", "Chest")
    doc.set_line("en", "garde", 1, "Nobody crosses.")
    assert doc.modified and doc.missing("en").dialogues == ["panneau"]
    assert doc.undo() and doc.lines("en", "garde") == ["Halt!"]
    assert doc.undo() and doc.text("en", "Coffre") == ""
    assert not doc.can_undo and not doc.modified
    assert doc.redo() and doc.text("en", "Coffre") == "Chest"
    assert doc.can_redo


def test_cles_et_repliques(tmp_path):
    doc = LanguageDocument.load(_projet(tmp_path))
    assert doc.add_text("Marchande") and not doc.add_text("Ancien") and not doc.add_text(" ")
    assert "Marchande" in doc.text_keys() and doc.missing("en").texts == ["Coffre"]
    assert doc.rename_text("Ancien", "ancien.nom")
    assert doc.text_keys()[0] == "ancien.nom" and doc.text("en", "ancien.nom") == "Elder"
    assert doc.remove_text("Coffre") and "Coffre" not in doc.text_keys()
    doc.set_text("fr", "Marchande", "")                               # vide partout : la clé reste
    assert "Marchande" in doc.text_keys()

    doc.insert_line("garde", 1)                                       # entre les deux répliques
    assert doc.lines("fr", "garde") == ["Halte !", "", "Personne ne passe."]
    assert doc.lines("en", "garde") == ["Halt!", ""]
    doc.remove_line("garde", 0)
    assert doc.lines("fr", "garde") == ["", "Personne ne passe."]
    assert doc.add_dialogue("forgeron") and doc.lines("fr", "forgeron") == []
    assert doc.rename_dialogue("forgeron", "forge") and "forge" in doc.dialogue_keys()
    assert doc.remove_dialogue("forge") and "forge" not in doc.dialogue_keys()


def test_ajouter_une_langue_et_enregistrer(tmp_path):
    root = _projet(tmp_path)
    doc = LanguageDocument.load(root)
    assert not doc.add_language("fr") and not doc.add_language("Français!")
    assert doc.add_language("es")
    assert doc.languages == ["fr", "en", "es"] and doc.name_of("es") == "Español"
    assert doc.missing("es").texts == ["Ancien", "Coffre"]
    doc.set_text("es", "Ancien", "Anciano")
    doc.save()
    assert not doc.modified
    assert _lire(root, "es") == {"language": "Español", "texts": {"Ancien": "Anciano"},
                                 "dialogues": {}}
    fr = _lire(root, "fr")
    assert fr["notes"] == "gardé tel quel" and fr["dialogues"]["panneau"] == ["← Forêt"]
    manifeste = json.loads(next(root.glob("*.orvyx")).read_text())
    assert manifeste["i18n"] == {"default": "fr", "languages": ["fr", "en", "es"]}
    assert LanguageDocument.load(root).languages == ["fr", "en", "es"]


def test_texte_vide_dans_le_jeu_repli_sur_la_langue_par_defaut(tmp_path):
    from orvyx.runtime.engine import Engine
    from orvyx.runtime.project import Project
    root = _projet(tmp_path)
    doc = LanguageDocument.load(root)
    doc.add_text("Titre")
    doc.set_text("fr", "Titre", "Le jeu")
    doc.save()                                                        # en : pas de « Titre »
    engine = Engine(Project.load(str(root)))
    engine.start()
    engine.language.set_language("en")
    assert engine.language.text("Titre") == "Le jeu"


def test_fichier_absent_ou_abime(tmp_path):
    root = _projet(tmp_path)
    (root / "lang" / "en.json").write_text("{abîmé")
    doc = LanguageDocument.load(root)
    assert doc.languages == ["fr", "en"] and doc.text_keys() == ["Ancien", "Coffre"]
    with pytest.raises(FileNotFoundError):
        LanguageDocument.load(tmp_path / "rien")


# ── LangEd ──────────────────────────────────────────────────────────────────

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
def tab(app):
    from orvyx.editor.ui.tabs.language_editor.language_editor_tab import LanguageEditorTab
    t = LanguageEditorTab(app)
    t.resize(1000, 700)
    yield t
    t.shutdown()
    t.deleteLater()


def _cellule(table, row, col):
    return table.item(row, col)


def test_onglet_sans_projet(tab):
    assert tab.document is None
    assert not tab._toolbar.action("key.add").isEnabled()
    assert not tab._toolbar.action("edit.undo").isEnabled()


def test_tableau_des_textes_et_manques_signales(tab, tmp_path):
    tab.load_project(str(_projet(tmp_path)))
    table = tab._texts
    entetes = [table.horizontalHeaderItem(c).text() for c in range(table.columnCount())]
    assert entetes == ["Key", "Français (fr, default)", "English (en)"]
    assert [table.item(r, 0).text() for r in range(table.rowCount())] == ["Ancien", "Coffre"]
    manque = _cellule(table, 1, 2)                                    # Coffre en anglais
    assert manque.text() == "" and manque.toolTip() == "Missing in English"
    assert manque.background().color().alpha() > 0
    assert _cellule(table, 0, 2).toolTip() == ""
    assert tab._status._fields["missing"].text() == "3 missing translations"

    _cellule(table, 1, 2).setText("Chest")                            # saisie
    assert tab.document.text("en", "Coffre") == "Chest"
    assert tab._status._fields["missing"].text() == "2 missing translations"
    assert tab._toolbar.action("edit.undo").isEnabled()
    tab.undo_edit()
    assert tab.document.text("en", "Coffre") == ""
    tab.redo_edit()
    assert tab.document.text("en", "Coffre") == "Chest"


def test_renommer_une_cle_et_n_afficher_que_les_manques(tab, tmp_path):
    tab.load_project(str(_projet(tmp_path)))
    tab._texts.item(0, 0).setText("ancien")
    assert tab.document.text_keys() == ["ancien", "Coffre"]
    tab._toolbar.action("view.missing").trigger()
    assert [tab._texts.item(r, 0).text() for r in range(tab._texts.rowCount())] == ["Coffre"]
    tab.show_page(1)
    assert [tab._keys.item(r).text() for r in range(tab._keys.count())] == ["garde", "panneau"]


def test_ajouter_une_cle_selon_la_page(tab, tmp_path):
    tab.load_project(str(_projet(tmp_path)))
    assert tab.add_key("Marchande") and "Marchande" in tab.document.text_keys()
    assert not tab.add_key("Marchande")
    tab.show_page(1)
    assert tab.add_key("forgeron") and tab.current_dialogue() == "forgeron"
    assert tab._lines.rowCount() == 0


def test_ajouter_une_langue(tab, tmp_path):
    root = _projet(tmp_path)
    tab.load_project(str(root))
    assert tab.add_language("de") and not tab.add_language("de")
    assert tab._texts.columnCount() == 4
    assert tab._texts.horizontalHeaderItem(3).text() == "Deutsch (de)"
    tab.save_document()
    assert (root / "lang" / "de.json").is_file() and not tab.has_unsaved_changes()


def test_interface_en_francais(app, tab, tmp_path):
    app.set_language("fr")
    tab.load_project(str(_projet(tmp_path)))
    assert tab._texts.horizontalHeaderItem(0).text() == "Clé"
    assert tab._pages.tabText(1) == "Dialogues"
    assert tab._status._fields["missing"].text() == "3 traductions manquantes"
    assert tab._texts.item(1, 2).toolTip() == "Manque en English"


# ── Critère d'acceptation : la démo ─────────────────────────────────────────
# (écrit pour le garde ; depuis le ticket 9.3, son dialogue a des choix, dont la
# structure ne s'édite pas ici : la même manipulation se fait sur le panneau, la
# marchande ayant elle aussi des choix depuis le ticket 10.7)

def test_demo_replique_du_panneau_en_francais_et_en_anglais(tab, tmp_path):
    if not (DEMO / "demo_rpg.orvyx").is_file():
        pytest.skip("démo absente (~/Bureau/demo_rpg)")
    root = tmp_path / "demo_rpg"
    shutil.copytree(DEMO, root, ignore=shutil.ignore_patterns("__pycache__"))
    tab.load_project(str(root))
    avant = tab.document.lines("fr", "panneau")
    assert tab._status._fields["missing"].text() == "All translated"

    tab.show_page(1)
    tab.select_dialogue("panneau")
    tab._lines.setCurrentCell(len(avant) - 1, 0)
    tab.add_line()                                                    # à la fin
    row = len(avant)
    assert tab._lines.rowCount() == row + 1
    tab._lines.item(row, 0).setText("Reviens quand l'ancien t'aura parlé.")
    # Une seule langue remplie : la réplique anglaise manque, et c'est signalé
    assert tab._lines.item(row, 1).toolTip() == "Missing in English"
    assert tab._status._fields["missing"].text() == "1 missing translation"
    assert not tab._keys.currentItem().icon().isNull()
    tab._lines.item(row, 1).setText("Come back once the elder has spoken to you.")
    assert tab._status._fields["missing"].text() == "All translated"
    tab.save_document()

    fr, en = _lire(root, "fr"), _lire(root, "en")
    assert fr["dialogues"]["panneau"] == [*avant, "Reviens quand l'ancien t'aura parlé."]
    assert en["dialogues"]["panneau"][-1] == "Come back once the elder has spoken to you."
    assert fr["texts"] == json.loads((DEMO / "lang" / "fr.json").read_text())["texts"]

    from orvyx.runtime.engine import Engine
    from orvyx.runtime.project import Project
    engine = Engine(Project.load(str(root)))
    engine.start()
    assert engine.language.lines("panneau")[-1] == "Reviens quand l'ancien t'aura parlé."
    engine.language.set_language("en")
    assert engine.language.lines("panneau")[-1] == "Come back once the elder has spoken to you."
