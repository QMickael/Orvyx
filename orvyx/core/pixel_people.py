"""Personnages et animaux en pixel art, dessinés par le code (voir :mod:`orvyx.core.pixelart`).

Un personnage tient dans une case de :data:`CELL_W` × :data:`CELL_H` pixels,
les pieds en bas. Sa planche (:func:`person_sheet`) a une ligne par direction
(bas, gauche, droite, haut) et quatre colonnes : immobile, pas du pied
gauche, pas du pied droit, coup d'épée — les clips de
:data:`orvyx.core.topdown_template.PERSON_CLIPS`.

Un style s'écrit en dictionnaire (:data:`HERO`, :data:`ELDER`…) : couleurs de
la peau, des cheveux, de la tunique, de la ceinture, des jambes, des bottes,
de la lame, et la coiffure (``"short"``, ``"long"``, ``"bun"``, ``"hood"``).
"""

from __future__ import annotations

import math

from orvyx.core import pixelart as px

CELL_W, CELL_H = 24, 32
DIRECTIONS = ("down", "left", "right", "up")
#: Clips d'une planche de personnage, pour le composant Animation.
CLIPS = {"idle": "0", "walk": "1,0,2,0", "attack": "3"}

HERO = {"skin": "#f0c096", "hair": "#8a4f2a", "tunic": "#3f8f4f", "belt": "#6a4426",
        "legs": "#5a4a40", "boots": "#4a3224", "blade": "#dfe4ee", "style": "short",
        "cape": "#b8463a"}
ELDER = {"skin": "#eac4a4", "hair": "#dcdce6", "tunic": "#7a4a96", "belt": "#c8a048",
         "legs": "#7a4a96", "boots": "#4a3a50", "blade": None, "style": "bun", "robe": True}
VILLAGER = {"skin": "#d9a27a", "hair": "#3a2a24", "tunic": "#c27a3a", "belt": "#5a3a22",
            "legs": "#4a5a7a", "boots": "#3a2a22", "blade": None, "style": "short"}


def _ramps(style: dict) -> dict:
    out = {}
    for key in ("skin", "hair", "tunic", "belt", "legs", "boots", "blade", "cape"):
        if style.get(key):
            out[key] = px.ramp(style[key], 5)
    return out


