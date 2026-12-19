"""Relief des cartes isométriques : collines en pente douce (sprint 25).

Le modèle (niveaux des coins, propriétés de la carte, modelage, lumière), la
projection qui monte ce qui est posé sur le sol, le monde du moteur (tuiles
déformées, entités montées, niveau du sol, bonus de hauteur au combat) et les
éditeurs (ScenEd, outil Relief de TileMapEd).
"""

import json

import pytest

from orvyx.core import iso_template
from orvyx.core import project as core_project
from orvyx.core.isometric import IsoProjection
from orvyx.core.relief import (
    MAX_DIFF, RELIEF_KEY, STEP_KEY, Relief, TileMesh, bilinear, cell_uv, warp_tile,
)
from orvyx.core.scene import SceneDocument
from orvyx.core.tilemap import TilemapDocument


def _carte(colonnes=8, rangees=6):
    doc = TilemapDocument(colonnes, rangees, 64, 32)
    doc.orientation = "isometric"
    return doc


# ── Le modèle ─────────────────────────────────────────────────────────────────

def test_relief_range_dans_les_proprietes_de_la_carte(tmp_path):
    doc = _carte()
    assert Relief.of(doc) is None
    plat = Relief.of(doc, create=True)
    assert plat.flat and plat.step == 8 and (plat.columns, plat.rows) == (8, 6)
    plat.set_corner(3, 2, 2)
    plat.write(doc)
    assert doc.properties[STEP_KEY] == 8
    assert doc.properties[RELIEF_KEY].split(",")[2] == "001210000"
    doc.save(tmp_path / "carte.tmj")
    relue = Relief.of(TilemapDocument.load_file(tmp_path / "carte.tmj"))
    assert relue.levels() == plat.levels()
    # Une liste de propriétés de Tiled garde sa forme et ses autres propriétés.
    doc.properties = [{"name": "musique", "type": "string", "value": "theme.ogg"}]
    plat.write(doc)
    noms = [p["name"] for p in doc.properties]
    assert noms == ["musique", RELIEF_KEY, STEP_KEY]
    assert doc.properties[2]["type"] == "int"
    # Aplanie : les propriétés du relief s'en vont.
    plat.flatten([(i, j) for i in range(9) for j in range(7)], 0)
    plat.write(doc)
    assert [p["name"] for p in doc.properties] == ["musique"]


def test_relief_d_une_carte_agrandie_complete_par_la_plaine():
    doc = _carte(4, 3)
    relief = Relief.of(doc, create=True)
    relief.set_corner(4, 3, 1)
    relief.write(doc)
    doc.resize(6, 5)
    grand = Relief.of(doc)
    assert (grand.columns, grand.rows) == (6, 5)
    assert grand.level(4, 3) == 1 and grand.level(6, 5) == 0


def test_monter_un_coin_entraine_ses_voisins():
    relief = Relief(10, 10, 8, 32)
    changes = relief.raise_corner(5, 5, 3)
    assert relief.level(5, 5) == 3
    assert relief.level(4, 4) == 2 and relief.level(3, 5) == 1 and relief.level(2, 5) == 0
    assert (5, 5) in changes and (3, 5) in changes
    for i in range(11):
        for j in range(10):
            assert abs(relief.level(i, j) - relief.level(i, j + 1)) <= MAX_DIFF
    relief.raise_corner(5, 5, -3)                             # creuser le sommet : ses voisins
    assert relief.level(5, 5) == 0 and relief.level(4, 4) == 1  # descendent à un niveau de lui
    relief.flatten([(i, j) for i in range(11) for j in range(11)], 0)
    assert relief.flat
    # Une colline ronde ne creuse rien ; adoucir rapproche un pic de ses voisins.
    relief.set_corner(2, 2, 1)
    relief.hill(5, 5, 3, 3)
    assert relief.level(5, 5) == 3 and relief.level(2, 2) == 1
    relief.smooth([(5, 5)])
    assert relief.level(5, 5) == 2


def test_hauteur_du_sol_fondue_entre_les_coins():
    relief = Relief(4, 4, 8, 32)
    relief.set_corner(1, 1, 1)
    assert relief.height(32, 32) == 8
    assert relief.height(48, 32) == pytest.approx(4)
    assert relief.height(48, 48) == pytest.approx(2)
    assert relief.height(-50, 999) == 0                      # hors de la carte : son bord
    assert relief.cell_heights(0, 0) == (0, 0, 8, 0)
    assert relief.sloped(0, 0) and not relief.sloped(3, 3)
    assert bilinear(1, 2, 3, 4, 0, 0) == 1 and bilinear(1, 2, 3, 4, 1, 1) == 3


