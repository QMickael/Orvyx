"""Vérification du projet (Sprint 10, ticket 10.0) : ``orvyx.core.checks``,
``orvyx check`` et « Jeu → Vérifier le projet » dans l'éditeur."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from orvyx.core.checks import ERROR, WARNING, check_project, count, has_path
from orvyx.core.scene import SceneDocument

DEMO = Path.home() / "Bureau" / "demo_rpg"
GARDE = "Garde du pont"

pytestmark = pytest.mark.skipif(not DEMO.is_dir(), reason="démo absente (~/Bureau/demo_rpg)")


@pytest.fixture
def demo(tmp_path):
    root = tmp_path / "demo_rpg"
    shutil.copytree(DEMO, root, ignore=shutil.ignore_patterns("__pycache__"))
    return root


def _lire(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _ecrire(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _creer_scenes_absentes(root):
    for nom in ("boutique", "foret"):
        SceneDocument.blank(nom).save(root / "scenes" / f"{nom}.scene")


def _entite(scene, nom):
    return next(e for e in scene["entities"] + [c for e in scene["entities"]
                                                 for c in e.get("children", [])]
                if e["name"] == nom)


def _composant(entite, type_id):
    return next(c for c in entite["components"] if c["type_id"] == type_id)


def _objet(carte, nom):
    return next(o for lay in carte["layers"] if lay["type"] == "objectgroup"
                for o in lay["objects"] if o["name"] == nom)


def _trouve(problemes, fichier, morceau, gravite=ERROR):
    trouves = [p for p in problemes if p.file == fichier and morceau in p.message
               and p.severity == gravite]
    assert trouves, f"« {morceau} » absent de :\n" + "\n".join(map(str, problemes))
    return trouves[0]


# ── La démo ─────────────────────────────────────────────────────────────────

def test_la_demo_signale_ses_portes_vers_des_scenes_absentes(demo):
    problemes = check_project(demo)
    assert [(p.file, p.message) for p in problemes] == [
        ("maps/village.tmj", "la porte mène à une scène absente : scenes/boutique.scene"),
        ("maps/village.tmj", "la porte mène à une scène absente : scenes/foret.scene"),
    ]
    assert all(p.ref[0] == "object" for p in problemes)


def test_scenes_creees_plus_rien_a_signaler(demo):
    _creer_scenes_absentes(demo)
    assert check_project(demo) == []


def test_sans_manifeste(tmp_path):
    with pytest.raises(FileNotFoundError):
        check_project(tmp_path)


def test_chemin_de_ronde_par_points_numerotes():
    objets = {"Ronde du garde 1", "Ronde du garde 2", "Tanière"}
    assert has_path(objets, "Ronde du garde")
    assert has_path(objets, "Tanière")
    assert not has_path(objets, "Ronde du loup")


# ── Chaque sorte de problème ────────────────────────────────────────────────

@pytest.fixture
def casse(demo):
    """La démo, corrigée puis abîmée exprès à plusieurs endroits."""
    _creer_scenes_absentes(demo)
    village = demo / "scenes" / "village.scene"
    scene = _lire(village)
    _composant(_entite(scene, "Ancien"), "Sprite")["props"]["asset"] = "assets/sprites/absent.png"
    garde = _entite(scene, GARDE)
    brain = _composant(garde, "Brain")["props"]
    brain["zone"] = "Zone fantôme"
    brain["states"][1]["path"] = "Ronde du fantôme"
    brain["states"][1]["enter"] = [{"action": "sound", "path": "assets/sounds/absent.wav"}]
    brain["states"].append({"name": "Oublié", "behaviour": "idle", "transitions": []})
    _ecrire(village, scene)

    carte_path = demo / "maps" / "village.tmj"
    carte = _lire(carte_path)
    _objet(carte, "Panneau")["properties"]["dialogue"] = "panneau_inconnu"
    _objet(carte, "Porte : maison du héros")["properties"]["action"] = json.dumps(
        {"action": "goto", "scene": "scenes/maison.scene", "spawn": "Cave"})
    _objet(carte, "Sortie ouest")["properties"] = {"action": "{pas du json"}
    _objet(carte, "Tanière du loup")["properties"] = {"action": json.dumps(
        [{"action": "open_menu", "menu": "credits"}, {"action": "dialog", "key": "inconnu"},
         {"action": "move", "entity": "Fantôme", "to": "Départ"}])}
    _ecrire(carte_path, carte)

    menu_path = demo / "menus" / "title.json"
    menu = _lire(menu_path)
    menu["elements"][0]["image"] = "assets/ui/absent.png"
    menu["elements"][1]["text"] = "menu.credits"
    _ecrire(menu_path, menu)

    fr = demo / "lang" / "fr.json"
    langue = _lire(fr)
    langue["dialogues"]["ancien"] = [{"text": "Bonjour", "goto": "nulle_part"}]
    langue["texts"]["seulement.fr"] = "Rien qu'en français"
    _ecrire(fr, langue)

    (demo / "scripts" / "casse.py").write_text("x = 1\ndef f(:\n    pass\n", encoding="utf-8")
    return demo


def test_problemes_des_scenes(casse):
    problemes = check_project(casse)
    sprite = _trouve(problemes, "scenes/village.scene", "fichier absent : assets/sprites/absent.png")
    assert sprite.ref[0] == "entity" and "Ancien" in sprite.where
    _trouve(problemes, "scenes/village.scene", "zone d'errance introuvable dans les cartes : « Zone fantôme »")
    ronde = _trouve(problemes, "scenes/village.scene", "chemin de ronde introuvable")
    assert ronde.ref[2] == "Ronde"                 # l'état fautif, pour le panneau des états
    _trouve(problemes, "scenes/village.scene", "son absent : assets/sounds/absent.wav")
    oublie = _trouve(problemes, "scenes/village.scene", "état « Oublié » jamais atteint", WARNING)
    assert oublie.ref[2] == "Oublié"


def test_problemes_des_cartes(casse):
    problemes = check_project(casse)
    carte = "maps/village.tmj"
    _trouve(problemes, carte, "dialogue inconnu « panneau_inconnu »")
    _trouve(problemes, carte, "point d'arrivée « Cave » introuvable dans scenes/maison.scene")
    _trouve(problemes, carte, "JSON invalide")
    _trouve(problemes, carte, "menu inconnu « credits »")
    _trouve(problemes, carte, "dialogue inconnu « inconnu »")
    _trouve(problemes, carte, "entité introuvable « Fantôme »")


def test_problemes_des_menus_langues_et_scripts(casse):
    problemes = check_project(casse)
    image = _trouve(problemes, "menus/title.json", "image absente : assets/ui/absent.png")
    assert image.ref == ("element", 0)
    _trouve(problemes, "menus/title.json", "texte inconnu « menu.credits »", WARNING)
    goto = _trouve(problemes, "lang/fr.json", "dialogue inconnu « nulle_part »")
    assert goto.ref == ("dialogue", "ancien")
    manque = _trouve(problemes, "lang/en.json", "traduction manquante", WARNING)
    assert manque.ref == ("text", "seulement.fr")
    syntaxe = _trouve(problemes, "scripts/casse.py", "erreur de syntaxe")
    assert syntaxe.ref == ("line", 2)


def test_erreurs_d_abord(casse):
    problemes = check_project(casse)
    erreurs, avertissements = count(problemes)
    assert erreurs and avertissements
    assert all(p.is_error for p in problemes[:erreurs])


def test_manifeste(demo):
    data = _lire(demo / "demo_rpg.orvyx")
    data["scenes"].append("scenes/absente.scene")
    data["engine"]["sounds"]["menu"] = "assets/sounds/absent.wav"
    _ecrire(demo / "demo_rpg.orvyx", data)
    problemes = check_project(demo)
    _trouve(problemes, "demo_rpg.orvyx", "scène absente : scenes/absente.scene")
    _trouve(problemes, "demo_rpg.orvyx", "son absent : assets/sounds/absent.wav")


# ── En ligne de commande ────────────────────────────────────────────────────

def _orvyx_check(root):
    return subprocess.run([sys.executable, "-m", "orvyx.cli.main", "check", str(root)],
                          capture_output=True, text=True, timeout=120)


def test_orvyx_check_sur_la_demo():
    resultat = _orvyx_check(DEMO)
    assert resultat.returncode == 1
    assert "scenes/boutique.scene" in resultat.stdout
    assert "scenes/foret.scene" in resultat.stdout
    assert "2 erreur(s), 0 avertissement(s)" in resultat.stdout


def test_orvyx_check_projet_correct(demo):
    _creer_scenes_absentes(demo)
    resultat = _orvyx_check(demo)
    assert resultat.returncode == 0
    assert "Aucun problème" in resultat.stdout


def test_orvyx_check_avertissements_seuls(demo):
    _creer_scenes_absentes(demo)
    fr = demo / "lang" / "fr.json"
    langue = _lire(fr)
    langue["texts"]["seulement.fr"] = "Rien qu'en français"
    _ecrire(fr, langue)
    resultat = _orvyx_check(demo)
    assert resultat.returncode == 0
    assert "0 erreur(s), 1 avertissement(s)" in resultat.stdout


# ── Dans l'éditeur ──────────────────────────────────────────────────────────

@pytest.fixture
def fenetre(casse):
    pytest.importorskip("PySide6")
    from orvyx.editor.app import OrvyxApp
    from orvyx.editor.ui.main_window import MainWindow
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance()
    app = app if isinstance(app, OrvyxApp) else OrvyxApp([])
    assert app.project_manager.open(str(casse))
    w = MainWindow(app)
    yield w
    if getattr(w, "check_dialog", None) is not None:
        w.check_dialog.hide()
    for tab in w.editor_tabs:
        tab.shutdown()
    w.deleteLater()


def _verifier(fenetre):
    from orvyx.editor.commands.project import check_dialog
    dialogue = check_dialog(fenetre)
    dialogue.check(fenetre.app.project_manager.root)
    return dialogue


def reveal_problem(fenetre, probleme):
    from orvyx.editor.commands.project import reveal_problem as ouvrir
    return ouvrir(fenetre, probleme)


def _probleme(fenetre, fichier, morceau):
    return next(p for p in fenetre.check_dialog.problems if p.file == fichier and morceau in p.message)


def test_commande_dans_le_menu_jeu(fenetre):
    assert "game.check" in fenetre.actions
    fenetre.commands.run("game.check")
    dialogue = fenetre.check_dialog
    assert dialogue.isVisible()
    assert dialogue.tree.topLevelItemCount() == len(dialogue.problems) > 0


def test_double_clic_ouvre_la_scene_sur_l_entite(fenetre):
    _verifier(fenetre)
    p = _probleme(fenetre, "scenes/village.scene", "chemin de ronde")
    assert reveal_problem(fenetre, p)
    scenes = fenetre.scene_editor_tab
    assert fenetre.stack.currentWidget() is scenes
    assert scenes._doc.find_entity(scenes._selected_uid).name == GARDE
    assert scenes._brain.graph.current == "Ronde"


def test_double_clic_ouvre_la_carte_sur_l_objet(fenetre):
    _verifier(fenetre)
    p = _probleme(fenetre, "maps/village.tmj", "panneau_inconnu")
    item = fenetre.check_dialog.tree.topLevelItem(fenetre.check_dialog.problems.index(p))
    fenetre.check_dialog.tree.itemActivated.emit(item, 0)       # comme un double-clic
    cartes = fenetre.tilemap_editor_tab
    assert fenetre.stack.currentWidget() is cartes
    assert cartes._canvas.objects.selected_object().name == "Panneau"


def test_double_clic_langue_menu_script(fenetre):
    _verifier(fenetre)
    assert reveal_problem(fenetre, _probleme(fenetre, "lang/fr.json", "nulle_part"))
    assert fenetre.language_editor_tab.current_dialogue() == "ancien"
    assert reveal_problem(fenetre, _probleme(fenetre, "menus/title.json", "absent.png"))
    assert fenetre.screen_editor_tab._current == 0
    assert reveal_problem(fenetre, _probleme(fenetre, "scripts/casse.py", "syntaxe"))
    code = fenetre.code_editor_tab
    assert fenetre.stack.currentWidget() is code
    assert code.docs.current().editor.textCursor().blockNumber() == 1
