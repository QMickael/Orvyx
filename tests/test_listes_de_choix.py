"""Listes de choix au lieu de noms tapés (Sprint 10, ticket 10.1) :
``orvyx.core.catalog``, ``ChoiceBox`` et son branchement dans les éditeurs."""

import shutil
import time
from pathlib import Path

import pytest

from orvyx.core.catalog import build, looks_like_key

DEMO = Path.home() / "Bureau" / "demo_rpg"
GARDE = "Garde du pont"
VILLAGE = "scenes/village.scene"

pytestmark = pytest.mark.skipif(not DEMO.is_dir(), reason="démo absente (~/Bureau/demo_rpg)")


@pytest.fixture
def demo(tmp_path):
    root = tmp_path / "demo_rpg"
    shutil.copytree(DEMO, root, ignore=shutil.ignore_patterns("__pycache__"))
    return root


# ── Catalogue ───────────────────────────────────────────────────────────────

def test_catalogue_de_la_demo(demo):
    c = build(demo)
    assert c.scenes == ["scenes/maison.scene", VILLAGE]
    assert {"title", "pause", "options"} <= set(c.menus)
    assert c.dialogues == ["ancien", "garde", "marchande", "panneau"]
    assert "coffre.ouvert" in c.texts
    assert "assets/sounds/coffre.wav" in c.sounds
    assert "assets/sprites/garde.png" in c.images
    assert "Départ" in c.objects(VILLAGE) and "Entrée" in c.objects("scenes/maison.scene")
    assert c.paths(VILLAGE)[0] == "Ronde du garde"          # les points 1, 2, 3 de la ronde
    assert {"vu_ancien", "ecarte", "ouvert"} <= c.written    # dialogues et script du coffre
    assert c.choices("spawn", "scenes/maison.scene") == c.objects("scenes/maison.scene")


def test_valeurs_connues_ou_non(demo):
    c = build(demo)
    assert c.known("scene", VILLAGE) and c.known("scene", "scenes/boutique.scene") is False
    assert c.known("variable", "vu_ancien") and c.known("variable", "vu_ancein") is False
    assert c.known("variable", "!vu_ancien")
    assert c.known("path", "Ronde du garde") and c.known("path", "Ronde du loup") is False
    assert c.known("spawn", "Entrée", "scenes/maison.scene")
    assert c.known("spawn", "Cave", "scenes/maison.scene") is False
    assert c.known("spawn", "Cave", "scenes/absente.scene") is None   # on ne sait pas
    assert c.known("entity", "Loup") is None                          # sans scène éditée
    assert c.known("effect", "fumée") and c.known("weather", "none")
    assert c.known("text", "menu.continue")                           # texte du moteur
    assert c.known("scene", "")                                       # vide : rien à dire


def test_catalogue_d_une_scene_ouverte(demo):
    from orvyx.core.scene import SceneDocument
    c = build(demo)
    doc = SceneDocument.load(demo / VILLAGE)
    scoped = c.for_scene(doc)
    assert GARDE in scoped.choices("entity") and "self" in scoped.choices("entity")
    assert scoped.known("entity", "Loupp") is False
    assert "Départ" in scoped.choices("object") and "Entrée" not in scoped.choices("object")


def test_sans_projet(tmp_path):
    c = build(tmp_path)
    assert c.scenes == [] and c.choices("scene") == [] and "title" in c.menus


def test_ressemble_a_une_cle():
    assert looks_like_key("menu.credits") and not looks_like_key("Crédits")
    assert not looks_like_key("Bonjour !") and not looks_like_key("titre")


# ── Éditeur ─────────────────────────────────────────────────────────────────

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
    yield w
    for tab in w.editor_tabs:
        tab.shutdown()
    w.deleteLater()


def test_champ_a_liste_signale_l_inconnu():
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from orvyx.editor.ui.common.choice_box import ChoiceBox
    QApplication.instance() or QApplication([])
    box = ChoiceBox()
    box.set_choices(["scenes/a.scene", "scenes/b.scene"],
                    lambda v: v in ("scenes/a.scene", "scenes/b.scene"))
    box.setText("scenes/a.scene")
    assert not box.is_unknown and box.toolTip() == ""
    box.setText("scenes/c.scene")
    assert box.is_unknown and "scenes/c.scene" in box.toolTip()
    assert "color" in box.styleSheet()
    box.set_choices(["x"])                                   # sans test : rien de signalé
    assert box.text() == "scenes/c.scene" and not box.is_unknown


def test_ronde_du_garde_choisie_dans_l_inspecteur(fenetre):
    """Critère : régler le chemin de ronde du garde sans rien taper."""
    scenes = fenetre.scene_editor_tab
    scenes.reveal(fenetre.app.project_manager.root / VILLAGE)
    garde = next(e for e in scenes._doc.all_entities() if e.name == GARDE)
    scenes.on_selection_changed([garde.uid])
    section = next(s for s in scenes._inspector._sections if s.type_id == "Brain")
    champ = section._field_widgets["path"]
    assert "Ronde du garde" in champ.choices()
    champ.setCurrentIndex(champ.findText("Ronde du garde"))     # choisi dans la liste
    assert garde.get_component("Brain").props["path"] == "Ronde du garde"
    assert not champ.is_unknown
    zone = section._field_widgets["zone"]
    zone.setText("Tanière du lou")
    assert zone.is_unknown


