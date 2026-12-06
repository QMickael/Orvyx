"""Moteur, ticket 9.0 : actions et conditions sans script (ActionRunner)."""

import json
import logging
import shutil
import sys
import textwrap
from pathlib import Path

import pytest
from test_degats_contact import _fin_du_fondu
from test_runtime_scripts import _engine, _objet, _projet, _tick

from orvyx.core.tilemap import TilemapDocument, TilemapObject
from orvyx.runtime import actions as fmt
from orvyx.runtime.managers import actions as runner_module
from orvyx.runtime.tree import translate

DEMO = Path.home() / "Bureau" / "demo_rpg"

LEVIER = '''
from orvyx.runtime.script import Behaviour


class Levier(Behaviour):
    def baisser(self, combien=1):
        self.game["baisse"] = self.game.get("baisse", 0) + combien

    def on_interact(self, player):
        self.run({"action": "set", "var": "tire", "entity": "self"})
        return self.check({"if": "tire", "entity": "self"})
'''


@pytest.fixture(autouse=True)
def _imports_propres(tmp_path):
    path = list(sys.path)
    yield
    sys.path[:] = path
    for name, module in list(sys.modules.items()):
        if str(getattr(module, "__file__", None) or "").startswith(str(tmp_path)):
            del sys.modules[name]


def _jeu(tmp_path, zones=(), autres=()):
    """Projet de test (village et maison sur la même carte) avec des zones en plus."""
    root = _projet(tmp_path, autres=[_objet("Levier", 200, 200, script="scripts/levier.py"),
                                     *autres])
    (root / "scripts" / "levier.py").write_text(textwrap.dedent(LEVIER), encoding="utf-8")
    carte = TilemapDocument.load(root / "maps" / "carte.tmj")
    calque = next(layer for layer in carte.layers if getattr(layer, "name", "") == "Événements")
    calque.add_object(TilemapObject(0, "Arrivée", "point", 260, 60))
    for nom, x, y, props in zones:
        calque.add_object(TilemapObject(0, nom, "rect", x, y, 30, 30, properties=props))
    carte.save(root / "maps" / "carte.tmj")
    return root, _engine(root)


def _aller(engine, x, y, n=3):
    heros = engine.entities.player.entity
    translate(heros, x - heros.x, y - heros.y)
    _tick(engine, n)


# --- format -----------------------------------------------------------------------------

def test_le_format_decrit_exactement_les_actions_du_moteur():
    assert set(runner_module._BUILTIN_ACTIONS) == set(fmt.ACTIONS)
    from orvyx.runtime.managers import ai
    assert set(runner_module._BUILTIN_CHECKS) | set(ai.CHECKS) == set(fmt.CHECKS)


def test_parse_lit_le_json_et_garde_le_reste():
    assert fmt.parse('{"action": "quit"}') == {"action": "quit"}
    assert fmt.parse(' [{"action": "quit"}] ') == [{"action": "quit"}]
    assert fmt.parse("vu_ancien") == "vu_ancien"
    assert fmt.parse(True) is True
    with pytest.raises(ValueError):
        fmt.parse("{pas du json")


def test_validate_signale_les_problemes():
    assert fmt.validate([{"action": "set", "var": "x", "value": 1},
                         {"action": "goto", "scene": "s.scene", "if": "!x"},
                         {"if": {"all": ["a", {"if": "n", "ge": 2}]},
                          "then": [{"action": "quit"}], "else": {"action": "save"}}]) == []
    problems = fmt.validate([{"action": "voler"}, {"action": "goto"}, {"var": "x"},
                             {"action": "move", "entity": "Garde"},
                             {"action": "quit", "bruit": 1}, "texte",
                             {"action": "quit", "if": {"check": "lune"}}])
    assert len(problems) == 7
    assert "inconnue « voler »" in problems[0] and "scene" in problems[1]
    assert "« action » manquante" in problems[2] and "l'un de" in problems[3]
    assert "bruit" in problems[4] and "dictionnaire" in problems[5] and "lune" in problems[6]
    assert fmt.validate_condition({"if": "x", "eq": 1, "gt": 0})


