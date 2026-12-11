"""Isométrique : objets tuiles triés selon leur emprise au sol, déplacement à
la souris (suite du ticket 11.13)."""

import json

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import Qt  # noqa: E402
from pyglet.window import key  # noqa: E402

from orvyx.core import iso_template, solid_tiles, tile_objects  # noqa: E402
from orvyx.core import project as core_project  # noqa: E402
from orvyx.core.tilemap import ObjectLayer, TilemapDocument, TilemapObject  # noqa: E402

from test_isometrique_confort import _engine, _joueur, _ouvrir, _projet, _tick  # noqa: E402

TH = iso_template.TILE_H


def _carte_iso():
    doc = TilemapDocument(8, 8, 64, 32)
    doc.orientation = "isometric"
    for ts in iso_template.build_map().tilesets:
        doc.add_tileset(ts)
    calque = ObjectLayer("Objets")
    doc.layers.append(calque)
    return doc, calque


# ── Le modèle ────────────────────────────────────────────────────────────────

def test_objet_tuile_au_format_de_tiled(tmp_path):
    doc, calque = _carte_iso()
    calque.add_object(TilemapObject(0, "arbre", "", 96, 96, 64, 96,
                                    gid=iso_template.TREE | 0x80000000))
    doc.save(tmp_path / "c.tmj")
    brut = json.loads((tmp_path / "c.tmj").read_text(encoding="utf-8"))
    assert brut["layers"][-1]["objects"][0]["gid"] == iso_template.TREE | 0x80000000
    relu = TilemapDocument.load_file(tmp_path / "c.tmj")
    obj = relu.layers[-1].objects[0]
    assert obj.shape == "tile" and obj.outline() is None
    relu.save(tmp_path / "copie.tmj")
    assert json.loads((tmp_path / "copie.tmj").read_text(encoding="utf-8")) == brut
    # Les autres objets n'ont pas de « gid ».
    assert "gid" not in TilemapObject(1, "", "rect", 0, 0, 8, 8).to_tiled()
    # L'image est posée au-dessus de son point.
    assert obj.contains(100, 50) and not obj.contains(100, 100)


def test_emprise_au_sol():
    doc, _ = _carte_iso()
    maison = TilemapObject(1, "", "", 6 * TH, 6 * TH, 128, 128, gid=iso_template.TREE)
    assert tile_objects.footprint_cells(doc, maison) == (2, 2)      # 128 px : 2 tuiles
    assert tile_objects.footprint(doc, maison) == (4 * TH, 4 * TH, 2 * TH, 2 * TH)
    maison.properties = [{"name": "emprise", "type": "string", "value": "3x1"}]
    assert tile_objects.footprint(doc, maison) == (3 * TH, 5 * TH, 3 * TH, TH)
    maison.properties = {"footprint": 1}
    assert tile_objects.footprint_cells(doc, maison) == (1, 1)
    # Orthogonal : le rectangle de l'image, au-dessus du point.
    ortho = TilemapDocument(4, 4, 16, 16)
    assert tile_objects.footprint(ortho, TilemapObject(1, "", "", 16, 48, 16, 32, gid=1)) == (
        16, 16, 16, 32)
    assert tile_objects.nearest_point((0, 0, 10, 10), 15, -3) == (10, 0)


def test_objet_tuile_solide():
    doc, calque = _carte_iso()
    calque.add_object(TilemapObject(0, "", "", 3 * TH, 3 * TH, 64, 96, gid=iso_template.TREE))
    calque.add_object(TilemapObject(0, "", "", TH, TH, 64, 32, gid=iso_template.GRASS))
    cote = TH * iso_template.TRUNK                          # l'arbre : son tronc
    assert solid_tiles.solid_rects(doc) == [pytest.approx(
        (2.5 * TH - cote / 2, 2.5 * TH - cote / 2, cote, cote))]
    calque.visible = False
    assert solid_tiles.solid_rects(doc) == []


# ── Le jeu ───────────────────────────────────────────────────────────────────

