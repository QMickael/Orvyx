"""Ruines d'un bâtiment faites de son image (pur Python et PIL, sans Qt) :
voir :func:`ruin`. SpritEd s'en sert (Image → Faire des ruines…) ; le
composant Health d'une entité les affiche à sa mort (réglage « Image des
restes »).
"""

from __future__ import annotations

import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter


def guess_footprint(img: Image.Image, isometric: bool = True) -> tuple[float, float]:
    """``(pieds, emprise)`` probables d'un bâtiment : son emprise remplit la
    largeur de sa partie visible, son bas touche le bas de l'image."""
    box = img.convert("RGBA").getchannel("A").getbbox() or (0, 0, img.width, img.height)
    width, below = box[2] - box[0], img.height - box[3]
    if isometric:
        size = width / 2 * 0.9
        return below + size / 2, size
    size = width * 0.9
    return below + size / 4, size


def ruin(img: Image.Image, foot: float, size: float, seed: int = 0,
         isometric: bool = True) -> Image.Image:
    """Ruine d'un bâtiment, faite de son image ``img`` (pieds ``foot`` px
    au-dessus du bas, emprise ``size`` : en isométrique un losange de
    2·size × size, sinon une ellipse de size × size/2) : le bas des murs,
    brisé en dents de scie et calciné, sur un sol brûlé, et des débris du
    bâtiment lui-même éparpillés sur l'emprise. Même taille et même bas que
    ``img`` : elle se pose à sa place avec les mêmes pieds."""
    rnd = random.Random(seed)
    img = img.convert("RGBA")
    if not isometric:
        size = size / 2                                 # demi-largeur : comme le losange
    W, H = img.size
    cx, cy = W / 2, H - foot
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    # Sol brûlé : le losange de l'emprise, taché.
    burn = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(burn)
    if isometric:
        d.polygon([(cx - size, cy), (cx, cy - size / 2), (cx + size, cy), (cx, cy + size / 2)],
                  fill=190)
    else:
        d.ellipse((cx - size, cy - size / 2, cx + size, cy + size / 2), fill=190)
    for _ in range(14):
        x, y = cx + rnd.uniform(-0.8, 0.8) * size, cy + rnd.uniform(-0.35, 0.35) * size
        r = rnd.uniform(0.12, 0.25) * size
        d.ellipse((x - r, y - r / 2, x + r, y + r / 2), fill=rnd.randint(90, 190))
    burn = burn.filter(ImageFilter.GaussianBlur(size * 0.08))
    soot = Image.new("RGBA", (W, H), (30, 24, 20, 0))
    soot.putalpha(burn)
    out.alpha_composite(soot)
    # Le bas des murs : coupé en dents de scie au-dessus du sol.
    keep = Image.new("L", (W, H), 0)
    kd = ImageDraw.Draw(keep)
    base = cy - size * 0.12
    x, h, pts = 0.0, 0.0, []
    while x <= W:                         # profil irrégulier : des pans plus hauts que d'autres
        h = max(-0.1, min(0.3, h + rnd.uniform(-0.1, 0.1)))
        pts.append((x, base - h * size + rnd.uniform(-2, 2)))
        x += rnd.uniform(3, 7)
    kd.polygon(pts + [(W, H), (0, H)], fill=255)
    walls = img.copy()
    walls.putalpha(ImageChops.multiply(img.getchannel("A"), keep))
    out.alpha_composite(_charred(walls, rnd, 0.62))
    # Poutres calcinées encore debout, sur le pourtour de l'emprise.
    beams = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(beams)
    for _ in range(int(2 + size / 25)):
        t = rnd.uniform(0, 1)
        side = rnd.choice(((-1, 0, 0, -0.5), (0, -0.5, 1, 0), (-1, 0, 0, 0.5), (0, 0.5, 1, 0)))
        bx = cx + size * 0.85 * (side[0] + (side[2] - side[0]) * t)
        by = cy + size * 0.85 * (side[1] + (side[3] - side[1]) * t)
        tall, lean, w = rnd.uniform(0.14, 0.32) * size, rnd.uniform(-0.1, 0.1) * size, rnd.uniform(4.0, 6.5)
        top = (bx + lean, by - tall)
        bd.polygon([(bx - w / 2, by), (bx + w / 2, by), (top[0] + w / 3, top[1] + 2),
                    (top[0], top[1]), (top[0] - w / 3, top[1] + 3)],
                   fill=(44, 32, 24, 255))
        bd.line([(bx - w / 2 + 1, by), (top[0] - w / 3 + 0.5, top[1])], fill=(78, 58, 40, 255), width=1)
    out.alpha_composite(beams)
    # Débris : des morceaux du haut du bâtiment (toit, poutres), éparpillés.
    top = img.crop((0, 0, W, max(1, int(base))))
    for _ in range(int(14 + size / 5)):
        w = int(rnd.uniform(0.12, 0.26) * size) + 4
        h = int(w * rnd.uniform(0.45, 0.8)) + 2
        for _try in range(12):
            x0, y0 = rnd.randrange(0, max(1, W - w)), rnd.randrange(0, max(1, top.height - h))
            piece = top.crop((x0, y0, x0 + w, y0 + h))
            if piece.getchannel("A").point(lambda a: 255 if a > 200 else 0).getbbox() is not None:
                break
        mask = Image.new("L", (w, h), 0)                 # un éclat irrégulier
        ImageDraw.Draw(mask).polygon([(rnd.uniform(0, w * 0.3), rnd.uniform(0, h)),
                                      (rnd.uniform(w * 0.3, w * 0.7), 0),
                                      (w, rnd.uniform(0, h)),
                                      (rnd.uniform(w * 0.3, w * 0.7), h)], fill=255)
        piece.putalpha(ImageChops.multiply(piece.getchannel("A"), mask))
        piece = _charred(piece, rnd, 0.45).rotate(rnd.uniform(-70, 70), resample=Image.BICUBIC, expand=True)
        u, v = rnd.uniform(-1, 1), rnd.uniform(-1, 1)       # dans le losange
        if abs(u) + abs(v) > 0.9:
            u, v = u * 0.9 / (abs(u) + abs(v)), v * 0.9 / (abs(u) + abs(v))
        px, py = cx + u * size * 0.85, cy + v * size * 0.42
        out.alpha_composite(piece, (int(px - piece.width / 2), int(py - piece.height * 0.8)))
    return out




