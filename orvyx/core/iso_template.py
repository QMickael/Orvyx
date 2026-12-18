"""Projets isométriques : ce que le lanceur ajoute à un nouveau projet quand
on choisit la vue isométrique (pur Python, sans Qt).

- deux jeux de tuiles dessinés ici : le **sol** (herbe, chemin, sable, eau,
  des losanges de 64 × 32) et le **décor** (un arbre et un bloc de pierre,
  64 × 96 : plus hauts qu'une case, ils passent devant ou derrière les
  personnages) ;
- dans le sol, deux **terrains** de 16 tuiles (modèle « coins », voir
  :mod:`orvyx.core.autotile`) : « Chemin » (herbe et chemin) et « Eau »
  (herbe et eau, avec une rive de sable). Les coins d'une case sont ses
  sommets : haut, droite, bas, gauche du losange. Le pinceau de terrain de
  TileMapEd s'en sert dès l'ouverture du projet ;
- un jeu de tuiles de **relief** (64 × 64) : un bloc d'estrade et un
  escalier (propriété ``escalier``, voir :mod:`orvyx.core.levels`) ;
- une carte ``maps/main.tmj`` de 16 × 16 cases d'orientation ``isometric`` :
  calques « Sol » (le chemin et la mare sont peints avec les terrains),
  « Estrade » (niveau 1 : une estrade de 3 × 3 cases, son escalier est dans
  « Décor ») et « Décor », « Collisions » et « Événements » (vides).
  Les murs viennent des **tuiles solides** (voir :mod:`orvyx.core.solid_tiles`) :
  l'eau et les pierres bloquent toute leur case, un arbre son tronc ;
- dans la scène, la carte, puis selon le modèle le joueur (au milieu de la
  carte, avec son sprite, son corps et sa caméra) et un personnage.

Les positions sont dans l'espace de la carte (voir :mod:`orvyx.core.isometric`).
"""

from __future__ import annotations

import math
from pathlib import Path

from orvyx.core import pixel_people as people
from orvyx.core import pixelart as px
from orvyx.core.autotile import CORNER, WangColor, WangSet, corner_template, full_wangid
from orvyx.core.isometric import ISOMETRIC
from orvyx.core.levels import LEVEL_KEYS, STAIR_KEYS
from orvyx.core.solid_tiles import set_solidity
from orvyx.core.scene import EntityData, SceneDocument
from orvyx.core.tilemap import TilemapDocument, TilesetRef

#: Vues proposées à la création d'un projet.
VIEWS = ("orthogonal", ISOMETRIC)
#: Modèles qui peuvent être isométriques (un jeu de plateforme reste de côté).
ISOMETRIC_TEMPLATES = ("Empty", "Top-down", "RPG", "Strategy")

TILE_W, TILE_H = 64, 32
DECOR_H = 96
MAP_SIZE = 16
MAP_FILE = "maps/main.tmj"
GROUND_IMAGE = "assets/tilemaps/iso_sol.png"
DECOR_IMAGE = "assets/tilemaps/iso_decor.png"
RELIEF_IMAGE = "assets/tilemaps/iso_relief.png"
PLAYER_IMAGE = "assets/sprites/joueur_iso.png"
NPC_IMAGE = "assets/sprites/pnj_iso.png"

#: Tuiles du sol, dans l'ordre de l'image : couleur (claire, sombre).
GROUND = (((96, 176, 80), (78, 150, 66)),      # herbe
          ((196, 160, 104), (170, 136, 86)),   # chemin
          ((226, 208, 140), (204, 186, 120)),  # sable
          ((70, 130, 200), (56, 110, 178)))    # eau
GRASS, PATH, SAND, WATER = 1, 2, 3, 4           # GID (premier jeu : 1)
#: Image du sol : 4 colonnes ; la première ligne a les tuiles pleines, puis un
#: bloc de 4 × 4 par terrain (tuile ``origine + masque``, voir :func:`corner_template`).
GROUND_COLUMNS = 4
PATH_BLOCK, WATER_BLOCK = 4, 20                 # numéros locaux du début des blocs
GROUND_COUNT = 36
TREE, ROCK = GROUND_COUNT + 1, GROUND_COUNT + 2  # GID du décor
BLOCK, STAIRS = ROCK + 1, ROCK + 2              # GID du relief
RELIEF_H = 64
#: Coins d'une case → bit du masque de :func:`orvyx.core.autotile.corner_wangid`.
CORNER_BITS = {(0, 0): 1, (1, 0): 2, (1, 1): 4, (0, 1): 8}
TRUNK = 0.4                                     # emprise au sol d'un arbre (côté de la case)

