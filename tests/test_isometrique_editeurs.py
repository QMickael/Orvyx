"""Sprint 11, ticket 11.13 : isométrique dans les éditeurs et modèle de projet.

Critère : créer depuis le lanceur un projet isométrique, peindre une carte,
poser une porte et le héros, lancer le jeu, sans ouvrir Tiled.
"""

import json

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402
from pyglet.window import key  # noqa: E402

from orvyx.core import iso_template  # noqa: E402
from orvyx.core import project as core_project  # noqa: E402
from orvyx.core.autotile import CORNER, corner_set, full_wangid  # noqa: E402
from orvyx.core.isometric import MapGeometry  # noqa: E402
from orvyx.core.scene import SceneDocument  # noqa: E402
from orvyx.core.tilemap import TilemapDocument  # noqa: E402
from orvyx.runtime.engine import Engine  # noqa: E402
from orvyx.runtime.project import Project  # noqa: E402


# ── La géométrie des éditeurs ─────────────────────────────────────────────────

def test_geometrie_isometrique():
    g = MapGeometry("isometric", 12, 10, 64, 32)
    assert g.isometric and g.cell_size == (32, 32)
    assert g.map_size == (384, 320) and g.size == (704, 352)
    assert g.to_display(0, 0) == (320, 0)                    # sommet de la case (0, 0)
    for point in ((0, 0), (50, 13), (384, 320)):
        assert g.to_map(*g.to_display(*point)) == pytest.approx(point)
    assert g.cell_at_display(*g.to_display(3 * 32 + 16, 7 * 32 + 16)) == (3, 7)
    assert g.cell_polygon(0, 0) == [(320, 0), (352, 16), (320, 32), (288, 16)]
    assert g.cell_bounds(0, 0) == (288, 0, 64, 32)
    assert g.tile_rect(0, 0, 64, 96) == (288, -64, 64, 96)   # un arbre dépasse en haut
    assert g.snap(40, 70) == (32, 64) and g.snap(40, 70, centre=True) == (48, 80)


def test_geometrie_orthogonale_inchangee():
    g = MapGeometry("orthogonal", 12, 10, 16, 16)
    assert not g.isometric and g.projection is None
    assert g.size == g.map_size == (192, 160)
    assert g.to_display(5, 7) == (5, 7) and g.cell_at_display(17, 33) == (1, 2)
    assert g.tile_rect(2, 3, 16, 32) == (32, 48, 16, 16)     # la case, comme avant


# ── Le modèle de projet ───────────────────────────────────────────────────────

def test_creer_un_projet_isometrique(tmp_path):
    root, data = core_project.create_project("Iso", tmp_path, template="RPG", view="isometric")
    assert data["engine"]["view"] == "isometric" and data["engine"]["gravity"] is False
    carte = TilemapDocument.load_file(root / iso_template.MAP_FILE)
    assert carte.orientation == "isometric" and (carte.width, carte.tile_width) == (16, 64)
    assert [c.name for c in carte.layers] == ["Sol", "Estrade", "Décor", "Collisions",
                                               "Événements"]
    for image in (iso_template.GROUND_IMAGE, iso_template.DECOR_IMAGE,
                  iso_template.PLAYER_IMAGE, iso_template.NPC_IMAGE):
        assert (root / image).is_file()
    scene = SceneDocument.load(root / "scenes" / "main.scene")
    noms = [e.name for e in scene.all_entities()]
    assert {"Map", "Player", "Camera", "NPC_01"} <= set(noms)


def test_les_modeles_et_la_vue(tmp_path):
    with pytest.raises(ValueError):
        core_project.create_project("Plat", tmp_path, template="Platformer", view="isometric")
    with pytest.raises(ValueError):
        core_project.create_project("X", tmp_path, view="hexagonal")
    root, data = core_project.create_project("Vide", tmp_path, view="isometric")
    assert data["engine"]["view"] == "isometric"
    noms = [e.name for e in SceneDocument.load(root / "scenes" / "main.scene").all_entities()]
    assert noms == ["Map"]                                    # vide : la carte seule
    _, ortho = core_project.create_project("Ortho", tmp_path, template="Top-down")
    assert ortho["engine"]["view"] == "orthogonal"
    carte = TilemapDocument.load(tmp_path / "Ortho" / iso_template.MAP_FILE)
    assert carte.orientation == "orthogonal"                  # la salle du modèle Top-down


# ── Les éditeurs ──────────────────────────────────────────────────────────────

@pytest.fixture
def app(tmp_path, monkeypatch):
    QApplication.instance() or QApplication([])
    from orvyx.editor.app import OrvyxApp
    from orvyx.editor.backend import paths
    monkeypatch.setattr(paths, "SETTINGS_FILE", tmp_path / "config" / "settings.json")
    a = OrvyxApp([])
    yield a
    a.set_language("en")