def _charred(img: Image.Image, rnd, amount: float = 0.55) -> Image.Image:
    """``img`` noircie par le feu (``amount`` : 0 à 1), plus sombre par endroits."""
    rgb = img.convert("RGB")
    dark = Image.blend(rgb, Image.new("RGB", img.size, (34, 26, 22)), amount)
    spots = Image.new("L", img.size, 0)
    sd = ImageDraw.Draw(spots)
    for _ in range(max(2, img.width * img.height // 600)):
        x, y = rnd.uniform(0, img.width), rnd.uniform(0, img.height)
        r = rnd.uniform(2, 7)
        sd.ellipse((x - r, y - r, x + r, y + r), fill=rnd.randint(60, 160))
    dark = Image.composite(Image.new("RGB", img.size, (18, 14, 12)), dark,
                           spots.filter(ImageFilter.GaussianBlur(2)))
    out = dark.convert("RGBA")
    out.putalpha(img.getchannel("A"))
    return out


def _charred(img: Image.Image, rnd, amount: float = 0.55) -> Image.Image:
    """``img`` noircie par le feu (``amount`` : 0 à 1), plus sombre par endroits."""
    rgb = img.convert("RGB")
    dark = Image.blend(rgb, Image.new("RGB", img.size, (34, 26, 22)), amount)
    spots = Image.new("L", img.size, 0)
    sd = ImageDraw.Draw(spots)
    for _ in range(max(2, img.width * img.height // 600)):
        x, y = rnd.uniform(0, img.width), rnd.uniform(0, img.height)
        r = rnd.uniform(2, 7)
        sd.ellipse((x - r, y - r, x + r, y + r), fill=rnd.randint(60, 160))
    dark = Image.composite(Image.new("RGB", img.size, (18, 14, 12)), dark,
                           spots.filter(ImageFilter.GaussianBlur(2)))
    out = dark.convert("RGBA")
    out.putalpha(img.getchannel("A"))
    return out