TREES = ((3, 4), (4, 11), (11, 3), (12, 12), (6, 13))
ROCKS = ((10, 9), (10, 10))
POND = ((12, 6), (13, 6), (12, 7), (13, 7))
#: L'estrade (niveau 1), et son escalier qui y monte depuis la droite de l'écran.
PLATFORM = tuple((i, j) for j in (0, 1, 2) for i in (1, 2, 3))
STAIRS_CELL = (4, 1)


def _in_diamond(x: float, y: float) -> bool:
    """Le pixel ``(x, y)`` d'une case 64 × 32 est-il dans son losange ?"""
    return abs(x + 0.5 - TILE_W / 2) / (TILE_W / 2) + abs(y + 0.5 - TILE_H / 2) / (TILE_H / 2) <= 1.0


def _block_mask(tile: int) -> tuple[int, int] | None:
    """``(terrain, masque)`` d'une tuile des blocs (terrain : indice dans
    :data:`GROUND`), ``None`` pour une tuile pleine."""
    for terrain, origin in ((PATH - 1, PATH_BLOCK), (WATER - 1, WATER_BLOCK)):
        if origin <= tile < origin + 16:
            return terrain, tile - origin
    return None


def _coverage(mask: int, lx: float, y: float) -> float:
    """Part du terrain au pixel ``(lx, y)`` d'une tuile de transition :
    interpolation de ses quatre coins (sommets du losange), un peu ondulée."""
    u = (lx + 0.5 - TILE_W / 2) / TILE_W + (y + 0.5) / TILE_H
    v = (y + 0.5) / TILE_H - (lx + 0.5 - TILE_W / 2) / TILE_W
    corner = {bit: 1.0 if mask & bit else 0.0 for bit in (1, 2, 4, 8)}
    value = (corner[1] * (1 - u) * (1 - v) + corner[2] * u * (1 - v)
             + corner[4] * u * v + corner[8] * (1 - u) * v)
    # ondulation nulle sur les bords : les tuiles voisines se raccordent
    return value + 0.07 * math.sin(2 * math.pi * u) * math.sin(4 * math.pi * v)


#: Dégradés des terrains (du plus sombre au plus clair).
GRASS_RAMP = px.ramp("#5c9e3c", 6)
PATH_RAMP = px.ramp("#b48552", 6)
SAND_RAMP = px.ramp("#dcc58a", 5)
WATER_RAMP = px.ramp("#3a78c4", 6)
#: Taille, dans une case, de la grille des touffes, cailloux et reflets.
DETAIL_GRID = 6


def _detail(u: float, v: float, seed: int) -> tuple[float, float, float]:
    """Détail de la petite case de ``(u, v)`` : ``(dx, dy, tirage)``, décalage du
    pixel au centre de la petite case (pixels de l'écran) et tirage de 0 à 1 ;
    périodique d'une tuile à l'autre (les détails se raccordent)."""
    gu, gv = u * DETAIL_GRID, v * DETAIL_GRID
    cu, cv = math.floor(gu), math.floor(gv)
    cu, cv = cu % DETAIL_GRID, cv % DETAIL_GRID
    # le détail n'est pas au milieu de sa petite case : un peu de désordre
    fu = gu - math.floor(gu) - 0.5 - (px.hash01(cu, cv, seed + 1) - 0.5) * 0.5
    fv = gv - math.floor(gv) - 0.5 - (px.hash01(cu, cv, seed + 2) - 0.5) * 0.5
    scale = TILE_W / 2 / DETAIL_GRID
    return (fu - fv) * scale, (fu + fv) * scale / 2, px.hash01(cu, cv, seed)


