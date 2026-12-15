"""Sauvegarde complète (Sprint 10, ticket 10.13) : état et temps des Brain,
position et vie des PNJ et des ennemis, entités retirées pour de bon,
inventaire, argent et quêtes ; format en version 2, version 1 toujours lisible."""

import json
import shutil
from pathlib import Path

import pytest
from test_degats_contact import _bete, _engine, _entite, _fin_du_fondu, _heros, _projet, _tick

from orvyx.core.scene import EntityData
from orvyx.runtime import actions as fmt
from orvyx.runtime.managers.saves import VERSION
from orvyx.runtime.managers.scripts import REMOVED

DEMO = Path.home() / "Bureau" / "demo_rpg"

#: Machine à états d'un garde : au poste, il compte ses prises de poste.
ETATS = {"behaviour": "idle", "start": "Poste", "states": [
    {"name": "Poste", "behaviour": "idle",
     "enter": [{"action": "add", "var": "prises_de_poste"}],
     "transitions": [{"to": "Ronde", "when": {"check": "timer", "seconds": 0.5}}]},
    {"name": "Ronde", "behaviour": "idle",
     "enter": [{"action": "add", "var": "rondes"}],
     "transitions": [{"to": "Poste", "when": {"check": "timer", "seconds": 60}}]},
]}


def _garde(x=200, y=60):
    garde = EntityData.create("Garde", x, y)
    garde.tags = ["pnj"]
    garde.add_component("RigidBody").props.update(friction=0.0, gravity_scale=0.0)
    garde.add_component("BoxCollider").props.update(width=10.0, height=6.0)
    garde.add_component("Brain").props.update(json.loads(json.dumps(ETATS)))
    return garde


def _objet(nom, x, y):
    objet = EntityData.create(nom, x, y)
    objet.add_component("Sprite").props["asset"] = "assets/heros.png"
    return objet


def _jeu(tmp_path):
    root = _projet(tmp_path, [_heros(100, 100), _bete("Loup", 250, 180, vie=5), _garde(),
                              _objet("Gemme", 40, 200)])
    engine = _engine(root)
    _tick(engine, 0.05)
    return engine


def _relancer(engine):
    """Quitte, relance le jeu et reprend la sauvegarde (« Continuer »)."""
    from orvyx.runtime.engine import Engine
    project = engine.project
    engine.stop()
    engine = Engine(project)
    engine.start()
    assert engine.screens.continue_game()
    _fin_du_fondu(engine)
    return engine


def _noms(engine):
    return {e.name for e in engine.scene.all_entities()}


# ── Format ──────────────────────────────────────────────────────────────────

def test_format_version_2(tmp_path):
    engine = _jeu(tmp_path)
    loup, garde = _entite(engine, "Loup"), _entite(engine, "Garde")
    engine.health.hit(loup, 2)
    _tick(engine, 0.7)                                              # le garde passe en « Ronde »
    data = engine.saves.snapshot()
    assert data["version"] == VERSION == 3
    par_nom = {next(e.name for e in engine.scene.all_entities() if e.uid == item["uid"]): item
               for item in data["entities"]}
    assert set(par_nom) == {"Loup", "Garde"}                        # ni le joueur, ni la gemme
    assert par_nom["Loup"]["health"] == {"current": 3, "maximum": 5}
    assert (par_nom["Loup"]["x"], par_nom["Loup"]["y"]) == (loup.x, loup.y)
    brain = par_nom["Garde"]["brain"]
    assert brain["state"] == "Ronde" and 0 < brain["time"] < 0.5
    assert "health" not in par_nom["Garde"] and (par_nom["Garde"]["x"], par_nom["Garde"]["y"]) \
        == (garde.x, garde.y)
    json.dumps(data)                                                # tout s'écrit en JSON


def test_une_sauvegarde_version_1_se_relit(tmp_path):
    engine = _jeu(tmp_path)
    assert engine.saves.save()
    path = engine.saves.path()
    data = json.loads(path.read_text())
    data["version"] = 1
    del data["entities"]
    path.write_text(json.dumps(data))
    engine = _relancer(engine)
    assert {"Loup", "Garde", "Gemme"} <= _noms(engine)
    assert engine.ai.brain(_entite(engine, "Garde")).state_name == "Poste"   # départ normal


# ── Entités de la scène ─────────────────────────────────────────────────────

def test_position_vie_et_etat_reviennent(tmp_path):
    engine = _jeu(tmp_path)
    loup, garde = _entite(engine, "Loup"), _entite(engine, "Garde")
    engine.health.hit(loup, 3)
    _tick(engine, 0.8)                                              # « Ronde » depuis 0,3 s
    from test_degats_contact import _aller
    _aller(engine, garde, 150, 120)
    _tick(engine, 0.05)
    temps = engine.ai.brain(garde).state_time
    position = (garde.x, garde.y)
    assert engine.saves.save()
    assert engine.scripts.game == {"prises_de_poste": 1, "rondes": 1}

    engine = _relancer(engine)
    loup, garde = _entite(engine, "Loup"), _entite(engine, "Garde")
    brain = engine.ai.brain(garde)
    assert brain.state_name == "Ronde"
    assert brain.state_time == pytest.approx(temps + 0.35, abs=0.1)  # + la fin du fondu
    assert (garde.x, garde.y) == pytest.approx(position, abs=0.5)
    assert engine.health.health(loup) == (2, 5)
    assert engine.scripts.game == {"prises_de_poste": 1, "rondes": 1}   # pas d'actions d'entrée


