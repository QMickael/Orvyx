"""Sprint 19 : images des modèles de projet, dessinées par le code.

Chaque image a la taille que ses entités attendent (planches, tuiles), les
tuiles se raccordent à leurs voisines, et chaque camp, chaque voiture, chaque
tour se distingue des autres.
"""

from orvyx.core import pixel_people as people
from orvyx.core import platformer_art, race_art, rts_art, shmup_art, td_art, topdown_art
from orvyx.core import platformer_template as plat
from orvyx.core import race_template as race
from orvyx.core import rts_template as rts
from orvyx.core import shmup_template as shmup
from orvyx.core import td_template as td
from orvyx.core import topdown_template as top


def _taille(canvas):
    return canvas.w, canvas.h


def _pixels(canvas, box):
    crop = canvas.image.crop(box)
    return [crop.getpixel((x, y)) for y in range(crop.height) for x in range(crop.width)]


def _ecart(a, b):
    return sum(abs(x - y) for p, q in zip(a, b) for x, y in zip(p[:3], q[:3])) / max(1, len(a))


def test_plateforme():
    w, h = plat.HERO_CELL
    assert _taille(platformer_art.hero_sheet()) == (w * 5, h * 2)
    sw, sh = plat.SLIME_CELL
    assert _taille(platformer_art.slime_sheet()) == (sw * 2, sh * 2)
    assert _taille(platformer_art.tileset(plat.TILESET_COLUMNS)) == (plat.TILE * 8, plat.TILE)
    assert _taille(platformer_art.platform(*plat.PLATFORM_SIZE)) == plat.PLATFORM_SIZE
    from orvyx.core import parallax
    assert _taille(platformer_art.sky(*parallax.SKY_SIZE)) == parallax.SKY_SIZE
    collines = platformer_art.hills(*parallax.HILLS_SIZE)
    assert collines.get(0, 0)[3] == 0 and collines.get(0, collines.h - 1)[3] == 255
    # La terre se raccorde à elle-même, à droite comme en bas.
    terre = platformer_art.tileset()
    x0 = plat.TILE * plat.DIRT
    gauche = _pixels(terre, (x0, 0, x0 + 1, 16))
    droite = _pixels(terre, (x0 + 15, 0, x0 + 16, 16))
    assert _ecart(gauche, droite) < 60


