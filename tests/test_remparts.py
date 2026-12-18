"""Remparts et portes : un mur ferme le passage, une porte ne laisse passer
que son camp, une armée sans chemin attaque le rempart."""

from test_degats_contact import _engine, _tick
from test_economie import _batiment, _camp, _ouvrier
from test_strategie import _e, _projet, _unite

from orvyx.core import prefab


def _rempart(porte_en=None, camp=1):
    """Un mur de haut en bas de la carte, en x = 320 ; une porte en ``porte_en``."""
    morceaux = []
    for i, y in enumerate(range(16, 480, 32)):
        porte = porte_en is not None and abs(y - porte_en) < 16
        morceaux.append(_batiment("Porte" if porte else f"Mur {i}", 320, y, camp,
                                  gate=porte, line=True))
    return morceaux


def test_une_porte_ne_laisse_passer_que_son_camp(tmp_path):
    root = _projet(tmp_path, [*_rempart(porte_en=240), _unite("Ami", 100, 240, attaque=False),
                              _unite("Autre", 100, 300, 2, attaque=False)])
    engine = _engine(root)
    ami, autre = _e(engine, "Ami", "Autre")
    assert len(engine.economy.gates) == 1
    engine.units.order_move([ami], (500, 240))
    engine.units.order_move([autre], (500, 300))
    _tick(engine, 10.0)
    assert ami.x > 400                                   # par la porte
    assert autre.x < 320 - 10                            # arrêté au mur


def test_une_armee_sans_chemin_attaque_le_rempart(tmp_path):
    root = _projet(tmp_path, [*_rempart(), _unite("Soldat", 100, 240, 2)])
    engine = _engine(root)
    soldat = _e(engine, "Soldat")
    engine.units.order_move([soldat], (500, 240), attack=True)
    _tick(engine, 8.0)
    cible = engine.units.unit(soldat).target
    assert cible is not None and cible.has_component("Building")
    assert soldat.x < 320
    _tick(engine, 4.0)
    vie = engine.health.health(cible)
    assert vie is None or vie[0] < vie[1]                # entamé (ou déjà abattu)


def test_un_mur_se_pose_en_ligne(tmp_path):
    root = _projet(tmp_path, [_camp(bois=1000), _ouvrier("Ouvrier", 100, 100)])
    (root / "prefabs").mkdir(exist_ok=True)
    prefab.save(_batiment("Mur", taille=16, cost_wood=5, time=0.5, line=True),
                root / "prefabs" / "mur.entity")
    engine = _engine(root)
    eco = engine.economy
    points = eco.line_points("prefabs/mur.entity", (200, 200), (262, 210))
    assert points == [(200, 200), (216, 200), (232, 200), (248, 200), (264, 200)]
    assert eco.line_points("prefabs/mur.entity", (200, 200), (205, 150))[-1] == (200, 152)
    ouvrier = _e(engine, "Ouvrier")
    sites = [eco.place(1, "prefabs/mur.entity", x, y, [ouvrier] if i == 0 else [])
             for i, (x, y) in enumerate(points)]
    assert all(sites) and eco.stocks[1]["wood"] == 1000 - 5 * 5
    _tick(engine, 12.0)
    assert not any(eco.under_construction(s) for s in sites)   # de morceau en morceau
