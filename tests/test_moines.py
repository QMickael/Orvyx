"""Soigneurs (composant Healer) : un moine soigne les unités de son camp."""

from test_degats_contact import _engine, _tick
from test_economie import _batiment
from test_strategie import _e, _projet, _unite


def _moine(nom="Moine", x=100, y=100, camp=1, **reglages):
    moine = _unite(nom, x, y, camp, attaque=False, vitesse=60.0, vue=120.0)
    moine.add_component("Healer").props.update(amount=1, cooldown=0.2, range=30.0, effect="",
                                               **reglages)
    return moine


def _blesse(entite, vie=1, maximum=10):
    entite.get_component("Health").props.update(maximum=maximum, current=vie)
    return entite


def test_un_moine_soigne_un_blesse_proche(tmp_path):
    root = _projet(tmp_path, [_moine(), _blesse(_unite("Blessé", 160, 100, attaque=False)),
                              _blesse(_unite("Ennemi", 100, 150, 2, attaque=False))])
    engine = _engine(root)
    moine, blesse, ennemi = _e(engine, "Moine", "Blessé", "Ennemi")
    _tick(engine, 4.0)
    assert engine.health.health(blesse) == (10, 10)
    assert engine.health.health(ennemi)[0] == 1                 # pas les adversaires
    assert engine.units.unit(moine).patient is None              # guéri : il s'arrête


def test_clic_droit_sur_un_allie_blesse(tmp_path):
    root = _projet(tmp_path, [_moine(),
                              _blesse(_unite("Loin", 400, 300, attaque=False))])
    engine = _engine(root)
    moine, loin = _e(engine, "Moine", "Loin")
    engine.units.select([moine])
    engine.units._right_click((loin.x, loin.y))
    assert engine.units.unit(moine).patient is loin
    _tick(engine, 10.0)
    assert engine.health.health(loin) == (10, 10)


def test_un_batiment_seulement_s_il_repare(tmp_path):
    maison = _batiment("Maison", 150, 100)
    maison.get_component("Health").props["current"] = 5
    root = _projet(tmp_path, [_moine(), maison])
    engine = _engine(root)
    _tick(engine, 3.0)
    assert engine.health.health(_e(engine, "Maison"))[0] == 5
    moine = _e(engine, "Moine")
    moine.get_component("Healer").props["buildings"] = True
    _tick(engine, 6.0)
    assert engine.health.health(_e(engine, "Maison"))[0] == 20
