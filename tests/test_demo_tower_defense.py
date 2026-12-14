"""La démo tower defense « Les Remparts » livrée avec Orvyx."""

import json
from pathlib import Path

import pytest

import orvyx
from orvyx.core.checks import check_project
from orvyx.runtime.engine import Engine
from orvyx.runtime.project import Project

DEMO = Path(orvyx.__file__).parent / "examples" / "tower_defense"


@pytest.fixture
def engine():
    engine = Engine(Project.load(str(DEMO)))
    engine.start()
    assert engine.screens.top is not None                           # le menu titre…
    engine.screens.reset()                                          # …fermé : le jeu tourne
    yield engine
    engine.stop()


def test_la_demo_est_livree_et_propre():
    manifeste = json.loads((DEMO / "tower_defense.orvyx").read_text(encoding="utf-8"))
    assert manifeste["scenes"] == ["scenes/gue.scene", "scenes/passe.scene"]
    assert manifeste["engine"]["title_screen"] and not manifeste["engine"]["gravity"]
    assert manifeste["title"] == "Les Remparts"
    assert check_project(DEMO) == []
    for menu in ("hud", "victory"):
        assert (DEMO / "menus" / f"{menu}.json").is_file()


def _architecte(engine) -> None:
    """Un joueur sans script : il construit sur chaque emplacement libre dès
    qu'il en a les moyens (archers et canons en alternance), puis améliore."""
    socles = [e for e in engine.scene.all_entities() if e.has_component("BuildSpot")]
    for i, socle in enumerate(socles):
        if engine.towers.tower_at(socle) is None:
            engine.towers.build(socle, "prefabs/archer.entity" if i % 2 == 0
                                else "prefabs/canon.entity")
    for tour in list(engine.towers.built.values()):
        engine.towers.upgrade(tour.entity)


def test_les_deux_cartes_se_jouent_sans_script(engine):
    """Du gué à la victoire dans la passe, avec un joueur automatique."""
    niveaux = []
    engine.events.subscribe("level.changed", lambda scene, _spawn: niveaux.append(scene.name))
    jeu = engine.scripts.game
    assert (jeu["vies"], jeu["argent"], jeu["vagues"]) == (10, 40, 4)
    for _ in range(int(400 / 0.5)):                                  # 400 s de jeu au plus
        _architecte(engine)
        for _ in range(30):
            engine.update(1 / 60)
        if "victory" in engine.screens.names or "defeat" in engine.screens.names:
            break
    assert niveaux == ["passe"]
    assert engine.screens.names[-1] == "victory" and jeu["vies"] > 0
    assert jeu["vague"] == jeu["vagues"] == 5
