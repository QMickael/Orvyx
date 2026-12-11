"""Sprint 11, ticket 11.12 : cartes isométriques dans le moteur.

Critères : dans un petit projet isométrique, le héros marche autour d'un
arbre et passe devant puis derrière ; les murs le bloquent ; un ennemi le
poursuit en contournant un obstacle.
"""

import json
import math

import pytest
from PIL import Image, ImageDraw
from pyglet.window import key

from orvyx.core import isometric as iso
from orvyx.core import project as core_project
from orvyx.core.scene import ComponentData, EntityData, SceneDocument
from orvyx.core.tilemap import TilemapDocument, TilemapObject, TilesetRef
from orvyx.runtime.engine import Engine
from orvyx.runtime.project import Project
from orvyx.runtime.sprites import SPRITE_LAYER_BASE
from orvyx.runtime.tree import translate

HERBE = (60, 170, 70)
FEUILLES = (20, 110, 40)
PIERRE = (130, 130, 140)
ARBRE = (5, 5)                       # case de l'arbre
MUR_X = 8                            # colonne du mur, cases 2 à 9
P = iso.IsoProjection(64, 32)


# ── Le module pur ─────────────────────────────────────────────────────────────

def test_projection_carte_ecran_et_retour():
    assert P.ratio == 1.0
    assert P.to_screen(0, 0) == (0, 0)
    assert P.to_screen(32, 0) == (32, 16)                    # x de la carte : en bas à droite
    assert P.to_screen(0, 32) == (-32, 16)                   # y de la carte : en bas à gauche
    for point in ((0, 0), (17.5, 3), (-40, 250), (384, 384)):
        assert P.to_map(*P.to_screen(*point)) == pytest.approx(point)
    autre = iso.IsoProjection(96, 32)                        # cases plus larges
    assert autre.to_map(*autre.to_screen(12, 40)) == pytest.approx((12, 40))


def test_cases_et_losanges():
    assert P.cell_top(0, 0) == (0, 0)
    assert P.cell_center(0, 0) == (0, 16)
    assert P.diamond(0, 0) == [(0, 0), (32, 16), (0, 32), (-32, 16)]
    assert P.cell_at(40, 70) == (1, 2)
    assert P.cell_at_screen(*P.cell_center(3, 7)) == (3, 7)
    assert P.cell_at(-1, 0) == (-1, 0)
    # Une tuile haute (un arbre de 96 px) : son bas sur le bas du losange.
    assert P.tile_image_rect(0, 0, 64, 32) == (-32, 0, 64, 32)
    assert P.tile_image_rect(0, 0, 64, 96) == (-32, -64, 64, 96)
    assert P.map_size(12, 10) == (384, 320)
    assert P.screen_bounds((0, 0, 384, 384)) == (-384, 0, 768, 384)
    assert P.depth(10, 30) == 20 and P.depth(10, 30) == P.to_screen(10, 30)[1]


def test_directions():
    assert iso.direction_8(1, 0) == "right" and iso.direction_8(0, -1) == "up"
    assert iso.direction_8(1, 1) == "down_right" and iso.direction_8(-1, -1) == "up_left"
    assert iso.direction_8(0, 0) is None
    assert iso.direction_4(3, 1) == "right" and iso.direction_4(-1, 5) == "down"
    # Pousser à droite de l'écran : un pas en diagonale dans la carte, même longueur.
    mx, my = P.map_vector(1, 0)
    assert (mx, my) == pytest.approx((math.sqrt(0.5), -math.sqrt(0.5)))
    sx, sy = P.screen_vector(mx, my)
    assert sy == pytest.approx(0) and sx > 0
    assert P.map_vector(0, 0) == (0, 0)
    assert iso.is_isometric("isometric") and not iso.is_isometric("orthogonal")


def test_l_option_du_controleur():
    assert ComponentData.make("PlayerController").props["iso_axes"] is False


# ── Le petit projet isométrique ──────────────────────────────────────────────

