"""Tuiles solides : les collisions portées par les tuiles (pur Python, sans Qt).

Une tuile d'un jeu de tuiles est **solide** si elle a la propriété ``solide``
(ou ``solid``), au format de Tiled (onglet « Propriétés » d'une tuile) :

- ``true`` : toute sa case est un mur ;
- un nombre entre 0 et 1 : un carré centré dans la case, de ce côté (0,4 :
  le tronc d'un arbre) ; 0 ou ``false`` : pas de mur.

Peindre la tuile suffit alors : plus besoin de dessiner un mur dessous dans le
calque « Collisions ». Le mur est l'**emprise au sol** de la case dans
l'espace de la carte, celui de la physique : un rectangle de
``tile_width`` × ``tile_height`` en orthogonal, un carré de ``tile_height``
de côté en isométrique (un losange à l'écran). Les cases pleines voisines
d'une même rangée font un seul mur.

Falaises et murs hauts
----------------------

Une tuile solide qui a aussi la propriété ``falaise`` (ou ``cliff``) est
dessinée plus haute que sa case : son dessus est ``falaise`` pixels au-dessus
du sol (un bloc de falaise, le haut d'un mur vu de face). À l'écran, ce dessus
couvre le sol de derrière ; le mur s'y prolonge, pour que personne ne se tienne
dessous en ayant l'air de marcher dessus. Le prolongement va vers le haut de
l'écran : vers le nord et l'ouest de la carte en isométrique (``falaise``
pixels d'écran y font ``falaise`` pixels de la carte sur chaque axe), vers le
nord en orthogonal. Il s'arrête contre une case voisine aussi haute (le dessus
d'un plateau n'a besoin de prolongement que sur ses bords de derrière) ; il
n'y en a pas sur les cartes décalées.

La propriété est rangée dans la liste ``tiles`` du jeu de tuiles, comme Tiled
le fait : la carte rouverte dans Tiled garde ses tuiles solides.
"""

from __future__ import annotations

from orvyx.core.isometric import MapGeometry

#: Noms reconnus de la propriété (le premier est celui qu'écrit l'éditeur).
SOLID_KEYS = ("solide", "solid")
#: Propriété des tuiles d'**eau** : les unités qui naviguent (bateaux) n'y
#: vont que là (voir :func:`water_rects`).
WATER_KEYS = ("eau", "water")
#: Propriété des tuiles hautes : de combien de pixels (à l'écran) leur dessus
#: est dessiné au-dessus de leur case (voir « Falaises et murs hauts »).
CLIFF_KEYS = ("falaise", "cliff")
#: Plus haut dessus réglable (pixels).
MAX_CLIFF = 1024

Rect = tuple[float, float, float, float]


def _fraction(value) -> float:
    """Valeur de la propriété → côté du mur (0 à 1)."""
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    if isinstance(value, str):
        text = value.strip().lower()
        if text in ("true", "vrai", "oui", "yes"):
            return 1.0
        try:
            value = float(text.replace(",", "."))
        except ValueError:
            return 0.0
    try:
        return max(0.0, min(1.0, float(value)))
    except (TypeError, ValueError):
        return 0.0


def _tile_entry(tileset, local: int) -> dict | None:
    for entry in tileset.extra.get("tiles") or ():
        if isinstance(entry, dict) and entry.get("id") == local:
            return entry
    return None


def _properties(entry: dict | None) -> dict:
    raw = (entry or {}).get("properties") or []
    if isinstance(raw, dict):
        return dict(raw)
    return {p.get("name"): p.get("value") for p in raw if isinstance(p, dict)}


def solidity(tileset, local: int) -> float:
    """Côté du mur de la tuile ``local`` du jeu ``tileset`` (0 : pas solide)."""
    props = _properties(_tile_entry(tileset, local))
    for name in SOLID_KEYS:
        if name in props:
            return _fraction(props[name])
    return 0.0


def set_solidity(tileset, local: int, value: float) -> None:
    """Rend la tuile ``local`` solide (``value`` : 1 = toute la case, 0 = pas
    solide). Écrit la propriété ``solide`` de Tiled, sans toucher le reste de
    la tuile (animation, autres propriétés…)."""
    value = max(0.0, min(1.0, float(value)))
    prop = None
    if value > 0.0:
        prop = ({"name": SOLID_KEYS[0], "type": "bool", "value": True} if value >= 1.0
                else {"name": SOLID_KEYS[0], "type": "float", "value": round(value, 3)})
    set_tile_property(tileset, local, SOLID_KEYS, prop)


