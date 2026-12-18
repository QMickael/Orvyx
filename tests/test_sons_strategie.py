"""Stratégie : bruitages synthétisés, sons joués là où le joueur regarde,
alerte « vous êtes attaqué »."""

import wave

from test_degats_contact import _ecoute, _tick
from test_economie import _camp, _centre, _eco
from test_strategie import _e, _unite

from orvyx.core import rts_template as rts
from orvyx.core import sfx


def test_les_bruitages_s_ecrivent(tmp_path):
    chemins = sfx.write_all(tmp_path)
    assert set(chemins) == set(sfx.RECIPES)
    for chemin in chemins.values():
        with wave.open(str(chemin)) as w:
            assert w.getframerate() == sfx.RATE and 0.1 < w.getnframes() / sfx.RATE < 1.5
    assert max(abs(v) for v in sfx.horn()) <= 1.0


def test_le_modele_a_ses_sons(tmp_path):
    rts.write_sounds(tmp_path)
    assert (tmp_path / rts.sound_path("hache")).exists()
    villageois = rts.make_unit(1, "villageois")
    assert villageois.get_component("Worker").props["build_sound"] == rts.sound_path("marteau")
    assert rts.make_camp(1).get_component("Camp").props["alert"] == rts.sound_path("cor")
    assert "alert" not in rts.make_camp(2).get_component("Camp").props or \
        not rts.make_camp(2).get_component("Camp").props["alert"]


def test_son_seulement_a_l_ecran(tmp_path):
    engine = _eco(tmp_path, [_camp(), _centre()])
    son = engine.sound
    x, y = engine.camera.view_rect()[:2]
    assert son.play_at("a.wav", x + 10, y + 10)
    assert not son.play_at("a.wav", x + 10, y + 10)              # trop tôt pour le même
    assert not son.play_at("b.wav", x - 5000, y)                  # hors de la vue
    _tick(engine, 0.2)
    assert son.play_at("a.wav", x + 10, y + 10)


def test_alerte_quand_le_joueur_est_attaque(tmp_path):
    engine = _eco(tmp_path, [_camp(), _centre(), _unite("Moi", 100, 100),
                             _unite("Lui", 130, 100, 2)])
    alertes = _ecoute(engine, "camp.attacked")
    moi, lui = _e(engine, "Moi", "Lui")
    engine.health.hit(moi, 1, source=lui)
    engine.health.hit(moi, 1, source=lui)                         # pas deux fois de suite
    engine.health.hit(lui, 1, source=moi)                         # pas pour l'adversaire
    assert len(alertes) == 1
    assert any("attaqu" in n[0] or "attack" in n[0] for n in engine.ui.notes)


def test_batiment_qui_brule_puis_ruine_qui_fume(tmp_path):
    engine = _eco(tmp_path, [_camp(), _centre()])
    centre = next(e for e in engine.scene.all_entities() if e.has_component("Building"))
    centre.get_component("Building").props["burns"] = True
    vie = engine.health.health(centre)
    engine.health.wound(centre, vie[1] * 3 // 4)
    _tick(engine, 1.0)
    assert centre.uid in engine.economy._fires
    engine.health.wound(centre, vie[1])
    _tick(engine, 0.5)
    assert centre.uid not in engine.economy._fires and engine.economy._smokes


def test_le_brouillard_se_fond_aux_bords():
    from orvyx.runtime.managers.fog import ALPHA, UNSEEN, VISIBLE, FogManager

    fog = FogManager.__new__(FogManager)
    fog.cols, fog.rows = 3, 1
    fog.cells = bytearray([VISIBLE, VISIBLE, UNSEEN])
    coins = fog._corners()
    assert coins[:4] == [0, 0, ALPHA[UNSEEN] // 2, ALPHA[UNSEEN]]   # le fondu
