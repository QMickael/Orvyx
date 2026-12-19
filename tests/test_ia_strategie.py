"""Stratégie, lot 3 : l'IA qui mène un camp adverse."""

from test_degats_contact import _ecoute, _engine, _tick
from test_economie import _arbre, _batiment, _ouvrier
from test_strategie import _e, _projet, _unite

from orvyx.core import prefab
from orvyx.core.scene import ComponentData, EntityData
from orvyx.runtime.managers import strategy as ia


def _camp_ia(camp=2, niveau="normal", *, bois=500, nourriture=500, ouvriers=4, armee=2,
             attaque=0.0):
    entite = EntityData.create(f"Camp {camp}")
    entite.add_component("Camp").props.update(
        camp=camp, ai=niveau, wood=bois, food=nourriture, gold=0, stone=0, max_population=50,
        workers=ouvriers, army=armee, first_attack=attaque)
    return entite


def _joueur():
    entite = EntityData.create("Camp 1")
    entite.add_component("Camp").props.update(camp=1, wood=0, food=0, gold=0, stone=0)
    return entite


def _soldat():
    soldat = _unite("Soldat", 0, 0, 2)
    soldat.get_component("Unit").props.update(cost_food=20, time=1.0, population=1)
    return soldat


def _ia(tmp_path, entites):
    root = _projet(tmp_path, entites)
    (root / "prefabs").mkdir(exist_ok=True)
    ouvrier = _ouvrier(camp=2)
    ouvrier.get_component("Worker").props.update(build_1="prefabs/maison.entity",
                                                 build_2="prefabs/caserne.entity",
                                                 build_3="prefabs/depot.entity")
    prefab.save(ouvrier, root / "prefabs" / "ouvrier.entity")
    prefab.save(_soldat(), root / "prefabs" / "soldat.entity")
    prefab.save(_batiment("Maison", camp=2, cost_wood=30, time=1.0, population=5),
                root / "prefabs" / "maison.entity")
    prefab.save(_batiment("Caserne", camp=2, cost_wood=60, time=1.0,
                          unit_1="prefabs/soldat.entity"),
                root / "prefabs" / "caserne.entity")
    prefab.save(_batiment("Depot", camp=2, cost_wood=40, time=1.0, drop_wood=True),
                root / "prefabs" / "depot.entity")
    return _engine(root)


def _centre_ia(x=400, y=240, population=5):
    return _batiment("Centre IA", x, y, camp=2, drop_wood=True, drop_food=True,
                     population=population, unit_1="prefabs/ouvrier.entity")


def test_reglages_du_camp():
    cles = {f["key"] for f in ComponentData.REGISTRY["Camp"]}
    assert {"ai", "workers", "army", "first_attack"} <= cles
    niveau = next(f for f in ComponentData.REGISTRY["Camp"] if f["key"] == "ai")
    assert [c for c, _ in niveau["choices"]] == list(ia.LEVELS)


def test_seuls_les_camps_reglés_sont_menes(tmp_path):
    engine = _ia(tmp_path, [_joueur(), _camp_ia(3, "none"), _camp_ia(2, "hard"),
                            _centre_ia(), _unite("Moi", 100, 100)])
    assert list(engine.strategy.minds) == [2]
    assert engine.strategy.gather_factor(2) > 1.0 and engine.strategy.gather_factor(1) == 1.0


def test_recolte_et_forme_des_ouvriers(tmp_path):
    engine = _ia(tmp_path, [_joueur(), _camp_ia(ouvriers=3), _centre_ia(),
                            _ouvrier("Ouv IA", 440, 240, camp=2), _arbre("Arbre", 480, 260, 500),
                            _unite("Moi", 100, 100)])
    _tick(engine, 1.0)
    assert engine.units.unit(_e(engine, "Ouv IA")).task is not None      # au travail
    _tick(engine, 6.0)
    ouvriers = [e for e in engine.units.camp_units(2) if e.has_component("Worker")]
    assert len(ouvriers) == 3                                             # formés, pas plus


def test_construit_une_maison_puis_une_caserne(tmp_path):
    engine = _ia(tmp_path, [_joueur(), _camp_ia(ouvriers=1), _centre_ia(population=1),
                            _ouvrier("Ouv IA", 440, 240, camp=2), _unite("Moi", 60, 60)])
    poses = _ecoute(engine, "building.placed")
    _tick(engine, 12.0)
    noms = [b.name for b, *_ in poses]
    assert noms and noms[0].startswith("Maison")                         # population pleine
    assert any(n.startswith("Caserne") for n in noms)
    assert not engine.economy.can_place("prefabs/maison.entity", 400, 240)


