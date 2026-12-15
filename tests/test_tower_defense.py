"""Tower defense : fin de chemin, portée et cible du Tir, clics, tours, vagues."""

from test_degats_contact import _ecoute, _engine, _tick
from test_generateurs import _gobelin, _projet

from orvyx.core import prefab
from orvyx.core.checks import ERROR, check_project
from orvyx.core.scene import ADDABLE_COMPONENTS, EntityData
from orvyx.runtime import actions as fmt
from orvyx.runtime.managers.towers import BuildScreen


def _ennemi(**mover):
    """Modèle d'ennemi qui suit la route et fait perdre une vie au bout."""
    return _gobelin(Mover={"path": "Route", "speed": 100.0, "loop": "remove", "pause": 0.0,
                           "on_end": [{"action": "add", "var": "vies", "value": -1}], **mover})


def _tour(nom, prix, *, amelioration="", degats=1, portee=60.0, cible="first"):
    tour = EntityData.create(nom, 0, 0)
    tour.add_component("Tower").props.update(cost=prix, upgrade=amelioration)
    tour.add_component("Shooter").props.update(
        fire="auto", target="enemies", aim=True, range=portee, priority=cible, amount=degats,
        speed=400.0, cooldown=0.25, delay=0.0, walls=False)
    return tour


def _td(tmp_path, entites, *, ennemi=None):
    root = _projet(tmp_path, entites, modele=ennemi if ennemi is not None else _ennemi())
    prefab.save(_tour("Archer", 10, amelioration="prefabs/archer2.entity"),
                root / "prefabs" / "archer.entity")
    prefab.save(_tour("Archer II", 15, degats=2), root / "prefabs" / "archer2.entity")
    return root


def _emplacement(nom, x, y):
    spot = EntityData.create(nom, x, y)
    spot.add_component("BuildSpot").props.update(tower_1="prefabs/archer.entity")
    return spot


def _gobelins(engine):
    return [e for e in engine.scene.entities if e.name == "Gobelin"]


# ── Composants et actions ───────────────────────────────────────────────────

def test_composants_et_actions():
    assert {"Clickable", "BuildSpot", "Tower"} <= set(ADDABLE_COMPONENTS)
    assert {"wave", "build", "upgrade_tower", "sell_tower"} <= set(fmt.ACTIONS)
    assert {"range", "priority"} <= set(fmt.SHOOTER_KEYS)
    assert fmt.validate({"action": "build"})                         # prefab obligatoire


# ── Fin du chemin ───────────────────────────────────────────────────────────

def test_l_ennemi_au_bout_du_chemin_fait_perdre_une_vie(tmp_path):
    root = _td(tmp_path, [])
    engine = _engine(root)
    engine.scripts.game["vies"] = 3
    arrives = _ecoute(engine, "mover.end")
    gobelin = engine.spawns.spawn("prefabs/gobelin.entity", 60, 50)
    _tick(engine, 0.5)
    assert 30 < engine.movers.progress(gobelin) < 100                # en route
    _tick(engine, 1.5)
    assert arrives == [(gobelin,)]
    assert engine.scripts.game["vies"] == 2
    assert gobelin not in engine.scene.all_entities()                # disparu au bout


# ── Portée et cible ─────────────────────────────────────────────────────────

def test_portee_et_cible_du_tir(tmp_path):
    tour = _tour("Tour", 0, portee=50.0)
    tour.x, tour.y = 150, 100
    root = _td(tmp_path, [tour], ennemi=_ennemi(speed=0.0))
    engine = _engine(root)
    tirs = _ecoute(engine, "projectile.fired")
    loin = engine.spawns.spawn("prefabs/gobelin.entity", 150, 20)   # à 80 px
    _tick(engine, 0.5)
    assert tirs == [] and engine.projectiles.target_of(_jeu(engine, "Tour")) is None
    proche = engine.spawns.spawn("prefabs/gobelin.entity", 120, 80)
    devant = engine.spawns.spawn("prefabs/gobelin.entity", 175, 100)
    engine.movers.movers[devant.uid].travelled = 90.0                # le plus avancé
    engine.movers.movers[proche.uid].travelled = 10.0
    tour_jeu = _jeu(engine, "Tour")
    assert engine.projectiles.target_of(tour_jeu) is devant          # « le plus avancé »
    tour_jeu.get_component("Shooter").props["priority"] = "last"
    assert engine.projectiles.target_of(tour_jeu) is proche
    tour_jeu.get_component("Shooter").props["priority"] = "nearest"
    assert engine.projectiles.target_of(tour_jeu) is devant          # 25 px contre 36
    proche.get_component("Health").props["current"] = 1
    tour_jeu.get_component("Shooter").props["priority"] = "weakest"
    assert engine.projectiles.target_of(tour_jeu) is proche
    _tick(engine, 0.3)
    assert tirs                                                      # une cible à portée : il tire
    assert loin in engine.scene.all_entities()