# --- variables et conditions ------------------------------------------------------------

def test_variables_de_partie_et_d_entite(tmp_path):
    _, engine = _jeu(tmp_path)
    actions, scripts = engine.actions, engine.scripts
    vus = []
    engine.events.subscribe("var.changed", lambda *a: vus.append(a))
    assert actions.run([{"action": "set", "var": "vu_ancien", "value": True},
                        {"action": "add", "var": "pieces", "value": 5},
                        {"action": "add", "var": "pieces"},
                        {"action": "toggle", "var": "porte"},
                        {"action": "set", "var": "ouvert", "entity": "Levier"}])
    assert scripts.game == {"vu_ancien": True, "pieces": 6, "porte": True}
    levier = next(e for e in engine.scene.all_entities() if e.name == "Levier")
    assert scripts.state_of(levier) == {"ouvert": True}
    assert [v[:2] for v in vus] == [("vu_ancien", True), ("pieces", 5), ("pieces", 6),
                                    ("porte", True), ("ouvert", True)]
    assert vus[-1][2] is levier and vus[0][2] is None


def test_conditions(tmp_path):
    _, engine = _jeu(tmp_path)
    actions = engine.actions
    engine.scripts.game.update(vu_ancien=True, pieces=6, nom="Léa")
    levier = next(e for e in engine.scene.all_entities() if e.name == "Levier")
    engine.scripts.state_of(levier)["ouvert"] = True
    vrai = ["vu_ancien", "!absent", True, ["vu_ancien", {"if": "pieces", "ge": 6}],
            {"if": "pieces", "lt": 10}, {"if": "nom", "in": ["Léa", "Tom"]},
            {"if": "pieces", "ne": 5}, {"if": "absent", "eq": None},
            {"not": "absent"}, {"any": ["absent", "vu_ancien"]},
            {"if": "ouvert", "entity": "Levier"}, {"check": "scene", "scene": "scenes/village.scene"},
            '{"if": "pieces", "gt": 1}']
    faux = ["absent", "!vu_ancien", False, {"if": "pieces", "gt": 6}, {"if": "absent", "lt": 3},
            {"all": ["vu_ancien", "absent"]}, {"if": "ouvert"},
            {"check": "scene", "scene": "scenes/maison.scene"}, {"check": "saved"}]
    assert [c for c in vrai if not actions.test(c)] == []
    assert [c for c in faux if actions.test(c)] == []
    assert actions.test({"if": "ouvert", "entity": "self"}, entity=levier)


def test_condition_invalide_est_fausse_et_signalee(tmp_path, caplog):
    _, engine = _jeu(tmp_path)
    with caplog.at_level(logging.WARNING):
        assert not engine.actions.test({"check": "lune"})
        assert not engine.actions.test({"if": "x", "entity": "Personne"})
        assert not engine.actions.test(3)
    assert "lune" in caplog.text and "Personne" in caplog.text


def test_action_conditionnelle_et_embranchement(tmp_path):
    _, engine = _jeu(tmp_path)
    game = engine.scripts.game
    engine.actions.run([{"action": "set", "var": "a", "if": "cle", "else": [
                            {"action": "set", "var": "sans_cle"}]},
                        {"if": "sans_cle", "then": {"action": "set", "var": "b"}}])
    assert game == {"sans_cle": True, "b": True}


def test_action_inconnue_signalee_sans_arreter_les_suivantes(tmp_path, caplog):
    _, engine = _jeu(tmp_path)
    with caplog.at_level(logging.WARNING):
        ok = engine.actions.run([{"action": "voler"}, {"action": "move", "entity": "Personne",
                                                       "x": 1},
                                 {"action": "set", "var": "fait"}, "{cassé"],
                                source="test")
        assert not engine.actions.run("{cassé")
    assert not ok and engine.scripts.game == {"fait": True}
    assert "inconnue « voler »" in caplog.text and "Personne" in caplog.text
    assert "(test)" in caplog.text and "JSON invalide" in caplog.text


