"""Effets passagers : ralenti, hâte, poison, régénération, étourdissement ;
composant Effet infligé, actions effect et cure, test has_effect."""

import pytest
from test_degats_contact import _bete, _ecoute, _engine, _heros, _tick
from test_degats_contact import _projet as _projet_combat
from test_tower_defense import _ennemi, _td, _tour

from orvyx.core.checks import check_project
from orvyx.core.scene import ADDABLE_COMPONENTS, COMPONENT_DISPLAY_NAMES, ComponentData
from orvyx.runtime import actions as fmt
from orvyx.runtime.managers import effects as fx


def _combat(tmp_path, *entites):
    root = _projet_combat(tmp_path, [_heros(100, 100), *entites])
    engine = _engine(root)
    return engine, engine.entities.player.entity


def _vie(entite):
    return entite.get_component("Health").props["current"]


# --- format -------------------------------------------------------------------------

def test_composant_actions_et_test():
    assert "Afflict" in ADDABLE_COMPONENTS and "Afflict" in COMPONENT_DISPLAY_NAMES
    champs = {f["key"]: f for f in ComponentData.REGISTRY["Afflict"]}
    assert [c for c, _ in champs["kind"]["choices"]] == list(fmt.EFFECTS)
    assert fx.KINDS == fmt.EFFECTS
    assert {"effect", "cure"} <= set(fmt.ACTIONS) and "has_effect" in fmt.CHECKS
    from orvyx.editor.ui.tabs.language_editor.dialogue_editor import ACTION_LABELS
    assert {"effect", "cure"} <= set(ACTION_LABELS)


# --- effets -------------------------------------------------------------------------

def test_ralenti_et_hate_changent_la_vitesse_du_joueur(tmp_path):
    engine, heros = _combat(tmp_path)

    def distance(secondes=0.5):
        depart = heros.x
        engine.input.on_key_press(fx_key("RIGHT"), 0)
        _tick(engine, secondes)
        engine.input.on_key_release(fx_key("RIGHT"), 0)
        _tick(engine, 0.1)
        return heros.x - depart

    normale = distance()
    assert engine.effects.apply(heros, "slow", 5.0)
    assert engine.effects.speed_factor(heros) == pytest.approx(0.5)
    lente = distance()
    engine.effects.cure(heros)
    engine.effects.apply(heros, "haste", 5.0, 1.0)
    rapide = distance()
    assert lente == pytest.approx(normale / 2, rel=0.15)
    assert rapide == pytest.approx(normale * 2, rel=0.15)


def fx_key(nom):
    from pyglet.window import key
    return getattr(key, nom)


def test_poison_et_regeneration(tmp_path):
    engine, heros = _combat(tmp_path)
    debuts = _ecoute(engine, "effect.started")
    fins = _ecoute(engine, "effect.ended")
    engine.effects.apply(heros, "poison", 3.0)
    assert debuts == [(heros, "poison")]
    _tick(engine, 1.05)
    assert _vie(heros) == 5 and not engine.health.is_invulnerable(heros)
    _tick(engine, 2.0)
    assert _vie(heros) == 3 and fins == [(heros, "poison")]
    _tick(engine, 2.0)
    assert _vie(heros) == 3                                   # fini : plus de perte
    engine.effects.apply(heros, "regen", 2.0, 2)
    _tick(engine, 2.05)
    assert _vie(heros) == 6                                   # sans dépasser le maximum (6)


def test_un_effet_repris_est_prolonge(tmp_path):
    engine, heros = _combat(tmp_path)
    engine.effects.apply(heros, "slow", 1.0, 0.2)
    engine.effects.apply(heros, "slow", 3.0, 0.6)
    engine.effects.apply(heros, "slow", 2.0, 0.4)
    assert engine.effects.active(heros) == {"slow": 3.0}
    assert engine.effects.speed_factor(heros) == pytest.approx(0.4)


def test_le_poison_peut_tuer(tmp_path):
    bete = _bete("Rat", 200, 100, vie=2)
    engine, _ = _combat(tmp_path, bete)
    rat = next(e for e in engine.scene.all_entities() if e.name == "Rat")
    morts = _ecoute(engine, "health.dead")
    engine.effects.apply(rat, "poison", 5.0)
    _tick(engine, 2.1)
    assert morts and morts[0][0] is rat
    assert not engine.effects.has(rat)


def test_etourdi_puis_soigne(tmp_path):
    engine, heros = _combat(tmp_path)
    engine.effects.apply(heros, "stun", 2.0)
    assert engine.health.is_stunned(heros) and engine.effects.has(heros, "stun")
    depart = heros.x
    engine.input.on_key_press(fx_key("RIGHT"), 0)
    _tick(engine, 0.3)
    assert heros.x == depart                                  # ne bouge pas
    engine.effects.cure(heros, "stun")
    assert not engine.health.is_stunned(heros)
    _tick(engine, 0.3)
    assert heros.x > depart