def test_attaque_quand_l_armee_est_prete(tmp_path):
    soldats = [_unite(f"S{i}", 420 + i * 14, 300, 2) for i in range(3)]
    engine = _ia(tmp_path, [_joueur(), _camp_ia(armee=3, bois=0, nourriture=0),
                            _centre_ia(), *soldats,
                            _batiment("Base", 80, 80, camp=1), _unite("Moi", 60, 200)])
    attaques = _ecoute(engine, "strategy.attack")
    _tick(engine, 1.5)
    assert len(attaques) == 1
    camp, armee, cible = attaques[0]
    assert camp == 2 and len(armee) == 3 and cible is _e(engine, "Base")  # bâtiment d'abord
    assert all(engine.units.unit(s).order == "attack_move" for s in armee)


def test_pas_d_attaque_avant_l_heure(tmp_path):
    soldats = [_unite(f"S{i}", 420 + i * 14, 300, 2) for i in range(3)]
    engine = _ia(tmp_path, [_joueur(), _camp_ia(armee=1, attaque=60.0), _centre_ia(), *soldats,
                            _unite("Moi", 60, 200)])
    attaques = _ecoute(engine, "strategy.attack")
    _tick(engine, 3.0)
    assert not attaques


def test_defend_son_camp(tmp_path):
    engine = _ia(tmp_path, [_joueur(), _camp_ia(armee=10, attaque=999.0, bois=0, nourriture=0),
                            _centre_ia(), _unite("Garde", 420, 320, 2),
                            _unite("Moi", 200, 240)])
    garde, moi = _e(engine, "Garde", "Moi")
    engine.health.hit(_e(engine, "Centre IA"), 1, source=moi)
    _tick(engine, 1.5)
    assert engine.units.unit(garde).order == "attack_move"


def test_trouve_une_place_libre(tmp_path):
    engine = _ia(tmp_path, [_joueur(), _camp_ia(), _centre_ia(), _unite("Moi", 60, 60)])
    x, y = engine.strategy.find_place("prefabs/maison.entity", (400, 240))
    assert engine.economy.can_place("prefabs/maison.entity", x, y, margin=ia.PLACE_MARGIN)
    assert abs(x - 400) + abs(y - 240) > 32


def test_les_distances_suivent_la_taille_des_cases(tmp_path, monkeypatch):
    from orvyx.runtime.managers.world import WorldManager
    engine = _ia(tmp_path, [_joueur(), _camp_ia(), _centre_ia(), _unite("Moi", 60, 60)])
    assert engine.world.distance_scale == 1.0                       # cases de 16 px : inchangé
    marges = []
    monkeypatch.setattr(engine.economy, "_snap", lambda prefab, x, y: (x, y))
    monkeypatch.setattr(engine.economy, "can_place",
                        lambda prefab, x, y, margin=0.0: marges.append(margin) or True)
    x1, _ = engine.strategy.find_place("prefabs/maison.entity", (400, 240))
    monkeypatch.setattr(WorldManager, "distance_scale", property(lambda self: 2.0))
    x2, _ = engine.strategy.find_place("prefabs/maison.entity", (400, 240))
    assert (x2 - 400) - (x1 - 400) == ia.PLACE_STEP                # premier anneau : pas doublé
    assert marges == [ia.PLACE_MARGIN, ia.PLACE_MARGIN * 2]


def test_une_vague_part_avec_une_armee_partielle(tmp_path, monkeypatch):
    monkeypatch.setitem(ia.DIFFICULTIES["normal"], "wave", 2.0)
    soldats = [_unite(f"S{i}", 420 + i * 14, 300, 2) for i in range(2)]
    engine = _ia(tmp_path, [_joueur(), _camp_ia(armee=4, bois=0, nourriture=0), _centre_ia(),
                            *soldats, _batiment("Base", 80, 80, camp=1), _unite("Moi", 60, 200)])
    attaques = _ecoute(engine, "strategy.attack")
    _tick(engine, 1.2)
    assert not attaques                                         # pas encore l'heure de la vague
    _tick(engine, 2.0)
    assert len(attaques) == 1 and len(attaques[0][1]) == 2


def test_un_raid_vise_les_ouvriers(tmp_path):
    soldats = [_unite(f"S{i}", 400 + i * 14, 300, 2) for i in range(2 + ia.ARMY_GROWTH)]
    engine = _ia(tmp_path, [_joueur(), _camp_ia(armee=2, bois=0, nourriture=0), _centre_ia(),
                            *soldats, _batiment("Base", 80, 80, camp=1),
                            _ouvrier("Paysan", 200, 300, camp=1)])
    engine.strategy.minds[2].attacks = 1                        # la deuxième attaque : un raid
    attaques = _ecoute(engine, "strategy.attack")
    _tick(engine, 1.5)
    assert attaques and attaques[0][2] is _e(engine, "Paysan")


