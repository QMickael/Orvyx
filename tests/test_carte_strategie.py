"""Stratégie, lot 4 : minicarte et brouillard de guerre."""

import pytest

from test_degats_contact import _engine, _tick
from test_economie import _arbre, _batiment
from test_strategie import _e, _projet, _unite

from orvyx.core.scene import ComponentData, EntityData
from orvyx.runtime.managers import fog as brouillard


def _projet_carte(tmp_path, entites, *, minicarte=True, voile=True):
    camera = EntityData.create("Camera", 160, 120)
    camera.add_component("Camera").props.update(is_main=True, zoom=1.0, smoothing=0.0, free=True,
                                                minimap=minicarte, fog=voile)
    return _engine(_projet(tmp_path, entites, camera=camera))


def test_reglages_de_la_camera():
    cles = {f["key"] for f in ComponentData.REGISTRY["Camera"]}
    assert {"minimap", "fog"} <= cles


def test_sans_reglage_ni_minicarte_ni_brouillard(tmp_path):
    engine = _projet_carte(tmp_path, [_unite("Moi", 100, 100)], minicarte=False, voile=False)
    assert not engine.minimap.active and not engine.fog.active
    assert engine.fog.visible_at(600, 400)                              # tout se voit


def test_le_brouillard_suit_la_vue(tmp_path):
    engine = _projet_carte(tmp_path, [_unite("Moi", 100, 100, attaque=False),
                                      _unite("Lui", 500, 400, 2, attaque=False),
                                      _batiment("Fort", 560, 400, camp=2),
                                      _arbre("Arbre", 620, 100)])
    moi, lui, fort, arbre = _e(engine, "Moi", "Lui", "Fort", "Arbre")
    assert engine.fog.active
    assert engine.fog.visible_at(100, 100)
    assert engine.fog.state_at(500, 400) == brouillard.UNSEEN
    assert not engine.fog.shown(lui) and not engine.fog.shown(fort) and not engine.fog.shown(arbre)
    assert engine.fog.shown(moi)
    engine.units.order_move([moi], (470, 380))
    _tick(engine, 12.0)
    assert engine.fog.shown(lui) and engine.fog.shown(fort)
    engine.units.order_move([moi], (100, 100))
    _tick(engine, 12.0)
    assert engine.fog.state_at(100, 100) == brouillard.VISIBLE
    assert engine.fog.state_at(500, 400) == brouillard.EXPLORED          # déjà vu
    assert not engine.fog.shown(lui)                                     # l'unité, plus
    assert engine.fog.shown(fort)                                        # le bâtiment, si


def test_tout_reveler(tmp_path):
    engine = _projet_carte(tmp_path, [_unite("Moi", 100, 100), _unite("Lui", 500, 400, 2)])
    engine.fog.reveal_all()
    assert engine.fog.shown(_e(engine, "Lui"))


def test_minicarte(tmp_path):
    engine = _projet_carte(tmp_path, [_unite("Moi", 100, 100)])
    mini = engine.minimap
    zone = mini.area
    largeur_vue = engine.view_size[0]
    assert mini.active and zone.x1 <= largeur_vue and zone.y0 >= 0
    assert mini.contains((zone.x0 + 1, zone.y0 + 1)) and not mini.contains((5, 5))
    x, y = mini.to_world(*mini.to_map(320, 200))
    assert abs(x - 320) < 1e-6 and abs(y - 200) < 1e-6


def test_la_minicarte_se_cache_sous_le_menu_titre(tmp_path):
    engine = _projet_carte(tmp_path, [_unite("Moi", 100, 100)])
    mini = engine.minimap
    _tick(engine, 0.1)
    assert not mini._covered
    engine.screens.open_menu("title")                    # opaque : il cache le jeu
    _tick(engine, 0.1)                                   # (le jeu est en pause)
    assert mini._covered and not mini._view
    engine.screens.pop()
    _tick(engine, 0.1)
    assert not mini._covered and mini.active


