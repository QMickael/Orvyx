"""Moteur, ticket 8.1 : cartes tournées, tuiles retournées, objets tournés."""

import itertools

import pytest
from PIL import Image

from orvyx.core import project as core_project
from orvyx.core.scene import EntityData, SceneDocument
from orvyx.core.tilemap import (
    FLIP_DIAGONAL, FLIP_HORIZONTAL, FLIP_VERTICAL, GID_MASK, TileFlip, TilemapDocument,
    TilemapObject, TilesetRef, split_gid,
)
from orvyx.runtime import capture
from orvyx.runtime.engine import Engine
from orvyx.runtime.project import Project

ROUGE, BLEU, FOND = (220, 30, 30), (30, 60, 220), (0, 0, 0)


# --- retournement des tuiles (cœur) ------------------------------------------------

def _tiled(flip: TileFlip, x, y):
    """Ce que fait Tiled à un point de la tuile (centre en 0, y vers le bas) :
    diagonale d'abord, puis miroirs."""
    if flip.diagonal:
        x, y = y, x
    if flip.horizontal:
        x = -x
    if flip.vertical:
        y = -y
    return x, y


def _orvyx(flip: TileFlip, x, y):
    """Miroirs puis rotation horaire (écran, y vers le bas), comme le sprite du jeu."""
    angle, fx, fy = flip.as_rotation()
    x, y = (-x if fx else x), (-y if fy else y)
    turns = round(angle / 90) % 4
    for _ in range(turns):
        x, y = -y, x                                   # quart de tour horaire
    return x, y


@pytest.mark.parametrize("h, v, d", list(itertools.product((False, True), repeat=3)))
def test_retournement_identique_a_tiled(h, v, d):
    flip = TileFlip(h, v, d)
    for point in ((1, 2), (-3, 1), (2, -5)):
        assert _orvyx(flip, *point) == _tiled(flip, *point)


def test_split_gid_et_jeu_de_tuiles():
    raw = 7 | FLIP_HORIZONTAL | FLIP_DIAGONAL
    gid, flip = split_gid(raw)
    assert gid == 7 and flip == TileFlip(True, False, True) and flip.any
    assert split_gid(7) == (7, TileFlip())
    assert not TileFlip().any
    doc = TilemapDocument(2, 2)
    doc.add_tileset(TilesetRef(first_gid=1, name="a", image="a.png", image_width=64,
                               image_height=16))
    ts = doc.tileset_for_gid(raw)
    assert ts is not None and ts.gid_to_local(raw) == 6
    assert doc.tileset_for_gid(FLIP_VERTICAL) is None              # tuile vide retournée
    assert raw & GID_MASK == 7


# --- projet de test ----------------------------------------------------------------

def _tuiles(path):
    """Deux tuiles de 16 px : 1 = moitié gauche rouge, moitié droite bleue ; 2 = bleue."""
    image = Image.new("RGBA", (32, 16), BLEU + (255,))
    image.paste(ROUGE + (255,), (0, 0, 8, 16))
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)


def _projet(tmp_path, cellules, *, rotation=0.0, objets=(), x=100.0, y=60.0):
    """Projet 320 × 240 : une carte (``cellules`` : lignes de GID) posée en
    ``(x, y)`` et tournée de ``rotation`` ; ``objets`` dans un calque « Collisions »
    (murs) et un calque « Événements »."""
    root, _ = core_project.create_project("Jeu", tmp_path, template="Empty",
                                          width=320, height=240)
    _tuiles(root / "assets" / "tuiles.png")
    doc = TilemapDocument(len(cellules[0]), len(cellules))
    doc.add_tileset(TilesetRef(first_gid=1, name="t", image="../assets/tuiles.png",
                               image_width=32, image_height=16))
    for ty, ligne in enumerate(cellules):
        for tx, gid in enumerate(ligne):
            doc.layers[0].set(tx, ty, gid)
    murs = doc.add_object_layer("Collisions")
    evenements = doc.add_object_layer("Événements")
    for calque, obj in objets:
        (murs if calque == "murs" else evenements).add_object(obj)
    (root / "maps").mkdir(exist_ok=True)
    doc.save(root / "maps" / "carte.tmj")

    scene = SceneDocument.blank("test", 320, 240)
    scene.bg_color = "#000000"
    carte = EntityData.create("Carte", x, y)
    carte.get_component("Transform").props["rotation"] = rotation
    carte.add_component("TilemapRenderer").props["asset"] = "maps/carte.tmj"
    scene.add_entity(carte)
    scene.save(root / core_project.MAIN_SCENE)
    return root


def _engine(root):
    engine = Engine(Project.load(str(root)))
    engine.start()
    return engine


# --- carte tournée ------------------------------------------------------------------

def test_carte_tournee_bornes_et_images(tmp_path):
    engine = _engine(_projet(tmp_path, [[2, 2, 2]], rotation=90))   # 48 × 16 → 16 × 48
    carte = engine.world.maps[0]
    assert carte.rotation == 90
    assert carte.to_world(0, 0) == pytest.approx((100, 60))
    assert carte.to_world(48, 0) == pytest.approx((100, 108))          # x de la carte → vers le bas
    assert carte.bounds == pytest.approx((84, 60, 16, 48))
    assert engine.camera.bounds == pytest.approx((84, 60, 16, 48))
    tuiles = engine.world.draws
    assert all(t.centered and t.rotation == 90 for t in tuiles)
    assert [(round(t.x), round(t.y)) for t in tuiles] == [(92, 68), (92, 84), (92, 100)]


