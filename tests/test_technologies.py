"""Technologies : recherchées par un bâtiment, leurs effets changent le camp."""

from orvyx.core import prefab
from orvyx.core.scene import EntityData
from orvyx.core import technology as eco

from test_degats_contact import _tick
from test_economie import _batiment, _camp, _centre, _eco, _ouvrier
from test_strategie import _e, _unite

FORGE = "prefabs/forgeage.entity"


def _techno(nom="Forgeage", **reglages):
    techno = EntityData(name=nom)
    techno.add_component("Technology").props.update(
        {"time": 2.0, "cost_gold": 50, "effect_1": "Attack.amount+2",
         "effect_2": "Health.maximum+5", **reglages})
    return techno


def _forge_eco(tmp_path, *entites, **reglages):
    engine = _eco(tmp_path, [_camp(nourriture=500), _centre(), _batiment(
        "Forge", 300, 240, unit_1=FORGE), *entites])
    root = next(tmp_path.glob("*/prefabs")).parent
    prefab.save(_techno(**reglages), root / FORGE)
    engine.economy.stocks[1]["gold"] = 120
    return engine


def test_lire_les_effets():
    assert eco.effects_of(_techno()) == [("Attack", "amount", 2.0), ("Health", "maximum", 5.0)]
    assert eco.effects_of(_techno(effect_1="n'importe quoi", effect_2=" Unit.speed - 4 ")) == [
        ("Unit", "speed", -4.0)]
    from orvyx.runtime.managers.economy import costs_of
    assert costs_of(_techno())["gold"] == 50


def test_une_technologie_change_le_camp(tmp_path):
    engine = _forge_eco(tmp_path, _unite("Soldat", 100, 100, vie=10),
                        _unite("Ennemi", 400, 100, 2, vie=10))
    forge = _e(engine, "Forge")
    assert engine.economy.offers(forge) == [FORGE]
    assert engine.economy.train(forge, FORGE)
    assert engine.economy.stock(1, "gold") == 70
    assert not engine.economy.train(forge, FORGE)                 # une seule fois
    _tick(engine, 2.5)
    assert engine.economy.has_researched(1, FORGE)
    soldat = _e(engine, "Soldat")
    assert soldat.get_component("Attack").props["amount"] == 3
    assert engine.health.health(soldat) == (15, 15)
    assert engine.health.health(_e(engine, "Ennemi")) == (10, 10)   # l'autre camp
    assert engine.economy.offers(forge) == []                      # plus proposée
    assert not engine.economy.train(forge, FORGE)


def test_les_unites_formees_ensuite_en_profitent(tmp_path):
    engine = _forge_eco(tmp_path, effect_1="Unit.speed+10", effect_2="", only="Worker")
    engine.economy.research(1, FORGE)
    centre = _e(engine, "Centre")
    assert engine.economy.train(centre, "prefabs/ouvrier.entity")
    _tick(engine, 12.0)
    nouveau = next(e for e in engine.scene.all_entities()
                   if e.has_component("Worker") and e.name == _ouvrier().name)
    assert nouveau.get_component("Unit").props["speed"] == _ouvrier().get_component(
        "Unit").props["speed"] + 10


def test_l_ia_ne_prend_pas_une_technologie_pour_une_unite(tmp_path):
    engine = _forge_eco(tmp_path)
    forge = _e(engine, "Forge")
    _camp_ia = engine.strategy
    assert engine.economy.is_technology(FORGE)
    assert all(p != FORGE for _, p in _camp_ia._producers(
        type("M", (), {"camp": 1})(), workers=False))
    assert forge is not None


def test_sauvegarde(tmp_path):
    engine = _forge_eco(tmp_path)
    engine.economy.research(1, FORGE)
    state = engine.economy.export_state()
    engine.economy.researched.clear()
    engine.economy.import_state(state)
    assert engine.economy.has_researched(1, FORGE)


def test_modele_strategie_iso_effets_a_l_echelle():
    from orvyx.core import rts_iso_template as iso_rts
    from orvyx.core import rts_template as rts
    tech = iso_rts.scale(rts.make_technology("empennage"), {})
    assert eco.effects_of(tech) == [("Shooter", "amount", 1.0),
                                    ("Shooter", "range", 16.0 * iso_rts.K)]
