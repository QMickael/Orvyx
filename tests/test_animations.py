"""Éditeur d'animations (Sprint 11, ticket 11.5) : format .oanim, lecture
par l'AnimationManager, panneau de SpritEd (découpe, animations, directions,
durées, aperçu, annuler / refaire) ; critère : la marche du loup dans les
quatre directions, faite dans l'éditeur, joue dans le jeu."""

import json
import shutil
from pathlib import Path

import pytest

from orvyx.core.animation_set import Animation, AnimationSet, Frame

DEMO = Path.home() / "Bureau" / "demo_rpg"
PLANCHE = Path(__file__).parent / "data" / "loup_marche.png"     # 3 × 4 cases de 16 px


# ── Format ──────────────────────────────────────────────────────────────────

def test_decoupe_marges_et_espacement():
    data = AnimationSet("p.png", (16, 16), (2, 3), (1, 1))
    assert data.grid((2 + 16 * 3 + 2 + 2, 3 + 16 * 2 + 1 + 3)) == (3, 2)
    assert data.cell_rect(2, 1) == (2 + 2 * 17, 3 + 17, 16, 16)
    assert AnimationSet("p.png", (16, 16)).grid((48, 64)) == (3, 4)


def test_images_durees_boucle_et_directions():
    marche = Animation("walk", True, {"down": [Frame((0, 0), 0.1), Frame((1, 0), 0.3)],
                                      "": [Frame((5, 5), 1.0)]})
    assert marche.frame_at(0.05, "down").cell == (0, 0)
    assert marche.frame_at(0.2, "down").cell == (1, 0)
    assert marche.frame_at(0.45, "down").cell == (0, 0)                     # boucle (0,4 s)
    assert marche.frame_at(0, "left").cell == (5, 5)                        # communes
    une_fois = Animation("attack", False, {"": [Frame((0, 0), 0.1), Frame((1, 0), 0.1)]})
    assert une_fois.frame_at(5.0).cell == (1, 0)                            # sans boucle : la dernière
    assert Animation("x").frame_at(0) is None


def test_fichier_aller_retour(tmp_path):
    data = AnimationSet("planche.png", (16, 20), (1, 2), (3, 4),
                        [Animation("walk", False, {"up": [Frame((2, 3), 0.25)]})])
    data.save(tmp_path / "a.oanim")
    relu = AnimationSet.load(tmp_path / "a.oanim")
    assert relu == data
    assert json.loads((tmp_path / "a.oanim").read_text())["format"] == "orvyx.animations"
    with pytest.raises(ValueError):
        AnimationSet.from_dict({"format": "autre"})
    abime = AnimationSet.from_dict({"format": "orvyx.animations", "cell": "x",
                                    "animations": [{"name": ""}, {"name": "ok", "directions": {
                                        "Down": [{"cell": [1, 1]}, {"oups": 1}]}}]})
    assert abime.cell == (16, 16) and abime.names() == ["ok"]
    assert [f.cell for f in abime.get("ok").directions["down"]] == [(1, 1)]


def test_ancienne_grille_convertie():
    data = AnimationSet.from_grid("m.png", (48, 80), 3, 4, ["down", "left", "right", "up"],
                                  {"idle": [0], "walk": [1, 2], "attack": []}, 10)
    assert data.cell == (16, 20) and data.names() == ["idle", "walk"]
    assert [f.cell for f in data.get("walk").directions["left"]] == [(1, 1), (2, 1)]
    assert data.get("walk").directions["up"][0].duration == pytest.approx(0.1)


# ── Panneau de SpritEd ──────────────────────────────────────────────────────

@pytest.fixture
def qapp():
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.fixture
def panneau(qapp):
    from orvyx.editor.ui.tabs.sprite_editor.animations_panel import AnimationsPanel
    p = AnimationsPanel()
    yield p
    p.deleteLater()


def _marche_du_loup(p, planche):
    """Ce que fait l'utilisateur : planche, cases de 16, « walk » dans les
    quatre directions (une ligne par direction), « idle » pour toutes."""
    p.new_set(planche)
    p.set_cut(cell=(16, 16))
    p.add_animation("walk")
    for ligne, direction in enumerate(("down", "left", "right", "up")):
        p.set_direction(direction)
        for colonne in (0, 1, 0, 2):
            p.sheet_view.cell_clicked.emit(colonne, ligne)                  # clic sur la planche
    p.set_all_durations(0.15)
    p.add_animation("idle")
    p.set_direction("")
    p.add_frame(0, 0, 0.5)


