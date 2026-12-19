"""Isométrique : estrades et escaliers (suite du ticket 11.13).

Le modèle isométrique a une estrade de niveau 1 (cases (1..3, 0..2)) et son
escalier en (4, 1), qui monte vers le x décroissant.
"""

import pytest

pytest.importorskip("PySide6")

from pyglet.window import key  # noqa: E402

from orvyx.core import iso_template  # noqa: E402
from orvyx.core.levels import LevelMap, layer_level  # noqa: E402
from orvyx.core.tilemap import TileLayer  # noqa: E402
from orvyx.runtime import pathfinding  # noqa: E402

from test_isometrique_confort import _engine, _joueur, _projet, _tick  # noqa: E402

TH = iso_template.TILE_H


# ── Le module pur ─────────────────────────────────────────────────────────────

def test_etages_du_modele():
    doc = iso_template.build_map()
    assert [layer_level(c) for c in doc.layers if isinstance(c, TileLayer)] == [0, 1, 0]
    niveaux = LevelMap(doc)
    assert niveaux.active and niveaux.height == TH and niveaux.top == 2
    assert niveaux.floor(2, 1) == 2 and niveaux.floor(4, 1) == 1 and niveaux.floor(8, 8) == 0
    # Du sol : ni l'estrade ; de l'estrade : ni le sol ; l'escalier mène aux deux.
    assert (2, 1) in niveaux.blocked(0) and (4, 1) not in niveaux.blocked(0)
    assert (8, 8) in niveaux.blocked(2) and (4, 1) not in niveaux.blocked(2)
    assert niveaux.blocked(1) == []
    murs = niveaux.blocked_rects(0)
    assert (TH, 0, 3 * TH, TH) in murs                       # une rangée de l'estrade, d'un bloc
    # Sur l'escalier, on monte en allant vers l'estrade.
    assert niveaux.lift(4.9 * TH, 1.5 * TH, 1) == pytest.approx(0.1 * TH)
    assert niveaux.lift(4.1 * TH, 1.5 * TH, 1) == pytest.approx(0.9 * TH)
    assert niveaux.lift(2.5 * TH, 1.5 * TH, 2) == TH
    assert niveaux.next_floor(2.5 * TH, 1.5 * TH, 0) == 0     # pas de saut du sol à l'estrade
    assert niveaux.next_floor(4.5 * TH, 1.5 * TH, 0) == 1


def test_sans_niveau_rien_ne_change():
    doc = iso_template.build_map()
    doc.layers[1].properties = []
    for calque in doc.layers:
        if isinstance(calque, TileLayer):
            calque.data = [0 if g == iso_template.STAIRS else g for g in calque.data]
    assert not LevelMap(doc).active


def test_grille_a_etages():
    grille = pathfinding.Grid(0, 0, 10, 4, 1, [False] * 4, [0, 0, 2, 2])
    assert pathfinding.find_path(grille, (5, 5), (35, 5)) is None    # une marche trop haute
    grille.floors = [0, 1, 2, 2]                                       # un escalier
    assert pathfinding.find_path(grille, (5, 5), (35, 5)) is not None


# ── En jeu ────────────────────────────────────────────────────────────────────

def _marcher(engine, touche, secondes):
    heros = _joueur(engine)
    heros.iso_axes = True                                     # gauche : le x décroissant de la carte
    engine.input.on_key_press(touche, 0)
    _tick(engine, secondes)
    engine.input.on_key_release(touche, 0)
    _tick(engine, 0.1)
    return heros


def test_le_bord_de_l_estrade_est_un_mur(tmp_path):
    engine = _engine(_projet(tmp_path, (5.5 * TH, 2.5 * TH)))   # devant l'estrade, sans escalier
    assert engine.world.has_levels
    heros = _marcher(engine, key.LEFT, 1.5)
    assert 4 * TH < heros.entity.x < 4.5 * TH
    assert engine.world.floor_of(heros.entity) == 0 and heros.drawable.lift == 0


def test_monter_par_l_escalier(tmp_path):
    engine = _engine(_projet(tmp_path, (5.5 * TH, 1.5 * TH)))   # au pied de l'escalier
    heros = _marcher(engine, key.LEFT, 0.5)
    assert 4 * TH < heros.entity.x < 5 * TH                    # sur l'escalier, à mi-hauteur
    assert engine.world.floor_of(heros.entity) == 1 and 0 < heros.drawable.lift < TH
    heros = _marcher(engine, key.LEFT, 2.0)
    assert engine.world.floor_of(heros.entity) == 2 and heros.drawable.lift == TH
    assert TH < heros.entity.x < 1.5 * TH                       # arrêté au bord de l'estrade
    # Le bloc sous ses pieds passe derrière lui.
    sous = [d for d, (x, y, w, h), _, etage in engine.world.footprints
            if etage == 2 and x <= heros.entity.x < x + w and y <= heros.entity.y < y + h]
    assert sous and sous[0].layer < heros.drawable.layer
    # Et il redescend.
    heros = _marcher(engine, key.RIGHT, 2.0)
    assert engine.world.floor_of(heros.entity) == 0 and heros.drawable.lift == 0
    assert heros.entity.x > 5 * TH


