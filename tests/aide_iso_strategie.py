"""Aide des tests : une petite partie de stratégie sur une carte isométrique."""

import json

from PIL import Image, ImageDraw

from orvyx.core import project as core_project
from orvyx.core.scene import EntityData, SceneDocument
from orvyx.core.tilemap import TilemapDocument, TilemapObject, TilesetRef
from orvyx.runtime.engine import Engine
from orvyx.runtime.project import Project

#: Carte de 24 × 24 cases de 64 × 32 : l'espace de la carte fait 768 × 768.
CASES, TUILE_L, TUILE_H = 24, 64, 32


def unite(nom, x, y, camp=1, *, attaque=True):
    e = EntityData.create(nom, x, y)
    e.add_component("Sprite").props["asset"] = "assets/u.png"
    e.add_component("BoxCollider").props.update(width=10.0, height=10.0, is_sensor=True)
    e.add_component("Unit").props.update(camp=camp, speed=80.0, sight=96.0, size=16.0)
    e.add_component("Health").props.update(maximum=10, current=10, invulnerable=0.0,
                                           blink=False)
    if attaque:
        e.add_component("Attack").props.update(target="foes", amount=2, range=8.0, width=14.0,
                                               cooldown=0.5)
    return e


def projet(tmp_path, entites, *, mur=None):
    """Écrit la partie et rend son moteur démarré."""
    engine = Engine(Project.load(str(ecrire(tmp_path, entites, mur=mur))))
    engine.start()
    return engine


def ecrire(tmp_path, entites, *, mur=None):
    """Écrit la partie (carte, scène, manifeste) ; rend la racine du projet."""
    root, _ = core_project.create_project("IsoStrat", tmp_path, template="Empty", width=320,
                                          height=240, fps=60, languages=["fr"],
                                          default_lang="fr")
    sol = Image.new("RGBA", (TUILE_L, TUILE_H), (0, 0, 0, 0))
    ImageDraw.Draw(sol).polygon([(32, 0), (63, 16), (32, 31), (0, 16)], fill=(60, 170, 70, 255))
    sol.save(root / "assets" / "sol.png")
    Image.new("RGBA", (8, 12), (200, 50, 50, 255)).save(root / "assets" / "u.png")
    carte = TilemapDocument(CASES, CASES, TUILE_L, TUILE_H)
    carte.orientation = "isometric"
    carte.add_tileset(TilesetRef(first_gid=1, name="sol", image="../assets/sol.png",
                                 tile_width=TUILE_L, tile_height=TUILE_H, image_width=TUILE_L,
                                 image_height=TUILE_H))
    for y in range(CASES):
        for x in range(CASES):
            carte.layers[0].set(x, y, 1)
    if mur is not None:
        carte.add_object_layer("Collisions").add_object(TilemapObject(0, "Mur", "rect", *mur))
    (root / "maps").mkdir()
    carte.save(root / "maps" / "plaine.tmj")
    scene = SceneDocument.blank("plaine", 320, 240)
    fond = EntityData.create("Carte")
    fond.add_component("TilemapRenderer").props["asset"] = "maps/plaine.tmj"
    scene.add_entity(fond)
    camera = EntityData.create("Camera", 200, 200)
    camera.add_component("Camera").props.update(is_main=True, zoom=1.0, smoothing=0.0, free=True,
                                                minimap=True, fog=True)
    scene.add_entity(camera)
    for e in entites:
        scene.add_entity(e)
    scene.save(root / "scenes" / "plaine.scene")
    manifeste = next(root.glob("*.orvyx"))
    data = json.loads(manifeste.read_text())
    data["scenes"] = ["scenes/plaine.scene"]
    data["engine"].update(title_screen=False, gravity=False, view="isometric")
    manifeste.write_text(json.dumps(data))
    return root


def ecran(engine, x, y):
    """Point du monde (carte) → position de la souris pour pyglet (y vers le haut)."""
    sx, sy = engine.camera.world_to_screen(x, y)
    return sx, engine.view_size[1] - sy