def _images(root):
    sol = Image.new("RGBA", (64, 32), (0, 0, 0, 0))
    ImageDraw.Draw(sol).polygon([(32, 0), (63, 16), (32, 31), (0, 16)], fill=HERBE + (255,))
    sol.save(root / "assets" / "sol.png")
    hauts = Image.new("RGBA", (128, 96), (0, 0, 0, 0))
    d = ImageDraw.Draw(hauts)
    d.rectangle((28, 50, 36, 80), fill=(110, 70, 30, 255))            # tronc
    d.ellipse((8, 0, 56, 56), fill=FEUILLES + (255,))                # feuillage
    d.polygon([(96, 0), (127, 16), (127, 80), (96, 95), (64, 80), (64, 16)],
              fill=PIERRE + (255,))                                    # bloc de mur
    hauts.save(root / "assets" / "hauts.png")
    Image.new("RGBA", (16, 32), (220, 60, 60, 255)).save(root / "assets" / "heros.png")
    Image.new("RGBA", (16, 24), (60, 60, 220, 255)).save(root / "assets" / "ennemi.png")


def _personnage(nom, x, y, image, **composants):
    e = EntityData.create(nom, x, y)
    e.add_component("Sprite").props["asset"] = f"assets/{image}"
    e.add_component("RigidBody").props.update(friction=0.0, gravity_scale=0.0)
    e.add_component("BoxCollider").props.update(width=10.0, height=10.0)
    for type_id, props in composants.items():
        e.add_component(type_id).props.update(props)
    return e


def _projet(tmp_path, heros=(140, 190), ennemi=None, iso_axes=False, animation=None):
    """Carte de 12 × 12 cases (64 × 32 px), un arbre au milieu et un mur de
    pierre (colonne 8, cases 2 à 9) ; l'espace de la carte fait 384 × 384."""
    root, _ = core_project.create_project("Iso", tmp_path, template="Empty", width=320,
                                          height=240, fps=60, languages=["fr"],
                                          default_lang="fr")
    _images(root)
    carte = TilemapDocument(12, 12, 64, 32)
    carte.orientation = "isometric"
    carte.add_tileset(TilesetRef(first_gid=1, name="sol", image="../assets/sol.png",
                                 tile_width=64, tile_height=32, image_width=64, image_height=32))
    carte.add_tileset(TilesetRef(first_gid=2, name="hauts", image="../assets/hauts.png",
                                 tile_width=64, tile_height=96, image_width=128, image_height=96))
    for y in range(12):
        for x in range(12):
            carte.layers[0].set(x, y, 1)
    decor = carte.add_tile_layer("Décor")
    decor.set(*ARBRE, 2)
    for j in range(2, 10):
        decor.set(MUR_X, j, 3)
    murs = carte.add_object_layer("Collisions")
    murs.add_object(TilemapObject(0, "Tronc", "rect", ARBRE[0] * 32 + 8, ARBRE[1] * 32 + 8, 16, 16))
    murs.add_object(TilemapObject(0, "Mur", "rect", MUR_X * 32, 2 * 32, 32, 8 * 32))
    (root / "maps").mkdir()
    carte.save(root / "maps" / "jardin.tmj")

    scene = SceneDocument.blank("jardin", 320, 240)
    entite = EntityData.create("Carte")
    entite.add_component("TilemapRenderer").props["asset"] = "maps/jardin.tmj"
    scene.add_entity(entite)
    h = _personnage("Héros", *heros, "heros.png",
                    PlayerController={"speed": 80.0, "iso_axes": iso_axes})
    h.tags = ["joueur"]
    if animation is not None:
        h.add_component("Animation").props.update(animation)
    camera = EntityData.create("Caméra", *heros)
    camera.add_component("Camera").props.update(is_main=True, smoothing=0.0, zoom=1.0)
    h.children.append(camera)
    scene.add_entity(h)
    if ennemi is not None:
        scene.add_entity(_personnage("Ennemi", *ennemi, "ennemi.png", Brain={
            "behaviour": "chase", "calm": "chase", "sight": 600, "give_up": 900,
            "run_speed": 70, "speed": 70}))
    scene.save(root / "scenes" / "jardin.scene")
    manifeste = next(root.glob("*.orvyx"))
    data = json.loads(manifeste.read_text())
    data["scenes"] = ["scenes/jardin.scene"]
    data["engine"]["title_screen"] = False
    manifeste.write_text(json.dumps(data))
    return root


def _engine(root):
    engine = Engine(Project.load(str(root)))
    engine.start()
    return engine


def _tick(engine, secondes):
    for _ in range(round(secondes * 60)):
        engine.update(1 / 60)


def _entite(engine, nom):
    return next(e for e in engine.scene.all_entities() if e.name == nom)


def _image(engine, entite):
    return engine.entities.find(entite.uid).drawable


def _arbre(engine):
    """L'image de l'arbre (calque « Décor », trié avec les entités)."""
    return next(d for d in engine.world.draws if d.region == (0, 0, 64, 96))