def test_une_teleportation_change_d_etage(tmp_path):
    engine = _engine(_projet(tmp_path, (6.5 * TH, 4.5 * TH)))
    heros = _joueur(engine)
    heros.entity.x, heros.entity.y = 2.5 * TH, 1.5 * TH        # une porte, un script
    _tick(engine, 0.2)
    assert engine.world.floor_of(heros.entity) == 2
    assert heros.entity.x == pytest.approx(2.5 * TH, abs=0.5)  # pas repoussé hors de l'estrade


def test_un_clic_sur_l_estrade_passe_par_l_escalier(tmp_path):
    engine = _engine(_projet(tmp_path, (6.5 * TH, 4.5 * TH)))
    heros = _joueur(engine)
    but = (2.5 * TH, 1.5 * TH)
    engine.input._mouse_in = engine.camera.world_to_screen(*but, lift=TH)   # le dessus de l'estrade
    engine.input._clicked_in = True
    _tick(engine, 1 / 60)
    assert heros.route and heros.route[-1] == pytest.approx(but)
    _tick(engine, 6.0)
    assert heros.entity.x == pytest.approx(but[0], abs=2.5)
    assert heros.entity.y == pytest.approx(but[1], abs=2.5)
    assert engine.world.floor_of(heros.entity) == 2


# ── TileMapEd ─────────────────────────────────────────────────────────────────

from orvyx.core import project as core_project  # noqa: E402
from orvyx.core.levels import is_stairs  # noqa: E402
from orvyx.core.tilemap import TilemapDocument  # noqa: E402

from test_isometrique_confort import _ouvrir, app, cartes  # noqa: E402, F401


def test_escalier_et_niveau_dans_tilemaped(app, cartes, tmp_path):  # noqa: F811
    root, _ = core_project.create_project("Iso", tmp_path, view="isometric")
    doc = _ouvrir(cartes, root / iso_template.MAP_FILE)
    # « Escalier » suit la tuile choisie, et se coche ou se décoche (annulable).
    tuiles = cartes._tileset_panel
    tuiles.select_gid(iso_template.STAIRS)
    cartes._on_tileset_tile_selected(iso_template.STAIRS)
    tuiles.refresh_solid()
    assert tuiles.stairs_check.isChecked()
    relief = doc.tilesets[2]
    tuiles.select_gid(iso_template.BLOCK)
    cartes._on_tileset_tile_selected(iso_template.BLOCK)
    tuiles.refresh_solid()
    assert not tuiles.stairs_check.isChecked()
    tuiles.stairs_check.setChecked(True)
    assert is_stairs(relief, iso_template.BLOCK - iso_template.BLOCK)
    cartes._on_undo()
    assert not is_stairs(relief, 0) and not tuiles.stairs_check.isChecked()
    # Le niveau d'un calque : propriété « niveau », affichée dans la liste.
    calques = cartes._layers_panel
    calques.set_level(2, 2)                                   # « Décor »
    assert layer_level(doc.layers[2]) == 2
    assert "2" in calques._items[2]._name_lbl.text()
    cartes._on_undo()
    assert layer_level(doc.layers[2]) == 0 and layer_level(doc.layers[1]) == 1
    assert calques._items[2]._name_lbl.text() == "Décor"
    doc.save(root / iso_template.MAP_FILE)
    relue = TilemapDocument.load_file(root / iso_template.MAP_FILE)
    assert [layer_level(c) for c in relue.layers if isinstance(c, TileLayer)] == [0, 1, 0]


def test_case_eau_dans_tilemaped(app, cartes, tmp_path):  # noqa: F811
    from orvyx.core.solid_tiles import is_water

    root, _ = core_project.create_project("Iso", tmp_path, view="isometric")
    doc = _ouvrir(cartes, root / iso_template.MAP_FILE)
    tuiles = cartes._tileset_panel
    tuiles.select_gid(iso_template.GRASS)
    cartes._on_tileset_tile_selected(iso_template.GRASS)
    tuiles.refresh_solid()
    sol = doc.tilesets[0]
    assert not tuiles.water_check.isChecked()
    tuiles.water_check.setChecked(True)                       # « Eau » : les bateaux y vont
    assert is_water(sol, iso_template.GRASS - 1)
    cartes._on_undo()
    assert not is_water(sol, iso_template.GRASS - 1) and not tuiles.water_check.isChecked()