def _avec_maison(root, emprise="3x1"):
    """Un objet tuile (une « maison » large de 3 tuiles) au point (6, 6) de la carte."""
    path = root / iso_template.MAP_FILE
    doc = TilemapDocument.load_file(path)
    calque = next(lay for lay in doc.layers if isinstance(lay, ObjectLayer))
    calque.add_object(TilemapObject(0, "maison", "", 6 * TH, 6 * TH, 192, 96, gid=iso_template.TREE,
                                    properties=[{"name": "emprise", "type": "string",
                                                 "value": emprise}]))
    doc.save(path)


def test_objet_tuile_trie_selon_son_emprise(tmp_path):
    from orvyx.runtime.sprites import sorted_layer

    # Devant le côté gauche de l'emprise (3..6 × 5..6), mais moins profond que
    # son centre : un tri sur le centre le cacherait derrière la maison.
    root = _projet(tmp_path, (3.2 * TH, 6.1 * TH))
    _avec_maison(root)
    engine = _engine(root)
    (maison, emprise, defaut, _), = [f for f in engine.world.footprints if f[3] == 0]
    assert emprise == (3 * TH, 5 * TH, 3 * TH, TH)
    heros = _joueur(engine)
    _tick(engine, 1 / 60)
    assert defaut > heros.drawable.layer > maison.layer
    # Derrière la maison : elle passe devant (et s'estompe).
    heros.entity.x, heros.entity.y = 4.5 * TH, 4.8 * TH
    _tick(engine, 0.5)
    assert maison.layer > heros.drawable.layer
    assert maison.opacity < 1.0
    # Loin d'elle : l'ordre de son centre.
    heros.entity.x, heros.entity.y = 13 * TH, 2 * TH
    _tick(engine, 0.1)                                        # son image suit une image après
    assert maison.layer == defaut == sorted_layer(engine.world.projection.depth(4.5 * TH, 5.5 * TH))


def test_objet_tuile_en_orthogonal(tmp_path):
    from orvyx.core.scene import EntityData, SceneDocument

    root, _ = core_project.create_project("Ortho", tmp_path, template="Top-down")
    iso_template.write_images(root)
    doc = TilemapDocument(8, 8, 16, 16)
    doc.add_tileset(iso_template.build_map().tilesets[0])
    calque = ObjectLayer("Objets")
    calque.add_object(TilemapObject(0, "", "", 32, 64, 64, 32, gid=1))
    doc.layers.append(calque)
    (root / "maps").mkdir()
    doc.save(root / "maps" / "o.tmj")
    scene = SceneDocument.load(root / "scenes" / "main.scene")
    carte = EntityData.create("Map", 0, 0)
    carte.add_component("TilemapRenderer").props["asset"] = "maps/o.tmj"
    scene.entities.insert(0, carte)
    scene.save(root / "scenes" / "main.scene")
    manifeste = core_project.find_project_file(root)
    data = json.loads(manifeste.read_text())
    data["engine"]["title_screen"] = False
    manifeste.write_text(json.dumps(data))
    engine = _engine(root)
    (draw,) = engine.world.draws                              # le calque de tuiles est vide
    assert (draw.x, draw.y, draw.width, draw.height) == (32, 32, 64, 32)
    assert draw.layer == 1 and draw.footprint is None         # après le calque « Ground »
    assert engine.world.footprints == []


def _cliquer(engine, x, y):
    engine.input._mouse_in = engine.camera.world_to_screen(x, y)
    engine.input._clicked_in = True


def test_deplacement_a_la_souris(tmp_path):
    """Devant les pierres (10, 9)-(10, 10) ; le but est derrière : il les contourne."""
    engine = _engine(_projet(tmp_path, (8 * TH + 16, 9 * TH + 32)))
    heros = _joueur(engine)
    assert heros.click_to_move                                # le modèle iso l'active
    but = (11 * TH + 16, 9 * TH + 32)
    _cliquer(engine, *but)
    _tick(engine, 1 / 60)
    assert len(heros.route) > 1 and heros.mark is not None    # un détour, une marque
    _tick(engine, 4.0)
    assert heros.entity.x == pytest.approx(but[0], abs=2.5)
    assert heros.entity.y == pytest.approx(but[1], abs=2.5)
    assert heros.route == [] and heros.mark is None and not heros.moving