def test_carte_non_tournee_inchangee(tmp_path):
    engine = _engine(_projet(tmp_path, [[2, 2]]))
    tuiles = engine.world.draws
    assert not any(t.centered for t in tuiles)
    assert [(t.x, t.y) for t in tuiles] == [(100, 60), (116, 60)]
    assert engine.world.maps[0].bounds == (100, 60, 32, 16)


def test_carte_tournee_avec_echelle(tmp_path):
    root = _projet(tmp_path, [[2]], rotation=90)
    scene = SceneDocument.load(root / core_project.MAIN_SCENE)
    t = scene.entities[0].get_component("Transform")
    t.props["scale_x"], t.props["scale_y"] = 2.0, 1.0
    scene.save(root / core_project.MAIN_SCENE)
    carte = _engine(root).world.maps[0]
    assert carte.bounds == pytest.approx((84, 60, 16, 32))            # 32 × 16 tourné


def test_murs_et_arrivee_suivent_la_carte_tournee(tmp_path):
    objets = [("murs", TilemapObject(0, "Mur", "rect", 0, 0, 32, 8)),
              ("zones", TilemapObject(0, "Arrivée", "point", 40, 4))]
    engine = _engine(_projet(tmp_path, [[2, 2, 2]], rotation=90, objets=objets))
    # Mur 32 × 8 en haut de la carte → après un quart de tour : x 92..100, y 60..92
    assert [c.name for c in engine.physics.collidables_at(96, 70)] == ["Mur"]
    assert "Mur" not in [c.name for c in engine.physics.collidables_at(110, 62)]   # sa place sans rotation
    assert engine.level.spawn_point("Arrivée") == pytest.approx((96, 100))


def test_objet_tourne_dans_la_carte(tmp_path):
    """Objet tourné de 90° dans Tiled, autour de son coin (x, y)."""
    mur = TilemapObject(0, "Mur", "rect", 20, 0, 40, 10, rotation=90)
    zone = TilemapObject(0, "Zone", "rect", 0, 30, 20, 10, rotation=90)
    engine = _engine(_projet(tmp_path, [[2] * 6] * 6, x=0, y=0,
                             objets=[("murs", mur), ("zones", zone)]))
    # Le mur occupe x 10..20, y 0..40
    assert [c.name for c in engine.physics.collidables_at(15, 30)] == ["Mur"]
    assert not engine.physics.collidables_at(40, 5)
    assert engine.world.maps[0].object_center(zone) == pytest.approx((-5, 40))


def test_tuile_retournee_dans_le_monde(tmp_path):
    raw = 1 | FLIP_HORIZONTAL | FLIP_DIAGONAL                        # quart de tour horaire
    engine = _engine(_projet(tmp_path, [[raw, 1 | FLIP_VERTICAL]], rotation=0))
    tournee, miroir = engine.world.draws
    assert (tournee.rotation, tournee.flip_x, tournee.flip_y) == (270, True, True)
    assert (tournee.x, tournee.y) == (108, 68)                        # centre de la case
    assert (miroir.rotation, miroir.flip_x, miroir.flip_y) == (0, False, True)
    assert tournee.region == miroir.region == (0, 0, 16, 16)


# --- image réelle ------------------------------------------------------------------

def _boite(image, couleur):
    """Rectangle (x0, y0, x1, y1) des pixels proches de ``couleur``."""
    pixels = [(x, y) for y in range(image.height) for x in range(image.width)
              if all(abs(a - b) <= 8 for a, b in zip(image.getpixel((x, y)), couleur))]
    assert pixels, f"aucun pixel {couleur}"
    xs, ys = [p[0] for p in pixels], [p[1] for p in pixels]
    return min(xs), min(ys), max(xs) + 1, max(ys) + 1


def _image(root, tmp_path):
    try:
        path = capture.capture(root, tmp_path / "image.png", 0.05)
    except RuntimeError as e:
        pytest.skip(str(e))
    return Image.open(path).convert("RGB")


def test_image_tuile_retournee(tmp_path):
    """Moitié rouge à gauche ; retournée horizontalement : rouge à droite."""
    image = _image(_projet(tmp_path / "a", [[1, 1 | FLIP_HORIZONTAL]]), tmp_path)
    rouge, bleu = _boite(image, ROUGE), _boite(image, BLEU)
    # rouge | bleu bleu | rouge (sans retournement : rouge | bleu rouge | bleu)
    assert rouge[2] - rouge[0] == 32
    assert (bleu[0] - rouge[0], bleu[2] - bleu[0]) == (8, 16)


def test_image_carte_tournee(tmp_path):
    """Une tuile 1 (rouge à gauche) dans une carte tournée de 90° : rouge en haut."""
    image = _image(_projet(tmp_path / "a", [[1]], rotation=90), tmp_path)
    rouge, bleu = _boite(image, ROUGE), _boite(image, BLEU)
    assert rouge[2] - rouge[0] == 16 and rouge[3] - rouge[1] == 8     # bande horizontale
    assert rouge[3] <= bleu[1]                                        # au-dessus du bleu
