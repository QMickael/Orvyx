"""Terrains de 16 tuiles du modèle isométrique (suite du ticket 11.13)."""
from __future__ import annotations

from orvyx.core import iso_template, solid_tiles
from orvyx.core import project as core_project
from orvyx.core.autotile import CORNER, terrain_changes
from orvyx.core.tilemap import TilemapDocument


def _carte(tmp_path) -> TilemapDocument:
    root, _ = core_project.create_project("Iso", tmp_path, view="isometric")
    return TilemapDocument.load_file(root / iso_template.MAP_FILE)


def test_le_sol_a_deux_terrains(tmp_path):
    sol = _carte(tmp_path).tilesets[0]
    assert sol.columns == iso_template.GROUND_COLUMNS
    assert sol.tile_count == iso_template.GROUND_COUNT
    chemin, eau = sol.wangsets
    assert (chemin.name, eau.name) == ("Chemin", "Eau")
    for ensemble in (chemin, eau):
        assert ensemble.type == CORNER
        assert [c.name for c in ensemble.colors][0] == "Herbe"
        assert len(ensemble.tiles) == 18                     # 16 tuiles + les deux pleines
        assert ensemble.best_tiles((1,) * 8)[0] == iso_template.GRASS - 1


def test_la_carte_est_peinte_avec_les_terrains(tmp_path):
    carte = _carte(tmp_path)
    sol, chemin, eau = carte.layers[0], *carte.tilesets[0].wangsets
    gids = {sol.get(i, j) for i in range(16) for j in range(16)}
    assert {iso_template.GRASS, iso_template.PATH, iso_template.WATER} <= gids
    assert iso_template.SAND not in gids
    # chaque case va avec ses voisines : un coin partagé a le même terrain
    def coins(i, j):
        local = sol.get(i, j) - 1
        for ensemble in (chemin, eau):
            wangid = ensemble.wangid(local)
            if wangid and local not in (iso_template.GRASS - 1,):
                return ensemble.name, wangid
        return None, (1,) * 8
    for j in range(15):
        for i in range(15):
            nom, ici = coins(i, j)
            nom_d, droite = coins(i + 1, j)
            if nom and nom_d and nom == nom_d:
                assert (ici[1], ici[3]) == (droite[7], droite[5])


def test_la_rive_est_solide_au_milieu(tmp_path):
    sol = _carte(tmp_path).tilesets[0]
    origine = iso_template.WATER_BLOCK
    assert solid_tiles.solidity(sol, origine + 15) == 1.0
    assert solid_tiles.solidity(sol, origine + 7) == 0.5     # trois coins d'eau
    assert solid_tiles.solidity(sol, origine + 3) == 0.0     # la moitié
    assert solid_tiles.solidity(sol, iso_template.PATH_BLOCK + 15) == 0.0


def test_peindre_de_l_eau_pose_les_transitions(tmp_path):
    carte = _carte(tmp_path)
    sol = carte.layers[0]
    eau = carte.tilesets[0].wangsets[1]
    assert sol.get(2, 2) == iso_template.GRASS

    def local(x, y):
        gid = sol.get(x, y)
        return gid - 1 if 1 <= gid <= iso_template.GROUND_COUNT else None
    changes = terrain_changes(local, 16, 16, eau, [(2, 2)], 2)
    assert changes[(2, 2)] == iso_template.WATER - 1
    assert set(changes) == {(i, j) for i in (1, 2, 3) for j in (1, 2, 3)}
    # la voisine de droite a l'eau à ses deux coins de gauche (masque 1 + 8)
    assert changes[(3, 2)] == iso_template.WATER_BLOCK + 9
    assert changes[(1, 1)] == iso_template.WATER_BLOCK + 4   # coin bas-droit seulement
