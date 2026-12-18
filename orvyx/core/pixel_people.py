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


# ── Petits personnages (16 × 16, vue de dessus) ──────────────────────────────

SMALL = 16
SKELETON = {"skin": "#e8e2cc", "hair": "#d8d2bc", "tunic": "#6e647e", "belt": "#4a404e",
            "legs": "#d8d2bc", "boots": "#a8a290", "blade": "#b8bcc8", "style": "skull"}


def small_frame(style: dict, direction: str = "down", frame: int = 0) -> px.Canvas:
    """Petit personnage de 16 × 16 (tête ronde, corps trapu), même planche que
    :func:`person_frame` : ``frame`` 0 immobile, 1 et 2 les pas, 3 le coup."""
    r = _ramps(style)
    c = px.Canvas(SMALL, SMALL)
    flip = direction == "right"
    if flip:
        direction = "left"
    side = direction == "left"
    step = {1: 1, 2: -1}.get(frame, 0)
    skull = style.get("style") == "skull"
    # jambes
    for k, x in enumerate((6, 9) if not side else (7, 8)):
        lift = max(0, step if k == 0 else -step)
        dx = (step if k == 0 else -step) if side else 0
        for y in range(12, 16 - lift):
            ramp = r["boots"] if y >= 14 - lift else r["legs"]
            c.ramp_pixel(x + dx, y, ramp, 0.6 - (0.25 if side and k == 1 else 0))
    # bras du fond (profil)
    if side:
        c.ramp_pixel(9 - step, 9, r["tunic"], 0.2)
        c.ramp_pixel(9 - step, 10, r["skin"], 0.3)
    # corps
    for y in range(8, 13):
        half = 3.0 if not side else 2.4
        cx = 8 if not side else 8.2
        for x in range(math.floor(cx - half), math.ceil(cx + half)):
            n = (x + 0.5 - cx) / half
            level = px.lit(n, 0.2, math.sqrt(max(0.0, 1 - n * n)), 0.25)
            ramp = r["belt"] if y == 11 else r["tunic"]
            c.ramp_pixel(x, y, ramp, level)
            if skull and y in (9, 10) and x % 2 == 0 and not side and direction == "down":
                c.ramp_pixel(x, y, r["skin"], level)          # côtes
    if style.get("cape") and direction == "up":
        for y in range(8, 13):
            for x in range(5, 11):
                c.ramp_pixel(x, y, r["cape"], 0.55 - abs(x - 7.5) * 0.08)
    # bras
    if not side:
        for k, x in enumerate((4, 11)):
            swing = step if k == 0 else -step
            for y in range(8 + swing, 11 + swing):
                c.ramp_pixel(x, y, r["tunic"], 0.65 if k == 0 else 0.35)
            c.ramp_pixel(x, 11 + swing, r["skin"], 0.6)
    else:
        c.ramp_pixel(6 + step, 9, r["tunic"], 0.7)
        c.ramp_pixel(6 + step, 10, r["skin"], 0.7)
    # tête
    hx, hy = 8.0, 4.6
    c.sphere(hx, hy, 4.3, 4.1, r["skin"], bias=0.05)
    hair = r["hair"]
    if not skull:
        for y in range(0, 9):
            for x in range(3, 13):
                dx, dy = (x + 0.5 - hx) / 4.6, (y + 0.5 - hy) / 4.4
                d = dx * dx + dy * dy
                if d > 1:
                    continue
                if direction == "up":
                    cover = dy < 0.7
                elif side:
                    cover = dy < -0.25 or (dx > 0.25 and dy < 0.5)
                else:
                    cover = dy < -0.2 or (abs(dx) > 0.78 and dy < 0.4)
                if cover:
                    c.ramp_pixel(x, y, hair, px.lit(dx, dy, math.sqrt(max(0.0, 1 - d)), 0.25))
    eye = (34, 26, 40) if not skull else (20, 14, 24)
    if direction == "down":
        for ex in (6, 9):
            c.set(ex, 5, eye)
            if skull:
                c.set(ex, 4, eye)
                c.set(ex + 1, 5, eye)
        if skull:
            c.set(8, 7, eye)
    elif side:
        c.set(5, 5, eye)
        if skull:
            c.set(5, 4, eye)
            c.set(6, 5, eye)
    # épée
    if frame == 3 and r.get("blade"):
        blade, hilt = r["blade"], r["belt"]
        if direction == "down":
            for y in range(11, 16):
                c.ramp_pixel(12, y, blade, 0.9)
            c.set(11, 10, hilt[2])
            c.set(12, 10, hilt[2])
            c.set(13, 10, hilt[2])
        elif direction == "up":
            for y in range(0, 7):
                c.ramp_pixel(3, y, blade, 0.9)
            for x in (2, 3, 4):
                c.set(x, 7, hilt[2])
        else:
            for x in range(0, 5):
                c.ramp_pixel(x, 10, blade, 0.95)
            for y in (9, 10, 11):
                c.set(5, y, hilt[2])
    c.outline(0.78)
    return c.mirrored() if flip else c