def person_frame(style: dict, direction: str = "down", frame: int = 0) -> px.Canvas:
    """Une image d'un personnage : ``frame`` 0 immobile, 1 et 2 les pas, 3 le coup."""
    r = _ramps(style)
    c = px.Canvas(CELL_W, CELL_H)
    side = direction in ("left", "right")
    flip = direction == "right"
    if flip:
        direction = "left"
    step = {1: 1, 2: -1}.get(frame, 0)
    bob = 1 if frame in (1, 2) else 0
    robe = bool(style.get("robe"))
    attack = frame == 3

    # --- jambes et bottes ---------------------------------------------------
    if not robe:
        legs = ((9, 11), (13, 15)) if not side else ((10, 12), (12, 14))
        for k, (x0, x1) in enumerate(legs):
            lift = (step if k == 0 else -step)
            if side:
                shift = (step * 2 if k == 0 else -step * 2)
                x0, x1 = x0 + shift, x1 + shift
                lift = 0
            bottom = CELL_H - 1 - max(0, lift)
            for y in range(24, bottom + 1):
                for x in range(x0, x1 + 1):
                    boot = y >= bottom - 1
                    ramp = r["boots"] if boot else r["legs"]
                    level = 0.65 if x == x0 else 0.4
                    if side and k == 1:
                        level -= 0.2                    # la jambe du fond
                    c.ramp_pixel(x, y, ramp, level)

    # --- corps ---------------------------------------------------------------
    top, bottom = 16 + bob, (31 if robe else 25) + (0 if robe else bob)
    half = 4.6 if not side else 3.6
    cx = 12 if not side else 12.5
    if style.get("cape") and direction == "left":
        for y in range(top, top + 12):
            w = 5 + (y - top) * 0.25
            for x in range(math.floor(cx - w), math.ceil(cx + w)):
                if direction == "left" and x < cx - 1:
                    continue
                c.ramp_pixel(x, y, r["cape"], 0.45 - (y - top) * 0.02)
    for y in range(top, bottom + 1):
        flare = (y - top) * (0.22 if robe else 0.08)
        w = half + flare
        for x in range(math.floor(cx - w), math.ceil(cx + w)):
            n = (x + 0.5 - cx) / w
            level = px.lit(n, 0.15, math.sqrt(max(0.0, 1 - n * n)), 0.25)
            belt_y = top + 6
            ramp = r["belt"] if y in (belt_y,) and not robe else r["tunic"]
            if robe and y == belt_y:
                ramp = r["belt"]
            c.ramp_pixel(x, y, ramp, level)
    if style.get("cape") and direction == "up":              # la cape, vue de dos
        for y in range(top, bottom + 2):
            w = half + 0.6 + (y - top) * 0.18
            for x in range(math.floor(cx - w), math.ceil(cx + w)):
                n = (x + 0.5 - cx) / w
                fold = 0.12 if (x - round(cx)) % 3 == 0 else 0.0
                c.ramp_pixel(x, y, r["cape"], 0.55 - abs(n) * 0.2 - fold)
    if not side and direction == "down":                     # col en V
        for k in range(3):
            c.set(12 - 1 + (1 if k == 2 else 0), top + k, px.shift(px.hex_rgb(style["skin"]), -0.1)
                  if k < 2 else None)
    if style.get("cape") and direction == "down":
        for y in range(top, top + 2):
            c.set(round(cx - half), y, r["cape"][2])
            c.set(round(cx + half) - 1, y, r["cape"][2])

    # --- bras ----------------------------------------------------------------
    def arm(x: int, y0: int, length: int, level: float, hand: bool = True) -> None:
        for y in range(y0, y0 + length):
            c.ramp_pixel(x, y, r["tunic"], level)
            c.ramp_pixel(x + 1, y, r["tunic"], level - 0.15)
        if hand:
            c.ramp_pixel(x, y0 + length, r["skin"], 0.7)
            c.ramp_pixel(x + 1, y0 + length, r["skin"], 0.5)

    if not side:
        swing = step
        arm(round(cx - half) - 2, top + 1 + swing, 6, 0.6)
        arm(round(cx + half), top + 1 - swing, 6, 0.35)
    else:
        arm(round(cx) - 1 + step, top + 1, 6, 0.55)

    # --- tête ----------------------------------------------------------------
    hx, hy = (12, 9 + bob) if not side else (11.5, 9 + bob)
    c.sphere(hx, hy, 6.4, 6.2, r["skin"])
    hair = r["hair"]
    hstyle = style.get("style", "short")
    for y in range(math.floor(hy - 7), math.ceil(hy + 8)):
        for x in range(math.floor(hx - 7), math.ceil(hx + 7)):
            dx, dy = (x + 0.5 - hx) / 6.8, (y + 0.5 - hy) / 6.6
            d = dx * dx + dy * dy
            if d > 1:
                continue
            if direction == "up":
                cover = dy < 0.75 or (hstyle in ("long", "bun") and dy < 1.0)
            elif side:
                cover = dy < -0.32 or (dx > 0.3 + dy * 0.25 and dy < 0.55)
                if hstyle == "long":
                    cover = cover or dx > -0.2
            else:
                cover = dy < -0.28 + 0.12 * math.cos(dx * 6) or abs(dx) > 0.82 - max(0, dy) * 0.1
                if hstyle == "long":
                    cover = cover or (abs(dx) > 0.6 and dy < 0.9)
            if cover:
                level = px.lit(dx, dy, math.sqrt(max(0.0, 1 - d)), 0.25)
                if (x + y * 2) % 7 == 0:
                    level -= 0.2                         # mèches
                c.ramp_pixel(x, y, hair, level)
    if hstyle == "bun":
        bx, by = (hx, hy - 6.5) if not side else (hx + 4, hy - 4.5)
        c.sphere(bx, by, 3, 2.6, hair)
    # yeux
    eye = (40, 30, 44)
    if direction == "down":
        for ex in (9, 14):
            c.set(ex, round(hy + 1), eye)
            c.set(ex, round(hy + 2), eye)
            c.set(ex, round(hy), (250, 250, 250))
        c.set(11, round(hy + 4), px.shift(px.hex_rgb(style["skin"]), -0.35))
        c.set(12, round(hy + 4), px.shift(px.hex_rgb(style["skin"]), -0.35))
    elif side:
        ex = 8
        c.set(ex, round(hy + 1), eye)
        c.set(ex, round(hy + 2), eye)
        c.set(ex + 1, round(hy), (250, 250, 250))
        c.set(6, round(hy + 2), px.shift(px.hex_rgb(style["skin"]), 0.1))     # nez

    # --- épée ----------------------------------------------------------------
    if attack and r.get("blade"):
        blade, hilt = r["blade"], r["belt"]
        if direction == "down":
            for y in range(top + 6, CELL_H - 1):
                c.ramp_pixel(18, y, blade, 0.9)
                c.ramp_pixel(19, y, blade, 0.5)
            for x in range(16, 21):
                c.set(x, top + 5, hilt[2])
        elif direction == "up":
            for y in range(0, top):
                c.ramp_pixel(5, y, blade, 0.9)
                c.ramp_pixel(6, y, blade, 0.5)
            for x in range(4, 9):
                c.set(x, top, hilt[2])
        else:
            y = top + 4
            for x in range(0, 8):
                c.ramp_pixel(x, y, blade, 0.95)
                c.ramp_pixel(x, y + 1, blade, 0.5)
            for yy in range(y - 2, y + 4):
                c.set(8, yy, hilt[2])
    c.outline(0.78)
    return c.mirrored() if flip else c