def test_un_boss_imperturbable_n_est_pas_etourdi(tmp_path):
    boss = _bete("Boss", 200, 100, vie=10)
    boss.get_component("Health").props["steady"] = True
    engine, _ = _combat(tmp_path, boss)
    boss = next(e for e in engine.scene.all_entities() if e.name == "Boss")
    assert not engine.effects.apply(boss, "stun", 2.0)
    assert engine.effects.apply(boss, "slow", 2.0)


def test_effet_inconnu(tmp_path):
    engine, heros = _combat(tmp_path)
    with pytest.raises(ValueError):
        engine.effects.apply(heros, "feu", 1.0)
    assert not engine.actions.run([{"action": "effect", "kind": "feu"}])


def test_teinte_pendant_l_effet(tmp_path):
    engine, heros = _combat(tmp_path)
    dessin = engine.entities.player.drawable
    assert dessin.color == (255, 255, 255)
    engine.effects.apply(heros, "poison", 1.0)
    assert dessin.color == fx.TINTS["poison"]
    engine.effects.apply(heros, "slow", 1.0)                 # le plus récent donne la teinte
    assert dessin.color == fx.TINTS["slow"]
    _tick(engine, 1.1)
    assert dessin.color == (255, 255, 255)


# --- en blessant ------------------------------------------------------------------

def test_le_contact_empoisonne(tmp_path):
    bete = _bete("Araignée", 108, 100, degats={"amount": 1, "target": "player", "reach": 10.0})
    bete.add_component("Afflict").props.update(kind="poison", duration=2.0)
    engine, heros = _combat(tmp_path, bete)
    _tick(engine, 0.1)
    assert engine.effects.has(heros, "poison")


def test_une_tour_de_givre_ralentit(tmp_path):
    tour = _tour("Givre", 0, portee=200.0, degats=1)
    tour.add_component("Afflict").props.update(kind="slow", duration=10.0, strength=0.5)
    tour.x, tour.y = 150, 100
    root = _td(tmp_path, [tour], ennemi=_ennemi(speed=60.0))
    engine = _engine(root)
    gobelin = engine.spawns.spawn("prefabs/gobelin.entity", 60, 50)
    gobelin.get_component("Health").props.update(maximum=50, current=50)
    _tick(engine, 0.5)
    assert engine.effects.has(gobelin, "slow")
    avant = engine.movers.progress(gobelin)
    _tick(engine, 0.5)
    assert engine.movers.progress(gobelin) - avant == pytest.approx(15.0, abs=2.0)   # 30 px/s


def test_chance_nulle(tmp_path):
    bete = _bete("Araignée", 108, 100, degats={"amount": 1, "target": "player", "reach": 10.0})
    bete.add_component("Afflict").props.update(kind="poison", chance=0.0)
    engine, heros = _combat(tmp_path, bete)
    _tick(engine, 0.1)
    assert _vie(heros) < 6 and not engine.effects.has(heros)


# --- actions et test --------------------------------------------------------------

def test_actions_et_test(tmp_path):
    engine, heros = _combat(tmp_path)
    assert engine.actions.run([{"action": "effect", "kind": "haste", "duration": 4}])
    assert engine.effects.active(heros) == {"haste": 4.0}
    assert engine.actions.test({"check": "has_effect", "kind": "haste"})
    assert engine.actions.test({"check": "has_effect"})
    assert not engine.actions.test({"check": "has_effect", "kind": "poison"})
    engine.actions.run([{"action": "effect", "kind": "poison"}])
    assert engine.actions.run([{"action": "cure", "kind": "poison"}])
    assert engine.effects.active(heros) == {"haste": 4.0}
    assert engine.actions.run([{"action": "cure"}])
    assert not engine.effects.has(heros)


def test_changer_de_scene_efface_les_effets(tmp_path):
    engine, heros = _combat(tmp_path)
    engine.effects.apply(heros, "slow", 10.0)
    engine.events.emit("scene.loaded", engine.scene)
    assert engine.effects.effects == {}


def test_la_verification_signale_un_effet_inconnu(tmp_path):
    heros = _heros(100, 100)
    heros.add_component("Clickable").props["on_click"] = [{"action": "effect", "kind": "feu"}]
    root = _projet_combat(tmp_path, [heros])
    messages = [p.message for p in check_project(root)]
    assert any("effet inconnu « feu »" in m for m in messages)
