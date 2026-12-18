"""Engins de siège : dégâts de zone et bonus contre les bâtiments (Shooter)."""

from test_degats_contact import _engine, _tick
from test_economie import _batiment
from test_strategie import _e, _projet, _unite


def _vie(engine, nom):
    return engine.health.health(_e(engine, nom))[0]


def _fort(nom, x, y, camp=2, vie=100):
    batiment = _batiment(nom, x, y, camp)
    batiment.get_component("Health").props.update(maximum=vie, current=vie)
    return batiment


def test_un_boulet_blesse_tout_le_groupe(tmp_path):
    root = _projet(tmp_path, [_unite("Lui", 300, 100, 2, vie=10, attaque=False),
                              _unite("Voisin", 312, 104, 2, vie=10, attaque=False),
                              _unite("Loin", 300, 200, 2, vie=10, attaque=False)])
    engine = _engine(root)
    engine.projectiles.shoot(200, 100, 300, 0, size=4, amount=3, target="foes", camp=1,
                             splash=24.0, effect="")
    _tick(engine, 1.0)
    assert _vie(engine, "Lui") == 7 and _vie(engine, "Voisin") == 7
    assert _vie(engine, "Loin") == 10


def test_plus_de_degats_aux_batiments(tmp_path):
    root = _projet(tmp_path, [_fort("Tour", 300, 100)])
    engine = _engine(root)
    engine.projectiles.shoot(200, 100, 300, 0, size=4, amount=2, target="foes", camp=1,
                             vs_buildings=4.0, effect="", walls=False)
    _tick(engine, 1.0)
    assert _vie(engine, "Tour") == 100 - 8


def test_une_catapulte_tire_sur_un_batiment(tmp_path):
    catapulte = _unite("Catapulte", 100, 100, vie=20, attaque=False, vitesse=20.0, vue=200.0)
    catapulte.add_component("Shooter").props.update(
        fire="actions", target="foes", aim=True, range=160.0, amount=2, speed=200.0,
        cooldown=0.5, walls=False, life=2.0, splash=16.0, vs_buildings=5.0, effect="")
    root = _projet(tmp_path, [catapulte, _fort("Fort", 220, 100)])
    engine = _engine(root)
    engine.units.order_attack([_e(engine, "Catapulte")], _e(engine, "Fort"))
    _tick(engine, 1.5)
    assert _vie(engine, "Fort") <= 100 - 20                       # au moins deux boulets