def test_lumiere_selon_la_pente():
    relief = Relief(6, 6, 8, 32)
    assert relief.shade(3, 3) == 1.0 and not relief.lit(3, 3)
    relief.set_corner(3, 3, 1)
    # La lumière vient de -x : la pente qui monte vers +x lui fait face.
    assert relief.shade(2, 3) > 1.0
    assert relief.shade(4, 3) < 1.0
    assert relief.warps(2, 2) and relief.sloped(2, 2)
    assert relief.warps(1, 3) and not relief.sloped(1, 3)      # éclairée par sa voisine
    assert not relief.warps(0, 0)
    assert relief.tile_lift(3, 3, sort=False) == 8 and relief.tile_lift(3, 3, sort=True) == 2


def test_maillage_d_une_tuile_en_pente():
    # Une tuile 64 × 32 sur un losange de 64 × 32 : son coin haut-gauche à (0, 0).
    mesh = TileMesh((0, 0, 64, 32), (32, 0), (32, 16), (8, 0, 0, 0), (1.2, 1, 1, 1), segments=2)
    assert len(mesh.points) == 9 and len(mesh.triangles) == 2 * 2 * 6
    centre = mesh.points[4]                                   # (32, 16) : le milieu du losange
    assert centre == pytest.approx((32, 16 - 2))
    haut = mesh.points[1]                                     # (32, 0) : le sommet du haut
    assert haut == pytest.approx((32, -8)) and mesh.shades[1] == pytest.approx(1.2)
    assert mesh.uvs[8] == (1.0, 1.0)
    assert cell_uv(32, 16, 32, 16) == (1.0, 0.0) and cell_uv(-32, 16, 32, 16) == (0.0, 1.0)


def test_image_deformee_pour_les_editeurs():
    from PIL import Image

    tuile = Image.new("RGBA", (64, 32), (100, 120, 80, 255))
    image, montee = warp_tile(tuile, (64, 32), (8, 0, 0, 0), (1.0, 1.0, 1.0, 1.0))
    assert image.size == (64, 40) and montee == 8
    # Le sommet du haut monte de 8 pixels : la colonne du milieu commence plus haut.
    assert image.getpixel((32, 1))[3] == 255 and image.getpixel((2, 1))[3] == 0
    sombre, _ = warp_tile(tuile, (64, 32), (0, 0, 0, 0), (0.5, 0.5, 0.5, 0.5))
    assert sombre.getpixel((32, 16))[:3] == pytest.approx((50, 60, 40), abs=2)


# ── La projection ─────────────────────────────────────────────────────────────

def test_la_projection_monte_ce_qui_est_sur_le_sol():
    relief = Relief(8, 8, 8, 32)
    relief.hill(4, 4, 3, 3)
    plate = IsoProjection(64, 32)
    iso = IsoProjection(64, 32, ground=relief.height)
    assert iso == plate                                       # même projection : le sol à part
    x, y = 4 * 32, 4 * 32
    assert iso.to_screen(x, y) == pytest.approx((plate.to_screen(x, y)[0],
                                                 plate.to_screen(x, y)[1] - 24))
    for point in ((128, 128), (100, 90), (40, 200)):
        assert iso.to_map(*iso.to_screen(*point)) == pytest.approx(point, abs=0.2)
    # Les vecteurs, la profondeur et le placement des tuiles restent à plat.
    assert iso.screen_vector(10, 0) == plate.screen_vector(10, 0)
    assert iso.depth(x, y) == plate.depth(x, y)
    assert iso.tile_image_rect(4, 4, 64, 32) == plate.tile_image_rect(4, 4, 64, 32)


# ── Le jeu ────────────────────────────────────────────────────────────────────

def _projet_colline(tmp_path):
    """Projet RPG isométrique dont la carte a une colline sous le héros."""
    root, _ = core_project.create_project("Iso", tmp_path, template="RPG", view="isometric")
    manifeste = core_project.find_project_file(root)
    data = json.loads(manifeste.read_text())
    data["engine"]["title_screen"] = False
    manifeste.write_text(json.dumps(data))
    path = root / iso_template.MAP_FILE
    doc = TilemapDocument.load_file(path)
    relief = Relief.of(doc, create=True)
    scene = SceneDocument.load(root / "scenes" / "main.scene")
    joueur = next(e for e in scene.all_entities() if e.name == "Player")
    th = doc.tile_height
    relief.hill(joueur.x / th, joueur.y / th, 4, 3)
    relief.write(doc)
    doc.save(path)
    return root, relief, (joueur.x, joueur.y)


