"""Isométrique : confort (suite du ticket 11.13).

Export PNG complet, cadre de caméra de ScenEd borné comme en jeu, tuiles
solides (collisions portées par les tuiles), décor estompé devant le joueur,
ombre au sol.
"""

import json

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QPainter, QPixmap  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402
from pyglet.window import key  # noqa: E402

from orvyx.core import iso_template, solid_tiles  # noqa: E402
from orvyx.core import project as core_project  # noqa: E402
from orvyx.core.isometric import MapGeometry  # noqa: E402
from orvyx.core.scene import SceneDocument  # noqa: E402
from orvyx.core.tilemap import TilemapDocument  # noqa: E402
from orvyx.runtime.engine import Engine  # noqa: E402
from orvyx.runtime.managers.physics import SOLID_TILE_NAME  # noqa: E402
from orvyx.runtime.managers.world import FADE_OPACITY  # noqa: E402
from orvyx.runtime.project import Project  # noqa: E402


# ── Tuiles solides : le module pur ────────────────────────────────────────────

def test_proprietes_de_tuile_au_format_de_tiled():
    doc = iso_template.build_map()
    sol, decor = doc.tilesets[:2]
    assert solid_tiles.solidity(sol, iso_template.WATER - 1) == 1.0
    assert solid_tiles.solidity(sol, iso_template.GRASS - 1) == 0.0
    assert solid_tiles.solidity(decor, 0) == iso_template.TRUNK
    brut = decor.to_tiled()["tiles"]
    assert {"name": "solide", "type": "float", "value": 0.4} in brut[0]["properties"]
    # Les autres réglages d'une tuile (Tiled) sont gardés ; plus rien : retirée.
    decor.extra["tiles"][0]["animation"] = [{"tileid": 0, "duration": 100}]
    solid_tiles.set_solidity(decor, 0, 0.0)
    assert decor.extra["tiles"][0] == {"id": 0, "animation": [{"tileid": 0, "duration": 100}]}
    solid_tiles.set_solidity(decor, 1, 0.0)
    assert [t["id"] for t in decor.extra["tiles"]] == [0]
    # « solid » (anglais), une chaîne, un booléen : lus aussi.
    decor.extra["tiles"].append({"id": 1, "properties": [{"name": "solid", "type": "string",
                                                          "value": "0,5"}]})
    assert solid_tiles.solidity(decor, 1) == 0.5
    decor.extra["tiles"][-1]["properties"] = {"solid": True}
    assert solid_tiles.solidity(decor, 1) == 1.0


def test_murs_des_tuiles_solides():
    doc = TilemapDocument(6, 4, 64, 32)
    doc.orientation = "isometric"
    for ts in iso_template.build_map().tilesets:
        doc.add_tileset(ts)
    sol = doc.layers[0]
    for i in (1, 2, 3):
        sol.set(i, 1, iso_template.WATER)                    # trois cases pleines voisines
    sol.set(5, 3, iso_template.WATER)
    decor = doc.add_tile_layer("Décor")
    decor.set(0, 3, iso_template.TREE)                        # un tronc
    murs = solid_tiles.solid_rects(doc)
    assert (32, 32, 96, 32) in murs                           # une seule boîte pour la rangée
    assert (160, 96, 32, 32) in murs
    cote = 32 * iso_template.TRUNK
    assert (16 - cote / 2, 96 + 16 - cote / 2, cote, cote) == pytest.approx(
        next(r for r in murs if r[2] < 32))
    decor.visible = False                                     # calque masqué : pas de mur
    assert len(solid_tiles.solid_rects(doc)) == 2
    # Orthogonal : la case est un rectangle de tuile.
    ortho = TilemapDocument(4, 4, 16, 16)
    ortho.add_tileset(doc.tilesets[0])
    ortho.layers[0].set(2, 1, iso_template.WATER)
    assert solid_tiles.solid_rects(ortho) == [(32, 16, 16, 16)]


def test_rendre_une_tuile_solide_s_annule():
    doc = iso_template.build_map()
    sol = doc.tilesets[0]
    doc.set_tile_solidity(sol, iso_template.SAND - 1, 0.6)
    assert solid_tiles.solidity(sol, iso_template.SAND - 1) == 0.6 and doc.modified
    doc.undo()
    assert solid_tiles.solidity(sol, iso_template.SAND - 1) == 0.0
    doc.redo()
    assert solid_tiles.solidity(sol, iso_template.SAND - 1) == 0.6


