"""Combat : attaque du héros (Sprint 10, ticket 10.3) — composant Attack,
touche « attack », mort des entités (retrait, état « mort », actions)."""

import shutil
from pathlib import Path

import pytest
from pyglet.window import key
from test_degats_contact import _aller, _bete, _ecoute, _engine, _entite, _heros, _projet, _tick, _vie

from orvyx.core.scene import ComponentData, EntityData
from orvyx.runtime.managers.health import Box, attack_box
from orvyx.runtime.managers.input import DEFAULT_BUTTONS, DEFAULT_KEYS

DEMO = Path.home() / "Bureau" / "demo_rpg"


def _guerrier(x, y, **attaque):
    heros = _heros(x, y)
    heros.add_component("Attack").props.update({"amount": 2, **attaque})
    return heros


def _appuyer(engine, touche=key.J):
    engine.input.on_key_press(touche, 0)
    engine.update(1 / 60)
    engine.input.on_key_release(touche, 0)
    engine.update(1 / 60)


def _regarder(engine, entite, direction):
    engine.entities.find(entite.uid).facing = direction


# ── Composants et outils ────────────────────────────────────────────────────

def test_composants_et_touche():
    defauts = {f["key"]: f["default"] for f in ComponentData.REGISTRY["Attack"]}
    assert defauts == {"amount": 1, "target": "enemies", "range": 14.0, "width": 16.0,
                       "cooldown": 0.4, "knockback": 160.0, "effect": "sparkles",
                       "stun": 0.2, "windup": 0.0, "combo": 1, "finisher": 1, "shake": 0.0,
                       "sound": ""}
    sante = {f["key"]: f for f in ComponentData.REGISTRY["Health"]}
    assert sante["on_death"]["type"] == "actions" and sante["remove"]["default"] is True
    assert sante["death_effect"]["default"] == "dust"
    a, b = ComponentData.make("Health"), ComponentData.make("Health")
    assert a.props["on_death"] == [] and a.props["on_death"] is not b.props["on_death"]
    assert key.J in DEFAULT_KEYS["attack"] and "x" in DEFAULT_BUTTONS["attack"]
    assert {f["key"] for f in ComponentData.REGISTRY["Animation"]} >= {"attack"}


def test_boite_d_attaque():
    e = EntityData.create("E", 100, 100)
    e.add_component("BoxCollider").props.update(width=10, height=6)
    assert attack_box(e, "right", 14, 16) == Box(105, 92, 119, 108)
    assert attack_box(e, "left", 14, 16) == Box(81, 92, 95, 108)
    assert attack_box(e, "up", 14, 16) == Box(92, 83, 108, 97)
    assert attack_box(e, "down", 14, 16) == Box(92, 103, 108, 117)


# ── Attaque ─────────────────────────────────────────────────────────────────

def test_la_touche_attaque_devant(tmp_path):
    root = _projet(tmp_path, [_guerrier(100, 100), _bete("Loup", 116, 100, vie=10)])
    engine = _engine(root)
    heros, loup = _entite(engine, "Héros"), _entite(engine, "Loup")
    attaques = _ecoute(engine, "health.attack")
    engine.update(1 / 60)
    _regarder(engine, heros, "right")
    particules = len(engine.particles.particles)
    _appuyer(engine)
    assert _vie(loup) == 8
    assert attaques and attaques[0][0] is heros and attaques[0][1] == [loup]
    assert len(engine.particles.particles) > particules              # gerbe d'étincelles
    assert engine.entities.find(heros.uid).attacking > 0               # clip « attack »


def test_de_dos_on_rate(tmp_path):
    root = _projet(tmp_path, [_guerrier(100, 100), _bete("Loup", 116, 100, vie=10)])
    engine = _engine(root)
    engine.update(1 / 60)
    _regarder(engine, _entite(engine, "Héros"), "left")
    _appuyer(engine)
    assert _vie(_entite(engine, "Loup")) == 10