def test_surveille_sa_base(tmp_path):
    engine = _ia(tmp_path, [_joueur(), _camp_ia(armee=10, attaque=999.0, bois=0, nourriture=0),
                            _centre_ia(), _unite("Garde", 420, 320, 2),
                            _unite("Éclaireur", 470, 240)])
    defenses = _ecoute(engine, "strategy.defend")
    assert engine.strategy.intruders(2) == [_e(engine, "Éclaireur")]
    _tick(engine, 1.5)                                          # sans coup reçu
    assert defenses and engine.units.unit(_e(engine, "Garde")).order == "attack_move"


def test_rappelle_son_armee_quand_la_base_est_menacee(tmp_path):
    loin = _unite("Parti", 60, 60, 2)
    envahisseurs = [_unite(f"E{i}", 460 + i * 12, 200) for i in range(ia.THREAT)]
    engine = _ia(tmp_path, [_joueur(), _camp_ia(armee=10, attaque=999.0, bois=0, nourriture=0),
                            _centre_ia(), loin, *envahisseurs])
    parti = _e(engine, "Parti")
    engine.units.order_move([parti], (20, 20), attack=True)
    _tick(engine, 1.2)
    cible = engine.units.unit(parti).goal
    assert cible is not None and cible[0] > 300                  # il revient vers la base


def test_recherche_une_technologie(tmp_path):
    techno = EntityData.create("Forgeage")
    techno.add_component("Technology").props.update(time=1.0, cost_wood=10,
                                                    effect_1="Attack.amount+1")
    engine = _ia(tmp_path, [_joueur(), _camp_ia(ouvriers=0, bois=500), _centre_ia(),
                            _batiment("Forge IA", 460, 320, camp=2,
                                      unit_1="prefabs/forgeage.entity"),
                            _unite("Moi", 60, 60)])
    root = next(tmp_path.glob("*/prefabs")).parent
    prefab.save(techno, root / "prefabs" / "forgeage.entity")
    _tick(engine, 3.0)
    assert engine.economy.has_researched(2, "prefabs/forgeage.entity")


def test_l_armee_s_arrete_a_la_taille_de_la_vague(tmp_path):
    engine = _ia(tmp_path, [_joueur(), _camp_ia(ouvriers=0, armee=2, attaque=9999.0,
                                                nourriture=2000),
                            _centre_ia(population=50),
                            _batiment("Caserne IA", 460, 320, camp=2,
                                      unit_1="prefabs/soldat.entity"),
                            _unite("Moi", 60, 60)])
    _tick(engine, 25.0)
    soldats = [e for e in engine.units.camp_units(2) if e.name == "Soldat"]
    assert len(soldats) <= 2 + ia.ARMY_SPARE                     # puis elle épargne


def test_ses_recolteurs_suivent_ce_qu_elle_veut_acheter(tmp_path):
    techno = EntityData.create("Orfèvrerie")
    techno.add_component("Technology").props.update(time=1.0, cost_gold=100,
                                                    effect_1="Attack.amount+1")
    or_ = EntityData.create("Or", 470, 200)
    or_.add_component("Deposit").props.update(resource="gold", amount=500, size=12.0)
    centre = _centre_ia()
    centre.get_component("Building").props["drop_gold"] = True
    engine = _ia(tmp_path, [_joueur(), _camp_ia(ouvriers=0), centre, or_,
                            _batiment("Forge IA", 340, 320, camp=2,
                                      unit_1="prefabs/orfevrerie.entity"),
                            *(_arbre(f"Arbre {i}", 330 + 12 * i, 160, 500) for i in range(4)),
                            *(_ouvrier(f"Ouvrier {i}", 380 + 10 * i, 200, camp=2)
                              for i in range(5)),
                            _unite("Moi", 60, 60)])
    root = next(tmp_path.glob("*/prefabs")).parent
    prefab.save(techno, root / "prefabs" / "orfevrerie.entity")
    mind = engine.strategy.minds[2]
    assert engine.strategy.shares(mind)["gold"] > ia.WANTED["gold"]   # il lui faut de l'or
    for e in engine.units.camp_units(2):                          # tous au bois
        engine.economy.gather([e], _e(engine, "Arbre 0"))
    _tick(engine, ia.REBALANCE_TIME + 3.0)
    assert any(getattr(engine.units.unit(e).task, "resource", "") == "gold"
               for e in engine.units.camp_units(2))


def test_le_menu_choisit_la_difficulte(tmp_path):
    engine = _ia(tmp_path, [_joueur(), _camp_ia(niveau="normal"), _centre_ia(),
                            _unite("Moi", 60, 60)])
    assert engine.actions.run({"action": "difficulty", "level": "hard"})
    assert engine.strategy.minds[2].level == "hard"
    assert not engine.actions.run({"action": "difficulty", "level": "impossible"})
    engine.screens.new_game()                                 # la partie suivante aussi
    _tick(engine, 0.2)
    assert engine.strategy.minds[2].level == "hard"
