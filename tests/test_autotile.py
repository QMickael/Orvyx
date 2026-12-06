"""Tuiles automatiques (Sprint 11, ticket 11.6) : ensembles de terrains au
format de Tiled (wang sets), pinceau qui choisit la tuile selon les voisines,
panneau « Terrains » de TileMapEd ; critère : un chemin et une rivière peints
dans la démo placent seuls bords et coins, et la carte garde ses tuiles pour Tiled."""

import json
import shutil
from pathlib import Path

import pytest

from orvyx.core.autotile import (
    CORNER, MIXED, WangColor, WangSet, corner_set, corner_template, corner_wangid, full_wangid,
    terrain_changes,
)
from orvyx.core.tilemap import TilemapDocument, TilesetRef

DEMO = Path.home() / "Bureau" / "demo_rpg"
TL, TR, BR, BL = 1, 2, 4, 8


def _mask(wangid, terrain=2):
    """Masque des coins de terrain d'un identifiant (1 haut-gauche, 2 haut-droit…)."""
    return sum(bit for pos, bit in ((7, TL), (1, TR), (3, BR), (5, BL)) if wangid[pos] == terrain)


def _set():
    """Ensemble 16 tuiles sur un jeu de 8 colonnes, bloc à la tuile 16 ; tuile 0 : herbe pleine."""
    ws = corner_set("Chemin", 16, 8, "Herbe", "Terre")
    ws.tiles[0] = full_wangid(CORNER, 1)
    return ws


def _grid(w, h, fill=0):
    return {(x, y): fill for x in range(w) for y in range(h)}


def _paint(grid, w, h, ws, cells, color):
    changes = terrain_changes(lambda x, y: grid.get((x, y)), w, h, ws, cells, color)
    grid.update(changes)
    return changes


def _coherent(grid, w, h, ws, zone=None):
    """Deux cases voisines de l'ensemble (dans ``zone``) ont les mêmes terrains à leurs coins communs."""
    for (x, y), local in grid.items():
        if zone is not None and not ((x, y) in zone and (x + 1, y) in zone and (x, y + 1) in zone):
            continue
        a = ws.wangid(local)
        right, below = ws.wangid(grid.get((x + 1, y), -1)), ws.wangid(grid.get((x, y + 1), -1))
        if a and right and (a[1], a[3]) != (right[7], right[5]):
            return False
        if a and below and (a[5], a[3]) != (below[7], below[1]):
            return False
    return True


# ── Ensembles et modèle ─────────────────────────────────────────────────────

def test_modele_16_tuiles():
    tiles = corner_template(16, 8)
    assert len(tiles) == 16
    assert tiles[16] == corner_wangid(0, 1, 2) == (0, 1, 0, 1, 0, 1, 0, 1)
    assert tiles[16 + 3 * 8 + 3] == (0, 2, 0, 2, 0, 2, 0, 2)                # masque 15 : tout terrain
    assert _mask(tiles[16 + 1]) == TL and _mask(tiles[16 + 8 + 1]) == TL | BR   # masques 1 et 5
    ws = _set()
    assert ws.best_tiles(full_wangid(CORNER, 2)) == [16 + 27]
    assert ws.best_tiles(full_wangid(CORNER, 1)) == [0, 16]


def test_un_coup_de_pinceau_place_bords_et_coins():
    ws, grid = _set(), _grid(5, 5)
    changes = _paint(grid, 5, 5, ws, [(2, 2)], 2)
    assert len(changes) == 9                                                # la case et ses 8 voisines
    attendu = {(1, 1): BR, (2, 1): BL | BR, (3, 1): BL, (1, 2): TR | BR, (2, 2): 15,
               (3, 2): TL | BL, (1, 3): TR, (2, 3): TL | TR, (3, 3): TL}
    assert {cell: _mask(ws.wangid(grid[cell])) for cell in attendu} == attendu
    assert _coherent(grid, 5, 5, ws)
    _paint(grid, 5, 5, ws, [(2, 2)], 1)                                     # l'herbe efface
    assert all(_mask(ws.wangid(v)) == 0 for v in grid.values())


def test_chemin_et_cases_etrangeres():
    ws, grid = _set(), _grid(8, 6)
    grid[(5, 1)] = 99                                                       # une autre tuile (un pont)
    for x in range(1, 7):
        _paint(grid, 8, 6, ws, [(x, 2)], 2)
    _paint(grid, 8, 6, ws, [(6, 3), (6, 4)], 2)
    assert grid[(5, 1)] == 99                                               # pas touchée
    assert _coherent(grid, 8, 6, ws)
    assert all(_mask(ws.wangid(grid[(x, 2)])) == 15 for x in range(1, 7))
    assert _mask(ws.wangid(grid[(3, 1)])) == BL | BR                        # bord du haut
    assert _mask(ws.wangid(grid[(7, 5)])) == TL                             # coin en bas à droite
    assert _paint(grid, 8, 6, ws, [(3, 2)], 2) == {}                       # déjà en place : rien