def _engine(root):
    from orvyx.runtime.engine import Engine
    from orvyx.runtime.project import Project

    engine = Engine(Project.load(str(root)))
    engine.start()
    return engine


def test_le_monde_deforme_le_sol_et_monte_les_personnages(tmp_path):
    root, relief, (px, py) = _projet_colline(tmp_path)
    engine = _engine(root)
    world = engine.world
    assert world.maps[0].relief is not None
    deformees = [d for d in world.draws if d.mesh is not None]
    assert deformees and len(deformees) == sum(relief.warps(i, j) for i in range(relief.columns)
                                               for j in range(relief.rows)
                                               if world.maps[0].document.layers[0].get(i, j))
    assert world.ground_level(px, py) == pytest.approx(3, abs=0.5)
    assert world.relief_top == 3 * relief.step
    # Le héros est dessiné à la hauteur du sol sous ses pieds.
    projection = world.projection
    joueur = engine.entities.player.entity
    montee = world.maps[0].ground(joueur.x, joueur.y)
    assert montee > 0
    assert projection.to_screen(joueur.x, joueur.y)[1] == pytest.approx(
        projection.flat_screen(joueur.x, joueur.y)[1] - montee)
    image = engine.entities.player.drawable
    assert image.screen_position()[1] == pytest.approx(
        projection.flat_screen(joueur.x, joueur.y)[1] - image.height / 2 - montee + image.foot)
    # La caméra laisse voir le sommet.
    plate = projection.screen_bounds(world.bounds)
    lift = max(world.relief_top, world.floor_lifts()[0][1])  # estrades du modèle RPG comprises
    assert engine.camera.bounds[1] == pytest.approx(world.display_bounds[1] - lift)
    assert plate[3] < engine.camera.bounds[3]


def test_frapper_d_en_haut_fait_plus_mal(tmp_path):
    from orvyx.runtime.managers.health import HIGH_GROUND, LOW_GROUND

    root, relief, (px, py) = _projet_colline(tmp_path)
    engine = _engine(root)
    health = engine.health
    haut = engine.entities.player.entity
    bas = SceneDocument.load(root / "scenes" / "main.scene").all_entities()[0]
    bas.x, bas.y = px + 9 * 32, py + 9 * 32                  # au pied de la colline
    assert engine.world.ground_level(bas.x, bas.y) == 0
    assert health.height_bonus(4, haut, bas) == round(4 * HIGH_GROUND)
    assert health.height_bonus(4, bas, haut) == round(4 * LOW_GROUND)
    assert health.height_bonus(1, bas, haut) == 1             # un coup qui blessait blesse
    assert health.height_bonus(4, None, haut) == 4


# ── Les éditeurs ──────────────────────────────────────────────────────────────

pytest.importorskip("PySide6")

from PySide6.QtCore import QEvent, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QMouseEvent  # noqa: E402

from test_isometrique_confort import _ouvrir, app, cartes  # noqa: E402, F401


def test_scened_rend_la_carte_avec_son_relief(app, tmp_path):  # noqa: F811
    from orvyx.editor.ui.tabs.scene_editor.tilemap_images import (
        TilemapImageCache, render_tilemap, top_margin,
    )

    root, relief, _ = _projet_colline(tmp_path)
    path = root / iso_template.MAP_FILE
    doc = TilemapDocument.load_file(path)
    plate = TilemapDocument.load_file(path)
    plate.properties = {}
    assert top_margin(doc) == top_margin(plate) + relief.top * relief.step
    image, _ = render_tilemap(doc, path)
    assert image.height() == render_tilemap(plate, path)[0].height() + relief.top * relief.step
    cache = TilemapImageCache()
    assert cache.relief(str(path), root).levels() == relief.levels()


def _clic(canvas, point, bouton=Qt.MouseButton.LeftButton, touches=Qt.KeyboardModifier.NoModifier):
    for kind in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease):
        boutons = bouton if kind == QEvent.Type.MouseButtonPress else Qt.MouseButton.NoButton
        event = QMouseEvent(kind, point, point, bouton, boutons, touches)
        if kind == QEvent.Type.MouseButtonPress:
            canvas.mousePressEvent(event)
        else:
            canvas.mouseReleaseEvent(event)


