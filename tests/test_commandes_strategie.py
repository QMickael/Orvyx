"""Stratégie : formations face à la marche, avancer en attaquant (Ctrl + clic
droit), touches des boutons du panneau, barre de ce qu'un bâtiment forme."""

from pyglet.window import key
from test_degats_contact import _tick
from test_economie import _camp, _centre, _eco, _ouvrier
from test_strategie import _clic, _e, _unite

from orvyx.runtime.managers import economy as eco
from orvyx.runtime.managers.units import formation, rank_of


def test_formation_face_a_la_marche():
    vers_la_droite = formation((100, 100), 4, 10, (1, 0))
    assert vers_la_droite[0][0] > vers_la_droite[-1][0]          # premier rang devant
    assert {round(y) for _, y in vers_la_droite[:2]} == {95, 105}  # rang en travers
    vers_le_bas = formation((100, 100), 4, 10, (0, 1))
    assert vers_le_bas[0][1] > vers_le_bas[-1][1]


def test_les_soldats_au_premier_rang(tmp_path):
    from test_degats_contact import _engine
    from test_strategie import _projet
    archers = [_unite(f"Archer {i}", 100, 100 + i * 14, tir=True, attaque=False) for i in range(2)]
    soldats = [_unite(f"Soldat {i}", 100, 130 + i * 14) for i in range(2)]
    assert rank_of(soldats[0]) == 0 and rank_of(archers[0]) == 1
    engine = _engine(_projet(tmp_path, archers + soldats))
    tous = _e(engine, "Archer 0", "Archer 1", "Soldat 0", "Soldat 1")
    engine.units.order_move(tous, (400, 110))
    x = {e.name: engine.units.unit(e).goal[0] for e in tous}
    assert min(x["Soldat 0"], x["Soldat 1"]) > max(x["Archer 0"], x["Archer 1"])


def test_ctrl_clic_droit_avance_en_attaquant(tmp_path):
    from test_degats_contact import _engine
    from test_strategie import _projet
    engine = _engine(_projet(tmp_path, [_unite("Soldat", 200, 200)]))
    soldat = _e(engine, "Soldat")
    engine.units.select([soldat])
    engine.input.on_key_press(key.LCTRL, key.MOD_CTRL)
    _clic(engine, 300, 200, bouton=4)
    engine.input.on_key_release(key.LCTRL, key.MOD_CTRL)
    assert engine.units.unit(soldat).order == "attack_move"
    _clic(engine, 250, 250, bouton=4)
    assert engine.units.unit(soldat).order == "move"


def test_touches_du_panneau(tmp_path):
    engine = _eco(tmp_path, [_camp(nourriture=500), _centre()])
    centre = _e(engine, "Centre")
    engine.units.select([centre])
    _tick(engine, 0.1)
    engine.input.on_key_press(getattr(key, eco.HOTKEYS[0]), 0)
    engine.update(1 / 60)
    engine.input.on_key_release(getattr(key, eco.HOTKEYS[0]), 0)
    assert engine.economy.queue(centre) == ["prefabs/ouvrier.entity"]


def test_touche_d_un_batiment_a_construire(tmp_path):
    engine = _eco(tmp_path, [_camp(bois=100), _centre(), _ouvrier("Ouvrier", 300, 300)])
    engine.units.select([_e(engine, "Ouvrier")])
    _tick(engine, 0.1)
    engine.input.on_key_press(getattr(key, eco.HOTKEYS[0]), 0)
    engine.update(1 / 60)
    assert engine.economy.placing == "prefabs/maison.entity"


def test_barre_de_ce_qu_un_batiment_forme(tmp_path):
    engine = _eco(tmp_path, [_camp(nourriture=500), _centre()])
    centre = _e(engine, "Centre")
    assert engine.units._work_done(centre) is None
    engine.economy.train(centre, "prefabs/ouvrier.entity")
    engine.economy.train(centre, "prefabs/ouvrier.entity")
    _tick(engine, 0.5)
    done, count = engine.units._work_done(centre)
    assert 0.0 < done < 1.0 and count == 2
    assert any(bars[0].visible for bars in engine.units._work_bars.values())
