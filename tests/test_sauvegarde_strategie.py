"""Sauvegarder et reprendre une partie de stratégie : unités formées et
bâtiments posés en cours de partie, réserves, chantiers, files de formation,
gisements entamés, ordres, IA, brouillard déjà vu, vue."""

import json

import pytest
from test_degats_contact import _engine

from orvyx.core import project as core_project
from orvyx.core import rts_template as tpl
from orvyx.runtime import paths
from orvyx.runtime.managers import fog as brouillard


@pytest.fixture
def partie(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "USER_DATA_ROOT", tmp_path / "joueur")
    root, _ = core_project.create_project("Strat", tmp_path, template="Strategy", width=960,
                                          height=540, languages=["fr"], default_lang="fr")
    return _engine(root)


def _par_nom(engine, debut):
    return [e for e in engine.scene.all_entities() if e.name.startswith(debut)]


def _reprendre(engine):
    assert engine.saves.save()
    engine.saves.load()
    engine.update(1 / 60)                         # la reprise se fait au début de l'image
    engine.update(1 / 60)


def test_la_partie_de_strategie_revient_comme_elle_etait(partie):
    engine = partie
    eco, units = engine.economy, engine.units
    forum = _par_nom(engine, "Town center 1")[0]
    villageois = [e for e in units.camp_units(1) if e.has_component("Worker")]
    # Une maison finie, posée en cours de partie, et un chantier de ferme entamé.
    maison = eco.place(1, tpl.prefab_path(1, "maison"),
                       *engine.strategy.find_place(tpl.prefab_path(1, "maison"),
                                                   (forum.x, forum.y)), [])
    eco.complete(maison)
    # Un villageois formé, un autre en file à mi-chemin, un ralliement.
    eco.add(1, "food", 500)
    assert eco.train(forum, tpl.prefab_path(1, "villageois"))
    for _ in range(int(8.2 * 60)):
        engine.update(1 / 60)
    forme = [e for e in units.camp_units(1) if e.has_component("Worker")
             and e.uid not in {v.uid for v in villageois}]
    assert len(forme) == 1
    eco.train(forum, tpl.prefab_path(1, "villageois"))
    eco.productions[forum.uid].progress = 0.5
    eco.set_rally(forum, (forum.x + 100, forum.y + 40))
    ferme_prefab = tpl.prefab_path(1, "ferme")
    ferme = eco.place(1, ferme_prefab, *engine.strategy.find_place(ferme_prefab,
                                                                    (forum.x + 60, forum.y)),
                      [villageois[0]])
    eco.sites[ferme.uid].progress = 0.4
    # Un arbre entamé, un villageois qui récolte, un milicien qui va quelque part.
    arbre = eco.nearest_deposit(forum.x, forum.y, "wood", camp=1)
    arbre.get_component("Deposit").props["amount"] = 37
    eco.gather([villageois[1]], arbre)
    milicien = _par_nom(engine, "Militia 1")[0]
    units.order_move([milicien], (forum.x + 200, forum.y + 100))
    engine.camera.center_on(forum.x + 150, forum.y + 50)
    stocks = {r: eco.stock(1, r) for r in tpl.START}
    vu = bytes(engine.fog.cells)
    engine.strategy.minds[2].clock, engine.strategy.minds[2].attacks = 99.0, 2
    attendu = {"maison": (maison.uid, maison.x, maison.y), "forme": forme[0].uid}

    _reprendre(engine)

    eco, units = engine.economy, engine.units
    trouve = engine.scene.find_entity
    maison = trouve(attendu["maison"][0])
    assert maison is not None and (maison.x, maison.y) == attendu["maison"][1:]
    assert not eco.under_construction(maison) and maison.uid in eco.productions
    assert engine.physics.wall_in_box(maison.x, maison.y, 2, 2)        # elle bloque encore
    ferme = trouve(ferme.uid)
    assert ferme is not None and eco.under_construction(ferme)
    assert eco.sites[ferme.uid].progress == pytest.approx(0.4, abs=0.02)
    assert trouve(attendu["forme"]) is not None and units.unit(trouve(attendu["forme"]))
    forum = trouve(forum.uid)
    production = eco.productions[forum.uid]
    assert production.queue == [tpl.prefab_path(1, "villageois")]
    assert production.progress == pytest.approx(0.5, abs=0.02)
    assert production.rally == pytest.approx((forum.x + 100, forum.y + 40))
    assert {r: eco.stock(1, r) for r in tpl.START} == stocks
    assert eco.population_cap(1) == 10                                 # forum + maison
    assert trouve(arbre.uid).get_component("Deposit").props["amount"] == 37
    tache = units.unit(trouve(villageois[1].uid)).task
    assert tache.kind == "gather" and tache.target is trouve(arbre.uid)
    tache = units.unit(trouve(villageois[0].uid)).task
    assert tache.kind == "build" and tache.target is ferme
    ordre = units.unit(trouve(milicien.uid))
    assert ordre.order == "move" and ordre.goal == pytest.approx((forum.x + 200, forum.y + 100))
    assert bytes(engine.fog.cells) != bytes(len(vu))                    # pas tout noir
    assert all(a == brouillard.UNSEEN or b != brouillard.UNSEEN for a, b in
               zip(vu, engine.fog.cells))                                # le vu reste vu
    assert engine.strategy.minds[2].clock == pytest.approx(99.0, abs=0.1)
    assert engine.strategy.minds[2].attacks == 2
    left, top, w, h = engine.camera.view_rect()
    centre = (left + w / 2, top + h / 2)
    assert centre == pytest.approx(engine.camera._clamped(
        engine.camera.display(forum.x + 150, forum.y + 50)), abs=1)
    # La partie continue : le villageois en file sort au ralliement.
    formes = []
    engine.events.subscribe("unit.trained", lambda u, b: formes.append(u) if b is forum else None)
    for _ in range(5 * 60):
        engine.update(1 / 60)
    assert len(formes) == 1


def test_une_unite_formee_puis_tuee_ne_revient_pas(partie):
    engine = partie
    eco = engine.economy
    forum = _par_nom(engine, "Town center 1")[0]
    eco.add(1, "food", 100)
    eco.train(forum, tpl.prefab_path(1, "villageois"))
    formes = []
    engine.events.subscribe("unit.trained", lambda u, b: formes.append(u))
    for _ in range(int(8.2 * 60)):
        engine.update(1 / 60)
    engine.health.hit(formes[0], 999)
    engine.update(1 / 60)
    _reprendre(engine)
    assert engine.scene.find_entity(formes[0].uid) is None


def test_le_format_des_sauvegardes(partie):
    engine = partie
    data = engine.saves.snapshot()
    assert data["version"] == 3
    assert {"economy", "units", "strategy", "fog", "camera"} <= set(data["managers"])
    json.dumps(data)                                                     # tout est du JSON
    ancienne = dict(data, version=2)
    del ancienne["managers"]
    engine.saves.pending = ancienne                                      # la version 2 se relit
    engine.update(1 / 60)
    assert engine.economy.active