def test_panneau_cree_les_animations(panneau, tmp_path):
    planche = tmp_path / "loup_marche.png"
    shutil.copy(PLANCHE, planche)
    _marche_du_loup(panneau, planche)
    marche = panneau.data.get("walk")
    assert sorted(marche.directions) == ["down", "left", "right", "up"]
    assert [f.cell for f in marche.directions["right"]] == [(0, 2), (1, 2), (0, 2), (2, 2)]
    assert {f.duration for fs in marche.directions.values() for f in fs} == {0.15}
    assert panneau.data.grid((48, 64)) == (3, 4)
    panneau.select_animation("walk")
    panneau.set_direction("left")
    assert panneau.frame_list.count() == 4 and panneau.sheet_view.used[1] == (1, 1)
    assert panneau.preview.animation is marche and panneau.preview.current_frame() is not None
    chemin = panneau.save(tmp_path / "loup")
    assert chemin == (tmp_path / "loup.oanim").resolve() and not panneau.modified
    fichier = json.loads(chemin.read_text())
    assert fichier["sheet"] == "loup_marche.png"                            # relatif au fichier
    assert AnimationSet.load(chemin).get("walk").frame_at(0.2, "up").cell == (1, 3)


def test_panneau_images_duree_ordre_et_annuler(panneau, tmp_path):
    panneau.new_set(PLANCHE, (16, 16))
    panneau.add_animation("attack", loop=False)
    for c in (0, 1, 2):
        panneau.add_frame(c, 0)
    panneau.move_frame(2, 0)
    assert [f.cell for f in panneau.frames()] == [(2, 0), (0, 0), (1, 0)]
    panneau.selected_frame = 1
    panneau.duration_spin.setValue(300)                                     # durée de l'image choisie
    assert panneau.frames()[1].duration == pytest.approx(0.3)
    panneau.remove_frame(0)
    assert [f.cell for f in panneau.frames()] == [(0, 0), (1, 0)]
    panneau.rename_animation("coup")
    assert panneau.data.names() == ["coup"]
    panneau.undo()
    assert panneau.data.names() == ["attack"]
    panneau.undo()
    assert len(panneau.frames()) == 3
    panneau.redo()
    panneau.redo()
    assert panneau.data.names() == ["coup"] and len(panneau.frames()) == 2
    panneau.set_cut(margin=(1, 1), spacing=(2, 2))
    assert panneau.margin_x.value() == 1 and panneau.gap_y.value() == 2
    panneau.undo()
    assert panneau.data.margin == (0, 0)
    assert panneau.add_animation("coup") is None                            # nom déjà pris
    panneau.remove_animation("coup")
    assert panneau.data.animations == [] and panneau.can_undo
    panneau.grab()


def test_panneau_rouvre_un_fichier(panneau, tmp_path, qapp):
    planche = tmp_path / "loup_marche.png"
    shutil.copy(PLANCHE, planche)
    _marche_du_loup(panneau, planche)
    chemin = panneau.save(tmp_path / "loup.oanim")
    from orvyx.editor.ui.tabs.sprite_editor.animations_panel import AnimationsPanel
    autre = AnimationsPanel()
    assert autre.open(chemin) and not autre.modified
    assert autre.data.names() == ["walk", "idle"] and not autre.sheet_image.isNull()
    assert autre.windowTitle().endswith("loup.oanim")
    assert not autre.open(tmp_path / "absent.oanim")
    autre.deleteLater()


def test_dans_sprited(qapp, tmp_path, monkeypatch):
    from orvyx.editor.app import OrvyxApp
    from orvyx.editor.backend import paths
    from orvyx.editor.ui.tabs.sprite_editor.sprite_editor_tab import SpriteEditorTab
    monkeypatch.setattr(paths, "SETTINGS_FILE", tmp_path / "config" / "settings.json")
    tab = SpriteEditorTab(OrvyxApp([]))
    tab.show()
    p = tab.animations
    assert p.objectName() == "sprite.animations"
    p.new_set(PLANCHE, (16, 16))
    p.add_animation("walk")
    p.raise_()
    p.anim_list.setFocus()
    qapp.processEvents()
    tab._update_undo_btns()
    assert tab._toolbar.action("edit.undo").isEnabled()
    tab._toolbar.action("edit.undo").trigger()                              # Ctrl+Z dans le panneau
    assert p.data.animations == []
    answers = []
    assert not p.maybe_save(lambda name: answers.append(name) or "cancel") or not p.data.animations
    tab._toolbar.action("edit.redo").trigger()
    assert p.data.names() == ["walk"]
    assert not tab.animations.maybe_save(lambda name: "cancel")             # fermeture : on demande
    tab.deleteLater()