def set_tile_property(tileset, local: int, keys: tuple[str, ...], prop: dict | None) -> None:
    """Remplace les propriétés ``keys`` de la tuile ``local`` par ``prop``
    (propriété de Tiled ``{"name", "type", "value"}`` ; ``None`` : les retire),
    sans toucher le reste de la tuile. Une tuile qui n'a plus rien est retirée."""
    tiles = tileset.extra.setdefault("tiles", [])
    entry = _tile_entry(tileset, local)
    if entry is None:
        if prop is None:
            if not tiles:
                tileset.extra.pop("tiles", None)
            return
        entry = {"id": local}
        tiles.append(entry)
        tiles.sort(key=lambda e: e.get("id", 0) if isinstance(e, dict) else 0)
    raw = entry.get("properties") or []
    if isinstance(raw, dict):
        raw = [{"name": k, "type": "string", "value": v} for k, v in raw.items()]
    raw = [p for p in raw if not (isinstance(p, dict) and p.get("name") in keys)]
    if prop is not None:
        raw.append(prop)
    if raw:
        entry["properties"] = raw
    else:
        entry.pop("properties", None)
        if set(entry) == {"id"}:                       # la tuile n'a plus rien : retirée
            tiles.remove(entry)
    if not tiles:
        tileset.extra.pop("tiles", None)


def cliff_height(tileset, local: int) -> int:
    """Hauteur (pixels d'écran) du dessus de la tuile ``local`` du jeu
    ``tileset`` au-dessus de sa case (0 : une tuile à plat)."""
    props = _properties(_tile_entry(tileset, local))
    for name in CLIFF_KEYS:
        if name in props:
            value = props[name]
            if isinstance(value, bool):
                return 0
            try:
                return max(0, min(MAX_CLIFF, round(float(str(value).replace(",", ".")))))
            except ValueError:
                return 0
    return 0


def set_cliff_height(tileset, local: int, height: int) -> None:
    """Règle la hauteur du dessus de la tuile ``local`` (0 : retirée)."""
    height = max(0, min(MAX_CLIFF, int(height)))
    set_tile_property(tileset, local, CLIFF_KEYS,
                      {"name": CLIFF_KEYS[0], "type": "int", "value": height} if height else None)


def cliff_cells(document) -> dict[tuple[int, int], int]:
    """Cases de la carte couvertes par une tuile solide (toute la case) et
    haute : ``{(i, j): hauteur}`` (la plus haute l'emporte)."""
    from orvyx.core.tilemap import TileLayer
    cache: dict[tuple[int, int], int] = {}
    cells: dict[tuple[int, int], int] = {}
    for layer in document.layers:
        if not isinstance(layer, TileLayer) or not layer.visible:
            continue
        for j in range(layer.height):
            for i in range(layer.width):
                gid = layer.get(i, j)
                tileset = document.tileset_for_gid(gid) if gid else None
                if tileset is None:
                    continue
                local = tileset.gid_to_local(gid)
                key = (id(tileset), local)
                if key not in cache:
                    cache[key] = (cliff_height(tileset, local)
                                  if solidity(tileset, local) >= 1.0 else 0)
                if cache[key] > cells.get((i, j), 0):
                    cells[(i, j)] = cache[key]
    return cells


def cliff_rects(document) -> list[Rect]:
    """Prolongements des murs des tuiles hautes sous leur dessus (voir
    « Falaises et murs hauts »), dans l'espace de la carte, ceux d'une même
    rangée réunis."""
    geometry = MapGeometry.of(document)
    if geometry.stagger is not None:
        return []
    cells = cliff_cells(document)
    if not cells:
        return []
    cw, ch = geometry.cell_size
    iso = geometry.isometric
    strips: list[Rect] = []
    for (i, j), top in sorted(cells.items(), key=lambda c: (c[0][1], c[0][0])):
        back = cells.get((i, j - 1), 0) < top                 # rien d'aussi haut derrière
        if back:
            strips.append((i * cw, j * ch - top, cw, top))
        if iso and cells.get((i - 1, j), 0) < top:
            up = top if back else 0
            strips.append((i * cw - top, j * ch - up, top, ch + up))
    return _merge_rows(strips)


def _merge_rows(rects: list[Rect]) -> list[Rect]:
    """Réunit les rectangles bout à bout d'une même rangée (même haut, même hauteur)."""
    merged: list[Rect] = []
    for x, y, w, h in sorted(rects, key=lambda r: (r[1], r[3], r[0])):
        if merged:
            mx, my, mw, mh = merged[-1]
            if my == y and mh == h and abs(mx + mw - x) < 1e-6:
                merged[-1] = (mx, my, mw + w, mh)
                continue
        merged.append((x, y, w, h))
    return merged


