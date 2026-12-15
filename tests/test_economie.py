"""Stratégie, lot 2 : ressources, gisements, ouvriers, chantiers, formation,
panneau de commandes, bâtiments qui bloquent le passage."""

from test_degats_contact import _ecoute, _engine, _tick
from test_strategie import _clic, _e, _projet, _unite

from orvyx.core import prefab
from orvyx.core.scene import ADDABLE_COMPONENTS, COMPONENT_DISPLAY_NAMES, ComponentData, EntityData
from orvyx.runtime.managers import economy as eco


def _ouvrier(nom="Ouvrier", x=0, y=0, camp=1):
    ouvrier = _unite(nom, x, y, camp, attaque=False, vitesse=80.0)
    ouvrier.get_component("Unit").props.update(cost_food=50, time=1.0, population=1)
    ouvrier.add_component("Worker").props.update(
        capacity=10, gather_rate=10.0, build_rate=1.0, build_1="prefabs/maison.entity",
        build_2="prefabs/caserne.entity")
    return ouvrier


def _batiment(nom, x=0, y=0, camp=1, *, taille=32, **reglages):
    batiment = EntityData.create(nom, x, y)
    batiment.add_component("Building").props.update(camp=camp, **reglages)
    batiment.add_component("BoxCollider").props.update(width=taille, height=taille,
                                                       is_sensor=True)
    batiment.add_component("Health").props.update(maximum=20, current=20, invulnerable=0.0,
                                                  blink=False)
    return batiment


def _arbre(nom, x, y, quantite=20):
    arbre = EntityData.create(nom, x, y)
    arbre.add_component("Deposit").props.update(resource="wood", amount=quantite, size=12.0)
    return arbre


def _camp(bois=0, nourriture=0, maximum=200, camp=1):
    entite = EntityData.create(f"Camp {camp}")
    entite.add_component("Camp").props.update(camp=camp, wood=bois, food=nourriture, gold=0,
                                              stone=0, max_population=maximum)
    return entite


def _eco(tmp_path, entites, **options):
    root = _projet(tmp_path, entites, **options)
    (root / "prefabs").mkdir(exist_ok=True)
    prefab.save(_ouvrier(), root / "prefabs" / "ouvrier.entity")
    prefab.save(_batiment("Maison", cost_wood=30, time=2.0, population=5),
                root / "prefabs" / "maison.entity")
    prefab.save(_batiment("Caserne", taille=48, cost_wood=500, time=5.0),
                root / "prefabs" / "caserne.entity")
    return _engine(root)


def _centre(x=200, y=240, population=5, **reglages):
    return _batiment("Centre", x, y, drop_wood=True, drop_food=True, population=population,
                     unit_1="prefabs/ouvrier.entity", **reglages)


# ── Format ──────────────────────────────────────────────────────────────────

def test_composants():
    for nom in ("Building", "Worker", "Deposit", "Camp"):
        assert nom in ADDABLE_COMPONENTS and nom in COMPONENT_DISPLAY_NAMES
    unite = {f["key"] for f in ComponentData.REGISTRY["Unit"]}
    assert {"cost_food", "cost_wood", "cost_gold", "cost_stone", "time", "population"} <= unite
    batiment = {f["key"] for f in ComponentData.REGISTRY["Building"]}
    assert {"camp", "cost_wood", "time", "population", "drop_wood", "unit_1", "unit_4"} <= batiment
    gisement = next(f for f in ComponentData.REGISTRY["Deposit"] if f["key"] == "resource")
    assert [c for c, _ in gisement["choices"]] == list(eco.RESOURCES)
    assert eco.costs_of(_ouvrier()) == {"food": 50, "wood": 0, "gold": 0, "stone": 0}


# ── Réserves ────────────────────────────────────────────────────────────────

def test_reserves_et_variables(tmp_path):
    engine = _eco(tmp_path, [_camp(bois=100, nourriture=60), _centre(), _ouvrier("O", 240, 240)])
    game = engine.scripts.game
    assert (game["bois"], game["nourriture"], game["or"], game["pierre"]) == (100, 60, 0, 0)
    assert (game["population"], game["population_max"]) == (1, 5)
    assert engine.economy.pay(1, {"wood": 40})
    assert game["bois"] == 60
    assert not engine.economy.pay(1, {"wood": 100})                 # rien n'est payé
    assert game["bois"] == 60
    engine.economy.add(1, "gold", -5)
    assert game["or"] == 0