def test_outil_relief_de_tilemaped(app, cartes, tmp_path):  # noqa: F811
    root, _ = core_project.create_project("Iso", tmp_path, view="isometric")
    doc = _ouvrir(cartes, root / iso_template.MAP_FILE)
    canvas = cartes._canvas
    cartes._select_tool("relief")
    canvas.relief_radius = 0
    th = doc.tile_height
    point = canvas.map_to_widget(5 * th, 6 * th)
    _clic(canvas, QPointF(point))
    _clic(canvas, canvas.map_to_widget(5 * th, 6 * th))      # le coin a monté : il suit
    relief = Relief.of(doc)
    assert relief.level(5, 6) == 2 and relief.level(4, 6) == 1
    assert canvas.relief() is not None
    # Le point visé est retrouvé sur la colline, pas derrière elle.
    mx, my = canvas.widget_to_map(*(lambda p: (p.x(), p.y()))(canvas.map_to_widget(5 * th, 6 * th)))
    assert (mx, my) == pytest.approx((5 * th, 6 * th), abs=1)
    _clic(canvas, canvas.map_to_widget(5 * th, 6 * th), Qt.MouseButton.RightButton)
    assert Relief.of(doc).level(5, 6) == 1                    # clic droit : creuse
    cartes._on_undo()
    assert Relief.of(doc).level(5, 6) == 2                    # un coup s'annule d'un bloc
    # Maj : aplanit au niveau du premier coin touché.
    canvas.relief_radius = 1
    _clic(canvas, canvas.map_to_widget(9 * th, 9 * th), touches=Qt.KeyboardModifier.ShiftModifier)
    assert Relief.of(doc).level(5, 6) == 2
    cartes._on_undo()
    cartes._on_undo()
    assert Relief.of(doc) is None                             # plate : plus de propriété
    # Le dessin passe par les tuiles déformées sans erreur.
    _clic(canvas, canvas.map_to_widget(5 * th, 6 * th))
    canvas.repaint()


def test_on_ne_batit_pas_sur_une_pente(tmp_path):
    root, _ = core_project.create_project("S", tmp_path, template="Strategy", view="isometric")
    manifeste = core_project.find_project_file(root)
    data = json.loads(manifeste.read_text())
    data["engine"]["title_screen"] = False
    manifeste.write_text(json.dumps(data))
    path = root / "maps" / "main.tmj"
    doc = TilemapDocument.load_file(path)
    th, maison = doc.tile_height, "prefabs/1/maison.entity"
    economy = _engine(root).economy                           # une place libre, sur le plat
    place = next((i * th, j * th) for j in range(4, doc.height - 4) for i in range(4, doc.width - 4)
                 if economy.can_place(maison, i * th, j * th, margin=th))
    relief = Relief.of(doc, create=True)
    relief.hill(place[0] / th - 2, place[1] / th, 4, 3)       # la place, à mi-pente
    relief.write(doc)
    doc.save(path)
    engine = _engine(root)
    assert 0 < engine.world.ground_level(*place) < 3
    assert not engine.economy.can_place(maison, *place)
    relief.flatten([(i, j) for i in range(relief.columns + 1) for j in range(relief.rows + 1)], 2)
    relief.write(doc)
    doc.save(path)
    engine = _engine(root)                                    # sur un plateau plat : oui
    assert engine.world.ground_level(*place) == 2
    assert engine.economy.can_place(maison, *place)


def test_un_ordre_sur_un_grand_mur_mene_a_son_bord():
    """Un clic au milieu d'un plateau (ou d'un lac) plus large que la recherche
    de base : les unités vont au bord le plus proche, au lieu de ne pas bouger."""
    from orvyx.runtime import pathfinding as pf
    from orvyx.runtime.managers.units import UnitManager

    def mur(x, y):
        return 0 <= x < 400 and 0 <= y < 400                 # 40 × 40 cases bloquées

    grid = pf.Grid.build((0, 0, 600, 600), 10, mur)
    x, y = UnitManager._free_point(grid, (195, 380))
    assert grid.free(grid.cell_of((x, y)))
    assert (x, y) == pytest.approx((195, 405))               # juste sous le mur
    assert UnitManager._free_point(grid, (500, 500)) == (500, 500)
