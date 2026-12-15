"""La démo de course « Grand Prix » livrée avec Orvyx."""

import json
from pathlib import Path

import pytest

import orvyx
from orvyx.core.checks import check_project
from orvyx.runtime.engine import Engine
from orvyx.runtime.project import Project
from test_course import conduire

DEMO = Path(orvyx.__file__).parent / "examples" / "racing"


@pytest.fixture
def engine():
    engine = Engine(Project.load(str(DEMO)))
    engine.start()
    assert engine.screens.top is not None                           # le menu titre…
    engine.screens.reset()                                          # …fermé : le jeu tourne
    yield engine
    engine.stop()


def test_la_demo_est_livree_et_propre():
    manifeste = json.loads((DEMO / "racing.orvyx").read_text(encoding="utf-8"))
    assert manifeste["scenes"] == ["scenes/parc.scene", "scenes/lac.scene"]
    assert manifeste["engine"]["title_screen"] and not manifeste["engine"]["gravity"]
    assert manifeste["title"] == "Grand Prix"
    assert check_project(DEMO) == []
    for menu in ("hud", "finish"):
        assert (DEMO / "menus" / f"{menu}.json").is_file()


def test_les_deux_circuits_se_courent_sans_script(engine):
    """Le Parc puis le Lac gelé, avec un joueur automatique ; les
    adversaires finissent aussi, sans rester bloqués."""
    arrivees = []
    engine.events.subscribe("race.finished", lambda e, t, p: arrivees.append(e.name))
    assert conduire(engine, 150.0, lambda: "finish" in engine.screens.names), arrivees
    assert engine.race.laps == 3 and "Player" in arrivees
    # « Circuit suivant » : seulement sur le Parc.
    engine.actions.run([{"action": "close_menu"}, {"action": "goto", "scene": "scenes/lac.scene"}])
    for _ in range(120):
        engine.update(1 / 60)
    assert Path(engine.scene_path).name == "lac.scene" and len(engine.race.drivers) == 4
    arrivees.clear()
    assert conduire(engine, 150.0, lambda: "finish" in engine.screens.names), arrivees
    engine.screens.reset()                                          # les autres finissent
    for _ in range(60 * 40):
        engine.update(1 / 60)
        if len(arrivees) == 5:
            break
    assert len(arrivees) == 5, arrivees