def test_etats_de_l_ia_proposent_les_objets_de_la_carte(fenetre):
    scenes = fenetre.scene_editor_tab
    scenes.reveal(fenetre.app.project_manager.root / VILLAGE)
    garde = next(e for e in scenes._doc.all_entities() if e.name == GARDE)
    scenes.on_selection_changed([garde.uid])
    panneau = scenes._brain
    panneau.graph.select("Ronde")
    assert panneau.settings["path"].text() == "Ronde du garde"
    assert "Ronde du garde" in panneau.settings["path"].choices()
    assert "Tanière du loup" in panneau.settings["zone"].choices()
    panneau.condition.set_condition("vu_ancein")               # faute de frappe
    assert panneau.condition.var.is_unknown


def test_porte_reglee_sans_rien_taper(fenetre):
    """Critère : régler la cible d'une porte depuis une liste, et voir l'arrivée."""
    from PySide6.QtWidgets import QStyleOptionViewItem

    from orvyx.core.tilemap import ObjectLayer
    cartes = fenetre.tilemap_editor_tab
    root = fenetre.app.project_manager.root
    cartes.reveal(root / "maps" / "village.tmj")
    doc = cartes._doc
    index, obj = next((i, o) for i, lay in enumerate(doc.layers) if isinstance(lay, ObjectLayer)
                      for o in lay.objects if o.name == "Porte : boutique")
    cartes.reveal(root / "maps" / "village.tmj", ("object", index, obj.id))
    panneau = cartes._object_panel
    table = panneau._table
    assert table.item(0, 0).text() == "cible"
    from orvyx.editor.ui.common.theme_manager import ThemeManager
    assert "scenes/boutique.scene" in table.item(0, 1).toolTip()   # scène absente : signalée
    assert table.item(0, 1).foreground().color() == ThemeManager.instance().get_color("danger")

    delegue = table.itemDelegateForColumn(1)
    case = table.model().index(0, 1)
    editeur = delegue.createEditor(table.viewport(), QStyleOptionViewItem(), case)
    assert editeur.choices() == ["scenes/maison.scene", VILLAGE]
    delegue.setEditorData(editeur, case)
    assert editeur.is_unknown
    editeur.setCurrentIndex(editeur.findText("scenes/maison.scene"))
    delegue.setModelData(editeur, table.model(), case)
    assert panneau.current_object().properties["cible"] == "scenes/maison.scene"
    assert table.item(0, 1).toolTip() == ""                         # plus rien à signaler

    panneau.add_property("arrivee")
    ligne = next(r for r in range(table.rowCount()) if table.item(r, 0).text() == "arrivee")
    case = table.model().index(ligne, 1)
    editeur = delegue.createEditor(table.viewport(), QStyleOptionViewItem(), case)
    assert "Entrée" in editeur.choices()                            # objets de la maison


def test_variable_mal_tapee_dans_un_dialogue(fenetre):
    """Critère : une faute de frappe dans un nom de variable se voit tout de suite."""
    langues = fenetre.language_editor_tab
    langues.show_page(1)
    langues.select_dialogue("ancien")
    editeur = langues._dialogue
    condition = editeur.condition
    condition.set_condition("vu_ancien")
    assert not condition.var.is_unknown
    condition.var.setText("vu_ancein")
    assert condition.var.is_unknown
    assert "vu_ancein" in condition.var.toolTip()
    # Écrire une variable nouvelle n'est pas une faute.
    actions = editeur.actions
    actions.set_actions([{"action": "set", "var": "nouvelle", "value": True}])
    assert not actions._fields["var"].is_unknown
    # Les autres réglages viennent du projet.
    actions.set_actions([{"action": "goto", "scene": "scenes/maison.scene"}])
    assert actions._fields["scene"].choices() == ["scenes/maison.scene", VILLAGE]
    assert "Entrée" in actions._fields["spawn"].choices()
    actions.set_param("scene", VILLAGE)
    assert "Départ" in actions._fields["spawn"].choices()
    actions.set_actions([{"action": "sound", "path": "assets/sounds/absent.wav"}])
    assert actions._fields["path"].is_unknown
    actions.set_actions([{"action": "open_menu", "menu": "options"}])
    assert not actions._fields["menu"].is_unknown


def test_texte_de_menu(fenetre):
    ecrans = fenetre.screen_editor_tab
    assert ecrans.open_menu("title", ask=False)
    ecrans.select(1)                                               # bouton « Continuer »
    texte = ecrans.inspector.fields["text"]
    assert texte.text() == "menu.continue" and not texte.is_unknown
    assert "coffre.ouvert" in texte.choices()
    texte.setText("menu.continu")
    assert texte.is_unknown
    texte.setText("Bonjour !")                                     # texte affiché tel quel
    assert not texte.is_unknown


def test_catalogue_relu_quand_un_fichier_change(fenetre):
    pm = fenetre.app.project_manager
    premier = pm.catalog()
    assert pm.catalog() is premier                                 # rien n'a changé
    time.sleep(0.01)
    (pm.root / "menus" / "credits.json").write_text('{"elements": []}', encoding="utf-8")
    assert "credits" in pm.catalog().menus
