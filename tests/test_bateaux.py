"""Bateaux : unités qui naviguent sur les tuiles d'eau, port sur la rive,
poissons pêchés par les bateaux seuls."""

from PIL import Image
from test_degats_contact import _engine, _tick
from test_economie import _batiment, _camp, _ouvrier
from test_strategie import _e, _projet, _unite

from orvyx.core import prefab, solid_tiles
from orvyx.core.tilemap import TilemapDocument, TilemapObject, TilesetRef

#: La carte (40 × 30 cases de 16 px) : de l'eau à partir de x = 384 (colonne 24).
RIVE = 384


#: Avec ``nord`` : de l'eau au-dessus de y = 160 (lignes 0 à 9), la terre dessous.
NORD = 160
#: Avec ``riviere`` : l'eau s'arrête à x = 576 (colonne 36) ; l'autre rive au-delà.
AUTRE_RIVE = 576


def _carte(root, nord=False, riviere=False):
    Image.new("RGBA", (32, 16), (60, 160, 60, 255)).save(root / "assets" / "sol.png")
    carte = TilemapDocument(40, 30, 16, 16)
    jeu = TilesetRef(first_gid=1, name="sol", image="../assets/sol.png", tile_width=16,
                     tile_height=16, image_width=32, image_height=16)
    carte.add_tileset(jeu)
    solid_tiles.set_solidity(jeu, 1, 1.0)                 # la tuile 2 : de l'eau
    solid_tiles.set_water(jeu, 1, True)
    for j in range(30):
        for i in range(40):
            eau = j * 16 < NORD if nord else RIVE <= i * 16 < (AUTRE_RIVE if riviere else 1e9)
            carte.layers[0].set(i, j, 2 if eau else 1)
    carte.add_object_layer("Points").add_object(
        TilemapObject(1, "Ralliement", "point", 500, 300, 0, 0))
    carte.save(root / "maps" / "carte.tmj")


def _bateau(nom, x, y, camp=1, *, pecheur=False):
    bateau = _unite(nom, x, y, camp, attaque=False, vitesse=80.0, vue=120.0)
    bateau.get_component("Unit").props.update(naval=True, cost_wood=50, time=1.0)
    if pecheur:
        bateau.add_component("Worker").props.update(capacity=10, gather_rate=20.0)
    return bateau


def _poissons(nom, x, y, quantite=100):
    banc = _unite(nom, x, y, 0, attaque=False)
    for composant in ("Unit", "Health"):
        banc.remove_component(composant)
    banc.add_component("Deposit").props.update(resource="food", amount=quantite, size=12.0,
                                               water=True)
    return banc


def _port(x=RIVE, y=240, camp=1):
    return _batiment("Port", x, y, camp, drop_food=True, shore=True,
                     unit_1="prefabs/bateau.entity", cost_wood=100, time=2.0)


def _partie(tmp_path, entites, nord=False, riviere=False):
    root = _projet(tmp_path, entites)
    _carte(root, nord, riviere)
    (root / "prefabs").mkdir(exist_ok=True)
    prefab.save(_bateau("Bateau", 0, 0, pecheur=True), root / "prefabs" / "bateau.entity")
    prefab.save(_port(0, 0), root / "prefabs" / "port.entity")
    return _engine(root)


def test_l_eau_de_la_carte(tmp_path):
    engine = _partie(tmp_path, [])
    physics = engine.physics
    assert physics.in_water(RIVE + 4, 100) and not physics.in_water(RIVE - 4, 100)
    assert physics.water_in_box(RIVE + 40, 100, 6, 6)
    assert not physics.water_in_box(RIVE + 3, 100, 6, 6)
    grille = engine.ai.grid(8, (3, 3), water=True)
    assert grille.free(grille.cell_of((500, 200))) and not grille.free(grille.cell_of((100, 200)))


def test_un_bateau_reste_sur_l_eau(tmp_path):
    engine = _partie(tmp_path, [_bateau("Barque", 600, 100)])
    barque = _e(engine, "Barque")
    engine.units.order_move([barque], (100, 100))                 # sur la terre : il s'arrête
    _tick(engine, 8.0)
    assert engine.physics.in_water(barque.x, barque.y)
    assert barque.x < RIVE + 24
    engine.units.order_move([barque], (580, 400))                  # sur l'eau : il y va
    _tick(engine, 8.0)
    assert abs(barque.x - 580) < 8 and abs(barque.y - 400) < 8


def test_le_port_se_pose_sur_la_rive(tmp_path):
    engine = _partie(tmp_path, [])
    eco = engine.economy
    assert eco.can_place("prefabs/port.entity", RIVE, 240)          # à cheval sur la rive
    assert not eco.can_place("prefabs/port.entity", 200, 240)       # dans les terres
    assert not eco.can_place("prefabs/port.entity", 560, 240)       # en pleine eau