def test_sans_economie_pas_de_variables(tmp_path):
    engine = _eco(tmp_path, [_unite("A", 200, 240)])
    assert not engine.economy.active and "bois" not in engine.scripts.game


# ── Récolte ─────────────────────────────────────────────────────────────────

def test_recolte_et_depot(tmp_path):
    engine = _eco(tmp_path, [_camp(), _centre(200, 240), _ouvrier("O", 240, 240),
                             _arbre("Arbre", 300, 240, 15), _arbre("Arbre 2", 320, 270, 50)])
    ouvrier, arbre = _e(engine, "O", "Arbre")
    livre = _ecoute(engine, "economy.delivered")
    assert engine.economy.gather([ouvrier], arbre) == [ouvrier]
    _tick(engine, 4.0)
    assert livre and livre[0] == (1, "wood", 10)
    assert engine.scripts.game["bois"] >= 10
    _tick(engine, 6.0)
    assert arbre not in engine.scene.all_entities()                 # vidé, il disparaît
    assert engine.units.unit(ouvrier).task.target is _e(engine, "Arbre 2")   # au suivant
    assert engine.scripts.game["bois"] >= 15


def test_clic_droit_sur_un_gisement(tmp_path):
    engine = _eco(tmp_path, [_camp(), _centre(), _ouvrier("O", 240, 240),
                             _arbre("Arbre", 300, 240)])
    ouvrier = _e(engine, "O")
    engine.units.select([ouvrier])
    _clic(engine, 300, 240, bouton=4)
    tache = engine.units.unit(ouvrier).task
    assert tache is not None and tache.kind == "gather" and tache.resource == "wood"


# ── Construction ────────────────────────────────────────────────────────────

def test_chantier_puis_batiment(tmp_path):
    engine = _eco(tmp_path, [_camp(bois=100), _centre(), _ouvrier("O", 240, 240)])
    ouvrier = _e(engine, "O")
    finis = _ecoute(engine, "building.completed")
    maison = engine.economy.place(1, "prefabs/maison.entity", 304, 240, [ouvrier])
    assert maison is not None and engine.economy.under_construction(maison)
    assert engine.scripts.game["bois"] == 70
    assert maison.get_component("Health").props["current"] == 2     # 10 % de sa vie
    assert engine.scripts.game["population_max"] == 5                # pas encore logé
    _tick(engine, 4.0)
    assert finis == [(maison,)] and not engine.economy.under_construction(maison)
    assert maison.get_component("Health").props["current"] == 20
    assert engine.scripts.game["population_max"] == 10


def test_pas_de_place_ou_pas_de_quoi_payer(tmp_path):
    engine = _eco(tmp_path, [_camp(bois=40), _centre(200, 240), _arbre("Arbre", 300, 240)])
    refus = _ecoute(engine, "economy.refused")
    assert not engine.economy.can_place("prefabs/maison.entity", 200, 240)   # sur le centre
    assert not engine.economy.can_place("prefabs/maison.entity", 300, 240)   # sur l'arbre
    assert not engine.economy.can_place("prefabs/maison.entity", 5, 5)       # hors de la carte
    assert engine.economy.place(1, "prefabs/maison.entity", 200, 240) is None
    assert engine.economy.place(1, "prefabs/caserne.entity", 400, 300) is None
    assert [r for _, r in refus] == ["place", "resources"]
    assert engine.scripts.game["bois"] == 40


def test_poser_a_la_souris(tmp_path):
    engine = _eco(tmp_path, [_camp(bois=100), _centre(), _ouvrier("O", 240, 240)])
    ouvrier = _e(engine, "O")
    engine.units.select([ouvrier])
    titre, boutons = engine.economy.layout()
    assert titre == "O" and [b["prefab"] for _, b in boutons] == [
        "prefabs/maison.entity", "prefabs/caserne.entity"]
    boite = boutons[0][0]
    engine.input.on_mouse_press(boite.x0 + 2, engine.view_size[1] - boite.y0 - 2, 1, 0)
    engine.update(1 / 60)
    engine.input.on_mouse_release(boite.x0 + 2, engine.view_size[1] - boite.y0 - 2, 1, 0)
    engine.update(1 / 60)
    assert engine.economy.placing == "prefabs/maison.entity"
    assert engine.units.selection == [ouvrier]                       # le clic n'a pas désélectionné
    _clic(engine, 320, 300)
    assert engine.economy.placing is None
    assert len(engine.economy.sites) == 1
    assert engine.units.unit(ouvrier).task.kind == "build"