def _grass(x: int, y: int, u: float, v: float, flowers: bool = True, variant: int = 0):
    level = 0.55 + (px.fbm(u * 8, v * 8, 2, seed=3, period=8) - 0.5) * 0.3
    dx, dy, roll = _detail(u, v, 11 + 97 * variant)
    if roll < 0.42 and -1.5 <= dx <= 1.5 and -2.5 <= dy <= 0.5:
        # touffe : trois brins, le milieu plus haut, clair sur sombre
        blade = {(-1, 0), (0, -1), (0, -2), (1, 0), (0, 0)}
        if (round(dx), round(dy)) in blade:
            return GRASS_RAMP[5 if dy < -0.5 else 4]
        if round(dy) == 1 and abs(dx) <= 1.5:
            return GRASS_RAMP[1]
    if flowers and 0.95 < roll and abs(dx) < 0.8 and abs(dy) < 0.8:
        return (240, 226, 120) if roll > 0.975 else (236, 140, 170)
    return GRASS_RAMP[px.dither(level, x, y, len(GRASS_RAMP))]


def _dirt(x: int, y: int, u: float, v: float, variant: int = 0):
    level = 0.5 + (px.fbm(u * 8, v * 8, 2, seed=7, period=8) - 0.5) * 0.28
    dx, dy, roll = _detail(u, v, 23 + 97 * variant)
    if roll < 0.3 and abs(dx) <= 1 and abs(dy) <= 0.6:          # caillou
        return PATH_RAMP[5] if dy < 0 else PATH_RAMP[2]
    if 0.3 <= roll < 0.42 and abs(dx) <= 0.6 and abs(dy) <= 0.6:
        return PATH_RAMP[1]
    return PATH_RAMP[px.dither(level, x, y, len(PATH_RAMP))]


def _sand(x: int, y: int, u: float, v: float):
    level = 0.6 + (px.fbm(u * 4, v * 4, 2, seed=5, period=4) - 0.5) * 0.4
    _, _, roll = _detail(u, v, 31)
    if roll > 0.9 and px.hash01(x, y, 3) > 0.7:
        return SAND_RAMP[1]
    return SAND_RAMP[px.dither(level, x, y, len(SAND_RAMP))]


def _water(x: int, y: int, u: float, v: float, depth: float = 1.0):
    """Eau : plus claire au bord (``depth`` petit), vaguelettes claires."""
    level = 0.5 + (px.fbm(u * 2, v * 2, 2, seed=9, period=2) - 0.5) * 0.3 + (1 - depth) * 0.3
    dx, dy, roll = _detail(u, v, 41)
    if roll < 0.35 and abs(dy) < 0.5 and -2.5 <= dx <= 2.5:      # reflet : un trait horizontal
        return WATER_RAMP[5] if roll < 0.12 else WATER_RAMP[4]
    return WATER_RAMP[px.dither(level, x, y, len(WATER_RAMP))]


def _ground_pixel(tile: int, lx: int, ly: int):
    """Couleur du pixel ``(lx, ly)`` de la tuile de sol ``tile`` (``None`` : hors du losange)."""
    if not _in_diamond(lx, ly):
        return None
    u, v = px.iso_uv(lx, ly, TILE_W, TILE_H)
    block = _block_mask(tile)
    if block is None:
        return (_grass, _dirt, _sand, _water)[min(tile, 3)](lx, ly, u, v)
    terrain, mask = block
    f = _coverage(mask, lx, ly)
    if terrain == PATH - 1:
        if f > 0.56:
            return _dirt(lx, ly, u, v)
        if f > 0.5:                                        # bord du chemin, un peu creusé
            return PATH_RAMP[1]
        if f > 0.43:                                       # l'herbe qui le borde, ombrée
            return GRASS_RAMP[1] if px.hash01(lx, ly, 2) > 0.8 else GRASS_RAMP[2]
        return _grass(lx, ly, u, v)
    # eau : sable, écume, eau claire puis profonde
    if f > 0.5:
        if f < 0.545:
            return (232, 240, 244)                          # écume
        return _water(lx, ly, u, v, depth=min(1.0, (f - 0.5) / 0.25))
    if f > 0.36:
        return _sand(lx, ly, u, v) if f < 0.47 else SAND_RAMP[1]
    if f > 0.32:
        return GRASS_RAMP[1]
    return _grass(lx, ly, u, v)


