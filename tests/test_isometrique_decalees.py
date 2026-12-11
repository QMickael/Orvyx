"""Cartes isométriques décalées (``staggered`` de Tiled), suite du ticket 11.13.

Une carte décalée de 8 × 16 cases (rangées impaires décalées) faite avec les
tuiles du modèle isométrique, à la place de sa carte losange.
"""

import json

import pytest

pytest.importorskip("PySide6")

from pyglet.window import key  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QImage  # noqa: E402

from orvyx.core import iso_template  # noqa: E402
from orvyx.core import project as core_project  # noqa: E402
from orvyx.core.isometric import IsoProjection, MapGeometry  # noqa: E402
from orvyx.core.scene import SceneDocument  # noqa: E402
from orvyx.core.staggered import OUTSIDE_LAYER, StaggerGrid, to_isometric  # noqa: E402
from orvyx.core.tilemap import ObjectLayer, TilemapDocument, TilemapObject  # noqa: E402

from test_isometrique_confort import _engine, _joueur, _ouvrir, _tick, app, cartes  # noqa: E402, F401

TW, TH = iso_template.TILE_W, iso_template.TILE_H
COLS, ROWS = 8, 16
ROCHER = (3, 7)


def _carte() -> TilemapDocument:
    modele = iso_template.build_map()
    doc = TilemapDocument(COLS, ROWS, TW, TH)
    doc.orientation = "staggered"
    doc.tilesets = modele.tilesets[:2]
    doc.layers[0].name = "Sol"
    for j in range(ROWS):
        for i in range(COLS):
            doc.layers[0].set(i, j, iso_template.GRASS)
    decor = doc.add_tile_layer("Décor")
    decor.set(*ROCHER, iso_template.ROCK)
    evenements = doc.add_object_layer("Événements")
    evenements.add_object(TilemapObject(0, "arrivee", "point", 100.0, 60.0, 0, 0))
    return doc


def _centre(doc, c, r):
    """Point de la carte isométrique (le monde) au centre de la case décalée ``(c, r)``."""
    grille = StaggerGrid.of(doc)
    _, _, (dx, dy) = grille.iso_layout()
    x, y = grille.center(c, r)
    return IsoProjection(TW, TH).to_map(x - dx, y - dy)


def _projet(tmp_path, case):
    root, _ = core_project.create_project("Iso", tmp_path, template="RPG", view="isometric")
    manifeste = core_project.find_project_file(root)
    data = json.loads(manifeste.read_text())
    data["engine"]["title_screen"] = False
    manifeste.write_text(json.dumps(data))
    doc = _carte()
    doc.save(root / iso_template.MAP_FILE)
    scene = SceneDocument.load(root / "scenes" / "main.scene")
    scene.entities = [e for e in scene.entities if e.name != "NPC_01"]
    joueur = next(e for e in scene.all_entities() if e.name == "Player")
    x, y = _centre(doc, *case)
    dx, dy = x - joueur.x, y - joueur.y
    for e in (joueur, *joueur.children):
        e.x, e.y = e.x + dx, e.y + dy
    scene.save(root / "scenes" / "main.scene")
    return root


# ── Le module pur ─────────────────────────────────────────────────────────────

def test_grille_decalee():
    g = StaggerGrid(COLS, ROWS, TW, TH)
    assert g.size == (COLS * TW + TW / 2, (ROWS + 1) * TH / 2)
    assert g.center(0, 0) == (TW / 2, TH / 2) and g.center(0, 1) == (TW, TH)   # rangée décalée
    assert g.cell_at(TW / 2, TH / 2) == (0, 0) and g.cell_at(TW, TH) == (0, 1)
    assert g.tile_rect(0, 0, 64, 96) == (0, -64, 64, 96)       # un rocher dépasse en haut
    for axe in "xy":
        for indice in ("odd", "even"):
            g = StaggerGrid(5, 6, TW, TH, axe, indice)
            cases, _, (dx, dy) = g.iso_layout()
            assert len(set(cases.values())) == 30
            for (c, r), (i, j) in cases.items():               # même centre à l'écran
                x, y = g.center(c, r)
                assert (x - dx, y - dy) == pytest.approx(((i - j) * TW / 2, (i + j + 1) * TH / 2))
                assert g.cell_at(x + 5, y - 3) == (c, r)


def test_la_carte_reste_decalee_pour_tiled(tmp_path):
    doc = _carte()
    doc.stagger_axis, doc.stagger_index = "x", "even"
    doc.save(tmp_path / "d.tmj")
    brut = json.loads((tmp_path / "d.tmj").read_text())
    assert (brut["orientation"], brut["staggeraxis"], brut["staggerindex"]) == ("staggered", "x", "even")
    relue = TilemapDocument.load_file(tmp_path / "d.tmj")
    assert (relue.stagger_axis, relue.stagger_index) == ("x", "even")
    relue.save(tmp_path / "e.tmj")
    assert json.loads((tmp_path / "e.tmj").read_text()) == brut