def person_sheet(style: dict) -> px.Canvas:
    """Planche 4 × 4 : lignes bas, gauche, droite, haut ; colonnes immobile,
    pas gauche, pas droit, coup d'épée."""
    return px.sheet([[person_frame(style, d, f) for f in range(4)] for d in DIRECTIONS])


WOLF_W, WOLF_H = 40, 30


def wolf_frame(frame: int = 0, fur: str = "#8a8a98") -> px.Canvas:
    """Un loup de profil, tourné vers la droite : ``frame`` 0 et 1, deux temps
    de la course (pattes allongées, puis rassemblées)."""
    r = px.ramp(fur, 6)
    belly = px.ramp(px.mix(px.hex_rgb(fur), (235, 230, 220), 0.55), 4)
    c = px.Canvas(WOLF_W, WOLF_H)
    ground = WOLF_H - 1
    bob = 1 if frame == 1 else 0

    def leg(x0: float, y0: float, x1: float, far: bool) -> None:
        """Une patte de l'épaule (x0, y0) au sol en x1, un peu coudée."""
        level = 0.25 if far else 0.5
        knee_x, knee_y = (x0 + x1) / 2 + (1 if far else -1), (y0 + ground) / 2 + 1
        for (ax, ay), (bx, by) in (((x0, y0), (knee_x, knee_y)), ((knee_x, knee_y), (x1, ground))):
            n = max(1, round(max(abs(bx - ax), abs(by - ay))))
            for k in range(n + 1):
                x = round(ax + (bx - ax) * k / n)
                y = round(ay + (by - ay) * k / n)
                c.ramp_pixel(x, y, r, level + 0.1)
                c.ramp_pixel(x + 1, y, r, level - 0.1)
        c.set(round(x1), ground, r[0])
        c.set(round(x1) + 1, ground, r[0])

    stride = (6, -5) if frame == 0 else (-2, 3)
    # pattes du fond
    leg(12, 17 + bob, 12 - stride[0], True)
    leg(28, 16 + bob, 28 + stride[1], True)
    # queue touffue, qui retombe
    for k in range(10):
        t = k / 9
        x = 8 - k * 0.9
        y = 11 + bob + t * t * 7 - (2 if frame == 1 else 0) * (1 - t)
        rad = 2.6 - t * 1.0
        c.sphere(x, y, rad, rad, r, bias=-0.05)
    # corps : arrière-train, échine, poitrail plus haut
    c.sphere(14, 14 + bob, 7.5, 5.5, r)
    c.sphere(21, 13.5 + bob, 7.5, 5.8, r, bias=0.03)
    c.sphere(27, 13 + bob, 5.5, 6.2, r, bias=0.06)
    for x in range(11, 30):                                  # ventre clair
        y = 18 + bob - (1 if x > 24 else 0)
        if c.opaque(x, y):
            c.set(x, y, belly[2] if x % 3 else belly[1])
    # pattes de devant
    leg(15, 17 + bob, 15 + stride[0] - 2, False)
    leg(29, 17 + bob, 29 - stride[1], False)
    # tête : crâne, museau allongé, oreilles pointues, œil jaune
    hx, hy = 32, 9 + bob
    c.sphere(hx, hy, 4.6, 4.2, r, bias=0.1)
    c.poly([(hx + 2, hy - 1), (hx + 8, hy + 1), (hx + 8, hy + 3), (hx + 1, hy + 4)],
           lambda x, y: r[3] if y <= hy + 1 else belly[2])
    c.set(hx + 8, hy + 1, (34, 28, 36))                    # truffe
    c.poly([(hx - 3, hy - 2), (hx - 2, hy - 8), (hx + 0.5, hy - 2.5)], r[3])
    c.poly([(hx - 0.5, hy - 2.5), (hx + 1, hy - 8), (hx + 2.5, hy - 2)], r[4])
    c.set(hx + 2, hy - 1, (250, 210, 70))
    c.set(hx + 2, hy, (120, 80, 20))
    c.outline(0.8)
    return c


def wolf_sheet(fur: str = "#8a8a98") -> px.Canvas:
    """Planche du loup : deux images de course, tourné vers la droite."""
    return px.sheet([[wolf_frame(0, fur), wolf_frame(1, fur)]])
