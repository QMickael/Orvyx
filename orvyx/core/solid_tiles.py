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
    objets tuiles solides y sont aussi (voir :mod:`orvyx.core.tile_objects`)."""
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