def test_carte_isometrique_equivalente():
    doc = _carte()
    iso = to_isometric(doc)
    assert iso.orientation == "isometric"
    cases, _, _ = StaggerGrid.of(doc).iso_layout()
    assert iso.layers[1].get(*cases[ROCHER]) == iso_template.ROCK
    assert sum(1 for g in iso.layers[0].data if g) == COLS * ROWS
    # Le point d'arrivée est au même endroit à l'écran.
    (arrivee,) = [o for o in iso.layers[2].objects if o.name == "arrivee"]
    grille = StaggerGrid.of(doc)
    _, _, (dx, dy) = grille.iso_layout()
    assert IsoProjection(TW, TH).to_screen(arrivee.x, arrivee.y) == pytest.approx((100 - dx, 60 - dy))
    # Hors du rectangle de la carte : des murs.
    dehors = next(c for c in iso.layers if c.name == OUTSIDE_LAYER)
    assert isinstance(dehors, ObjectLayer) and dehors.objects and not dehors.visible


# ── En jeu ────────────────────────────────────────────────────────────────────

def test_jouer_une_carte_decalee(tmp_path):
    root = _projet(tmp_path, (3, 9))                            # juste sous le rocher
    engine = _engine(root)
    world = engine.world
    assert world.projection is not None
    loaded = world.maps[0]
    assert loaded.screen_rect[2:] == StaggerGrid.of(_carte()).size
    # Le rocher est dessiné là où TileMapEd le montre.
    g = StaggerGrid.of(_carte())
    x, y, w, h = g.tile_rect(*ROCHER, 64, 96)
    sx, sy = loaded.screen_rect[:2]
    assert any((d.x, d.y, d.width, d.height) == pytest.approx((sx + x, sy + y, w, h))
               for d in world.draws)
    # Il bloque le héros qui monte vers lui.
    heros = _joueur(engine)
    depart = (heros.entity.x, heros.entity.y)
    engine.input.on_key_press(key.UP, 0)
    _tick(engine, 1.0)
    engine.input.on_key_release(key.UP, 0)
    assert world.floor_at(heros.entity.x, heros.entity.y) == 0
    rocher = _centre(_carte(), *ROCHER)
    assert (heros.entity.x - rocher[0]) ** 2 + (heros.entity.y - rocher[1]) ** 2 > 10 ** 2
    assert (heros.entity.x, heros.entity.y) != depart
    # La caméra reste dans le rectangle de la carte.
    assert engine.camera.bounds == pytest.approx(loaded.screen_rect)


def test_on_ne_sort_pas_du_rectangle(tmp_path):
    engine = _engine(_projet(tmp_path, (0, 4)))                 # au bord gauche
    heros = _joueur(engine)
    engine.input.on_key_press(key.LEFT, 0)
    _tick(engine, 1.5)
    gauche = engine.world.maps[0].screen_rect[0]
    sx, _ = engine.world.projection.to_screen(heros.entity.x, heros.entity.y)
    assert sx >= gauche


# ── Éditeurs ──────────────────────────────────────────────────────────────────

def test_tilemaped_edite_une_carte_decalee(app, cartes, tmp_path):  # noqa: F811
    path = tmp_path / "maps" / "d.tmj"
    _carte().save(path)
    doc = _ouvrir(cartes, path)
    canvas = cartes._canvas
    assert canvas.diamonds and not canvas.isometric
    assert MapGeometry.of(doc).size == StaggerGrid.of(doc).size
    # Un clic au centre d'une case de rangée décalée la peint.
    g = StaggerGrid.of(doc)
    from PySide6.QtTest import QTest

    from orvyx.editor.ui.tabs.tilemap_editor.tilemap_canvas import TOOL_PENCIL
    canvas.zoom_fit()
    canvas.set_active_layer(0)
    canvas.set_tool(TOOL_PENCIL)
    canvas.set_gid(iso_template.WATER)
    centre = canvas.map_to_widget(*g.center(2, 5))
    assert canvas._widget_to_tile(centre.x(), centre.y()) == (2, 5)
    QTest.mouseClick(canvas, Qt.MouseButton.LeftButton, pos=centre.toPoint())
    assert doc.layers[0].get(2, 5) == iso_template.WATER
    assert doc.layers[0].get(2, 4) == iso_template.GRASS and doc.layers[0].get(3, 5) == iso_template.GRASS
    # Les objets restent en pixels : l'aimant va de demi-case en demi-case.
    assert canvas.cell_size() == (TW / 2, TH / 2)
    assert canvas.widget_to_map(*(lambda p: (p.x(), p.y()))(canvas.map_to_widget(40, 20))) \
        == pytest.approx((40, 20))


def test_nouvelle_carte_decalee(app):  # noqa: F811
    from orvyx.editor.ui.tabs.tilemap_editor.tilemap_editor_tab import NewMapDialog
    d = NewMapDialog(tile_size=32, orientation="staggered")
    data = d.get_data()
    assert data["orientation"] == "staggered" and data["tile_width"] == 64


def test_scened_montre_la_carte_decalee(app, tmp_path):  # noqa: F811
    from orvyx.editor.ui.tabs.scene_editor.tilemap_images import TilemapImageCache
    path = tmp_path / "maps" / "d.tmj"
    _carte().save(path)
    (tmp_path / "assets").mkdir(exist_ok=True)
    iso_template.write_images(tmp_path)
    cache = TilemapImageCache()
    image = cache.image(str(path), tmp_path)
    geometry, _ = cache.geometry(str(path), tmp_path)
    assert isinstance(image, QImage) and not image.isNull()
    assert geometry.isometric                                  # montrée par sa carte isométrique