def test_la_carte_reste_identique_pour_tiled(tmp_path):
    root, _ = core_project.create_project("Iso", tmp_path, view="isometric")
    path = root / iso_template.MAP_FILE
    brut = json.loads(path.read_text(encoding="utf-8"))
    assert any(t.get("properties") for ts in brut["tilesets"] for t in ts.get("tiles", []))
    TilemapDocument.load_file(path).save(tmp_path / "copie.tmj")
    assert json.loads((tmp_path / "copie.tmj").read_text(encoding="utf-8")) == brut


# ── Le jeu ───────────────────────────────────────────────────────────────────

def _projet(tmp_path, heros):
    """Projet RPG isométrique, le héros (et sa caméra) placé en ``heros``."""
    root, _ = core_project.create_project("Iso", tmp_path, template="RPG", view="isometric")
    manifeste = core_project.find_project_file(root)
    data = json.loads(manifeste.read_text())
    data["engine"]["title_screen"] = False
    manifeste.write_text(json.dumps(data))
    scene = SceneDocument.load(root / "scenes" / "main.scene")
    joueur = next(e for e in scene.all_entities() if e.name == "Player")
    dx, dy = heros[0] - joueur.x, heros[1] - joueur.y
    for e in (joueur, *joueur.children):
        e.x, e.y = e.x + dx, e.y + dy
    scene.save(root / "scenes" / "main.scene")
    return root


def _engine(root):
    engine = Engine(Project.load(str(root)))
    engine.start()
    return engine


def _tick(engine, secondes):
    for _ in range(round(secondes * 60)):
        engine.update(1 / 60)


def _joueur(engine):
    return engine.entities.player


def test_les_tuiles_solides_bloquent_le_heros(tmp_path):
    """Les pierres (10, 9) et (10, 10) : un mur, sans objet dessiné dessous."""
    engine = _engine(_projet(tmp_path, (8 * 32 + 16, 9 * 32 + 32)))
    murs = [c for c in engine.physics.map_collidables if c.name == SOLID_TILE_NAME]
    assert len(murs) == len(solid_tiles.solid_rects(engine.world.maps[0].document))
    heros = _joueur(engine).entity
    _joueur(engine).iso_axes = True                       # droite : l'axe x de la carte
    engine.input.on_key_press(key.RIGHT, 0)
    _tick(engine, 1.5)
    assert heros.x < 10 * 32                                # arrêté devant la pierre
    assert heros.x > 9 * 32


def test_le_decor_s_estompe_devant_le_heros(tmp_path):
    # Juste derrière l'arbre (3, 4) : son image le cache.
    engine = _engine(_projet(tmp_path, (3 * 32 + 10, 4 * 32 + 2)))
    x, y, _, _ = engine.render.projection.tile_image_rect(3, 4, 64, 96)
    arbre = next(d for d, _, _ in engine.world.faders if (d.x, d.y) == (x, y))
    _tick(engine, 0.5)
    assert arbre.opacity == pytest.approx(FADE_OPACITY)
    # Le héros s'éloigne (vers le haut de l'écran) : l'arbre revient.
    engine.input.on_key_press(key.UP, 0)
    _tick(engine, 2.0)
    engine.input.on_key_release(key.UP, 0)
    _tick(engine, 0.5)
    assert arbre.opacity == pytest.approx(1.0)
    # Le sol ne s'estompe jamais.
    assert all(d.layer >= 1000 for d, _, _ in engine.world.faders)


def test_estomper_se_coupe_par_calque(tmp_path):
    root = _projet(tmp_path, (3 * 32 + 10, 4 * 32 + 2))
    path = root / iso_template.MAP_FILE
    doc = TilemapDocument.load_file(path)
    for calque in doc.layers[1:3]:                           # l'estrade et le décor
        calque.properties = [{"name": "estomper", "type": "bool", "value": False}]
    doc.save(path)
    engine = _engine(root)
    assert engine.world.faders == []