def test_les_bateaux_pechent_et_les_villageois_non(tmp_path):
    engine = _partie(tmp_path, [_camp(), _port(), _bateau("Pêcheur", 470, 240, pecheur=True),
                                _poissons("Banc", 520, 300), _ouvrier("Paysan", 300, 240)])
    eco = engine.economy
    banc, pecheur, paysan = _e(engine, "Banc", "Pêcheur", "Paysan")
    assert eco.gather([paysan], banc) == []
    assert eco.gather([pecheur], banc) == [pecheur]
    _tick(engine, 6.0)
    assert eco.stock(1, "food") > 0                                 # livré au port
    assert engine.physics.in_water(pecheur.x, pecheur.y)


def test_un_bateau_forme_au_port_sort_sur_l_eau(tmp_path):
    port = _port()
    port.get_component("Building").props["population"] = 5
    engine = _partie(tmp_path, [_camp(bois=200), port])
    eco = engine.economy
    assert eco.train(_e(engine, "Port"), "prefabs/bateau.entity")
    _tick(engine, 1.5)
    bateau = next(e for e in engine.scene.all_entities() if e.name == "Bateau")
    assert engine.physics.in_water(bateau.x, bateau.y)


def test_un_bateau_sort_du_cote_de_l_eau(tmp_path):
    port = _port(300, NORD)                                    # l'eau au nord du port
    port.get_component("Building").props["population"] = 5
    port.get_component("BoxCollider").props.update(width=96, height=96)   # loin du sud
    engine = _partie(tmp_path, [_camp(bois=200), port], nord=True)
    assert engine.economy.train(_e(engine, "Port"), "prefabs/bateau.entity")
    _tick(engine, 1.5)
    bateau = next(e for e in engine.scene.all_entities() if e.name == "Bateau")
    assert engine.physics.in_water(bateau.x, bateau.y) and bateau.y < NORD


def test_la_rive_ne_depend_pas_de_l_ecart(tmp_path):
    engine = _partie(tmp_path, [])
    eco = engine.economy
    for y in range(120, 360, 8):                                   # le long de la rive
        for x in range(RIVE - 24, RIVE + 25, 4):
            if eco.can_place("prefabs/port.entity", x, y, margin=8.0):
                assert eco.can_place("prefabs/port.entity", x, y)


def test_l_ia_pose_un_port_face_aux_poissons(tmp_path, monkeypatch):
    from test_ia_strategie import _camp_ia, _joueur

    from orvyx.runtime.managers import strategy

    monkeypatch.setattr(strategy, "PORT_WORKERS", 1)
    ouvrier = _ouvrier("Ouvrier IA", 300, 200, camp=2)
    ouvrier.get_component("Worker").props["build_1"] = "prefabs/port2.entity"
    centre = _batiment("Centre IA", 250, 240, 2, drop_food=True, population=10)
    engine = _partie(tmp_path, [_joueur(), _camp_ia(ouvriers=1, bois=500), centre, ouvrier,
                                _poissons("Banc", 460, 240), _unite("Moi", 60, 60)])
    root = next(tmp_path.glob("*/prefabs")).parent
    prefab.save(_port(0, 0, camp=2), root / "prefabs" / "port2.entity")
    _tick(engine, 3.0)
    ports = [e for e in engine.scene.all_entities() if e.name == "Port"]
    assert ports and abs(ports[0].x - RIVE) < 48


def test_le_port_de_l_ia_reste_de_son_cote_de_l_eau(tmp_path, monkeypatch):
    """Les poissons touchent l'autre rive : le port reste sur la sienne (ses
    ouvriers n'ont pas à passer l'eau)."""
    from test_ia_strategie import _camp_ia, _joueur

    from orvyx.runtime.managers import strategy

    monkeypatch.setattr(strategy, "PORT_WORKERS", 1)
    ouvrier = _ouvrier("Ouvrier IA", 300, 200, camp=2)
    ouvrier.get_component("Worker").props["build_1"] = "prefabs/port2.entity"
    centre = _batiment("Centre IA", 250, 240, 2, drop_food=True, population=10)
    engine = _partie(tmp_path, [_joueur(), _camp_ia(ouvriers=1, bois=500), centre, ouvrier,
                                _poissons("Banc", AUTRE_RIVE - 14, 240), _unite("Moi", 60, 60)],
                     riviere=True)
    root = next(tmp_path.glob("*/prefabs")).parent
    prefab.save(_port(0, 0, camp=2), root / "prefabs" / "port2.entity")
    _tick(engine, 3.0)
    ports = [e for e in engine.scene.all_entities() if e.name == "Port"]
    assert ports and abs(ports[0].x - RIVE) < 48