def _jeu(engine, nom):
    return next(e for e in engine.scene.all_entities() if e.name == nom)


# ── Clics ───────────────────────────────────────────────────────────────────

def test_clic_sur_une_entite(tmp_path):
    drapeau = EntityData.create("Drapeau", 100, 100)
    drapeau.add_component("Clickable").props["on_click"] = [
        {"action": "set", "var": "clic", "value": True}]
    root = _td(tmp_path, [drapeau])
    engine = _engine(root)
    clics = _ecoute(engine, "entity.clicked")
    left, top, _w, h = engine.camera.view_rect()
    engine.input.on_mouse_press(150 - left, h - (100 - top), 1, 0)   # à côté : rien
    _tick(engine, 0.05)
    assert clics == []
    engine.input.on_mouse_press(104 - left, h - (98 - top), 1, 0)
    engine.input.on_mouse_release(104 - left, h - (98 - top), 1, 0)
    _tick(engine, 0.05)
    assert [c[0].name for c in clics] == ["Drapeau"]
    assert engine.scripts.game.get("clic") is True


# ── Construire, améliorer, vendre ───────────────────────────────────────────

def test_construire_ameliorer_vendre(tmp_path):
    root = _td(tmp_path, [_emplacement("Socle", 150, 100)])
    engine = _engine(root)
    engine.inventory.add_money(25)
    socle = _jeu(engine, "Socle")
    engine.clicks.click(socle)
    menu = engine.screens.top
    assert isinstance(menu, BuildScreen) and engine.paused
    textes = [e.get("text") for e in menu.elements]
    assert "Archer  —  10" in textes
    bouton = next(i for i, e in enumerate(menu.elements) if e.get("id") == "tower:prefabs/archer.entity")
    assert menu.press(bouton)
    assert not isinstance(engine.screens.top, BuildScreen)           # le menu se ferme
    tour = engine.towers.tower_at(socle).entity
    assert tour.name == "Archer" and (tour.x, tour.y) == (150, 100)
    assert engine.inventory.money == 15
    engine.clicks.click(tour)                                        # améliorer
    menu = engine.screens.top
    ids = [e.get("id") for e in menu.elements]
    assert "upgrade" in ids and "sell" in ids
    assert menu.press(ids.index("upgrade"))
    nouvelle = engine.towers.tower_at(socle).entity
    assert nouvelle.name == "Archer II" and engine.inventory.money == 0
    assert tour not in engine.scene.all_entities()
    assert engine.towers.refund(nouvelle) == 12                      # (10 + 15) × 50 %
    assert engine.towers.sell(nouvelle) == 12
    assert engine.towers.tower_at(socle) is None and engine.inventory.money == 12


def test_pas_assez_d_argent(tmp_path):
    root = _td(tmp_path, [_emplacement("Socle", 150, 100)])
    engine = _engine(root)
    refus = _ecoute(engine, "tower.refused")
    socle = _jeu(engine, "Socle")
    engine.towers.open_menu(socle)
    menu = engine.screens.top
    bouton = next(i for i, e in enumerate(menu.elements) if e.get("id", "").startswith("tower:"))
    assert not menu.press(bouton)
    assert menu.message == "Pas assez d'argent." and engine.screens.top is menu
    assert refus == [("prefabs/archer.entity", "money")]
    assert engine.actions.run({"action": "build", "entity": "Socle",
                               "prefab": "prefabs/archer.entity", "free": True})
    assert engine.towers.tower_at(socle) is not None
    assert engine.towers.build(socle, "prefabs/archer.entity", free=True) is None   # occupé


# ── Vagues ──────────────────────────────────────────────────────────────────

def _vague(nom, numero, combien, **props):
    gen = EntityData.create(nom, 60, 50)
    gen.add_component("Spawner").props.update(
        {"prefab": "prefabs/gobelin.entity", "wave": numero, "count": combien,
         "interval": 0.1, **props})
    return gen