def test_une_touche_reprend_la_main(tmp_path):
    engine = _engine(_projet(tmp_path, (5 * TH, 5 * TH)))
    heros = _joueur(engine)
    _cliquer(engine, 2 * TH, 2 * TH)
    _tick(engine, 0.2)
    assert heros.route
    engine.input.on_key_press(key.DOWN, 0)
    _tick(engine, 1 / 60)
    assert heros.route == [] and heros.mark is None
    engine.input.on_key_release(key.DOWN, 0)
    # Sans « Déplacement à la souris », un clic ne fait rien.
    heros.click_to_move = False
    _cliquer(engine, 2 * TH, 2 * TH)
    _tick(engine, 0.2)
    assert heros.route == [] and not heros.moving


def test_heros_bloque_renonce(tmp_path):
    engine = _engine(_projet(tmp_path, (5 * TH, 5 * TH)))
    heros = _joueur(engine)
    heros.route = [(5 * TH, 5 * TH + 40)]
    engine.physics.set_velocity = lambda *a: True             # la physique ne le bouge plus
    _tick(engine, 1.0)
    assert heros.route == []


# ── Les éditeurs ──────────────────────────────────────────────────────────────

from test_isometrique_confort import app, cartes  # noqa: E402, F401


def test_outil_objet_tuile(app, cartes, tmp_path):  # noqa: F811
    from orvyx.editor.ui.tabs.tilemap_editor.object_tools import TOOL_OBJECT_TILE

    root, _ = core_project.create_project("Iso", tmp_path, view="isometric")
    doc = _ouvrir(cartes, root / iso_template.MAP_FILE)
    cartes._tileset_panel.select_gid(iso_template.TREE)
    cartes._on_tileset_tile_selected(iso_template.TREE)
    cartes._select_tool(TOOL_OBJECT_TILE)
    canvas = cartes._canvas
    calque = doc.layer_at(canvas.active_layer)
    assert isinstance(calque, ObjectLayer)
    avant = len(calque.objects)
    pos = canvas.map_to_widget(4.5 * TH, 6.5 * TH)              # dans la case (4, 6)
    canvas._objects.press(pos, Qt.KeyboardModifier.NoModifier, TOOL_OBJECT_TILE)
    obj = calque.objects[-1]
    assert len(calque.objects) == avant + 1
    assert (obj.gid, obj.x, obj.y, obj.width, obj.height) == (iso_template.TREE, 5 * TH, 7 * TH,
                                                              64, iso_template.DECOR_H)
    # Sélection : un clic sur son image (au-dessus du point).
    rect = canvas.tile_object_rect(obj)
    assert canvas._objects.object_at(*canvas.widget_to_map(rect.center().x(), rect.top() + 5)) \
        == (canvas.active_layer, obj.id)
    assert not canvas.grab().isNull()
    cartes._on_undo()
    assert len(calque.objects) == avant


def test_scened_dessine_les_objets_tuiles(app, tmp_path):  # noqa: F811
    from orvyx.core.isometric import MapGeometry
    from orvyx.editor.ui.tabs.scene_editor.tilemap_images import render_tilemap

    iso_template.write_images(tmp_path)
    (tmp_path / "maps").mkdir()
    path = tmp_path / "maps" / "c.tmj"                        # les images : « ../assets/… »
    doc, calque = _carte_iso()
    geo = MapGeometry.of(doc)
    x, y = int(geo.origin_x), int(4 * TH + geo.top - 30)       # dans l'arbre, au-dessus du point
    vide, _ = render_tilemap(doc, path)
    assert vide.pixelColor(x, y).alpha() == 0
    calque.add_object(TilemapObject(0, "", "", 4 * TH, 4 * TH, 64, 96, gid=iso_template.TREE))
    image, _ = render_tilemap(doc, path)
    assert image.pixelColor(x, y).alpha() > 0