def small_sheet(style: dict) -> px.Canvas:
    """Planche 4 × 4 de petits personnages (lignes bas, gauche, droite, haut)."""
    return px.sheet([[small_frame(style, d, f) for f in range(4)] for d in DIRECTIONS])


# ── Combattants de profil (beat'em up) ───────────────────────────────────────

#: Images d'une planche de combattant : repos, marche ×2, coup ×2, pied, garde, sonné.
FIGHTER_FRAMES = 8
FIGHTER_CLIPS = {"idle": "0", "walk": "1,0,2,0", "attack": "3", "attack2": "4",
                 "attack3": "5", "guard": "6", "hurt": "7"}

BRAWLER = {"skin": "#f0c096", "hair": "#3a2418", "shirt": "#eef0f4", "belt": "#2a2630",
           "pants": "#3a5cb0", "shoes": "#2a2630", "glove": "#d83a3a", "style": "short"}


def fighter_frame(style: dict, frame: int, width: int = 24, height: int = 32) -> px.Canvas:
    """Un combattant de profil, tourné vers la droite, dessiné dans un repère
    de 24 × 32 agrandi à ``width`` × ``height`` : ``frame`` de 0 à 7 (voir
    :data:`FIGHTER_CLIPS`)."""
    k = width / 24
    r = {key: px.ramp(style[key], 5) for key in ("skin", "hair", "shirt", "belt", "pants",
                                                    "shoes", "glove")}
    c = px.Canvas(width, height)
    lean = {3: 1, 4: 1, 5: -1, 7: -2}.get(frame, 0)
    bob = 1 if frame in (1, 2) else 0

    def limb(points, colors, level, thick=2.6):
        """Un membre en segments, épais de ``thick`` (repère 24 × 32)."""
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            n = max(1, round(max(abs(x1 - x0), abs(y1 - y0)) * k * 1.5))
            for i in range(n + 1):
                t = i / n
                cx, cy = (x0 + (x1 - x0) * t) * k, (y0 + (y1 - y0) * t) * k
                rad = thick * k / 2
                for y in range(math.floor(cy - rad), math.ceil(cy + rad)):
                    for x in range(math.floor(cx - rad), math.ceil(cx + rad)):
                        d = (x + 0.5 - cx) / rad
                        if abs(d) <= 1 and abs(y + 0.5 - cy) <= rad:
                            c.ramp_pixel(x, y, colors, level - d * 0.2 - (y + 0.5 - cy) / rad * 0.1)

    def fist(x, y, colors=None):
        c.sphere(x * k, y * k, 1.9 * k, 1.8 * k, colors or r["glove"], bias=0.05)

    hip_y = 20 + bob
    # --- jambe du fond, bras du fond --------------------------------------
    back_leg = {1: [(11, hip_y), (9, 26), (8, 31)], 2: [(11, hip_y), (13, 26), (14, 31)],
                5: [(10, hip_y), (9, 26), (8, 31)], 7: [(10, hip_y), (8, 26), (7, 31)]}
    pts = back_leg.get(frame, [(11, hip_y), (10, 26), (9, 31)])
    limb(pts, r["pants"], 0.3)
    c.rect((pts[-1][0] - 1.5) * k, 29.5 * k, (pts[-1][0] + 2.5) * k, 31.5 * k, r["shoes"][1])
    back_arm = {6: [(10, 11), (13, 13), (16, 9)], 7: [(10, 11), (6, 12), (3, 10)],
                3: [(10, 11), (11, 15), (14, 13)], 4: [(10, 11), (12, 15), (15, 13)]}
    arm = back_arm.get(frame, [(10, 11 + bob), (12, 15 + bob), (15, 12 + bob)])
    limb(arm, r["skin"], 0.25, 2.2)
    fist(arm[-1][0], arm[-1][1], [px.shade(col, 0.75) for col in r["glove"]])
    # --- torse ----------------------------------------------------------------
    for y in range(round(10 * k), round((hip_y + 1) * k)):
        yy = y / k
        cx = 11.5 + lean * (1 - (yy - 10) / 10)
        half = 3.8 - max(0, yy - 16) * 0.12
        for x in range(math.floor((cx - half) * k), math.ceil((cx + half) * k)):
            n = (x + 0.5 - cx * k) / (half * k)
            level = px.lit(n, 0.15, math.sqrt(max(0.0, 1 - n * n)), 0.25)
            ramp = r["belt"] if yy >= hip_y - 1 else r["shirt"]
            c.ramp_pixel(x, y, ramp, level)
    # --- jambe de devant -------------------------------------------------------
    front_leg = {1: [(13, hip_y), (15, 26), (16, 31)], 2: [(13, hip_y), (11, 26), (10, 31)],
                 5: [(13, hip_y - 1), (18, 19), (23, 18)], 7: [(13, hip_y), (14, 26), (15, 31)]}
    pts = front_leg.get(frame, [(13, hip_y), (14, 26), (15, 31)])
    limb(pts, r["pants"], 0.6)
    if frame == 5:
        c.rect(21 * k, 16.5 * k, 24 * k, 19.5 * k, r["shoes"][2])
    else:
        c.rect((pts[-1][0] - 1.5) * k, 29.5 * k, (pts[-1][0] + 3) * k, 31.5 * k, r["shoes"][2])
    # --- tête -------------------------------------------------------------------
    hx, hy = 12 + lean, 6 + bob
    c.sphere(hx * k, hy * k, 4.3 * k, 4.6 * k, r["skin"], bias=0.05)
    for y in range(round((hy - 5) * k), round((hy + 3) * k)):
        for x in range(round((hx - 5) * k), round((hx + 5) * k)):
            dx, dy = (x + 0.5 - hx * k) / (4.6 * k), (y + 0.5 - hy * k) / (4.9 * k)
            d = dx * dx + dy * dy
            if d > 1:
                continue
            bald = style.get("style") == "bald"
            cover = (dy < -0.35 + (0.12 if dx > 0.3 else 0)) or (dx < -0.3 and dy < 0.35)
            if style.get("style") == "spiky":
                cover = cover or (dy < -0.1 and (x // max(1, round(k))) % 2 == 0)
            if cover and not bald:
                c.ramp_pixel(x, y, r["hair"], px.lit(dx, dy, math.sqrt(max(0.0, 1 - d)), 0.3))
    if style.get("style") == "spiky":
        for i in range(3):
            c.ramp_pixel(round((hx - 2 + i * 2) * k), round((hy - 5.2) * k), r["hair"], 0.7)
    eye_x, eye_y = round((hx + 2.2) * k), round((hy - 0.2) * k)
    c.set(eye_x, eye_y, (24, 20, 30))
    c.set(eye_x, eye_y + 1, (24, 20, 30) if frame != 7 else r["skin"][2])
    if style.get("beard"):
        for x in range(round((hx - 1) * k), round((hx + 4) * k)):
            for y in range(round((hy + 2) * k), round((hy + 4.2) * k)):
                if c.opaque(x, y):
                    c.ramp_pixel(x, y, r["hair"], 0.4)
    # --- bras de devant ----------------------------------------------------------
    front_arm = {3: [(13, 11), (18, 11), (22, 11)], 4: [(13, 11), (17, 14), (21, 8)],
                 6: [(13, 11), (15, 12), (17, 7)], 7: [(13, 11), (9, 14), (6, 16)],
                 5: [(13, 11), (11, 14), (13, 10)]}
    arm = front_arm.get(frame, [(13, 11 + bob), (15, 15 + bob), (17, 11 + bob)])
    limb(arm, r["skin"], 0.65, 2.4)
    fist(arm[-1][0], arm[-1][1])
    c.outline(0.78)
    return c


def fighter_sheet(style: dict, width: int = 24, height: int = 32) -> px.Canvas:
    """Planche d'un combattant : les 8 images vers la droite, puis vers la gauche."""
    right = [fighter_frame(style, f, width, height) for f in range(FIGHTER_FRAMES)]
    return px.sheet([right, [f.mirrored() for f in right]])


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