def ground_canvas() -> px.Canvas:
    """Image des tuiles du sol (voir :data:`GROUND`, :data:`PATH_BLOCK`, :data:`WATER_BLOCK`)."""
    rows = GROUND_COUNT // GROUND_COLUMNS
    canvas = px.Canvas(TILE_W * GROUND_COLUMNS, TILE_H * rows)
    for tile in range(GROUND_COUNT):
        row, column = divmod(tile, GROUND_COLUMNS)
        for ly in range(TILE_H):
            for lx in range(TILE_W):
                color = _ground_pixel(tile, lx, ly)
                if color is not None:
                    canvas.set(column * TILE_W + lx, row * TILE_H + ly, color)
    return canvas


def terrain_sets() -> list[WangSet]:
    """Les deux terrains du sol : « Chemin » et « Eau » (fond : l'herbe).
    Les tuiles pleines de la première ligne en font partie : peindre à côté
    d'elles les change aussi."""
    sets = []
    for name, color, terrain, origin in (("Chemin", "#b07a46", PATH, PATH_BLOCK),
                                         ("Eau", "#3f7fd0", WATER, WATER_BLOCK)):
        tiles = corner_template(origin, GROUND_COLUMNS)
        tiles[GRASS - 1] = full_wangid(CORNER, 1)
        tiles[terrain - 1] = full_wangid(CORNER, 2)
        colors = [WangColor("Herbe", "#5fa83a", GRASS - 1), WangColor(name, color, terrain - 1)]
        sets.append(WangSet(name, CORNER, colors, tiles, terrain - 1))
    return sets


LEAF_RAMP = px.ramp("#3f8a3a", 6)
BARK_RAMP = px.ramp("#7a5230", 5)
STONE_RAMP = px.ramp("#8f8c96", 6)
CLIFF_RAMP = px.ramp("#9a7350", 6)


def ground_shadow(canvas: px.Canvas, cx: float, cy: float, rx: float, ry: float,
                  strength: float = 0.34) -> None:
    """Ombre douce au pied d'un objet : une ellipse sombre et bleutée, plus dense au centre."""
    for y in range(math.floor(cy - ry), math.ceil(cy + ry) + 1):
        for x in range(math.floor(cx - rx), math.ceil(cx + rx) + 1):
            d = ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2
            if d <= 1:
                a = strength * (1.0 if d < 0.55 else 0.6)
                canvas.set(x, y, (24, 30, 52, round(255 * a)))