def test_vagues(tmp_path):
    root = _td(tmp_path, [_vague("V1", 1, 2), _vague("V2", 2, 1, delay=5.0),
                          _vague("V3", 3, 1, delay=5.0)],
               ennemi=_ennemi(speed=0.0))
    engine = _engine(root)
    vagues = _ecoute(engine, "spawner.wave")
    fini = _ecoute(engine, "spawner.waves_done")
    assert engine.scripts.game["vagues"] == 3 and engine.scripts.game["vague"] == 1
    _tick(engine, 0.5)
    assert len(_gobelins(engine)) == 2
    for g in _gobelins(engine):
        engine.remove_entity(g)
    engine.update(1 / 60)
    assert engine.scripts.game["vague"] == 2 and vagues == [(2,)]
    _tick(engine, 1.0)
    assert _gobelins(engine) == []                                   # le délai de la vague 2
    assert engine.actions.run({"action": "wave"})                    # la vague 3, en avance
    _tick(engine, 0.1)
    assert engine.scripts.game["vague"] == 3 and len(_gobelins(engine)) == 1
    _tick(engine, 5.0)
    assert len(_gobelins(engine)) == 2                               # la vague 2 arrive aussi
    assert not engine.actions.run({"action": "wave"})                # plus de vague
    for g in _gobelins(engine):
        engine.remove_entity(g)
    engine.update(1 / 60)
    assert fini == [()]


# ── Vérification ────────────────────────────────────────────────────────────

def test_verification(tmp_path):
    mauvais = EntityData.create("Mauvais", 10, 10)
    mauvais.add_component("BuildSpot").props["tower_1"] = "prefabs/gobelin.entity"   # pas de Tower
    bon = _emplacement("Bon", 40, 10)
    root = _td(tmp_path, [mauvais, bon])
    textes = [(p.severity, p.where, p.message) for p in check_project(root)]
    assert any(s == ERROR and "Mauvais" in w and "Tower" in m for s, w, m in textes)
    assert not any("Bon" in w for _s, w, _m in textes)


def test_scened_montre_la_portee():
    from orvyx.core import shooter
    tour = _tour("Tour", 5, portee=72.0)
    assert shooter.preview(tour).reach == 72.0


# ── Modèle de projet ────────────────────────────────────────────────────────

def _modele(tmp_path):
    from orvyx.core import project as core_project
    root, data = core_project.create_project("td", tmp_path, template="Tower-defense",
                                             width=1280, height=720, languages=["fr"],
                                             default_lang="fr")
    return root, data


def test_modele_tower_defense(tmp_path):
    from orvyx.core import graph as graph_format
    from orvyx.core import td_template
    root, data = _modele(tmp_path)
    assert data["engine"]["gravity"] is False
    assert {p.name for p in (root / "prefabs").glob("*.entity")} == {
        "gobelin.entity", "orc.entity", "archer.entity", "archer2.entity", "canon.entity",
        "canon2.entity", "givre.entity", "givre2.entity"}
    assert not [p for p in check_project(root) if p.severity == ERROR]
    graphe = graph_format.read((root / td_template.START_GRAPH).read_text(encoding="utf-8"))
    assert graph_format.translate(graphe)["start"] == [
        {"action": "set", "var": "vies", "value": td_template.START_LIVES},
        {"action": "set", "var": "argent", "value": td_template.START_MONEY}]


def test_le_modele_se_gagne_avec_des_tours(tmp_path):
    root, _ = _modele(tmp_path)
    engine = _engine(root)
    jeu = engine.scripts.game
    assert (jeu["vies"], jeu["argent"], jeu["vague"], jeu["vagues"]) == (10, 40, 1, 3)
    socles = [e for e in engine.scene.all_entities() if e.has_component("BuildSpot")]
    for _ in range(200):                                      # 100 s de jeu au plus
        for i, socle in enumerate(socles):
            if engine.towers.tower_at(socle) is None:
                engine.towers.build(socle, "prefabs/archer.entity" if i % 2 == 0
                                    else "prefabs/canon.entity")
        for tour in list(engine.towers.built.values()):
            engine.towers.upgrade(tour.entity)
        _tick(engine, 0.5)
        if "victory" in engine.screens.names:
            break
    assert "victory" in engine.screens.names and jeu["vies"] > 0


def test_le_modele_se_perd_sans_tour(tmp_path):
    root, _ = _modele(tmp_path)
    engine = _engine(root)
    engine.scripts.game["vies"] = 1
    _tick(engine, 25.0)                                       # le premier gobelin arrive (~21 s)
    assert engine.screens.names[-1] == "defeat"