def test_ensemble_mixte_case_par_case():
    # 2 terrains, bords et coins : les voisines prennent le terrain aux positions communes.
    ws = WangSet("Blob", MIXED, [WangColor("Herbe"), WangColor("Terre")])
    import itertools
    for local, ids in enumerate(itertools.product((1, 2), repeat=8)):
        ws.tiles[local] = ids
    grid = _grid(6, 6, ws.best_tiles((1,) * 8)[0])
    for cell in ((1, 1), (2, 1), (3, 1), (1, 2), (2, 2), (3, 2), (1, 3), (2, 3), (3, 3)):
        _paint(grid, 6, 6, ws, [cell], 2)
    assert all(ws.wangid(grid[(x, y)]) == (2,) * 8 for x in (1, 2, 3) for y in (1, 2, 3))
    assert ws.wangid(grid[(2, 0)]) == (1, 1, 1, 2, 2, 2, 1, 1)              # au-dessus : le bas
    assert ws.wangid(grid[(0, 0)]) == (1, 1, 1, 2, 1, 1, 1, 1)              # en diagonale : un coin
    assert ws.wangid(grid[(4, 4)]) == (1, 1, 1, 1, 1, 1, 1, 2)
    assert ws.wangid(grid[(5, 5)]) == (1,) * 8                              # plus loin : rien


def test_format_tiled_aller_retour():
    raw = {"firstgid": 1, "name": "v", "image": "v.png", "tilewidth": 16, "tileheight": 16,
           "imagewidth": 128, "imageheight": 96, "margin": 0, "spacing": 0,
           "tiles": [{"id": 3, "probability": 0.5}], "transformations": {"hflip": True},
           "wangsets": [{"name": "Chemin", "type": "corner", "tile": 43, "class": "sol",
                         "colors": [{"name": "Herbe", "color": "#00ff00", "tile": 0, "probability": 1,
                                     "class": ""}],
                         "wangtiles": [{"tileid": 0, "wangid": [0, 1, 0, 1, 0, 1, 0, 1]},
                                       {"tileid": 9, "wangid": [1, 2]}]}]}
    ts = TilesetRef.from_tiled(raw)
    assert ts.tile_count == 48 and ts.wangsets[0].tiles == {0: (0, 1, 0, 1, 0, 1, 0, 1)}
    out = ts.to_tiled()
    assert out["tiles"] == raw["tiles"] and out["transformations"] == {"hflip": True}
    assert out["wangsets"][0]["class"] == "sol" and out["wangsets"][0]["colors"][0]["class"] == ""
    assert TilesetRef.from_tiled(out).to_tiled() == out
    assert "wangsets" not in TilesetRef.from_tiled({"name": "x"}).to_tiled()


def test_document_peint_annule_et_enregistre(tmp_path):
    doc = TilemapDocument(6, 6, 16, 16)
    ts = TilesetRef(1, "v", "v.png", image_width=128, image_height=96)
    doc.add_tileset(ts)
    layer = doc.layers[0] if doc.layers else doc.add_tile_layer("Sol")
    for y in range(6):
        for x in range(6):
            layer.set(x, y, 1)                                              # herbe (tuile 0)
    ws = _set()
    doc.add_wangset(ts, ws)
    index = doc.layers.index(layer)
    posees = doc.paint_terrain(index, [(2, 2)], ts, ws, 2)
    assert len(posees) == 9 and layer.get(2, 2) == 1 + 16 + 27
    doc.undo()
    assert layer.get(2, 2) == 1 and layer.get(1, 1) == 1                   # une seule annulation
    doc.redo()
    assert layer.get(2, 2) == 44
    doc.set_wangtile(ws, 5, full_wangid(CORNER, 2))
    doc.undo()
    assert 5 not in ws.tiles
    doc.save(tmp_path / "c.tmj")
    relu = TilemapDocument.load(tmp_path / "c.tmj")
    assert relu.tilesets[0].wangsets[0].tiles == ws.tiles
    doc.remove_wangset(ts, ws)
    assert ts.wangsets == []
    doc.undo()
    assert ts.wangsets == [ws]


# ── TileMapEd ────────────────────────────────────────────────────────────────

@pytest.fixture
def qapp():
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.fixture
def demo(tmp_path):
    if not (DEMO / "maps" / "village.tmj").is_file():
        pytest.skip("démo absente (~/Bureau/demo_rpg)")
    copie = tmp_path / "demo"
    shutil.copytree(DEMO, copie, ignore=shutil.ignore_patterns("__pycache__", "saves"))
    return copie


@pytest.fixture
def editeur(qapp, tmp_path, monkeypatch):
    from orvyx.editor.app import OrvyxApp
    from orvyx.editor.backend import paths
    from orvyx.editor.ui.tabs.tilemap_editor.tilemap_editor_tab import TilemapEditorTab
    monkeypatch.setattr(paths, "SETTINGS_FILE", tmp_path / "config" / "settings.json")
    tab = TilemapEditorTab(OrvyxApp([]))
    yield tab
    tab.deleteLater()