def tree(canvas: px.Canvas, cx: float, base: float, size: float = 1.0,
         leaves: list | None = None, seed: int = 0) -> None:
    """Un arbre feuillu : tronc ombré, houppier en grappes éclairées en haut à
    gauche, avec un contour. ``base`` : pied du tronc ; ``size`` : échelle."""
    leaves = leaves or LEAF_RAMP
    layer = px.Canvas(canvas.w, canvas.h)
    ground_shadow(canvas, cx + 4 * size, base - 1, 20 * size, 8 * size)
    # tronc, un peu évasé en bas, racines
    trunk_top = base - 30 * size
    for y in range(math.floor(trunk_top), math.ceil(base)):
        t = (y - trunk_top) / max(1, base - trunk_top)
        half = (3.2 + 2.2 * t ** 3) * size
        for x in range(math.floor(cx - half), math.ceil(cx + half)):
            n = (x + 0.5 - cx) / half
            level = px.lit(n, 0, math.sqrt(max(0.0, 1 - n * n)), 0.2)
            if px.hash01(x, y // 3, seed + 5) > 0.82:
                level -= 0.25                                   # écorce
            layer.ramp_pixel(x, y, BARK_RAMP, level)
    # houppier : grappes du fond (sombres) vers l'avant (claires)
    top = base - 62 * size
    clusters = [(-12, 14, 14, -0.18), (12, 12, 14, -0.15), (0, 2, 16, -0.05),
                (-14, -2, 13, 0.0), (13, -3, 12, 0.0), (-5, 15, 13, 0.05),
                (7, 17, 12, 0.02), (-2, -12, 12, 0.12), (0, 6, 14, 0.1)]
    for dx, dy, r, bias in clusters:
        jx = (px.hash01(dx, dy, seed) - 0.5) * 4
        jy = (px.hash01(dy, dx, seed + 1) - 0.5) * 3
        layer.sphere(cx + (dx + jx) * size, top + 22 * size + (dy + jy) * size,
                     r * size, r * size * 0.9, leaves, bias=bias,
                     texture=lambda x, y: px.fbm(x / 2.3, y / 2.3, 2, seed=seed + 3) * 2 - 1)
    # quelques feuilles claires piquées sur le haut
    for k in range(18):
        x = round(cx + (px.hash01(k, 1, seed) - 0.5) * 34 * size)
        y = round(top + 8 * size + px.hash01(k, 2, seed) * 22 * size)
        if layer.opaque(x, y) and layer.opaque(x, y - 2):
            layer.set(x, y, leaves[-1])
    layer.outline(0.72)
    canvas.paste(layer, 0, 0)


def stone_block(canvas: px.Canvas, point, z: float, moss: bool = True, seed: int = 0) -> None:
    """Un bloc de pierre taillée (emprise d'une case, hauteur ``z``), un peu de mousse dessus."""
    def face(level):
        def paint(x, y):
            joint = (y % 8 == 0) or ((x + (y // 8) * 6) % 13 == 0)
            crack = px.hash01(x // 2, y // 2, seed) > 0.93
            lv = level - (0.22 if joint else 0) - (0.12 if crack else 0)
            lv += (px.fbm(x / 4, y / 4, 2, seed=seed) - 0.5) * 0.18
            return STONE_RAMP[px.dither(lv, x, y, len(STONE_RAMP))]
        return paint

    def top(x, y):
        lv = 0.9 + (px.fbm(x / 4, y / 4, 2, seed=seed + 2) - 0.5) * 0.2
        if moss and px.fbm(x / 5, y / 4, 2, seed=seed + 9) > 0.55:
            return LEAF_RAMP[3 if px.hash01(x, y, 1) > 0.3 else 4]
        return STONE_RAMP[px.dither(lv, x, y, len(STONE_RAMP))]

    canvas.iso_box(point, 0.04, 0.96, 0.04, 0.96, 0, z, STONE_RAMP,
                   top=top, left=face(0.6), right=face(0.4))


#: Variantes des tuiles pleines d'herbe et de chemin (mêmes couleurs, détails ailleurs).
VARIANTS = 4


def variants_canvas() -> px.Canvas:
    """Variantes des tuiles pleines : une ligne d'herbe, une ligne de chemin
    (:data:`VARIANTS` chacune). Mêlées aux tuiles de base, elles cassent la
    répétition ; leurs bords se raccordent à toutes les autres."""
    canvas = px.Canvas(TILE_W * VARIANTS, TILE_H * 2)
    for row, paint in enumerate((_grass, _dirt)):
        for k in range(VARIANTS):
            for ly in range(TILE_H):
                for lx in range(TILE_W):
                    if _in_diamond(lx, ly):
                        u, v = px.iso_uv(lx, ly, TILE_W, TILE_H)
                        canvas.set(k * TILE_W + lx, row * TILE_H + ly,
                                   paint(lx, ly, u, v, variant=k + 1))
    return canvas


def decor_canvas() -> px.Canvas:
    """Image du décor (128 × 96) : un arbre, un bloc de pierre."""
    canvas = px.Canvas(TILE_W * 2, DECOR_H)
    tree(canvas, 32, DECOR_H - TILE_H / 2 + 2, 1.0, seed=4)
    block = px.Canvas(TILE_W, DECOR_H)
    stone_block(block, px.iso_point(32, DECOR_H, 1, TILE_W, TILE_H), 32, seed=2)
    block.outline(0.7)
    canvas.paste(block, TILE_W, 0)
    return canvas


def relief_canvas() -> px.Canvas:
    """Image du relief (128 × 64) : un bloc d'estrade (falaise de terre, herbe
    dessus), puis un escalier de pierre qui monte vers le ``x`` décroissant de
    la carte (le haut gauche de l'écran)."""
    canvas = px.Canvas(TILE_W * 2, RELIEF_H)
    point = px.iso_point(TILE_W / 2, RELIEF_H, 1, TILE_W, TILE_H)

    def cliff(level):
        def paint(x, y):
            strata = math.sin(y * 0.9 + px.fbm(x / 6, y / 6, 2, seed=8) * 6) * 0.12
            lv = level + strata + (px.fbm(x / 3, y / 3, 2, seed=4) - 0.5) * 0.2
            if px.hash01(x // 2, y // 2, 12) > 0.94:
                return STONE_RAMP[3]
            return CLIFF_RAMP[px.dither(lv, x, y, len(CLIFF_RAMP))]
        return paint

    def grass_top(x, y):
        u, v = px.iso_uv(x % TILE_W, y - (RELIEF_H - 2 * TILE_H), TILE_W, TILE_H)
        return _grass(x, y, u, v, flowers=False)

    canvas.iso_box(point, 0, 1, 0, 1, 0, TILE_H, CLIFF_RAMP,
                   top=grass_top, left=cliff(0.6), right=cliff(0.4))
    # rebord d'herbe qui déborde sur la falaise
    for u in [k / 40 for k in range(41)]:
        for (a, b) in ((u, 1.0), (1.0, u)):
            x, y = point(a, b, TILE_H)
            drop = 1 + round(px.hash01(round(x), 0, 6) * 2)
            for d in range(drop):
                canvas.set(round(x - 0.5), round(y - 0.5) + d, GRASS_RAMP[2 if d else 3])
    steps = 4
    stairs = px.Canvas(TILE_W, RELIEF_H)
    sp = px.iso_point(TILE_W / 2, RELIEF_H, 1, TILE_W, TILE_H)
    for k in range(steps):                               # la plus haute marche au fond
        stairs.iso_box(sp, k / steps, (k + 1) / steps, 0.02, 0.98, 0,
                       TILE_H * (steps - k) / steps, STONE_RAMP,
                       levels=(1.0, 0.6, 0.4))
    stairs.outline(0.7)
    canvas.paste(stairs, TILE_W, 0)
    return canvas


def write_images(root: Path) -> None:
    """Écrit les images des tuiles et des personnages dans le projet ``root``."""
    ground_canvas().save(root / GROUND_IMAGE)
    decor_canvas().save(root / DECOR_IMAGE)
    relief_canvas().save(root / RELIEF_IMAGE)
    people.person_sheet(people.HERO).save(root / PLAYER_IMAGE)
    people.person_sheet(people.VILLAGER).save(root / NPC_IMAGE)


def ground_cells() -> dict[tuple[int, int], int]:
    """GID du sol de chaque case : chaque sommet de la grille a un terrain
    (le chemin, la mare, sinon l'herbe), chaque case prend la tuile de ses
    quatre coins."""
    middle = MAP_SIZE // 2
    vertex: dict[tuple[int, int], int] = {}
    path = [(middle, j) for j in range(MAP_SIZE)] + [(i, middle) for i in range(middle)]
    for cells, terrain in ((path, PATH), (POND, WATER)):
        for i, j in cells:
            for di, dj in CORNER_BITS:
                vertex[(i + di, j + dj)] = terrain
    cells = {}
    for j in range(MAP_SIZE):
        for i in range(MAP_SIZE):
            terrains = {vertex.get((i + di, j + dj), GRASS) for di, dj in CORNER_BITS}
            other = terrains - {GRASS}
            if not other:
                cells[(i, j)] = GRASS
                continue
            terrain = other.pop()                      # le chemin et la mare ne se touchent pas
            mask = sum(bit for (di, dj), bit in CORNER_BITS.items()
                       if vertex.get((i + di, j + dj)) == terrain)
            if mask == 15:
                cells[(i, j)] = terrain
            else:
                cells[(i, j)] = 1 + (PATH_BLOCK if terrain == PATH else WATER_BLOCK) + mask
    return cells


def build_map() -> TilemapDocument:
    """La carte de départ (voir le module)."""
    doc = TilemapDocument(MAP_SIZE, MAP_SIZE, TILE_W, TILE_H)
    doc.orientation = ISOMETRIC
    doc.add_tileset(TilesetRef(first_gid=1, name="sol", image="../" + GROUND_IMAGE,
                               tile_width=TILE_W, tile_height=TILE_H,
                               image_width=TILE_W * GROUND_COLUMNS,
                               image_height=TILE_H * GROUND_COUNT // GROUND_COLUMNS))
    doc.add_tileset(TilesetRef(first_gid=TREE, name="decor", image="../" + DECOR_IMAGE,
                               tile_width=TILE_W, tile_height=DECOR_H,
                               image_width=TILE_W * 2, image_height=DECOR_H))
    ground_set = doc.tilesets[0]
    ground_set.wangsets.extend(terrain_sets())
    set_solidity(ground_set, WATER - 1, 1.0)
    for mask in range(16):                             # la rive : l'eau là où elle couvre le milieu
        water = bin(mask).count("1")
        if water >= 3:
            set_solidity(ground_set, WATER_BLOCK + mask, 1.0 if water == 4 else 0.5)
    set_solidity(doc.tilesets[1], TREE - TREE, TRUNK)
    set_solidity(doc.tilesets[1], ROCK - TREE, 1.0)
    doc.add_tileset(TilesetRef(first_gid=BLOCK, name="relief", image="../" + RELIEF_IMAGE,
                               tile_width=TILE_W, tile_height=RELIEF_H,
                               image_width=TILE_W * 2, image_height=RELIEF_H))
    doc.tilesets[2].extra["tiles"] = [{"id": STAIRS - BLOCK, "properties": [
        {"name": STAIR_KEYS[0], "type": "bool", "value": True}]}]
    ground = doc.layers[0]
    ground.name = "Sol"
    for (i, j), gid in ground_cells().items():
        ground.set(i, j, gid)
    platform = doc.add_tile_layer("Estrade")
    platform.properties = [{"name": LEVEL_KEYS[0], "type": "int", "value": 1}]
    for i, j in PLATFORM:
        platform.set(i, j, BLOCK)
    decor = doc.add_tile_layer("Décor")
    decor.set(*STAIRS_CELL, STAIRS)
    for i, j in TREES:
        decor.set(i, j, TREE)
    for i, j in ROCKS:
        decor.set(i, j, ROCK)
    doc.add_object_layer("Collisions")                 # pour les murs dessinés à la main
    doc.add_object_layer("Événements")
    return doc


def build_scene(template: str, name: str, width: int, height: int) -> SceneDocument:
    """La scène de départ : la carte, puis selon ``template`` le joueur et un personnage."""
    doc = SceneDocument.blank(name=name, width=width, height=height)
    carte = EntityData.create("Map", 0, 0)
    carte.add_component("TilemapRenderer").props["asset"] = MAP_FILE
    doc.entities.append(carte)
    centre = MAP_SIZE * TILE_H / 2
    if template in ("Top-down", "RPG"):
        player = EntityData.create("Player", centre + TILE_H / 2, centre + TILE_H / 2)
        player.tags = ["player"]
        player.add_component("Sprite").props["asset"] = PLAYER_IMAGE
        player.add_component("Animation").props.update(columns=4, rows=4, fps=8.0,
                                                       directions="down,left,right,up",
                                                       **people.CLIPS)
        player.add_component("RigidBody").props.update(is_static=False, gravity_scale=0.0,
                                                        friction=0.0)
        player.add_component("BoxCollider").props.update(width=10.0, height=10.0)
        player.add_component("PlayerController").props.update(speed=90.0, click_to_move=True)
        camera = EntityData.create("Camera", player.x, player.y)
        camera.add_component("Camera").props.update(is_main=True, zoom=2.0)
        player.children.append(camera)
        doc.entities.append(player)
        if template == "RPG":
            npc = EntityData.create("NPC_01", centre + 2.5 * TILE_H, centre - 1.5 * TILE_H)
            npc.add_component("Sprite").props["asset"] = NPC_IMAGE
            npc.add_component("Animation").props.update(columns=4, rows=4, idle="0", walk="1,0,2,0",
                                                        directions="down,left,right,up")
            npc.add_component("BoxCollider").props.update(width=10.0, height=10.0)
            doc.entities.append(npc)
    doc.mark_saved()
    return doc


def write_project_files(root: Path, template: str, name: str, width: int, height: int) -> Path:
    """Images, carte et scène ``scenes/<name>.scene`` d'un projet isométrique ;
    rend le chemin de la scène."""
    write_images(root)
    (root / "maps").mkdir(parents=True, exist_ok=True)
    build_map().save(root / MAP_FILE)
    path = root / "scenes" / f"{name}.scene"
    build_scene(template, name, width, height).save(path)
    return path

