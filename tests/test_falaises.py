"""Falaises et murs hauts : le mur d'une tuile solide se prolonge sous son
dessus dessiné plus haut (propriété ``falaise``, voir :mod:`orvyx.core.solid_tiles`)."""

import pytest

pytest.importorskip("PySide6")

from orvyx.core import iso_template, solid_tiles  # noqa: E402
from orvyx.core import project as core_project  # noqa: E402
from orvyx.core.tilemap import TilemapDocument, TilesetRef  # noqa: E402

from test_isometrique_confort import _ouvrir, app, cartes  # noqa: E402, F401


def _carte(orientation="isometric", cases=()):
    """Une carte 6 × 6 (tuiles 64 × 32) : ``cases`` portent un bloc haut de 20 px."""
    doc = TilemapDocument(6, 6, 64, 32)
    doc.orientation = orientation
    doc.add_tileset(TilesetRef(1, "blocs", "blocs.png", 64, 64, image_width=128,
                               image_height=64))
    ts = doc.tilesets[-1]
    solid_tiles.set_solidity(ts, 0, 1.0)
    solid_tiles.set_cliff_height(ts, 0, 20)
    layer = doc.layers[0]
    for i, j in cases:
        layer.set(i, j, ts.first_gid)
    return doc


def test_la_propriete():
    doc = _carte()
    ts = doc.tilesets[-1]
    assert solid_tiles.cliff_height(ts, 0) == 20 and solid_tiles.cliff_height(ts, 1) == 0
    solid_tiles.set_cliff_height(ts, 0, 0)                   # retirée : la tuile garde « solide »
    assert solid_tiles.cliff_height(ts, 0) == 0 and solid_tiles.solidity(ts, 0) == 1.0


def test_prolongement_en_isometrique():
    """Un plateau de 2 × 2 cases (côté 32 dans l'espace de la carte) : le mur se
    prolonge de 20 vers le nord et l'ouest, pas entre ses cases."""
    doc = _carte(cases=((2, 2), (3, 2), (2, 3), (3, 3)))
    rects = solid_tiles.cliff_rects(doc)
    assert (64, 44, 64, 20) in rects                         # le nord, d'un seul tenant
    assert (44, 44, 20, 52) in rects                         # l'ouest du coin, avec l'angle
    assert (44, 96, 20, 32) in rects                         # l'ouest de la case du dessous
    assert len(rects) == 3
    murs = solid_tiles.solid_rects(doc)
    assert all(r in murs for r in rects)


def test_prolongement_en_orthogonal_et_tuile_non_solide():
    doc = _carte("orthogonal", cases=((1, 1),))
    assert solid_tiles.cliff_rects(doc) == [(64, 12, 64, 20)]   # seulement vers le haut
    solid_tiles.set_solidity(doc.tilesets[-1], 0, 0.0)      # plus un mur : pas de prolongement
    assert solid_tiles.cliff_rects(doc) == []


def test_reglage_dans_tilemaped(app, cartes, tmp_path):  # noqa: F811
    root, _ = core_project.create_project("Iso", tmp_path, view="isometric")
    doc = _ouvrir(cartes, root / iso_template.MAP_FILE)
    tuiles = cartes._tileset_panel
    tuiles.select_gid(iso_template.BLOCK)
    cartes._on_tileset_tile_selected(iso_template.BLOCK)
    tuiles.refresh_solid()
    ts, local = tuiles.current_tileset(), tuiles.selected_local()
    solid_tiles.set_solidity(ts, local, 0.0)
    tuiles.refresh_solid()
    assert tuiles.cliff_size.value() == 0
    tuiles.cliff_size.setValue(24)                           # la tuile devient un mur haut
    assert solid_tiles.cliff_height(ts, local) == 24
    assert solid_tiles.solidity(ts, local) == 1.0 and tuiles.solid_check.isChecked()
    cartes._on_undo()
    assert solid_tiles.cliff_height(ts, local) == 0 and tuiles.cliff_size.value() == 0
    assert doc.modified