def test_recharge(tmp_path):
    root = _projet(tmp_path, [_guerrier(100, 100, cooldown=1.0),
                              _bete("Loup", 116, 100, vie=10)])
    engine = _engine(root)
    heros, loup = _entite(engine, "Héros"), _entite(engine, "Loup")
    engine.update(1 / 60)
    assert engine.health.attack(heros, "right") == [loup]
    _tick(engine, 0.7)                     # plus invulnérable, mais pas rechargé
    assert engine.health.attack(heros, "right") == []
    _aller(engine, loup, 116, 100)
    _tick(engine, 0.4)
    assert engine.health.attack(heros, "right") == [loup]
    assert _vie(loup) == 6


def test_le_joueur_n_attaque_pas_pendant_un_dialogue(tmp_path):
    root = _projet(tmp_path, [_guerrier(100, 100), _bete("Loup", 116, 100, vie=10)])
    engine = _engine(root)
    engine.update(1 / 60)
    _regarder(engine, _entite(engine, "Héros"), "right")
    engine.dialog.say(["Bonjour"])
    _appuyer(engine, key.C)
    assert _vie(_entite(engine, "Loup")) == 10


# ── Mort ────────────────────────────────────────────────────────────────────

def test_mort_retrait_actions_et_particules(tmp_path):
    loup = _bete("Loup", 116, 100, vie=2, degats={"reach": 2})     # trop loin pour mordre
    loup.get_component("Health").props["on_death"] = [{"action": "add", "var": "loups"}]
    loup.add_component("Sprite").props["asset"] = "assets/heros.png"
    root = _projet(tmp_path, [_guerrier(100, 100, knockback=0.0), loup])
    engine = _engine(root)
    heros, loup = _entite(engine, "Héros"), _entite(engine, "Loup")
    engine.update(1 / 60)
    morts, retraits = _ecoute(engine, "health.dead"), _ecoute(engine, "entity.removed")
    particules = len(engine.particles.particles)
    engine.health.attack(heros, "right")
    assert morts and morts[0][0] is loup and morts[0][1] is heros
    assert engine.scripts.game["loups"] == 1                        # actions à la mort
    assert len(engine.particles.particles) > particules + 8         # poussière en plus du coup
    assert retraits == [(loup,)]                                    # hors image : tout de suite
    assert engine.scene.find_entity(loup.uid) is None
    assert engine.physics.body_of(loup) is None and engine.entities.find(loup.uid) is None
    assert engine.ai.brain(loup) is None
    _aller(engine, heros, 110, 100)
    _tick(engine, 1.0)                                              # le mort ne mord plus
    assert _vie(heros) == 6


def test_mort_dans_un_etat_du_cerveau(tmp_path):
    loup = _bete("Loup", 116, 100, vie=2)
    loup.add_component("Brain").props.update({"behaviour": "idle", "states": [
        {"name": "Garde", "behaviour": "idle"}, {"name": "Mort", "behaviour": "idle"}]})
    root = _projet(tmp_path, [_guerrier(100, 100), loup])
    engine = _engine(root)
    heros, loup = _entite(engine, "Héros"), _entite(engine, "Loup")
    engine.update(1 / 60)
    engine.health.attack(heros, "right")
    _tick(engine, 0.1)
    assert engine.scene.find_entity(loup.uid) is not None
    assert engine.ai.brain(loup).state_name == "Mort"


def test_sans_disparaitre(tmp_path):
    coffre = _bete("Tonneau", 116, 100, vie=1, tags=("ennemi",))
    coffre.get_component("Health").props["remove"] = False
    root = _projet(tmp_path, [_guerrier(100, 100), coffre])
    engine = _engine(root)
    engine.update(1 / 60)
    engine.health.attack(_entite(engine, "Héros"), "right")
    _tick(engine, 0.1)
    tonneau = _entite(engine, "Tonneau")
    assert _vie(tonneau) == 0 and engine.health.is_dead(tonneau)