@pytest.fixture
def cartes(app):
    from orvyx.editor.ui.tabs.tilemap_editor.tilemap_editor_tab import TilemapEditorTab
    t = TilemapEditorTab(app)
    t.resize(1000, 700)
    t.show()
    yield t
    t.shutdown()
    t.deleteLater()


@pytest.fixture
def scenes(app):
    from orvyx.editor.ui.tabs.scene_editor.scene_editor_tab import SceneEditorTab
    t = SceneEditorTab(app)
    t.resize(1000, 700)
    t.show()
    yield t
    t.deleteLater()


def test_le_formulaire_propose_la_vue(app, tmp_path):
    from orvyx.editor.ui.launcher.project_form import ProjectForm
    form = ProjectForm(app)
    assert form.view == "orthogonal"
    form.select_template("Top-down")
    form.select_view("isometric")
    assert form.view == "isometric" and not form.gravity_check.isEnabled()
    assert form.values()["view"] == "isometric"
    form.select_template("Platformer")                        # toujours de côté
    assert not form.view_select.isEnabled() and form.values()["view"] == "orthogonal"
    form.select_template("RPG")
    assert form.view_select.isEnabled()


def _ouvrir_carte(tab, path):
    doc = TilemapDocument.load_file(path)
    doc.file_path = str(path)
    tab._load_doc(doc)
    QApplication.processEvents()
    return tab._canvas


def _point_case(canvas, i, j):
    """Centre (canevas) du losange de la case (i, j)."""
    cw, ch = canvas.cell_size()
    p = canvas.map_to_widget((i + 0.5) * cw, (j + 0.5) * ch)
    return QPoint(round(p.x()), round(p.y()))


def test_tilemaped_peint_et_selectionne_en_losanges(app, cartes, tmp_path):
    from orvyx.editor.ui.tabs.tilemap_editor.tilemap_canvas import TOOL_PENCIL, TOOL_SELECT
    root, _ = core_project.create_project("Iso", tmp_path, template="Top-down", view="isometric")
    app.project_manager.open(str(root))
    c = _ouvrir_carte(cartes, root / iso_template.MAP_FILE)
    assert c.isometric and c.cell_size() == (32, 32)
    c.zoom_fit()
    assert c._widget_to_tile(*_point_case(c, 3, 7).toTuple()) == (3, 7)
    c.set_active_layer(0)
    c.set_tool(TOOL_PENCIL)
    c.set_gid(iso_template.WATER)
    QTest.mouseClick(c, Qt.MouseButton.LeftButton, pos=_point_case(c, 3, 7))
    sol = c._doc.layer_at(0)
    assert sol.get(3, 7) == iso_template.WATER
    assert sol.get(4, 7) != iso_template.WATER and sol.get(3, 6) != iso_template.WATER
    # Sélection : de la case (1, 1) à la case (2, 3), en cases de la carte.
    c.set_tool(TOOL_SELECT)
    QTest.mousePress(c, Qt.MouseButton.LeftButton, pos=_point_case(c, 1, 1))
    QTest.mouseMove(c, _point_case(c, 2, 3))
    QTest.mouseRelease(c, Qt.MouseButton.LeftButton, pos=_point_case(c, 2, 3))
    r = c._sel_rect
    assert (r.x(), r.y(), r.width(), r.height()) == (1, 1, 2, 3)
    c.set_show_grid(True)
    assert not c.grab().isNull()


def test_tilemaped_objets_en_losanges(app, cartes, tmp_path):
    from orvyx.editor.ui.tabs.tilemap_editor.object_tools import TOOL_OBJECT_RECT
    root, _ = core_project.create_project("Iso", tmp_path, view="isometric")
    c = _ouvrir_carte(cartes, root / iso_template.MAP_FILE)
    c.zoom_fit()
    evenements = next(i for i, calque in enumerate(c._doc.layers) if calque.name == "Événements")
    c.set_active_layer(evenements)
    c.set_tool(TOOL_OBJECT_RECT)
    a, b = c.map_to_widget(2 * 32 + 5, 3 * 32 + 7), c.map_to_widget(4 * 32 - 3, 5 * 32 - 2)
    QTest.mousePress(c, Qt.MouseButton.LeftButton, pos=a.toPoint())
    QTest.mouseMove(c, b.toPoint())
    QTest.mouseRelease(c, Qt.MouseButton.LeftButton, pos=b.toPoint())
    obj = c._doc.layers[evenements].objects[-1]
    # Aimanté aux cases de la carte (32 × 32 dans l'espace des objets).
    assert (obj.x, obj.y, obj.width, obj.height) == (64, 96, 64, 64)
    assert not c.grab().isNull()