def _appui(engine, *touches):
    for t in touches:
        engine.input.on_key_press(t, 0)


def _relache(engine, *touches):
    for t in touches:
        engine.input.on_key_release(t, 0)


def test_le_monde_est_l_espace_de_la_carte(tmp_path):
    engine = _engine(_projet(tmp_path))
    world = engine.world
    assert world.projection == P and engine.render.projection == P
    assert world.bounds == (0, 0, 384, 384)                  # physique, IA : la carte
    assert engine.camera.bounds == (-384, 0, 768, 384)       # caméra : le losange affiché
    sol = [d for d in world.draws if d.region == (0, 0, 64, 32)]
    assert len(sol) == 144 and all(not d.projected for d in sol)
    premiere = next(d for d in sol if (d.x, d.y) == (-32, 0))       # la case (0, 0)
    assert premiere.layer < SPRITE_LAYER_BASE                        # le sol, sous tout
    arbre = _arbre(engine)
    assert (arbre.x, arbre.y) == P.tile_image_rect(*ARBRE, 64, 96)[:2]
    assert arbre.layer == SPRITE_LAYER_BASE + int(P.depth(176, 176))  # trié : son centre
    # Le héros : ses pieds sur sa position projetée.
    heros = _entite(engine, "Héros")
    image = _image(engine, heros)
    sx, sy = P.to_screen(heros.x, heros.y)
    assert image.screen_position() == pytest.approx((sx, sy - 16))
    assert image.layer == SPRITE_LAYER_BASE + int(P.depth(heros.x, heros.y))
    # La caméra suit sa position affichée ; l'écran et le monde se répondent.
    assert engine.camera.position == pytest.approx((sx, sy))
    point = engine.camera.world_to_screen(200, 100)
    w, h = engine.view_size
    retour = engine.camera.screen_to_world(point[0], h - point[1])
    assert retour == pytest.approx((200, 100))


def test_le_heros_passe_devant_puis_derriere_l_arbre(tmp_path):
    """Critère : il marche autour de l'arbre et passe devant, puis derrière."""
    engine = _engine(_projet(tmp_path))
    heros = _entite(engine, "Héros")
    arbre = _arbre(engine).layer
    assert _image(engine, heros).layer < arbre                      # derrière, au départ
    x_ecran = P.to_screen(heros.x, heros.y)[0]
    _appui(engine, key.DOWN)                                         # vers le bas de l'écran
    _tick(engine, 1.0)
    _relache(engine, key.DOWN)
    _tick(engine, 0.05)
    assert _image(engine, heros).layer > arbre                      # devant
    assert P.to_screen(heros.x, heros.y)[0] == pytest.approx(x_ecran, abs=1)   # tout droit
    _appui(engine, key.RIGHT)                                        # il passe devant l'arbre…
    _tick(engine, 1.2)
    _relache(engine, key.RIGHT)
    _appui(engine, key.UP)                                           # … et remonte derrière
    _tick(engine, 1.5)
    _relache(engine, key.UP)
    _tick(engine, 0.05)
    assert P.to_screen(heros.x, heros.y)[0] > P.cell_center(*ARBRE)[0]   # de l'autre côté
    assert _image(engine, heros).layer < arbre                      # derrière à nouveau


def test_le_mur_bloque_le_heros(tmp_path):
    """Critère : les murs le bloquent (la physique reste dans la carte)."""
    engine = _engine(_projet(tmp_path, heros=(220, 180)))
    heros = _entite(engine, "Héros")
    _appui(engine, key.RIGHT)
    _tick(engine, 1.5)
    assert heros.x <= MUR_X * 32 - 4                                 # contre le mur
    assert heros.y < 180                                             # il a glissé le long
    assert 64 < heros.y                                              # sans le contourner


def test_suivre_les_axes_isometriques(tmp_path):
    engine = _engine(_projet(tmp_path, heros=(60, 60), iso_axes=True))
    heros = _entite(engine, "Héros")
    _appui(engine, key.RIGHT)
    _tick(engine, 0.5)
    assert heros.x > 80 and heros.y == pytest.approx(60, abs=0.5)    # l'axe x de la carte