def test_le_joueur_mort_reste(tmp_path):
    root = _projet(tmp_path, [_heros(100, 100, vie=1), _bete("Loup", 112, 100, degats={})])
    engine = _engine(root)
    _tick(engine, 0.2)
    heros = _entite(engine, "Héros")
    assert _vie(heros) == 0 and engine.entities.player is not None


def test_retrait_pendant_une_image_attend_la_fin(tmp_path):
    loup = _bete("Loup", 200, 200)
    loup.children.append(EntityData.create("Ombre", 200, 205))
    root = _projet(tmp_path, [_heros(100, 100), loup])
    engine = _engine(root)
    engine.update(1 / 60)
    loup = _entite(engine, "Loup")
    retraits = _ecoute(engine, "entity.removed")
    vus = []
    engine.events.subscribe("health.hit", lambda *a: None)
    engine._updating = True                        # comme au milieu d'une image
    assert engine.remove_entity(loup)
    vus.append(engine.scene.find_entity(loup.uid) is not None)
    engine._updating = False
    engine.update(1 / 60)
    assert vus == [True]
    assert [e.name for (e,) in retraits] == ["Ombre", "Loup"]       # les sous-entités d'abord
    assert engine.scene.find_entity(loup.uid) is None
    assert not engine.remove_entity(loup)


# ── Éditeur ─────────────────────────────────────────────────────────────────

def test_actions_a_la_mort_dans_l_inspecteur():
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from orvyx.editor.ui.tabs.language_editor.dialogue_editor import ActionListEditor
    from orvyx.editor.ui.tabs.scene_editor.inspector_panel import InspectorPanel
    QApplication.instance() or QApplication([])
    loup = EntityData.create("Loup")
    loup.add_component("Health")
    panneau = InspectorPanel()
    panneau.set_entity(loup)
    section = next(s for s in panneau._sections if s.type_id == "Health")
    editeur = section._field_widgets["on_death"]
    assert isinstance(editeur, ActionListEditor)
    editeur.add_action("add")
    editeur.set_param("var", "loups_chasses")
    assert loup.get_component("Health").props["on_death"] == [{"action": "add", "var": "loups_chasses"}]


# ── Démo ────────────────────────────────────────────────────────────────────

def test_demo_le_heros_chasse_le_loup_en_trois_coups(tmp_path):
    """Critère : le héros chasse le loup en trois coups ; blessé (vie sous 30 %),
    le loup s'enfuit grâce à un état de son Brain, sans script."""
    if not (DEMO / "demo_rpg.orvyx").is_file():
        pytest.skip("démo absente (~/Bureau/demo_rpg)")
    from orvyx.runtime.engine import Engine
    from orvyx.runtime.project import Project
    root = tmp_path / "demo_rpg"
    shutil.copytree(DEMO, root, ignore=shutil.ignore_patterns("__pycache__"))
    engine = Engine(Project.load(str(root)))
    engine.ai.rng.seed(3)
    engine.start()
    engine.screens.reset()
    heros, loup = _entite(engine, "Héros"), _entite(engine, "Loup")
    _tick(engine, 0.05)
    brain = engine.ai.brain(loup)
    assert brain.state_name == "Chasse" and _vie(loup) == 10

    def coup():
        _aller(engine, heros, loup.x - 16, loup.y)
        _regarder(engine, heros, "right")
        _appuyer(engine)
        _tick(engine, 0.5)

    coup()
    assert _vie(loup) == 6 and brain.state_name == "Chasse"
    coup()
    assert _vie(loup) == 2 and brain.state_name == "Fuite"            # 20 % : il fuit
    avant = abs(loup.x - heros.x) + abs(loup.y - heros.y)
    _tick(engine, 0.5)
    assert abs(loup.x - heros.x) + abs(loup.y - heros.y) > avant      # il s'éloigne
    coup()
    assert engine.scene.find_entity(loup.uid) is None                  # chassé
    assert engine.scripts.game.get("loups_chasses") == 1