# --- actions du moteur ------------------------------------------------------------------

def test_dialogue_menus_et_quitter(tmp_path):
    _, engine = _jeu(tmp_path)
    actions = engine.actions
    assert actions.run({"action": "dialog", "key": "garde", "entity": "Levier"})
    assert engine.dialog.active and engine.dialog.line == "Halte !"
    engine.dialog.close()
    assert not actions.run({"action": "dialog", "key": "inexistant"})
    assert actions.run({"action": "open_menu", "menu": "pause"})
    assert engine.screens.names == ["game", "pause"] and engine.paused
    assert actions.run([{"action": "open_menu", "menu": "options"},
                        {"action": "close_menu"}])
    assert engine.screens.names == ["game", "pause"]
    assert actions.run([{"action": "open_menu", "menu": "options"},
                        {"action": "close_menu", "all": True}])
    assert engine.screens.names == ["game"]
    assert not actions.run({"action": "close_menu"})
    assert not actions.run({"action": "open_menu", "menu": "crédits"})
    actions.run({"action": "quit"})
    assert not engine.running


def test_deplacer_une_entite(tmp_path):
    _, engine = _jeu(tmp_path)
    actions = engine.actions
    levier = next(e for e in engine.scene.all_entities() if e.name == "Levier")
    actions.run({"action": "move", "entity": "Levier", "x": 100, "y": 50})
    assert (levier.x, levier.y) == (100, 50)
    actions.run({"action": "move", "entity": "self", "dx": 10}, entity=levier)
    assert (levier.x, levier.y) == (110, 50)
    actions.run({"action": "move", "entity": "Levier", "to": "Arrivée"})
    assert (levier.x, levier.y) == (260, 60)
    actions.run({"action": "move", "entity": "player", "to": "Arrivée"})
    assert (engine.entities.player.entity.x, engine.entities.player.entity.y) == (260, 60)
    assert not actions.run({"action": "move", "entity": "Levier", "to": "Nulle part"})


def test_meteo_sauvegarde_son_evenement_et_methode_de_script(tmp_path):
    _, engine = _jeu(tmp_path)
    actions = engine.actions
    assert actions.run({"action": "weather", "effect": "pluie", "intensity": 2, "fade": 0})
    assert engine.weather.effect == "rain" and engine.weather.intensity == 2
    assert actions.run({"action": "weather", "effect": "aucune", "fade": 0})
    _tick(engine)
    assert engine.weather.effect is None
    assert actions.run({"action": "save"}) and engine.saves.exists()
    assert actions.test({"check": "saved"})
    assert actions.run({"action": "sound", "path": "assets/sounds/rien.wav"})   # sans fenêtre : rien
    recus = []
    engine.events.subscribe("cloche", lambda *a: recus.append(a))
    actions.run([{"action": "emit", "event": "cloche", "args": [1, "a"]},
                 {"action": "emit", "event": "cloche"}])
    assert recus == [(1, "a"), ()]
    _tick(engine)                                         # les scripts démarrent
    assert actions.run({"action": "call", "entity": "Levier", "method": "baisser", "args": [3]})
    assert engine.scripts.game["baisse"] == 3
    assert not actions.run({"action": "call", "entity": "Levier", "method": "voler"})
    assert not actions.run({"action": "call", "entity": "Levier", "method": "_call"})


def test_un_script_execute_des_actions(tmp_path):
    _, engine = _jeu(tmp_path)
    _tick(engine)
    levier = next(e for e in engine.scene.all_entities() if e.name == "Levier")
    assert engine.scripts.interact(levier, engine.entities.player.entity)
    assert engine.scripts.state_of(levier) == {"tire": True}