def test_ombre_au_sol_en_isometrique(tmp_path):
    engine = _engine(_projet(tmp_path, (200, 200)))
    acteur = _joueur(engine)
    assert acteur.shadow is not None
    engine.input.on_key_press(key.DOWN, 0)
    _tick(engine, 0.3)
    assert (acteur.shadow.x, acteur.shadow.y) == (acteur.entity.x, acteur.entity.y)
    assert acteur.shadow.layer < acteur.drawable.layer


def test_pas_d_ombre_en_orthogonal(tmp_path):
    root, _ = core_project.create_project("Ortho", tmp_path, template="Top-down")
    manifeste = core_project.find_project_file(root)
    data = json.loads(manifeste.read_text())
    data["engine"]["title_screen"] = False
    manifeste.write_text(json.dumps(data))
    engine = _engine(root)
    assert all(a.shadow is None for a in engine.entities.actors)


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


def _ouvrir(tab, path):
    doc = TilemapDocument.load_file(path)
    doc.file_path = str(path)
    tab._load_doc(doc)
    QApplication.processEvents()
    return doc


def test_export_png_avec_les_tuiles_hautes(app, cartes, tmp_path):
    root, _ = core_project.create_project("Iso", tmp_path, view="isometric")
    doc = _ouvrir(cartes, root / iso_template.MAP_FILE)
    doc.layers[1].set(0, 0, iso_template.TREE)              # un arbre sur la première case
    geo = MapGeometry.of(doc)
    assert geo.top == iso_template.DECOR_H - iso_template.TILE_H
    assert cartes._canvas.export_size() == (1024, 512 + 64)
    pm = QPixmap(*cartes._canvas.export_size())
    pm.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pm)
    cartes._canvas.render_map(painter)
    painter.end()
    image = pm.toImage()
    # Le haut de l'arbre, au-dessus du losange de la carte, est dans l'image.
    x0 = int(geo.origin_x)
    assert any(image.pixelColor(x, y).alpha() > 0 for x in range(x0 - 20, x0 + 20) for y in range(10, 60))


def test_tuile_solide_dans_le_panneau(app, cartes, tmp_path):
    root, _ = core_project.create_project("Iso", tmp_path, view="isometric")
    doc = _ouvrir(cartes, root / iso_template.MAP_FILE)
    panneau = cartes._tileset_panel
    panneau.select_gid(iso_template.SAND)
    assert panneau.solid_check.isEnabled() and not panneau.solid_check.isChecked()
    panneau.solid_check.setChecked(True)                    # toute la case
    sable = doc.tilesets[0]
    assert solid_tiles.solidity(sable, iso_template.SAND - 1) == 1.0
    panneau.solid_size.setValue(50)
    assert solid_tiles.solidity(sable, iso_template.SAND - 1) == 0.5
    cartes._on_undo()                                       # 100 %
    assert panneau.solid_size.value() == 100 and panneau.solid_check.isChecked()
    cartes._on_undo()
    assert not panneau.solid_check.isChecked()
    panneau.select_gid(iso_template.WATER)                  # l'eau du modèle : solide
    assert panneau.solid_check.isChecked() and panneau.solid_size.value() == 100
    assert not cartes._canvas.grab().isNull() and not panneau.grab().isNull()


def test_cadre_de_camera_borne_comme_en_jeu(app, tmp_path):
    from orvyx.editor.ui.tabs.scene_editor.scene_editor_tab import SceneEditorTab
    root = _projet(tmp_path, (20, 20))                     # dans le coin du haut de la carte
    app.project_manager.open(str(root))
    tab = SceneEditorTab(app)
    tab.resize(1000, 700)
    tab.show()
    tab._load_scene(str(root / "scenes" / "main.scene"))
    QApplication.processEvents()
    canvas = tab._canvas
    canvas._fit_scene()
    camera = next(e for e in tab._doc.all_entities() if e.has_component("Camera"))
    cadre = canvas._camera_frame(camera)
    limites = canvas._iso_camera_bounds()
    haut_gauche = canvas.display_to_screen(limites.x(), limites.y())
    assert cadre.top() == pytest.approx(haut_gauche.y(), abs=0.5)   # gardé dans la carte
    assert cadre.center() != canvas.world_to_screen(camera.x, camera.y)
    tab.deleteLater()
