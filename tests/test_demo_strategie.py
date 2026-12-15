"""La démo de stratégie « Deux Rives » livrée avec Orvyx."""

import json
from pathlib import Path

import pytest

import orvyx
from orvyx.core.checks import check_project
from orvyx.runtime.engine import Engine
from orvyx.runtime.project import Project

DEMO = Path(orvyx.__file__).parent / "examples" / "strategy"


@pytest.fixture
def engine():
    engine = Engine(Project.load(str(DEMO)))
    engine.start()
    assert engine.screens.top is not None                           # le menu titre…
    engine.screens.reset()                                          # …fermé : le jeu tourne
    yield engine
    engine.stop()


def test_la_demo_est_livree_et_propre():
    manifeste = json.loads((DEMO / "strategy.orvyx").read_text(encoding="utf-8"))
    assert manifeste["scenes"] == ["scenes/plaine.scene", "scenes/rives.scene"]
    assert manifeste["engine"]["title_screen"] and not manifeste["engine"]["gravity"]
    assert manifeste["title"] == "Deux Rives"
    assert check_project(DEMO) == []
    for menu in ("hud", "victory"):
        assert (DEMO / "menus" / f"{menu}.json").is_file()


def test_les_deux_cartes_se_jouent_sans_script(engine):
    """La Plaine : un adversaire facile qui récolte, construit et forme ;
    les Deux Rives : deux adversaires, la rivière franchissable aux gués."""
    assert engine.economy.active and engine.fog.active and engine.minimap.active
    assert {c: m.level for c, m in engine.strategy.minds.items()} == {2: "easy"}
    poses = []
    engine.events.subscribe("building.placed", lambda b, *_: poses.append(b.name))
    for _ in range(60 * 30):
        engine.update(1 / 30)
    assert any(n.startswith("House") for n in poses)
    assert len(engine.units.camp_units(2)) > 4                      # il a formé des villageois
    engine.actions.run([{"action": "goto", "scene": "scenes/rives.scene"}])
    for _ in range(60):
        engine.update(1 / 30)
    assert Path(engine.scene_path).name == "rives.scene"
    assert {c: m.level for c, m in engine.strategy.minds.items()} == {2: "normal", 3: "hard"}
    forums = {e.name: e for e in engine.scene.all_entities() if e.name.startswith("Town center")}
    villageois = next(e for e in engine.units.camp_units(1) if e.has_component("Worker"))
    cible = forums["Town center 3"]
    engine.units.order_move([villageois], (cible.x - 60, cible.y))
    for _ in range(90 * 30):
        engine.update(1 / 30)
        if abs(villageois.x - (cible.x - 60)) < 24 and abs(villageois.y - cible.y) < 24:
            break
    assert villageois.x > engine.world.bounds[2] / 2                # passé de l'autre rive