def test_actions_ajoutees_par_le_jeu(tmp_path):
    _, engine = _jeu(tmp_path)
    engine.actions.register("double", lambda r, a, c: r.set(a["var"], r.get(a["var"]) * 2))
    engine.actions.register_check("pair", lambda r, cond, c: r.get(cond["var"]) % 2 == 0)
    engine.scripts.game["n"] = 3
    engine.actions.run({"action": "double", "var": "n"})
    assert engine.scripts.game["n"] == 6 and "double" in engine.actions.known
    assert engine.actions.test({"check": "pair", "var": "n"})


# --- zones de carte ---------------------------------------------------------------------

def test_zone_avec_action_a_l_entree_et_a_la_sortie(tmp_path):
    _, engine = _jeu(tmp_path, zones=[
        ("Cloche", 100, 20, {"action": '[{"action": "add", "var": "sonne"}]',
                             "action_sortie": '{"action": "set", "var": "parti"}'})])
    game = engine.scripts.game
    _aller(engine, 115, 35)
    assert game == {"sonne": 1}
    _aller(engine, 115, 35)                              # on y reste : pas de nouvelle entrée
    assert game == {"sonne": 1}
    _aller(engine, 250, 200)
    assert game == {"sonne": 1, "parti": True}
    _aller(engine, 115, 35)
    assert game["sonne"] == 2


def test_une_zone_ignore_les_entites_qui_ne_sont_pas_le_joueur(tmp_path):
    _, engine = _jeu(tmp_path, zones=[("Cloche", 100, 20, {"action": '{"action": "set", "var": "x"}'})])
    levier = next(e for e in engine.scene.all_entities() if e.name == "Levier")
    translate(levier, 115 - levier.x, 35 - levier.y)
    _tick(engine, 3)
    assert engine.scripts.game == {}


def test_porte_sans_script(tmp_path):
    action = json.dumps({"action": "goto", "scene": "scenes/maison.scene", "spawn": "Arrivée"})
    _, engine = _jeu(tmp_path, zones=[("Porte", 100, 20, {"action": action})])
    _aller(engine, 115, 35)
    _fin_du_fondu(engine)
    assert engine.scene_path.name == "maison.scene"
    heros = engine.entities.player.entity
    assert (heros.x, heros.y) == (260, 60)
    _aller(engine, 115, 35, n=1)                         # arrivée sur la porte : pas d'aller-retour
    assert engine.level.arriving and engine.level.pending is None


def test_porte_de_la_demo_sans_script(tmp_path):
    """Critère d'acceptation : la porte de la maison de la démo, par la propriété ``action``."""
    if not (DEMO / "demo_rpg.orvyx").is_file():
        pytest.skip("démo absente (~/Bureau/demo_rpg)")
    root = tmp_path / "demo_rpg"
    shutil.copytree(DEMO, root, ignore=shutil.ignore_patterns("__pycache__"))
    carte = root / "maps" / "village.tmj"
    data = json.loads(carte.read_text(encoding="utf-8"))
    porte = next(o for layer in data["layers"] for o in layer.get("objects", ())
                 if o["name"] == "Porte : maison du héros")
    porte["properties"] = [{"name": "action", "type": "string", "value": json.dumps(
        {"action": "goto", "scene": "scenes/maison.scene", "spawn": "Entrée"})}]
    carte.write_text(json.dumps(data), encoding="utf-8")
    engine = _engine(root)
    engine.screens.reset()                                # passe le menu titre
    _tick(engine, 2)
    assert engine.scene_path.name == "village.scene"
    _aller(engine, porte["x"] + porte["width"] / 2, porte["y"] + porte["height"] / 2)
    _fin_du_fondu(engine)
    assert engine.scene_path.name == "maison.scene"
    entree = engine.level.spawn_point("Entrée")
    heros = engine.entities.player.entity
    assert entree is not None and (heros.x, heros.y) == pytest.approx(entree)