def test_tilemaped_terrains_en_isometrique(app, cartes, tmp_path):
    from orvyx.editor.ui.tabs.tilemap_editor.tilemap_canvas import TOOL_TERRAIN
    root, _ = core_project.create_project("Iso", tmp_path, view="isometric")
    c = _ouvrir_carte(cartes, root / iso_template.MAP_FILE)
    c.zoom_fit()
    jeu = c._doc.tilesets[0]
    ensemble = corner_set("Chemin", 16, 8, "Herbe", "Terre")
    ensemble.tiles[0] = full_wangid(CORNER, 1)
    c.set_active_layer(0)
    c.set_terrain(jeu, ensemble, 2)
    c.set_tool(TOOL_TERRAIN)
    avant = {(i, j): c._doc.layer_at(0).get(i, j) for i in range(16) for j in range(16)}
    QTest.mouseClick(c, Qt.MouseButton.LeftButton, pos=_point_case(c, 6, 9))
    changees = {k for k, v in avant.items() if c._doc.layer_at(0).get(*k) != v}
    assert (6, 9) in changees                                 # la case cliquée et ses voisines
    assert all(abs(i - 6) <= 1 and abs(j - 9) <= 1 for i, j in changees)


def test_la_carte_reste_identique_pour_tiled(tmp_path):
    root, _ = core_project.create_project("Iso", tmp_path, view="isometric")
    path = root / iso_template.MAP_FILE
    brut = json.loads(path.read_text(encoding="utf-8"))
    assert brut["orientation"] == "isometric" and brut["tilewidth"] == 64
    copie = tmp_path / "copie.tmj"
    TilemapDocument.load_file(path).save(copie)
    assert json.loads(copie.read_text(encoding="utf-8")) == brut


def test_nouvelle_carte_isometrique(app):
    from orvyx.editor.ui.tabs.tilemap_editor.tilemap_editor_tab import NewMapDialog
    d = NewMapDialog(tile_size=32, orientation="isometric")
    data = d.get_data()
    assert data["orientation"] == "isometric"
    assert (data["tile_width"], data["tile_height"]) == (64, 32)
    d.deleteLater()


def test_scened_carte_et_entites_en_isometrique(app, scenes, tmp_path):
    root, _ = core_project.create_project("Iso", tmp_path, template="Top-down", view="isometric")
    app.project_manager.open(str(root))
    scenes._load_scene(str(root / "scenes" / "main.scene"))
    QApplication.processEvents()
    canvas = scenes._canvas
    canvas._fit_scene()
    p = canvas.projection
    assert p is not None and (p.tile_width, p.tile_height) == (64, 32)
    # Le monde reste l'espace de la carte : l'écran et le monde se répondent.
    point = canvas.world_to_screen(100, 60)
    assert (canvas.screen_to_world(point.x(), point.y()).toTuple()
            == pytest.approx((100, 60)))
    # Aimant : au centre des cases de la carte.
    canvas._snap_to_grid = True
    assert canvas._snap(70, 100) == (80, 112)
    # Le héros : glissé vers une autre case, il se pose au centre de celle-ci.
    heros = next(e for e in scenes._doc.all_entities() if e.name == "Player")
    depart = canvas.world_to_screen(heros.x, heros.y)
    arrivee = canvas.world_to_screen(heros.x + 64, heros.y + 32)
    pres = QPointF(depart.x(), depart.y() - 4)                # sur son image (ses pieds sont en bas)
    assert canvas._entity_at_screen(pres) is heros
    QTest.mousePress(canvas, Qt.MouseButton.LeftButton, pos=pres.toPoint())
    QTest.mouseMove(canvas, QPoint(round(arrivee.x()), round(arrivee.y() - 4)))
    QTest.mouseRelease(canvas, Qt.MouseButton.LeftButton,
                       pos=QPoint(round(arrivee.x()), round(arrivee.y() - 4)))
    assert (heros.x % 32, heros.y % 32) == (16, 16)
    assert (heros.x, heros.y) == pytest.approx((iso_template.MAP_SIZE * 16 + 16 + 64,
                                                iso_template.MAP_SIZE * 16 + 16 + 32), abs=0.5)
    assert not canvas.grab().isNull()


def test_scened_pose_l_image_selon_ses_pieds(app, scenes, tmp_path):
    """Réglage « pieds » du Sprite : ScenEd descend l'image comme le jeu."""
    root, _ = core_project.create_project("Iso", tmp_path, template="Top-down", view="isometric")
    app.project_manager.open(str(root))
    scenes._load_scene(str(root / "scenes" / "main.scene"))
    QApplication.processEvents()
    canvas = scenes._canvas
    heros = next(e for e in scenes._doc.all_entities() if e.name == "Player")
    avant = canvas._entity_screen_rect(heros)
    heros.get_component("Sprite").props["foot"] = 10.0
    apres = canvas._entity_screen_rect(heros)
    assert apres.x() == avant.x()
    assert apres.y() == pytest.approx(avant.y() + 10.0 * canvas._zoom)