def test_vue_de_dessus():
    image = topdown_art.tileset(top.TILESET_COLUMNS, top.TILE_COUNT, top.WALL_EDGES,
                                top.WATER_EDGES)
    assert _taille(image) == (top.TILE * top.TILESET_COLUMNS,
                              top.TILE * top.TILE_COUNT // top.TILESET_COLUMNS)
    cell = top.PERSON_CELL
    assert _taille(topdown_art.person_sheet()) == (cell * 4, cell * 4)
    assert _taille(people.small_sheet(people.SKELETON)) == (cell * 4, cell * 4)
    assert _taille(topdown_art.slime_sheet(size=32, crown=True)) == (64, 32)
    assert _taille(topdown_art.torch_sheet()) == (32, 16)
    # Une porte fermée et un coffre ouvert ne se confondent pas avec leur pendant.
    assert topdown_art.chest(True).image.tobytes() != topdown_art.chest(False).image.tobytes()
    assert topdown_art.lever(True).image.tobytes() != topdown_art.lever(False).image.tobytes()


def test_torche_eclaire():
    torche = top.make_torch(10, 20)
    lumiere = torche.get_component("Light")
    assert lumiere is not None and lumiere.props["flicker"] > 0
    assert torche.get_component("Sprite").props["asset"] == top.TORCH_IMAGE


def test_shoot_em_up():
    assert _taille(shmup_art.tileset(shmup.TILESET_COLUMNS)) == (shmup.TILE * 3, shmup.TILE)
    for fonction, taille in ((shmup_art.ship, shmup.SHIP_SIZE), (shmup_art.drone, shmup.DRONE_SIZE),
                             (shmup_art.fighter, shmup.FIGHTER_SIZE),
                             (shmup_art.turret, shmup.TURRET_SIZE), (shmup_art.boss, shmup.BOSS_SIZE)):
        assert _taille(fonction(*taille)) == taille
    loin = shmup_art.far_space(*shmup.STARS_SIZE)
    assert all(loin.get(x, y)[3] == 255 for x in (0, 100) for y in (0, 90))


def test_roche_du_dessous_en_stalactites():
    roche = shmup_art.tileset()
    dessous = [roche.get(32 + x, 12)[3] for x in range(16)]
    assert 0 in dessous and 255 in dessous                # des pointes, du vide entre


def test_course():
    tuiles = race_art.tileset(race.TILESET_COLUMNS)
    assert _taille(tuiles) == (race.TILE * race.TILESET_COLUMNS, race.TILE * race.TILESET_ROWS)
    rouge, bleue = race_art.car("#d8383a"), race_art.car("#3a64d8")
    assert _taille(rouge) == (12, 8)
    assert rouge.image.tobytes() != bleue.image.tobytes()


def test_vibreurs_au_bord_de_la_piste():
    doc, _entites = race.build_track(race.STARTER_TRACK)
    vibreurs = next(layer for layer in doc.layers if getattr(layer, "name", "") == "Kerbs")
    poses = [g for g in vibreurs.data if g]
    assert poses and all(race.KERBS + 1 < g <= race.KERBS + 16 for g in poses)


def test_circuit_d_hiver():
    doc, _entites = race.build_track(race.STARTER_TRACK, winter=True)
    sol = doc.layers[0]
    assert race.SNOW + 1 in sol.data and race.GRASS + 1 not in sol.data


def test_strategie():
    assert _taille(rts_art.tileset(rts.TILESET_COLUMNS)) == (rts.TILE * rts.TILESET_COLUMNS,
                                                             rts.TILE * rts.TILESET_ROWS)
    for nom, cote in rts.BUILDING_SIZES.items():
        bleu = rts_art.building(rts.CAMP_COLORS[0], nom, cote)
        rouge = rts_art.building(rts.CAMP_COLORS[1], nom, cote)
        assert _taille(bleu) == (cote, cote)
        assert bleu.image.tobytes() != rouge.image.tobytes(), nom   # la couleur du camp se voit
    for nom in rts.UNITS:
        if nom in rts.MACHINES:
            taille = rts.MACHINES[nom]
            dessin = rts_art.boat(rts.CAMP_COLORS[0], nom, *taille) if nom in rts.BOATS \
                else rts_art.catapult(rts.CAMP_COLORS[0], *taille)
            assert _taille(dessin) == taille
            continue
        assert _taille(rts_art.unit(rts.CAMP_COLORS[0], nom, *rts.UNIT_SIZE)) == rts.UNIT_SIZE


def test_rives_de_la_riviere():
    doc, _entites = rts.build_level(["1.......", "...~~...", "........"])
    sol = doc.layers[0]
    assert any(rts.SHORES + 1 < g <= rts.SHORES + 16 for g in sol.data)


def test_tower_defense():
    assert _taille(td_art.tileset(td.TILESET_COLUMNS)) == (td.TILE * td.TILESET_COLUMNS,
                                                           td.TILE * td.TILESET_ROWS)
    assert _taille(td_art.creature("#6ab84a", 10)) == (10, 10)
    assert _taille(td_art.creature("#7a9a4a", 14, tusks=True, helmet=True)) == (14, 14)
    niveaux = [td_art.tower(k, "#3a6ad8", n).image.tobytes()
               for k in ("archer", "cannon", "frost") for n in (1, 2)]
    assert len(set(niveaux)) == 6                         # chaque tour, chaque niveau


def test_combattants():
    planche = people.fighter_sheet(people.BRAWLER)
    assert _taille(planche) == (24 * people.FIGHTER_FRAMES, 32 * 2)
    assert _taille(people.fighter_sheet(people.BRAWLER, 30, 40)) == (30 * 8, 80)
    poing = people.fighter_frame(people.BRAWLER, 3)
    repos = people.fighter_frame(people.BRAWLER, 0)
    assert poing.get(22, 11)[3] > 0 and repos.get(22, 11)[3] == 0    # le bras tendu