def solid_cells(document) -> list[tuple[int, int, float]]:
    """Cases ``(i, j, côté)`` de la carte qui portent une tuile solide (calques
    de tuiles visibles ; la plus grande emprise l'emporte)."""
    from orvyx.core.tilemap import TileLayer
    cache: dict[tuple[int, int], float] = {}
    cells: dict[tuple[int, int], float] = {}
    for layer in document.layers:
        if not isinstance(layer, TileLayer) or not layer.visible:
            continue
        for j in range(layer.height):
            for i in range(layer.width):
                gid = layer.get(i, j)
                if not gid:
                    continue
                tileset = document.tileset_for_gid(gid)
                if tileset is None:
                    continue
                local = tileset.gid_to_local(gid)
                key = (id(tileset), local)
                if key not in cache:
                    cache[key] = solidity(tileset, local)
                if cache[key] > cells.get((i, j), 0.0):
                    cells[(i, j)] = cache[key]
    return [(i, j, f) for (i, j), f in sorted(cells.items(), key=lambda c: (c[0][1], c[0][0]))]


def solid_rects(document) -> list[Rect]:
    """Murs des tuiles solides, dans l'espace de la carte : ``(x, y, largeur,
    hauteur)`` ; les cases pleines voisines d'une rangée sont réunies. Les
    prolongements des tuiles hautes (:func:`cliff_rects`) et les objets
    tuiles solides (voir :mod:`orvyx.core.tile_objects`) y sont aussi."""
    geometry = MapGeometry.of(document)
    cw, ch = geometry.cell_size
    rects: list[Rect] = []
    run: list[int] | None = None                      # [i début, i fin, j]
    for i, j, f in solid_cells(document) + [(-2, -2, 0.0)]:
        if run is not None and not (f >= 1.0 and j == run[2] and i == run[1] + 1):
            rects.append((run[0] * cw, run[2] * ch, (run[1] - run[0] + 1) * cw, ch))
            run = None
        if f >= 1.0:
            run = [i, i, j] if run is None else [run[0], i, j]
        elif f > 0.0:
            w, h = cw * f, ch * f
            rects.append((i * cw + (cw - w) / 2, j * ch + (ch - h) / 2, w, h))
    rects.extend(cliff_rects(document))
    from orvyx.core.tile_objects import solid_rect, tile_objects
    for _, obj in tile_objects(document):
        rect = solid_rect(document, obj)
        if rect is not None:
            rects.append(rect)
    return rects


def is_water(tileset, local: int) -> bool:
    """La tuile ``local`` du jeu ``tileset`` est-elle de l'eau (propriété ``eau``) ?"""
    props = _properties(_tile_entry(tileset, local))
    return any(_fraction(props[name]) > 0.0 for name in WATER_KEYS if name in props)


def set_water(tileset, local: int, value: bool) -> None:
    """Marque la tuile ``local`` comme de l'eau (ou plus)."""
    set_tile_property(tileset, local, WATER_KEYS,
                      {"name": WATER_KEYS[0], "type": "bool", "value": True} if value else None)


def water_rects(document) -> list[Rect]:
    """Cases d'eau de la carte, dans l'espace de la carte : ``(x, y, largeur,
    hauteur)``, les cases voisines d'une rangée réunies (calques de tuiles
    visibles : une case est de l'eau si une de ses tuiles l'est)."""
    from orvyx.core.tilemap import TileLayer
    geometry = MapGeometry.of(document)
    cw, ch = geometry.cell_size
    cache: dict[tuple[int, int], bool] = {}
    cells: set[tuple[int, int]] = set()
    for layer in document.layers:
        if not isinstance(layer, TileLayer) or not layer.visible:
            continue
        for j in range(layer.height):
            for i in range(layer.width):
                gid = layer.get(i, j)
                tileset = document.tileset_for_gid(gid) if gid else None
                if tileset is None:
                    continue
                local = tileset.gid_to_local(gid)
                key = (id(tileset), local)
                if key not in cache:
                    cache[key] = is_water(tileset, local)
                if cache[key]:
                    cells.add((i, j))
    rects: list[Rect] = []
    for j in sorted({j for _, j in cells}):
        row = sorted(i for i, jj in cells if jj == j)
        start = prev = row[0]
        for i in row[1:] + [None]:
            if i is not None and i == prev + 1:
                prev = i
                continue
            rects.append((start * cw, j * ch, (prev - start + 1) * cw, ch))
            if i is not None:
                start = prev = i
    return rects
