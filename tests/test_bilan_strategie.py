"""Stratégie : statistiques de la partie et bilan de fin."""

from test_degats_contact import _tick
from test_economie import _batiment, _camp, _centre, _eco
from test_strategie import _e, _unite

from orvyx.core import rts_template as rts
from orvyx.runtime.managers import economy as eco


def test_les_statistiques_se_comptent(tmp_path):
    engine = _eco(tmp_path, [_camp(nourriture=500), _centre(), _unite("Moi", 100, 100),
                             _unite("Lui", 400, 100, 2), _batiment("Tour", 450, 300, 2)])
    economie, moi = engine.economy, _e(engine, "Moi")
    economie.train(_e(engine, "Centre"), "prefabs/ouvrier.entity")
    _tick(engine, 1.5)
    engine.health.hit(_e(engine, "Lui"), 99, source=moi)
    engine.health.hit(_e(engine, "Tour"), 99, source=moi)
    _tick(engine, 0.1)
    assert economie.stat(1, "trained") == 1
    assert economie.stat(1, "killed") == 1 and economie.stat(1, "razed") == 1
    assert economie.stat(2, "lost") == 1 and economie.stat(2, "buildings_lost") == 1
    economie.publish_stats()
    jeu = engine.scripts.game
    assert jeu["stat_killed"] == 1 and jeu["stat_foe_lost"] == 1
    assert jeu["stat_time"].startswith("0:0")


def test_bilan_a_la_victoire(tmp_path):
    engine = _eco(tmp_path, [_camp(), _centre(), _unite("Moi", 100, 100),
                             _unite("Lui", 400, 100, 2)])
    engine.health.hit(_e(engine, "Lui"), 99, source=_e(engine, "Moi"))
    _tick(engine, 4.0)
    assert engine.scripts.game["stat_killed"] == 1                  # publié à la fin


def test_menus_de_fin_du_modele():
    for menu in (rts.victory_menu(), rts.defeat_menu()):
        textes = " ".join(e.get("text", "") for e in menu["elements"])
        assert "{stat_time}" in textes
        for _, cle in rts.STAT_LINES:
            assert cle in eco.STATS and f"{{stat_{cle}}}" in textes
            assert f"{{stat_foe_{cle}}}" in textes