def test_panneau_terrains(editeur, demo):
    from orvyx.editor.ui.tabs.tilemap_editor.tilemap_canvas import TOOL_TERRAIN
    editeur._load_doc(TilemapDocument.load(demo / "maps" / "maison.tmj"))
    panneau, jeux = editeur._terrains, editeur._tileset_panel
    assert panneau.objectName() == "tilemap.terrains" and panneau.set_combo.count() == 0
    assert jeux.current_tileset().tile_count == 48                         # image agrandie : relue
    jeux.select_gid(1 + 6)                                                 # colonne 6 : le bloc dépasse
    assert panneau.create_corner_set("X", "a", "b") is None
    jeux.select_gid(1 + 16)
    ws = panneau.create_corner_set("Chemin", "Herbe", "Terre")
    assert ws is not None and panneau.set_combo.count() == 1
    assert editeur._current_tool == TOOL_TERRAIN                           # le terrain devient le pinceau
    assert editeur._canvas.terrain == (jeux.current_tileset(), ws, 2)
    panneau.colors.setCurrentRow(0)
    jeux.select_gid(1)
    assert panneau.use_selected_tile() and ws.tiles[0] == full_wangid(CORNER, 1)
    editeur._on_undo()
    assert 0 not in ws.tiles
    editeur._on_undo()
    assert panneau.set_combo.count() == 0                                  # l'ensemble est annulé
    editeur._on_redo()
    assert panneau.set_combo.count() == 1
    panneau.remove_set()
    assert panneau.set_combo.count() == 0
    panneau.grab()


def test_chemin_et_riviere_dans_la_demo(editeur, demo):
    """Critère : dans la carte du village (ensembles Chemin et Rivière), un
    chemin et une rivière peints au pinceau ; bords et coins se placent
    seuls ; rouverte, la carte garde ses tuiles et ses terrains pour Tiled."""
    carte = demo / "maps" / "village.tmj"
    editeur._load_doc(TilemapDocument.load(carte))
    doc, canvas, panneau = editeur._doc, editeur._canvas, editeur._terrains
    sol = next(i for i, layer in enumerate(doc.layers) if layer.name == "Sol")
    editeur._layers_panel.set_active_layer(sol)
    noms = [w.name for w in doc.tilesets[0].wangsets]
    assert noms == ["Chemin", "Rivière"], "lancer la création des ensembles de la démo"
    avant = list(doc.layers[sol].data)

    def peindre(ensemble, cases):
        panneau.choose(noms.index(ensemble), 2)
        canvas._painted_cells.clear()
        for x, y in cases:
            canvas._apply_tool(x, y)

    chemin = [(x, 5) for x in range(3, 12)] + [(11, y) for y in range(6, 11)]       # un L
    riviere = [(x, 17) for x in range(2, 9)] + [(8, y) for y in range(18, 23)]
    peindre("Chemin", chemin)
    peindre("Rivière", riviere)
    layer, ts = doc.layers[sol], doc.tilesets[0]
    for ensemble, cases in (("Chemin", chemin), ("Rivière", riviere)):
        ws = ts.wangsets[noms.index(ensemble)]
        grille = {(x, y): (layer.get(x, y) - 1 if layer.get(x, y) else None)
                  for x in range(layer.width) for y in range(layer.height)}
        assert all(ws.wangid(grille[c]) == full_wangid(CORNER, 2) for c in cases)   # plein
        x, y = cases[1]
        assert _mask(ws.wangid(grille[(x, y - 1)])) == BL | BR                      # bord au-dessus
        zone = {(x + dx, y + dy) for x, y in cases for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
        assert _coherent(grille, layer.width, layer.height, ws, zone)
    assert _mask(ts.wangsets[0].wangid(layer.get(12, 11) - 1)) == TL               # coin du bout
    assert _mask(ts.wangsets[1].wangid(layer.get(1, 16) - 1)) == BR                # coin de départ
    changees = sum(1 for a, b in zip(avant, layer.data) if a != b)
    assert changees > len(chemin) + len(riviere)                                    # voisines aussi
    assert doc.can_undo
    doc.save(carte)
    brut = json.loads(carte.read_text(encoding="utf-8"))
    jeu = brut["tilesets"][0]
    assert jeu["tilecount"] == 48 and jeu["imageheight"] == 96
    assert [w["name"] for w in jeu["wangsets"]] == ["Chemin", "Rivière"]
    assert all(w["type"] == "corner" and len(w["wangtiles"]) == 19 for w in jeu["wangsets"])
    sol_brut = next(lay for lay in brut["layers"] if lay["name"] == "Sol")
    assert sol_brut["data"] == layer.data
    assert max(sol_brut["data"]) <= 48                                              # tuiles connues de Tiled
    relu = TilemapDocument.load(carte)
    assert relu.tilesets[0].to_tiled() == ts.to_tiled()