def _clic_mini(engine, x, y, bouton=1):
    sx, sy = engine.minimap.to_map(x, y)
    hauteur = engine.view_size[1]
    engine.input.on_mouse_motion(sx, hauteur - sy, 0, 0)
    engine.input.on_mouse_press(sx, hauteur - sy, bouton, 0)
    engine.update(1 / 60)
    engine.input.on_mouse_release(sx, hauteur - sy, bouton, 0)
    engine.update(1 / 60)


def test_clic_sur_la_minicarte(tmp_path):
    engine = _projet_carte(tmp_path, [_unite("Moi", 100, 100)])
    moi = _e(engine, "Moi")
    engine.units.select([moi])
    _clic_mini(engine, 400, 300)
    left, top, w, h = engine.camera.view_rect()
    assert abs(left + w / 2 - 400) < 4 and abs(top + h / 2 - 300) < 4   # la vue y va
    assert engine.units.selection == [moi]                              # rien n'est désélectionné
    _clic_mini(engine, 300, 200, bouton=4)
    _tick(engine, 8.0)
    assert abs(moi.x - 300) < 8 and abs(moi.y - 200) < 8                # l'unité y va


# ── Modèle de projet ────────────────────────────────────────────────────────

def test_modele_strategie(tmp_path):
    from orvyx.core import project as core_project
    from orvyx.core import rts_template as tpl

    assert "Strategy" in core_project.TEMPLATES
    root, data = core_project.create_project("Strat", tmp_path, template="Strategy",
                                             width=960, height=540, languages=["fr"],
                                             default_lang="fr")
    assert data["engine"]["gravity"] is False
    for camp in (1, 2):
        for nom in (*tpl.UNITS, *tpl.BUILDINGS):
            assert (root / tpl.prefab_path(camp, nom)).is_file()
            assert (root / tpl.image_path(camp, nom)).is_file()
    assert (root / "menus" / "victory.json").is_file()
    engine = _engine(root)
    assert engine.economy.active and list(engine.strategy.minds) == [2]
    assert engine.fog.active and engine.minimap.active and engine.camera.free
    assert engine.economy.population(1) == 4 and engine.economy.population_cap(1) == 5
    villageois = next(e for e in engine.units.camp_units(1) if e.has_component("Worker"))
    assert len(engine.economy.buildable(villageois)) == len(tpl.VILLAGER_BUILDS)
    forum = next(e for e in engine.scene.all_entities() if e.name == "Town center 1")
    assert engine.economy.offers(forum) == [tpl.prefab_path(1, "villageois"),
                                            tpl.prefab_path(1, "brouette")]


def test_une_ferme_se_cultive_finie_et_par_son_camp(tmp_path):
    from orvyx.core import project as core_project
    from orvyx.core import rts_template as tpl

    root, _ = core_project.create_project("Strat", tmp_path, template="Strategy", width=960,
                                          height=540, languages=["fr"], default_lang="fr")
    engine = _engine(root)
    eco = engine.economy
    villageois = next(e for e in engine.units.camp_units(1) if e.has_component("Worker"))
    forum = next(e for e in engine.scene.all_entities() if e.name == "Town center 1")
    ferme_prefab = tpl.prefab_path(1, "ferme")
    x, y = engine.strategy.find_place(ferme_prefab, (forum.x, forum.y))
    ferme = eco.place(1, ferme_prefab, x, y, [villageois])
    assert ferme is not None and not eco.usable(ferme, 1)               # en chantier
    eco.complete(ferme)
    assert eco.usable(ferme, 1) and not eco.usable(ferme, 2)
    assert eco.nearest_deposit(x, y, "food", camp=2) is not ferme
    assert eco.gather([villageois], ferme) == [villageois]


def test_la_minicarte_reste_petite_dans_une_petite_vue(tmp_path):
    from orvyx.runtime.managers import minimap
    engine = _projet_carte(tmp_path, [_unite("Moi", 100, 100)])
    zone = engine.minimap.area
    largeur, hauteur = engine.view_size
    cote = max(zone.x1 - zone.x0, zone.y1 - zone.y0)
    assert cote == pytest.approx(min(minimap.SIZE, largeur * minimap.MAX_SHARE[0],
                                     hauteur * minimap.MAX_SHARE[1]))
    assert cote <= largeur / 4
