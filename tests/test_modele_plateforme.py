"""Sprint 12, ticket 12.0 : le modèle de projet Platformer est jouable."""

import pytest

from orvyx.core import platformer_template as tpl
from orvyx.core import project as core_project
from orvyx.core.checks import ERROR, check_project
from orvyx.core.scene import SceneDocument
from orvyx.core.tilemap import TilemapDocument
from orvyx.runtime import roles
from orvyx.runtime.engine import Engine
from orvyx.runtime.project import Project


@pytest.fixture
def root(tmp_path):
    root, _ = core_project.create_project("Plateforme", tmp_path, template="Platformer",
                                          width=960, height=540)
    return root


def test_le_modele_ecrit_images_carte_et_scene(root):
    for image in (tpl.TILESET_IMAGE, tpl.HERO_IMAGE, tpl.SLIME_IMAGE, tpl.COIN_IMAGE,
                  tpl.HEART_IMAGE, tpl.PLATFORM_IMAGE):
        assert (root / image).is_file()
    carte = TilemapDocument.load(root / "maps" / "main.tmj")
    murs = next(layer for layer in carte.layers if layer.name == "Collisions")
    assert any(o.properties.get("traversable") for o in murs.objects)      # la planche
    evenements = next(layer for layer in carte.layers if layer.name == "Événements")
    noms = {o.name for o in evenements.objects}
    assert {"Flag 1", "Exit", "Void", "Spikes 1"} <= noms
    assert carte.height * tpl.TILE >= 540 / tpl.CAMERA_ZOOM                 # au moins la vue


def test_le_joueur_est_un_joueur_que_la_camera_suit(root):
    scene = SceneDocument.load(root / core_project.MAIN_SCENE)
    joueur = next(e for e in scene.all_entities() if e.name == "Player")
    assert roles.is_player(joueur)
    assert joueur.get_component("RigidBody").props["friction"] == 0.0
    assert joueur.children[0].get_component("Camera").props["is_main"]
    assert Project.load(str(root)).gravity_enabled


def test_le_modele_se_joue(root):
    engine = Engine(Project.load(str(root)))
    engine.start()
    for _ in range(90):
        engine.update(1 / 60)
    joueur = engine.entities.player
    assert joueur.grounded                                                  # posé sur le sol
    assert engine.camera.zoom == tpl.CAMERA_ZOOM
    assert len(engine.pickups.pickups) == 4
    limace = next(a for a in engine.entities.actors if a.kind == "enemy")
    assert engine.ai.brains[limace.entity.uid].side


def test_le_modele_est_propre(root):
    assert [p for p in check_project(root) if p.severity == ERROR] == []


def test_un_niveau_en_texte():
    carte, entites = tpl.build_level([
        "    o   ",
        " P  E  D",
        "########",
    ], exit_target="scenes/suite.scene", min_rows=6)
    assert carte.height == 7                       # 3 rangées montées à 6, plus le vide
    assert [e.name for e in entites] == ["Coin 1", "Slime 1", "Player"]
    murs = next(layer for layer in carte.layers if layer.name == "Collisions")
    assert [(o.x, o.y, o.width, o.height) for o in murs.objects] == [(0, 80, 128, 16)]
    porte = next(o for layer in carte.layers if layer.name == "Événements"
                 for o in layer.objects if o.name == "Exit")
    assert porte.properties == {"cible": "scenes/suite.scene"}