def test_l_ennemi_contourne_le_mur(tmp_path):
    """Critère : un ennemi le poursuit en contournant un obstacle (chemin en
    espace de carte)."""
    engine = _engine(_projet(tmp_path, heros=(200, 190), ennemi=(330, 190)))
    heros, ennemi = _entite(engine, "Héros"), _entite(engine, "Ennemi")
    engine.ai.brain(ennemi).mode = "chase"
    ys = []
    for _ in range(20 * 60):
        engine.update(1 / 60)
        ys.append(ennemi.y)
        if math.dist((ennemi.x, ennemi.y), (heros.x, heros.y)) < 20:
            break
    assert math.dist((ennemi.x, ennemi.y), (heros.x, heros.y)) < 20
    assert min(ys) < 64 or max(ys) > 320                             # par un bout du mur


def test_animations_a_huit_directions(tmp_path):
    lignes = ",".join(("down", "down_left", "left", "up_left", "up", "up_right", "right",
                       "down_right"))
    root = _projet(tmp_path, heros=(100, 100), animation={
        "sheet": "assets/planche.png", "columns": 3, "rows": 8, "directions": lignes,
        "idle": "0", "walk": "1,2"})
    Image.new("RGBA", (48, 256), (255, 255, 255, 255)).save(root / "assets" / "planche.png")
    engine = _engine(root)
    heros = _entite(engine, "Héros")
    etat = engine.animation.state(heros)
    _appui(engine, key.RIGHT)
    _tick(engine, 0.2)
    assert etat.direction == "right"                                 # à droite de l'écran
    _appui(engine, key.DOWN)
    _tick(engine, 0.2)
    assert etat.direction == "down_right"
    _relache(engine, key.RIGHT, key.DOWN)
    _tick(engine, 0.2)
    assert etat.direction == "down_right" and etat.clip == "idle"    # il reste tourné


def test_animations_a_quatre_directions_en_isometrique(tmp_path):
    root = _projet(tmp_path, heros=(100, 100), animation={
        "sheet": "assets/planche.png", "columns": 3, "rows": 4, "idle": "0", "walk": "1,2"})
    Image.new("RGBA", (48, 128), (255, 255, 255, 255)).save(root / "assets" / "planche.png")
    engine = _engine(root)
    heros = _entite(engine, "Héros")
    etat = engine.animation.state(heros)
    _appui(engine, key.LEFT)
    _tick(engine, 0.2)
    assert etat.direction == "left"                                  # à l'écran, pas dans la carte
    _relache(engine, key.LEFT)
    _appui(engine, key.UP)
    _tick(engine, 0.2)
    assert etat.direction == "up"


def test_une_carte_orthogonale_ne_change_pas(tmp_path):
    root = _projet(tmp_path)
    carte = TilemapDocument.load_file(root / "maps" / "jardin.tmj")
    assert carte.orientation == "isometric"
    carte.orientation = "orthogonal"
    carte.save(root / "maps" / "jardin.tmj")
    engine = _engine(root)
    heros = _entite(engine, "Héros")
    assert engine.world.projection is None and engine.camera.projection is None
    assert _image(engine, heros).screen_position() == (heros.x, heros.y)
    translate(heros, 5, 0)
    _tick(engine, 0.05)
    assert _image(engine, heros).layer == SPRITE_LAYER_BASE + int(heros.y)


def test_capture_sans_fenetre(tmp_path):
    """Capture d'écran du projet isométrique, hors écran : le sol en losanges,
    l'arbre et le mur sont dessinés."""
    from orvyx.runtime import capture
    root = _projet(tmp_path, heros=(60, 60))       # loin de l'arbre : il ne s'estompe pas
    try:
        sortie = capture.capture(root, tmp_path / "iso.png", 0.2)
    except RuntimeError as e:
        pytest.skip(str(e))
    image = Image.open(sortie).convert("RGB")
    couleurs = {c for _, c in image.getcolors(image.width * image.height)}

    def present(couleur):
        return any(all(abs(a - b) <= 3 for a, b in zip(c, couleur)) for c in couleurs)
    assert present(HERBE) and present(FEUILLES)
    # Le coin haut-gauche est hors du losange de la carte : le fond.
    assert not all(abs(a - b) <= 3 for a, b in zip(image.getpixel((0, 0)), HERBE))


def test_verification_du_projet(tmp_path):
    from orvyx.core.checks import check_project
    root = _projet(tmp_path)
    assert [p for p in check_project(root) if "orientation" in p.message] == []
    carte = TilemapDocument.load_file(root / "maps" / "jardin.tmj")
    carte.orientation = "hexagonal"
    carte.save(root / "maps" / "jardin.tmj")
    (probleme,) = [p for p in check_project(root) if "orientation" in p.message]
    assert probleme.severity == "warning" and "hexagonal" in probleme.message