# ── Le critère ────────────────────────────────────────────────────────────────

def test_critere_du_lanceur_au_jeu_sans_tiled(app, cartes, scenes, tmp_path):
    """Lanceur → carte peinte → porte → héros placé → le jeu se lance et la
    porte mène à la maison."""
    from orvyx.editor.ui.launcher.project_launcher import ProjectLauncher
    from orvyx.editor.ui.tabs.tilemap_editor.object_tools import TOOL_OBJECT_RECT
    from orvyx.editor.ui.tabs.tilemap_editor.tilemap_canvas import TOOL_PENCIL

    launcher = ProjectLauncher(app)
    launcher.show_create()
    form = launcher.form
    form.name_input.setText("Jardin")
    form.path_input.setText(str(tmp_path))
    form.select_template("Top-down")
    form.select_view("isometric")
    launcher.create_project()
    root = tmp_path / "Jardin"
    assert app.project_manager.is_open and app.project_manager.root == root
    # Une deuxième scène, où mène la porte.
    maison = SceneDocument.blank(name="maison", width=640, height=360)
    maison.save(root / "scenes" / "maison.scene")

    # TileMapEd : un chemin d'eau peint, puis une porte dans « Événements ».
    c = _ouvrir_carte(cartes, root / iso_template.MAP_FILE)
    c.zoom_fit()
    c.set_active_layer(0)
    c.set_tool(TOOL_PENCIL)
    c.set_gid(iso_template.SAND)
    QTest.mouseClick(c, Qt.MouseButton.LeftButton, pos=_point_case(c, 1, 1))
    evenements = next(i for i, calque in enumerate(c._doc.layers) if calque.name == "Événements")
    c.set_active_layer(evenements)
    c.set_tool(TOOL_OBJECT_RECT)
    a, b = c.map_to_widget(6 * 32 + 2, 6 * 32 + 2), c.map_to_widget(7 * 32 - 2, 7 * 32 - 2)
    QTest.mousePress(c, Qt.MouseButton.LeftButton, pos=a.toPoint())
    QTest.mouseMove(c, b.toPoint())
    QTest.mouseRelease(c, Qt.MouseButton.LeftButton, pos=b.toPoint())
    porte = c._doc.layers[evenements].objects[-1]
    assert (porte.x, porte.y, porte.width, porte.height) == (192, 192, 32, 32)
    porte.name = "Porte"
    porte.properties["cible"] = "scenes/maison.scene"
    cartes.save_document()
    relue = TilemapDocument.load_file(root / iso_template.MAP_FILE)
    assert relue.orientation == "isometric" and relue.layer_at(0).get(1, 1) == iso_template.SAND

    # ScenEd : le héros posé sur la case (3, 3), à l'écart des pierres.
    scenes._load_scene(str(root / "scenes" / "main.scene"))
    QApplication.processEvents()
    canvas = scenes._canvas
    canvas._fit_scene()
    canvas._snap_to_grid = True
    heros = next(e for e in scenes._doc.all_entities() if e.name == "Player")
    depart = canvas.world_to_screen(heros.x, heros.y)
    arrivee = canvas.world_to_screen(3 * 32 + 10, 3 * 32 + 20)
    QTest.mousePress(canvas, Qt.MouseButton.LeftButton,
                     pos=QPoint(round(depart.x()), round(depart.y() - 4)))
    QTest.mouseMove(canvas, QPoint(round(arrivee.x()), round(arrivee.y() - 4)))
    QTest.mouseRelease(canvas, Qt.MouseButton.LeftButton,
                       pos=QPoint(round(arrivee.x()), round(arrivee.y() - 4)))
    assert (heros.x, heros.y) == pytest.approx((3 * 32 + 16, 3 * 32 + 16), abs=0.5)
    scenes.save_document()

    # Le jeu : le héros descend (bas de l'écran : la diagonale de la carte)
    # et passe la porte.
    manifeste = core_project.find_project_file(root)
    data = json.loads(manifeste.read_text())
    data["engine"]["title_screen"] = False
    manifeste.write_text(json.dumps(data))
    engine = Engine(Project.load(str(root)))
    engine.start()
    assert engine.world.projection is not None
    joueur = next(e for e in engine.scene.all_entities() if e.name == "Player")
    assert (joueur.x, joueur.y) == pytest.approx((3 * 32 + 16, 3 * 32 + 16))
    engine.input.on_key_press(key.DOWN, 0)
    for _ in range(120):
        engine.update(1 / 60)
        if engine.level.pending is not None or engine.scene_path.name == "maison.scene":
            break
    engine.input.on_key_release(key.DOWN, 0)
    arrive = engine.level.pending is not None or engine.scene_path.name == "maison.scene"
    assert arrive, (joueur.x, joueur.y)