def test_etat_inconnu_ou_entite_absente(tmp_path):
    engine = _jeu(tmp_path)
    assert engine.saves.save()
    path = engine.saves.path()
    data = json.loads(path.read_text())
    for item in data["entities"]:
        if "brain" in item:
            item["brain"]["state"] = "Disparu"
    data["entities"].append({"uid": "fantome", "x": 1, "y": 2})
    data["entities"].append("cassé")
    path.write_text(json.dumps(data))
    engine = _relancer(engine)
    assert engine.ai.brain(_entite(engine, "Garde")).state_name == "Poste"


# ── Entités retirées ────────────────────────────────────────────────────────

def test_un_ennemi_vaincu_ne_revient_pas(tmp_path):
    engine = _jeu(tmp_path)
    loup = _entite(engine, "Loup")
    partis = []
    engine.events.subscribe("entity.gone", lambda e: partis.append(e.name))
    engine.health.hit(loup, 99)
    _tick(engine, 0.1)
    assert "Loup" not in _noms(engine) and partis == ["Loup"]
    assert engine.scripts.existing_state(loup)[REMOVED] is True
    engine.level.change("scenes/village.scene")                     # on repasse dans la scène
    assert "Loup" not in _noms(engine)
    assert engine.saves.save()
    engine = _relancer(engine)                                      # ni à la reprise
    assert "Loup" not in _noms(engine) and "Garde" in _noms(engine)
    engine.screens.new_game()                                       # nouvelle partie : il revient
    _fin_du_fondu(engine)
    assert "Loup" in _noms(engine)


def test_un_retrait_provisoire_revient_avec_la_scene(tmp_path):
    engine = _jeu(tmp_path)
    engine.remove_entity(_entite(engine, "Gemme"), forever=False)
    assert "Gemme" not in _noms(engine)
    engine.level.change("scenes/village.scene")
    assert "Gemme" in _noms(engine)


def test_action_remove_pour_ramasser_un_objet(tmp_path):
    assert fmt.validate([{"action": "remove"}, {"action": "remove", "entity": "Gemme"}]) == []
    engine = _jeu(tmp_path)
    assert engine.actions.run({"action": "remove", "entity": "Gemme"})
    _tick(engine, 0.05)
    assert "Gemme" not in _noms(engine)
    assert not engine.actions.run({"action": "remove", "entity": "player"})   # pas le joueur
    assert engine.entities.player is not None
    assert engine.saves.save()
    engine = _relancer(engine)
    assert "Gemme" not in _noms(engine)


# ── Mémoire de la partie ────────────────────────────────────────────────────

def test_inventaire_argent_et_quetes_reviennent(tmp_path):
    from test_inventaire import POTION, _objets
    from test_quetes import PONT, _quetes
    root = _projet(tmp_path, [_heros(100, 100)])
    _objets(root, potion=POTION)
    _quetes(root, pont=PONT)
    engine = _engine(root)
    _tick(engine, 0.05)
    engine.inventory.give("potion", 2)
    engine.inventory.add_money(7)
    engine.quests.step("pont", 1)
    assert engine.saves.save()
    engine = _relancer(engine)
    assert engine.inventory.contents == {"potion": 2} and engine.inventory.money == 7
    assert engine.quests.is_active("pont") and engine.quests.step_of("pont") == 1


# ── Démo ────────────────────────────────────────────────────────────────────

def test_demo_le_garde_reprend_en_halte_et_le_loup_ne_revient_pas(tmp_path):
    """Critère : sauvegarder pendant que le garde est à l'arrêt et après avoir
    vaincu le loup, quitter, « Continuer » : le garde reprend en « Halte », le
    loup ne revient pas, l'inventaire est le même."""
    if not (DEMO / "demo_rpg.orvyx").is_file():
        pytest.skip("démo absente (~/Bureau/demo_rpg)")
    from test_runtime_saves import _aller, _parler

    from orvyx.runtime.engine import Engine
    from orvyx.runtime.project import Project
    root = tmp_path / "demo_rpg"
    shutil.copytree(DEMO, root, ignore=shutil.ignore_patterns("__pycache__"))
    engine = Engine(Project.load(str(root)))
    engine.ai.rng.seed(3)
    engine.start()
    engine.screens.new_game()
    _tick(engine, 0.1)

    _parler(engine, "Coffre")                                       # épée, potion, or
    _parler(engine, "Ancien")
    _parler(engine, "Garde du pont")                                # il s'écarte : « Ronde »
    loup = _entite(engine, "Loup")
    engine.health.hit(loup, 99, engine.entities.player.entity)      # vaincu
    _tick(engine, 0.1)
    assert "Loup" not in _noms(engine)

    garde = _entite(engine, "Garde du pont")
    brain = engine.ai.brain(garde)
    for _ in range(10 * 60):                                        # le héros le rejoint : « Halte »
        _aller(engine, garde.x, garde.y + 24)
        if brain.state_name == "Halte":
            break
    assert brain.state_name == "Halte"
    inventaire, argent = dict(engine.inventory.contents), engine.inventory.money
    assert inventaire and argent
    assert engine.saves.save()

    engine = _relancer(engine)
    garde = _entite(engine, "Garde du pont")
    assert engine.ai.brain(garde).state_name == "Halte"
    assert "Loup" not in _noms(engine)
    assert engine.inventory.contents == inventaire and engine.inventory.money == argent