def test_clic_droit_annule_la_pose(tmp_path):
    engine = _eco(tmp_path, [_camp(bois=100), _centre(), _ouvrier("O", 240, 240)])
    engine.units.select([_e(engine, "O")])
    engine.economy.start_placing("prefabs/maison.entity")
    _clic(engine, 320, 300, bouton=4)
    assert engine.economy.placing is None and not engine.economy.sites


# ── Formation ───────────────────────────────────────────────────────────────

def test_former_une_unite(tmp_path):
    engine = _eco(tmp_path, [_camp(nourriture=120), _centre()])
    centre = _e(engine, "Centre")
    formes = _ecoute(engine, "unit.trained")
    assert engine.economy.train(centre, "prefabs/ouvrier.entity")
    assert engine.economy.train(centre, "prefabs/ouvrier.entity")
    assert not engine.economy.train(centre, "prefabs/ouvrier.entity")  # plus de nourriture
    assert engine.scripts.game["nourriture"] == 20
    assert engine.economy.cancel(centre)                             # remboursé
    assert engine.scripts.game["nourriture"] == 70
    engine.economy.set_rally(centre, (300, 300))
    _tick(engine, 2.5)
    assert len(formes) == 1
    ouvrier = formes[0][0]
    assert engine.units.unit(ouvrier) is not None
    assert abs(ouvrier.x - 300) < 10 and abs(ouvrier.y - 300) < 10    # au ralliement
    assert engine.scripts.game["population"] == 1


def test_la_population_bloque_la_formation(tmp_path):
    engine = _eco(tmp_path, [_camp(nourriture=500), _centre(population=1),
                             _ouvrier("O", 300, 300)])
    centre = _e(engine, "Centre")
    refus = _ecoute(engine, "economy.refused")
    assert engine.economy.train(centre, "prefabs/ouvrier.entity")
    _tick(engine, 2.0)
    assert engine.economy.queue(centre) == ["prefabs/ouvrier.entity"]  # il attend une maison
    assert (1, "population") in refus


def test_former_au_panneau(tmp_path):
    engine = _eco(tmp_path, [_camp(nourriture=100), _centre()])
    centre = _e(engine, "Centre")
    _clic(engine, 200, 240)
    assert engine.units.selection == [centre]
    _, boutons = engine.economy.layout()
    boite = boutons[0][0]
    px, py = boite.x0 + 2, engine.view_size[1] - boite.y0 - 2
    engine.input.on_mouse_press(px, py, 1, 0)
    engine.update(1 / 60)
    engine.input.on_mouse_release(px, py, 1, 0)
    engine.update(1 / 60)
    assert engine.economy.queue(centre) == ["prefabs/ouvrier.entity"]
    assert engine.units.selection == [centre]
    assert [b["kind"] for _, b in engine.economy.layout()[1]] == ["train", "queue"]


def test_ralliement_au_clic_droit(tmp_path):
    engine = _eco(tmp_path, [_camp(), _centre()])
    centre = _e(engine, "Centre")
    engine.units.select([centre])
    _clic(engine, 300, 200, bouton=4)                                 # (au-dessus du panneau)
    rally = engine.economy.productions[centre.uid].rally
    assert rally is not None and abs(rally[0] - 300) < 2


# ── Passage ─────────────────────────────────────────────────────────────────

def test_les_batiments_bloquent_le_passage(tmp_path):
    engine = _eco(tmp_path, [_camp(), _batiment("Mur", 240, 240, taille=64),
                             _unite("U", 160, 240, attaque=False)])
    unite = _e(engine, "U")
    engine.units.order_move([unite], (320, 240))
    traverse = False
    for _ in range(360):
        engine.update(1 / 60)
        if 210 < unite.x < 270 and 210 < unite.y < 270:
            traverse = True
    assert not traverse
    assert abs(unite.x - 320) < 6 and abs(unite.y - 240) < 6
    engine.remove_entity(_e(engine, "Mur"))
    assert not engine.physics.wall_in_box(240, 240, 2, 2)              # le passage s'ouvre


def test_le_panneau_prend_la_souris(tmp_path):
    engine = _eco(tmp_path, [_camp(), _centre()])
    assert not engine.economy.wants_mouse((100, engine.view_size[1] - 10))
    engine.units.select([_e(engine, "Centre")])
    assert engine.economy.wants_mouse((100, engine.view_size[1] - 10))
    assert not engine.economy.wants_mouse((100, 10))
