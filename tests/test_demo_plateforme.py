"""Sprint 12, ticket 12.0 : la démo plateforme livrée avec Orvyx."""

import json
from pathlib import Path

import pytest

import orvyx
from orvyx.core.checks import check_project
from orvyx.core.tilemap import TilemapDocument
from orvyx.runtime.engine import Engine
from orvyx.runtime.project import Project

DEMO = Path(orvyx.__file__).parent / "examples" / "platformer"
SCENES = ["scenes/level1.scene", "scenes/level2.scene", "scenes/level3.scene"]


def _carte(n):
    return TilemapDocument.load(DEMO / "maps" / f"level{n}.tmj")


def _sortie(n):
    return next(o for layer in _carte(n).layers for o in getattr(layer, "objects", ())
                if o.name == "Exit")


@pytest.fixture
def engine():
    engine = Engine(Project.load(str(DEMO)))
    engine.start()
    assert engine.screens.top is not None                           # le menu titre…
    engine.screens.reset()                                          # …fermé : le jeu tourne
    yield engine
    engine.stop()


def _images(engine, n):
    for _ in range(n):
        engine.update(1 / 60)


def test_la_demo_est_livree_et_propre():
    manifeste = json.loads((DEMO / "platformer.orvyx").read_text(encoding="utf-8"))
    assert manifeste["scenes"] == SCENES
    assert manifeste["engine"]["title_screen"] and manifeste["engine"]["gravity"]
    assert check_project(DEMO) == []
    for menu in ("hud", "victory"):
        assert (DEMO / "menus" / f"{menu}.json").is_file()


def test_les_portes_enchainent_les_niveaux():
    assert _sortie(1).properties == {"cible": "scenes/level2.scene"}
    assert _sortie(2).properties == {"cible": "scenes/level3.scene"}
    fin = json.loads(_sortie(3).properties["action"])
    assert fin == [{"action": "open_menu", "menu": "victory"}]


@pytest.mark.parametrize("scene", SCENES)
def test_chaque_niveau_se_joue(engine, scene):
    engine.load_scene(scene)
    _images(engine, 60)
    heros = engine.entities.player
    assert heros.grounded and heros.entity.get_component("Health").props["current"] == 3
    assert engine.pickups.pickups                                   # des pièces à ramasser
    assert any(a.kind == "enemy" for a in engine.entities.actors)


def test_la_derniere_porte_ouvre_la_victoire(engine):
    engine.load_scene(SCENES[-1])
    _images(engine, 10)
    porte = _sortie(3)
    corps = engine.physics.body_of(engine.entities.player.entity).body
    corps.position = (porte.x + porte.width / 2, porte.y + porte.height - 12)
    corps.velocity = (0, 0)
    _images(engine, 20)
    assert engine.screens.top is not None and engine.screens.top.name == "victory"