# ── Critère : dans le jeu ───────────────────────────────────────────────────

@pytest.fixture
def demo(tmp_path):
    if not (DEMO / "scenes" / "village.scene").is_file():
        pytest.skip("démo absente (~/Bureau/demo_rpg)")
    copie = tmp_path / "demo"
    shutil.copytree(DEMO, copie, ignore=shutil.ignore_patterns("__pycache__", "saves"))
    return copie


def test_la_marche_du_loup_joue_dans_le_jeu(panneau, demo):
    planche = demo / "assets" / "sprites" / "loup_marche.png"
    shutil.copy(PLANCHE, planche)
    _marche_du_loup(panneau, planche)
    panneau.save(demo / "assets" / "sprites" / "loup.oanim")
    scene_file = demo / "scenes" / "village.scene"
    data = json.loads(scene_file.read_text(encoding="utf-8"))
    loup = next(e for e in data["entities"] if e["name"] == "Loup")
    loup["components"] = [c for c in loup["components"] if c["type_id"] != "Animation"]
    loup["components"].append({"type_id": "Animation",
                               "props": {"sheet": "assets/sprites/loup.oanim"}})
    scene_file.write_text(json.dumps(data), encoding="utf-8")

    from orvyx.runtime.engine import Engine
    from orvyx.runtime.project import Project
    engine = Engine(Project.load(str(demo)), start_scene="scenes/village.scene")
    engine.start()
    engine.update(1 / 60)
    entite = next(e for e in engine.scene.all_entities() if e.name == "Loup")
    etat = engine.animation.state(entite)
    assert etat is not None and etat.sheet == planche.resolve()
    assert etat.frame_size == (16, 16)
    vus = {}
    for direction, ligne in (("down", 0), ("left", 1), ("right", 2), ("up", 3)):
        engine.animation.play(entite, "walk", direction)                    # comme l'IA qui marche
        regions = set()
        for _ in range(40):                                                 # l'animation seule
            engine.animation.update(1 / 60)                                 # (l'IA ne s'en mêle pas)
            regions.add(etat.drawable.region)
        vus[direction] = regions
        assert {r[1] for r in regions} == {ligne * 16}                      # la ligne de la direction
        assert len(regions) >= 2                                            # les images changent
    engine.animation.play(entite, "idle", "left")
    engine.animation.update(0.1)
    assert etat.drawable.region == (0, 0, 16, 16)                           # « idle » : pour toutes


def test_le_loup_marche_tout_seul(panneau, demo):
    """L'IA du loup (errer, poursuivre) choisit l'animation et la direction."""
    planche = demo / "assets" / "sprites" / "loup_marche.png"
    shutil.copy(PLANCHE, planche)
    _marche_du_loup(panneau, planche)
    panneau.save(demo / "assets" / "sprites" / "loup.oanim")
    scene_file = demo / "scenes" / "village.scene"
    data = json.loads(scene_file.read_text(encoding="utf-8"))
    loup = next(e for e in data["entities"] if e["name"] == "Loup")
    loup["components"] = [c for c in loup["components"] if c["type_id"] != "Animation"]
    loup["components"].append({"type_id": "Animation", "props": {"sheet": "assets/sprites/loup.oanim"}})
    scene_file.write_text(json.dumps(data), encoding="utf-8")
    from orvyx.runtime.engine import Engine
    from orvyx.runtime.project import Project
    engine = Engine(Project.load(str(demo)), start_scene="scenes/village.scene")
    engine.start()
    entite = next(e for e in engine.scene.all_entities() if e.name == "Loup")
    etat = engine.animation.state(entite)
    clips = set()
    for _ in range(60 * 8):
        engine.update(1 / 60)
        clips.add((etat.clip, etat.direction))
    assert any(clip == "walk" for clip, _ in clips)
