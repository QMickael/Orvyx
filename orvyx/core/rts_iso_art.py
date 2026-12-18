"""Images du modèle Stratégie en vue isométrique, dessinées par le code (PIL
seul) : bâtiments des camps, unités, arbres, buissons, mines, flèche.

Chaque face d'un bâtiment est une texture (pierre, crépi, colombages,
planches, chaume, tuiles) plaquée par une transformation affine, dessinée trois
fois plus grande puis réduite (bords lissés) ; un trait sombre détoure le tout.

Géométrie : une emprise de ``size`` px de l'espace de la carte est un losange
de ``2 × size`` px de large à l'écran. Un point (u, v) de la carte (en px,
depuis le coin du haut de l'emprise) et une hauteur z (px d'écran) donnent à
l'écran x = Ox + (u − v), y = Oy + (u + v)/2 − z. Chaque dessin rend
``(image, foot)`` : ``foot`` est la hauteur des pieds (le centre de
l'emprise) au-dessus du bas de l'image (réglage ``foot`` du Sprite).
"""

from __future__ import annotations

import math
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter

SS = 3                      # sur-échantillonnage
OUTLINE = (34, 26, 22, 255)


# ── Outils ───────────────────────────────────────────────────────────────────

def noise(w: int, h: int, scale: float, seed: int) -> Image.Image:
    """Bruit lisse (L, 0-255) de période ``scale`` pixels."""
    rng = random.Random(seed)
    sw, sh = max(2, int(w / scale) + 2), max(2, int(h / scale) + 2)
    small = Image.new("L", (sw, sh))
    small.putdata([rng.randrange(256) for _ in range(sw * sh)])
    return small.resize((w, h), Image.BICUBIC)


def fbm(w: int, h: int, scale: float, seed: int, octaves: int = 3) -> Image.Image:
    """Bruit fractal (plusieurs octaves de :func:`noise`), en niveaux de gris."""
    out = noise(w, h, scale, seed)
    for k in range(1, octaves):
        out = Image.blend(out, noise(w, h, scale / 2 ** k, seed + k), 0.5 / k)
    return out


def tint(gray: Image.Image, dark: tuple, light: tuple) -> Image.Image:
    """Bruit gris → couleurs entre ``dark`` et ``light``."""
    lut = []
    for ch in range(3):
        lut += [round(dark[ch] + (light[ch] - dark[ch]) * i / 255) for i in range(256)]
    return Image.merge("RGB", [gray] * 3).point(lut)


def mul(img: Image.Image, k: float) -> Image.Image:
    """``img`` assombrie (``k`` < 1) ou éclaircie (``k`` > 1)."""
    return img.point(lambda v: max(0, min(255, round(v * k))))


def shade_rgb(c: tuple, k: float) -> tuple:
    """Assombrit (k < 1, vers le bleu) ou éclaircit (k > 1, vers le jaune)."""
    r, g, b = c[:3]
    if k < 1:
        return (round(r * k * 0.92), round(g * k * 0.96), round(min(255, b * k * 1.08 + 6)))
    t = k - 1
    return (min(255, round(r + (255 - r) * t)), min(255, round(g + (245 - g) * t)),
            min(255, round(b + (200 - b) * t * 0.8)))


def affine(screen: list, tex: list) -> tuple:
    """Coefficients PIL (écran → texture) pour 3 points appariés."""
    (x0, y0), (x1, y1), (x2, y2) = screen
    det = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
    out = []
    for k in range(2):
        t0, t1, t2 = (p[k] for p in tex)
        a = ((t1 - t0) * (y2 - y0) - (t2 - t0) * (y1 - y0)) / det
        b = ((x1 - x0) * (t2 - t0) - (x2 - x0) * (t1 - t0)) / det
        c = t0 - a * x0 - b * y0
        out += [a, b, c]
    return tuple(out)


class Sheet:
    """Une image en cours, sur-échantillonnée ; coordonnées en px finaux."""

    def __init__(self, w: int, h: int, ox: float = 0, oy: float = 0) -> None:
        self.w, self.h = w, h
        self.img = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
        self.ox, self.oy = ox, oy           # sommet du haut de l'emprise

    def p(self, u: float, v: float, z: float = 0.0) -> tuple[float, float]:
        """Point de l'écran du point ``(u, v)`` de la carte, à la hauteur ``z``."""
        return self.ox + (u - v), self.oy + (u + v) / 2 - z

    def _s(self, pts):
        return [(x * SS, y * SS) for x, y in pts]

    def poly(self, pts, color) -> None:
        """Polygone plein (points de l'écran)."""
        ImageDraw.Draw(self.img).polygon(self._s(pts), fill=tuple(color))

    def face(self, pts, tex: Image.Image, tex_pts: list, k: float = 1.0) -> None:
        """Polygone ``pts`` rempli de ``tex`` ; ses 3 premiers sommets vont sur
        ``tex_pts`` (px de la texture)."""
        if k != 1.0:
            tex = mul(tex, k)
        spts = self._s(pts)
        data = affine(spts[:3], tex_pts)
        warped = tex.convert("RGBA").transform(self.img.size, Image.AFFINE, data,
                                               resample=Image.BILINEAR)
        mask = Image.new("L", self.img.size, 0)
        ImageDraw.Draw(mask).polygon(spts, fill=255)
        self.img.paste(warped, (0, 0), mask)

    def overlay(self, pts, tex: Image.Image, tex_pts: list, layer: Image.Image | None = None) -> None:
        """Comme ``face`` mais en mélange : ``tex`` (RGBA) se pose par-dessus
        avec sa transparence (dégradés d'ombre, de lumière)."""
        target = self.img if layer is None else layer
        spts = self._s(pts)
        warped = tex.convert("RGBA").transform(target.size, Image.AFFINE, affine(spts[:3], tex_pts),
                                               resample=Image.BILINEAR)
        mask = Image.new("L", target.size, 0)
        ImageDraw.Draw(mask).polygon(spts, fill=255)
        warped.putalpha(ImageChops.multiply(warped.getchannel("A"), mask))
        target.alpha_composite(warped)

    def ellipse(self, cx, cy, rx, ry, color) -> None:
        """Ellipse pleine de centre ``(cx, cy)`` et de rayons ``rx``, ``ry``."""
        ImageDraw.Draw(self.img).ellipse(((cx - rx) * SS, (cy - ry) * SS, (cx + rx) * SS,
                                          (cy + ry) * SS), fill=tuple(color))

    def line(self, pts, color, width: float = 1.0) -> None:
        """Trait passant par ``pts``, de ``width`` pixels."""
        ImageDraw.Draw(self.img).line(self._s(pts), fill=tuple(color),
                                      width=max(1, round(width * SS)))

    def shadow(self, pts, alpha: int = 90, blur: float = 3.0) -> None:
        """Ombre portée douce, sous ce qui est déjà dessiné."""
        layer = Image.new("L", self.img.size, 0)
        ImageDraw.Draw(layer).polygon(self._s(pts), fill=alpha)
        layer = layer.filter(ImageFilter.GaussianBlur(blur * SS))
        dark = Image.new("RGBA", self.img.size, (16, 22, 30, 0))
        dark.putalpha(layer)
        dark.alpha_composite(self.img)
        self.img = dark

    def result(self, outline: bool = True) -> Image.Image:
        """L'image finale, réduite (bords lissés), détourée d'un trait sombre si ``outline``."""
        out = self.img.resize((self.w, self.h), Image.LANCZOS)
        if outline:
            a = out.getchannel("A").point(lambda v: 255 if v > 150 else 0)
            ring = ImageChops.subtract(a.filter(ImageFilter.MaxFilter(3)), a)
            line = Image.new("RGBA", out.size, OUTLINE)
            line.putalpha(ring.point(lambda v: 170 if v else 0))
            line.alpha_composite(out)
            out = line
        return out


# ── Textures ─────────────────────────────────────────────────────────────────

def stone_tex(w: int, h: int, base=(150, 144, 132), block=(18, 10), seed=1) -> Image.Image:
    """Texture de pierres appareillées (blocs de ``block`` px)."""
    bw, bh = block[0] * SS, block[1] * SS
    rng = random.Random(seed)
    img = tint(fbm(w, h, 14 * SS, seed), shade_rgb(base, 0.8), shade_rgb(base, 1.12))
    d = ImageDraw.Draw(img, "RGBA")
    mortar = (*shade_rgb(base, 0.55), 255)
    for row in range(h // bh + 2):
        off = (row % 2) * bw // 2
        for col in range(-1, w // bw + 2):
            x0, y0 = col * bw + off + rng.randrange(-SS, SS + 1), row * bh
            k = rng.uniform(-28, 28)
            d.rectangle((x0, y0, x0 + bw, y0 + bh), fill=(*[max(0, min(255, round(c + k)))
                                                             for c in base], 70))
            d.line((x0, y0, x0 + bw, y0), fill=mortar, width=SS)
            d.line((x0, y0, x0, y0 + bh), fill=mortar, width=SS)
            d.line((x0 + SS, y0 + SS, x0 + bw - SS, y0 + SS), fill=(255, 250, 235, 50), width=SS)
    return img


def plaster_tex(w: int, h: int, base=(222, 206, 176), seed=2) -> Image.Image:
    """Texture de crépi."""
    return tint(fbm(w, h, 10 * SS, seed), shade_rgb(base, 0.86), shade_rgb(base, 1.08))


def timber_tex(w: int, h: int, beams=(92, 60, 38), seed=3, step=22) -> Image.Image:
    """Texture de colombages : crépi et poutres tous les ``step`` px."""
    img = plaster_tex(w, h, seed=seed)
    d = ImageDraw.Draw(img)
    s = step * SS
    bw = round(3.2 * SS)
    for x in range(0, w + 1, s):
        d.line((x, 0, x, h), fill=beams, width=bw)
    for y in (bw // 2, h // 2, h - bw // 2):
        d.line((0, y, w, y), fill=beams, width=bw)
    for x in range(0, w - s + 1, s * 2):
        d.line((x, h // 2, x + s, bw), fill=beams, width=bw - SS)
    return img


def planks_tex(w: int, h: int, base=(128, 88, 54), seed=4, vertical=True) -> Image.Image:
    """Texture de planches (verticales ou horizontales)."""
    img = tint(fbm(w, h, 8 * SS, seed), shade_rgb(base, 0.75), shade_rgb(base, 1.12))
    d = ImageDraw.Draw(img)
    step = 7 * SS
    for k in range(0, (w if vertical else h) + step, step):
        c = shade_rgb(base, 0.55)
        d.line((k, 0, k, h) if vertical else (0, k, w, k), fill=c, width=SS)
    return img


def tiles_tex(w: int, h: int, base, seed=6) -> Image.Image:
    """Tuiles de toit : petites écailles, chacune sa nuance, bord bas ombré,
    quelques plaques de mousse ; rangs horizontaux, joints décalés."""
    rng = random.Random(seed)
    img = tint(fbm(w, h, 16 * SS, seed), darken(base, 0.82), shade_rgb(base, 1.06))
    d = ImageDraw.Draw(img, "RGBA")
    rh, tw = 4 * SS, 5 * SS
    for r in range(h // rh + 2):
        y = r * rh
        for x in range(-((r % 2) * tw // 2), w, tw):
            k = rng.uniform(0.84, 1.14)
            c = shade_rgb(base, k) if k > 1 else darken(base, k)
            d.rounded_rectangle((x + 1, y, x + tw - 1, y + rh + SS), radius=SS + 1, fill=(*c, 255))
            d.line((x + SS, y + SS, x + tw - 2 * SS, y + SS), fill=(255, 244, 222, 70), width=SS)
            d.line((x + 1, y + rh, x + tw - 1, y + rh), fill=(*darken(base, 0.45), 255), width=SS)
    for _ in range(w * h // (2600 * SS * SS)):                 # mousse, salissures
        x, y, r = rng.randrange(w), rng.randrange(h), rng.uniform(3, 8) * SS
        d.ellipse((x - r, y - r * 0.6, x + r, y + r * 0.6), fill=(70, 96, 46, 60))
    return img


def thatch_tex(w: int, h: int, seed=5) -> Image.Image:
    """Chaume : bottes de paille en rangs, brins clairs et sombres."""
    rng = random.Random(seed)
    img = tint(fbm(w, h, 9 * SS, seed), (112, 82, 40), (206, 172, 96))
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(w * h // (9 * SS * SS)):
        x, y = rng.randrange(w), rng.randrange(h)
        d.line((x, y, x + rng.randrange(-SS, SS + 1), y + rng.randrange(4, 9) * SS),
               fill=(84, 58, 26, 110) if rng.random() < 0.55 else (246, 222, 150, 90), width=SS)
    for y in range(0, h, 8 * SS):                               # rangs de bottes
        d.line((0, y, w, y), fill=(76, 52, 22, 150), width=2 * SS)
        d.line((0, y + 2 * SS, w, y + 2 * SS), fill=(240, 210, 140, 60), width=SS)
    return img


def dirt_tex(w: int, h: int, base=(140, 116, 80), seed=0) -> Image.Image:
    """Terre battue, cailloux."""
    rng = random.Random(seed)
    img = tint(fbm(w, h, 9 * SS, seed), darken(base, 0.76), shade_rgb(base, 1.1))
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(w * h // (70 * SS * SS)):
        x, y, r = rng.randrange(w), rng.randrange(h), rng.uniform(0.6, 1.6) * SS
        light = rng.random() < 0.5
        d.ellipse((x - r, y - r * 0.7, x + r, y + r * 0.7),
                  fill=(206, 196, 176, 150) if light else (70, 56, 40, 130))
    return img


def cobble_tex(w: int, h: int, base=(150, 144, 134), seed=0) -> Image.Image:
    """Pavés ronds, joints de terre."""
    rng = random.Random(seed)
    img = tint(fbm(w, h, 10 * SS, seed), (82, 70, 54), (112, 96, 74))
    d = ImageDraw.Draw(img, "RGBA")
    step = 5 * SS
    for row in range(h // step + 2):
        for col in range(w // step + 2):
            x = col * step + (row % 2) * step // 2 + rng.randrange(-SS, SS + 1)
            y = row * step + rng.randrange(-SS, SS + 1)
            k = rng.uniform(0.82, 1.16)
            c = shade_rgb(base, k) if k > 1 else darken(base, k)
            d.ellipse((x, y, x + step - SS, y + step - SS), fill=(*c, 255))
            d.ellipse((x + SS, y + SS, x + step // 2, y + step // 2), fill=(255, 250, 236, 60))
    return img


# ── Bâtiments ────────────────────────────────────────────────────────────────

#: Couleurs des camps (comme :data:`orvyx.core.rts_template.CAMP_COLORS`) :
#: toits, drapeaux, liserés.
CAMPS = {1: {"roof": (60, 92, 164), "flag": (52, 108, 230), "trim": (232, 238, 255)},
         2: {"roof": (170, 60, 44), "flag": (214, 44, 44), "trim": (255, 232, 210)},
         3: {"roof": (58, 124, 62), "flag": (70, 184, 82), "trim": (230, 250, 226)},
         4: {"roof": (176, 140, 40), "flag": (236, 196, 48), "trim": (255, 246, 214)}}

WOOD = (98, 64, 38)
DARK_WOOD = (66, 42, 26)
IRON = (44, 42, 46)
SILL = (200, 190, 170)
PLASTER = (226, 212, 182)
STONE = (162, 154, 140)
SHADOW = (22, 18, 28)


def darken(c, k):
    """Multiplie une couleur (garde son alpha)."""
    out = tuple(max(0, min(255, round(v * k))) for v in c[:3])
    return (*out, c[3]) if len(c) == 4 else out


def mean_color(img: Image.Image) -> tuple:
    """Couleur moyenne de ``img`` (RGB)."""
    return img.convert("RGB").resize((1, 1), Image.BOX).getpixel((0, 0))


def vgrad(h: float, stops) -> Image.Image:
    """Dégradé vertical RGBA de 4 × h·SS px ; ``stops`` : [(t, rgba)] croissants."""
    n = max(2, round(h * SS))
    rows = []
    for y in range(n):
        t = y / (n - 1)
        for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
            if t0 <= t <= t1:
                f = (t - t0) / (t1 - t0) if t1 > t0 else 0.0
                rows.append(tuple(round(a + (b - a) * f) for a, b in zip(c0, c1)))
                break
        else:
            rows.append(stops[-1][1] if t > stops[-1][0] else stops[0][1])
    img = Image.new("RGBA", (4, n))
    img.putdata([px for px in rows for _ in range(4)])
    return img


def wall_shade(hz: float, eave: bool) -> Image.Image:
    """Ombre d'un mur : sous l'avant-toit en haut (ou reflet si pas de toit),
    occlusion au pied."""
    e, g = min(0.45, 6 / hz), min(0.4, 7 / hz)
    top = [(0, (*SHADOW, 135)), (e, (*SHADOW, 0))] if eave else \
          [(0, (255, 248, 226, 50)), (min(0.3, 2.5 / hz), (255, 248, 226, 0))]
    return vgrad(hz, top + [(1 - g, (*SHADOW, 0)), (1, (*SHADOW, 95))])


class Wall:
    """Une face visible d'un bâtiment, en coordonnées locales (a, z) :
    côté ``"L"`` : v = ``at``, a = u (vers la droite de l'écran) ;
    côté ``"R"`` : u = ``at``, a = v (vers la gauche de l'écran). Les couleurs
    de la face droite, à l'ombre, sont assombries."""

    def __init__(self, b: "Building", side: str, at: float) -> None:
        self.b, self.side, self.at = b, side, at
        self.k = 1.0 if side == "L" else 0.68

    def pt(self, a, z):
        """Point de l'écran du point ``a`` le long du mur, à la hauteur ``z``."""
        return self.b.p(a, self.at, z) if self.side == "L" else self.b.p(self.at, a, z)

    def poly(self, pts, color) -> None:
        """Polygone plein sur le mur (points ``(a, z)``)."""
        self.b.sheet.poly([self.pt(a, z) for a, z in pts], darken(color, self.k))

    def rect(self, a0, a1, z0, z1, color) -> None:
        """Rectangle plein sur le mur, de ``a0`` à ``a1`` et de ``z0`` à ``z1``."""
        self.poly([(a0, z0), (a1, z0), (a1, z1), (a0, z1)], color)

    def beam(self, a0, z0, a1, z1, color=WOOD, w=1.6) -> None:
        """Poutre de ``(a0, z0)`` à ``(a1, z1)``, de ``w`` px."""
        self.b.sheet.line([self.pt(a0, z0), self.pt(a1, z1)], darken(color, self.k), w)

    def arch(self, a, half, z0, h, color) -> None:
        """Rectangle à haut arrondi, centré en ``a``."""
        zs = z0 + h - half * 0.9
        pts = [(a - half, z0), (a + half, z0), (a + half, zs)]
        pts += [(a + half * math.cos(t), zs + half * 0.9 * math.sin(t))
                for t in (math.pi * i / 10 for i in range(1, 10))]
        self.poly(pts + [(a - half, zs)], color)

    def timber(self, a0, a1, z0, z1, color=WOOD, bay=10.0, seed=0) -> None:
        """Colombages : sablière, poteaux, traverse et décharges en croix ou en V."""
        rng = random.Random(seed)
        lo, hi = min(a0, a1), max(a0, a1)
        n = max(1, round((hi - lo) / bay))
        step = (hi - lo) / n
        mid = z0 + (z1 - z0) * 0.48
        for i in range(n):
            a, c = lo + i * step, lo + (i + 1) * step
            kind = rng.choice(("x", "v", "k", "none"))
            if kind == "x":
                self.beam(a, z0, c, mid, color, 1.2)
                self.beam(a, mid, c, z0, color, 1.2)
            elif kind == "v":
                self.beam(a, z1, (a + c) / 2, mid, color, 1.2)
                self.beam(c, z1, (a + c) / 2, mid, color, 1.2)
            elif kind == "k":
                self.beam(a, mid, c, z1, color, 1.2)
        for i in range(n + 1):
            self.beam(lo + i * step, z0, lo + i * step, z1, color, 2.2 if i in (0, n) else 1.5)
        for z, w in ((z0 + 0.7, 2.0), (mid, 1.4), (z1 - 0.6, 2.0)):
            self.beam(lo, z, hi, z, color, w)

    def quoins(self, a, z0, z1, inward: int, color=STONE, block=4.0) -> None:
        """Chaîne d'angle : pierres alternées longues et courtes à l'arête ``a``."""
        z, i = z0, 0
        while z < z1 - 0.5:
            top = min(z1, z + block)
            length = 5.0 if i % 2 == 0 else 3.0
            self.rect(a, a + inward * length, z, top, shade_rgb(color, 1.04) if i % 2 else color)
            self.beam(a, z + 0.3, a + inward * length, z + 0.3, darken(color, 0.55), 0.6)
            z, i = top, i + 1

    def window(self, a, z, w=5.0, h=7.0, shutters=None, flowers=False, light=False) -> None:
        """Fenêtre : cadre, vitres à croisillons et reflet, appui de pierre,
        volets ouverts (couleur ``shutters``) et jardinière en option."""
        if shutters:
            for sgn in (-1, 1):
                x0 = a + sgn * (w / 2 + 0.8)
                x1 = x0 + sgn * (w / 2 + 0.6)
                self.rect(min(x0, x1), max(x0, x1), z - 0.4, z + h + 0.4, shutters)
                self.beam((x0 + x1) / 2, z, (x0 + x1) / 2, z + h, darken(shutters, 0.62), 0.5)
                self.beam(x0, z + h * 0.3, x1, z + h * 0.3, darken(shutters, 0.62), 0.5)
                self.beam(x0, z + h * 0.75, x1, z + h * 0.75, darken(shutters, 0.62), 0.5)
        self.rect(a - w / 2 - 0.9, a + w / 2 + 0.9, z - 0.9, z + h + 0.9, DARK_WOOD)
        glass = (255, 204, 112) if light else (44, 52, 70)
        self.rect(a - w / 2, a + w / 2, z, z + h, glass)
        self.poly([(a - w / 2, z + h), (a - w / 2 + w * 0.5, z + h), (a - w / 2, z + h * 0.35)],
                  (255, 236, 180) if light else (98, 120, 150))
        self.beam(a, z, a, z + h, DARK_WOOD, 0.7)
        self.beam(a - w / 2, z + h * 0.55, a + w / 2, z + h * 0.55, DARK_WOOD, 0.7)
        self.rect(a - w / 2 - 1.6, a + w / 2 + 1.6, z - 2.0, z - 0.7, SILL)
        if flowers:
            self.rect(a - w / 2 - 1, a + w / 2 + 1, z - 4.2, z - 2.0, (120, 78, 44))
            rng = random.Random(int(a * 7 + z))
            for _ in range(7):
                fa = a + rng.uniform(-w / 2 - 0.6, w / 2 + 0.6)
                x, y = self.pt(fa, z - 1.4)
                self.b.sheet.ellipse(x, y, 1.0, 1.0, darken((70, 130, 56), self.k))
                if rng.random() < 0.6:
                    self.b.sheet.ellipse(x, y - 0.6, 0.7, 0.7,
                                         darken(rng.choice([(230, 70, 80), (250, 220, 80), (240, 240, 250)]),
                                                self.k))

    def slit(self, a, z, h=7.0) -> None:
        """Meurtrière."""
        self.rect(a - 1.4, a + 1.4, z - 0.6, z + h + 0.6, darken(STONE, 0.8))
        self.rect(a - 0.6, a + 0.6, z, z + h, (26, 24, 30))

    def door(self, a, z0, w=8.0, h=12.0, wood=(112, 72, 42), surround=STONE, double=False) -> None:
        """Porte cintrée : encadrement de pierre, planches, pentures, poignée."""
        self.arch(a, w / 2 + 1.6, z0, h + 1.6, surround)
        self.arch(a, w / 2, z0, h, darken(wood, 0.45))
        self.arch(a, w / 2 - 0.7, z0, h - 0.8, wood)
        n = 4 if double else 3
        for i in range(1, n):
            x = a - w / 2 + 0.7 + i * (w - 1.4) / n
            self.beam(x, z0, x, z0 + h - 1.6, darken(wood, 0.62), 0.6 if not double or i != n // 2 else 1.1)
        for zz in (z0 + h * 0.22, z0 + h * 0.62):
            self.beam(a - w / 2 + 0.7, zz, a + w / 2 - 0.7, zz, IRON, 0.9)
        x, y = self.pt(a + (0.0 if double else w * 0.28), z0 + h * 0.42)
        self.b.sheet.ellipse(x, y, 0.7, 0.7, (200, 186, 140))

    def banner(self, a, ztop, w, h, color, trim) -> None:
        """Bannière suspendue à une hampe, pointe en bas, emblème losange."""
        self.beam(a - w / 2 - 1.2, ztop + 0.4, a + w / 2 + 1.2, ztop + 0.4, DARK_WOOD, 1.1)
        self.poly([(a - w / 2, ztop), (a + w / 2, ztop), (a + w / 2, ztop - h),
                   (a, ztop - h - w * 0.55), (a - w / 2, ztop - h)], darken(color, 0.62))
        self.poly([(a - w / 2 + 0.7, ztop - 0.3), (a + w / 2 - 0.7, ztop - 0.3), (a + w / 2 - 0.7, ztop - h),
                   (a, ztop - h - w * 0.4), (a - w / 2 + 0.7, ztop - h)], color)
        zc = ztop - h * 0.5
        self.poly([(a, zc + w * 0.42), (a + w * 0.3, zc), (a, zc - w * 0.42), (a - w * 0.3, zc)], trim)
        self.beam(a - w / 2 + 1.2, ztop - 1.4, a + w / 2 - 1.2, ztop - 1.4, trim, 0.5)

    def torch(self, a, z) -> None:
        """Torche accrochée au mur en ``a``, à la hauteur ``z``, avec sa lueur."""
        self.beam(a, z - 3, a, z, IRON, 0.9)
        x, y = self.pt(a, z + 1.2)
        self.b.sheet.ellipse(x, y, 2.4, 2.4, (255, 170, 60, 90))
        self.b.sheet.ellipse(x, y, 1.2, 1.6, (255, 214, 110))


class Building:
    """Toile d'un bâtiment d'emprise ``size`` px de la carte (carrée), de
    hauteur ``height`` px d'écran au plus ; ``foot`` : hauteur des pieds (le
    centre de l'emprise) au-dessus du bas de l'image. Le sol (cour, terre
    battue) est sur un calque à part, sous le bâtiment et sans contour."""

    def __init__(self, size: int, height: int, margin: int = 26) -> None:
        self.size = size
        self.margin = margin
        w = 2 * size + 2 * margin
        h = size + height + margin + 4
        self.sheet = Sheet(w, h, ox=w / 2, oy=height + margin)
        self.under = Image.new("RGBA", self.sheet.img.size, (0, 0, 0, 0))
        self.foot = size / 2 + 4

    def p(self, u, v, z=0.0):
        """Point de l'écran du point ``(u, v)`` de l'emprise, à la hauteur ``z``."""
        return self.sheet.p(u, v, z)

    def wall(self, side: str, at: float) -> Wall:
        """Le mur ``side`` (« L » : gauche, « R » : droite) posé en ``at``."""
        return Wall(self, side, at)

    # ── Sol ──
    def yard(self, u0, u1, v0, v1, tex: Image.Image, soft: float = 2.5, seed: int = 0) -> None:
        """Cour au sol aux bords irréguliers (sous tout le reste)."""
        s, p = self.sheet, self.p
        size = self.under.size
        pts = s._s([p(u0, v0), p(u1, v0), p(u1, v1), p(u0, v1)])
        warped = tex.convert("RGBA").transform(
            size, Image.AFFINE, affine(pts[:3], [(0, 0), ((u1 - u0) * SS, 0), ((u1 - u0) * SS, (v1 - v0) * SS)]),
            resample=Image.BILINEAR)
        mask = Image.new("L", size, 0)
        ImageDraw.Draw(mask).polygon(pts, fill=255)
        mask = mask.filter(ImageFilter.GaussianBlur(soft * SS))
        grain = noise(size[0], size[1], 4 * SS, seed + 77).point(lambda v: v // 2 + 64)
        a = ImageChops.add(mask, grain, 1.0, -128).point(lambda v: 0 if v < 110 else min(255, (v - 110) * 4))
        warped.putalpha(a)
        self.under.alpha_composite(warped)

    def ground_shadow(self, u0, u1, v0, v1, height):
        """Ombre portée vers la droite (lumière en haut à gauche)."""
        p = self.p
        d = min(height * 0.3, self.margin * 0.9)
        self.sheet.shadow([p(u0, v0), p(u1 + d, v0 - d * 0.3), p(u1 + d, v1 - d * 0.1),
                           p(u1, v1), p(u0, v1)], alpha=100, blur=2.5)

    # ── Volumes ──
    def box(self, u0, u1, v0, v1, z0, z1, left, right=None, top=None, scale=1.0,
            eave=False, ao=True):
        """Pavé : faces visibles (v = v1 à gauche, u = u1 à droite, dessus),
        ombrées (avant-toit, pied du mur) et arête avant éclairée."""
        s, p = self.sheet, self.p
        right = right or left
        lp = [p(u0, v1, z1), p(u1, v1, z1), p(u1, v1, z0), p(u0, v1, z0)]
        rp = [p(u1, v1, z1), p(u1, v0, z1), p(u1, v0, z0), p(u1, v1, z0)]
        s.face(lp, left, [(0, 0), ((u1 - u0) * SS * scale, 0), ((u1 - u0) * SS * scale, (z1 - z0) * SS * scale)])
        s.face(rp, right, [(0, 0), ((v1 - v0) * SS * scale, 0), ((v1 - v0) * SS * scale, (z1 - z0) * SS * scale)],
               0.66)
        if top is not None:
            s.face([p(u0, v0, z1), p(u1, v0, z1), p(u1, v1, z1), p(u0, v1, z1)], top,
                   [(0, 0), ((u1 - u0) * SS, 0), ((u1 - u0) * SS, (v1 - v0) * SS)], 1.08)
        if ao and z1 - z0 > 4:
            g = wall_shade(z1 - z0, eave)
            gt = [(0, 0), (4, 0), (4, g.size[1])]
            s.overlay(lp, g, gt)
            s.overlay(rp, g, gt)
        s.line([p(u1, v1, z0), p(u1, v1, z1)], (255, 246, 222, 90), 0.8)
        if top is not None:
            s.line([p(u0, v1, z1), p(u1, v1, z1), p(u1, v0, z1)], (255, 246, 222, 80), 0.7)

    def plinth(self, u0, u1, v0, v1, h=3, color=(118, 112, 100)):
        """Socle de pierre de hauteur ``h`` sous le bâtiment."""
        st = stone_tex(400 * SS // 3, 60 * SS // 3, color, block=(10, 5), seed=9)
        self.box(u0, u1, v0, v1, 0, h, st, top=st, ao=False)

    # ── Toits ──
    def _pan_shade(self, pts, slope):
        g = vgrad(slope, [(0, (255, 246, 220, 70)), (0.12, (255, 246, 220, 0)),
                          (0.75, (*SHADOW, 0)), (1, (*SHADOW, 70))])
        self.sheet.overlay(pts, g, [(0, g.size[1]), (4, g.size[1]), (4, 0)])

    def roof_u(self, u0, u1, v0, v1, z, rise, tex, gable_tex, overhang=3.0, trim=WOOD, frame=True):
        """Toit à deux pans, faîtage le long de u : pan gauche (vers v1)
        visible, pignon à droite (u = u1) : colombages, rives de bois, faîtière."""
        p, s = self.p, self.sheet
        col = mean_color(tex)
        vm = (v0 + v1) / 2
        o = overhang
        a0, a1 = u0 - o, u1 + o
        tw = (v1 - v0) * SS
        s.face([p(u1, v1, z), p(u1, v0, z), p(u1, vm, z + rise)], gable_tex,
               [(0, rise * SS), (tw, rise * SS), (tw / 2, 0)], 0.66)
        if frame:
            g = self.wall("R", u1)
            g.beam(v1, z + 0.8, v0, z + 0.8, trim, 1.8)
            g.beam(vm, z, vm, z + rise, trim, 1.6)
            g.beam(vm, z + rise * 0.3, (v1 + vm) / 2, z + rise * 0.6, trim, 1.1)
            g.beam(vm, z + rise * 0.3, (v0 + vm) / 2, z + rise * 0.6, trim, 1.1)
        # dessous de l'avant-toit arrière et tranche du pan arrière
        s.poly([p(u1, vm, z + rise), p(u1, v0, z), p(a1, v0 - o, z - o / 2), p(a1, vm, z + rise)],
               darken(col, 0.32))
        s.line([p(a1, vm, z + rise), p(a1, v0 - o, z - o / 2)], darken(col, 0.55), 2.0)
        slope = math.hypot(v1 + o - vm, rise)
        pan = [p(a0, v1 + o, z - o / 2), p(a1, v1 + o, z - o / 2), p(a1, vm, z + rise), p(a0, vm, z + rise)]
        s.face(pan, tex, [(0, slope * SS), ((a1 - a0) * SS, slope * SS), ((a1 - a0) * SS, 0)], 1.0)
        self._pan_shade(pan, slope)
        s.line([p(a0, v1 + o, z - o / 2), p(a1, v1 + o, z - o / 2)], darken(col, 0.4), 1.6)     # bord
        s.line([p(a1, v1 + o, z - o / 2), p(a1, vm, z + rise), p(a1, v0 - o, z - o / 2)],
               darken(trim, 0.85), 1.8)                                                       # rives
        s.line([p(a0, vm, z + rise), p(a1, vm, z + rise)], darken(col, 0.62), 3.0)            # faîtière
        s.line([p(a0, vm, z + rise + 0.9), p(a1, vm, z + rise + 0.9)], shade_rgb(col, 1.25), 0.9)

    def roof_v(self, u0, u1, v0, v1, z, rise, tex, gable_tex, overhang=3.0, trim=WOOD, frame=True):
        """Faîtage le long de v : pan droit (vers u1) visible, pignon à gauche."""
        p, s = self.p, self.sheet
        col = mean_color(tex)
        um = (u0 + u1) / 2
        o = overhang
        b0, b1 = v0 - o, v1 + o
        tw = (u1 - u0) * SS
        s.face([p(u0, v1, z), p(u1, v1, z), p(um, v1, z + rise)], gable_tex,
               [(0, rise * SS), (tw, rise * SS), (tw / 2, 0)], 1.0)
        if frame:
            g = self.wall("L", v1)
            g.beam(u0, z + 0.8, u1, z + 0.8, trim, 1.8)
            g.beam(um, z, um, z + rise, trim, 1.6)
            g.beam(um, z + rise * 0.3, (u0 + um) / 2, z + rise * 0.6, trim, 1.1)
            g.beam(um, z + rise * 0.3, (u1 + um) / 2, z + rise * 0.6, trim, 1.1)
        s.poly([p(um, v1, z + rise), p(u0, v1, z), p(u0 - o, b1, z - o / 2), p(um, b1, z + rise)],
               darken(col, 0.32))
        s.line([p(um, b1, z + rise), p(u0 - o, b1, z - o / 2)], darken(col, 0.55), 2.0)
        slope = math.hypot(u1 + o - um, rise)
        pan = [p(u1 + o, b1, z - o / 2), p(u1 + o, b0, z - o / 2), p(um, b0, z + rise), p(um, b1, z + rise)]
        s.face(pan, tex, [(0, slope * SS), ((b1 - b0) * SS, slope * SS), ((b1 - b0) * SS, 0)], 0.76)
        self._pan_shade(pan, slope)
        s.line([p(u1 + o, b1, z - o / 2), p(u1 + o, b0, z - o / 2)], darken(col, 0.36), 1.6)
        s.line([p(u1 + o, b1, z - o / 2), p(um, b1, z + rise), p(u0 - o, b1, z - o / 2)], trim, 1.8)
        s.line([p(um, b0, z + rise), p(um, b1, z + rise)], darken(col, 0.6), 3.0)
        s.line([p(um, b0, z + rise + 0.9), p(um, b1, z + rise + 0.9)], shade_rgb(col, 1.2), 0.9)

    def flag(self, u, v, z, h, color, length=12):
        """Mât et drapeau flottant à deux pointes."""
        p = self.p
        base, top = p(u, v, z), p(u, v, z + h)
        self.sheet.line([base, top], DARK_WOOD, 1.4)
        x, y = top
        self.sheet.ellipse(x, y - 0.6, 1.2, 1.2, (220, 190, 90))
        if length <= 0:
            return
        self.sheet.poly([(x, y), (x + length * 0.5, y + 1.5), (x + length, y + 1), (x + length - 2.5, y + 4.5),
                         (x + length, y + 8.5), (x + length * 0.5, y + 8), (x, y + 8)], color)
        self.sheet.poly([(x + length * 0.5, y + 5), (x + length - 2.5, y + 4.5), (x + length, y + 8.5),
                         (x + length * 0.5, y + 8), (x, y + 8), (x, y + 5.5)], darken(color, 0.7))
        self.sheet.line([(x + 1, y + 0.8), (x + length * 0.5, y + 2.2)], shade_rgb(color, 1.35), 0.6)

    def result(self) -> Image.Image:
        """L'image finale : le sol, puis le bâtiment détouré ; le vide du haut
        est retiré (la barre de vie se pose au-dessus de l'image)."""
        out = self.sheet.result()
        under = self.under.resize(out.size, Image.LANCZOS)
        under.alpha_composite(out)
        box = under.getchannel("A").getbbox()
        if box is not None and box[1] > 1:
            under = under.crop((0, box[1] - 1, under.width, under.height))
        return under


# ── Accessoires (posés au sol en (u, v)) ─────────────────────────────────────

def barrel(b: Building, u, v, color=(136, 90, 52)):
    """Tonneau posé en ``(u, v)``."""
    x, y = b.p(u, v)
    s, r, h = b.sheet, 3.2, 8.0
    s.ellipse(x, y, r, r * 0.5, darken(color, 0.5))
    s.poly([(x - r, y), (x + r, y), (x + r, y - h), (x - r, y - h)], color)
    s.poly([(x + r * 0.15, y), (x + r, y), (x + r, y - h), (x + r * 0.15, y - h)], darken(color, 0.7))
    s.poly([(x - r * 0.75, y - 1), (x - r * 0.35, y - 1), (x - r * 0.35, y - h + 1), (x - r * 0.75, y - h + 1)],
           shade_rgb(color, 1.15))
    for zz in (1.8, h - 1.8):
        s.line([(x - r, y - zz), (x + r, y - zz)], IRON, 0.8)
    s.ellipse(x, y - h, r, r * 0.5, shade_rgb(color, 1.1))
    s.ellipse(x, y - h, r * 0.7, r * 0.32, darken(color, 0.78))


def sack(b: Building, u, v, color=(206, 186, 140)):
    """Sac posé en ``(u, v)``."""
    x, y = b.p(u, v)
    s = b.sheet
    s.ellipse(x, y - 3, 3.4, 3.6, darken(color, 0.72))
    s.ellipse(x - 0.6, y - 3.4, 2.8, 3.0, color)
    s.poly([(x - 1.4, y - 6.4), (x + 1.4, y - 6.4), (x + 0.6, y - 8.2), (x - 0.6, y - 8.2)], darken(color, 0.85))
    s.line([(x - 1.4, y - 6.4), (x + 1.4, y - 6.4)], (120, 90, 50), 0.6)


def crate(b: Building, u, v, side=6.0, h=6.0, seed=7):
    """Caisse posée en ``(u, v)``."""
    wood = planks_tex(120, 120, (170, 128, 78), seed=seed)
    b.box(u, u + side, v, v + side, 0, h, wood, top=wood, ao=False)
    w = b.wall("L", v + side)
    w.beam(u, 0.4, u + side, h - 0.4, (110, 76, 44), 0.8)
    w.rect(u, u + side, h - 0.9, h, (120, 84, 50))
    r = b.wall("R", u + side)
    r.beam(v, 0.4, v + side, h - 0.4, (110, 76, 44), 0.8)


def log_pile(b: Building, u, v, rows=3, axis="v"):
    """Pile de rondins, bouts visibles."""
    for k in range(rows):
        for j in range(rows - k):
            if axis == "v":
                x, y = b.p(u, v + j * 6 + k * 3, 3 + k * 5)
            else:
                x, y = b.p(u + j * 6 + k * 3, v, 3 + k * 5)
            b.sheet.ellipse(x, y, 3.2, 3.2, (104, 70, 42))
            b.sheet.ellipse(x - 0.3, y - 0.2, 2.3, 2.3, (216, 178, 122))
            b.sheet.ellipse(x - 0.3, y - 0.2, 1.0, 1.0, (186, 146, 92))


def hay(b: Building, u, v, r=6.0):
    """Botte de foin posée en ``(u, v)``."""
    x, y = b.p(u, v)
    s = b.sheet
    s.ellipse(x, y - r * 0.55, r, r * 0.8, (164, 128, 56))
    s.ellipse(x - r * 0.2, y - r * 0.7, r * 0.82, r * 0.62, (220, 186, 96))
    rng = random.Random(int(u * 13 + v))
    for _ in range(10):
        a = rng.uniform(-r * 0.7, r * 0.6)
        s.line([(x + a, y - r * 0.2), (x + a + rng.uniform(-1, 1), y - r * 1.1)], (246, 220, 140, 170), 0.5)


def dummy(b: Building, u, v):
    """Mannequin d'entraînement : poteau, bras, sac de paille, casque."""
    p, s = b.p, b.sheet
    s.line([p(u, v, 0), p(u, v, 18)], DARK_WOOD, 1.8)
    s.line([p(u, v - 6, 12.5), p(u, v + 6, 12.5)], DARK_WOOD, 1.6)
    x, y = p(u, v, 11)
    s.poly([(x - 3.2, y - 4), (x + 3.2, y - 4), (x + 3.6, y + 3), (x - 3.6, y + 3)], (196, 160, 92))
    s.poly([(x + 0.4, y - 4), (x + 3.2, y - 4), (x + 3.6, y + 3), (x + 0.6, y + 3)], (156, 122, 64))
    s.line([(x - 3.6, y), (x + 3.6, y)], (110, 80, 40), 0.7)
    x, y = p(u, v, 20)
    s.ellipse(x, y, 2.8, 2.8, (200, 170, 110))
    s.ellipse(x, y - 1.4, 3.2, 2.2, (150, 154, 166))


def weapon_rack(b: Building, u, v, length, color):
    """Râtelier de lances (le long de u) et boucliers aux couleurs du camp."""
    p, s = b.p, b.sheet
    for k in (0, length):
        s.line([p(u + k, v, 0), p(u + k, v, 9)], DARK_WOOD, 1.4)
    s.line([p(u, v, 8), p(u + length, v, 8)], DARK_WOOD, 1.3)
    s.line([p(u, v, 3), p(u + length, v, 3)], DARK_WOOD, 1.1)
    for i in range(1, 5):
        a = u + i * length / 5
        s.line([p(a, v, 0.5), p(a + 1.5, v, 17)], (128, 92, 56), 0.8)
        x, y = p(a + 1.6, v, 17.6)
        s.poly([(x - 0.8, y + 1), (x + 0.8, y + 1), (x, y - 2)], (210, 214, 224))
    x, y = p(u + length + 3, v + 1, 5)
    s.ellipse(x, y, 3.6, 4.4, darken(color, 0.65))
    s.ellipse(x - 0.4, y, 3.0, 3.8, color)
    s.ellipse(x - 0.4, y, 0.9, 0.9, (220, 200, 120))


def target(b: Building, u, v, color):
    """Cible de paille sur chevalet, deux flèches plantées."""
    p, s = b.p, b.sheet
    s.line([p(u - 3, v, 0), p(u, v, 15)], DARK_WOOD, 1.5)
    s.line([p(u + 3, v, 0), p(u, v, 15)], DARK_WOOD, 1.5)
    s.line([p(u, v + 3, 0), p(u, v, 13)], darken(DARK_WOOD, 0.7), 1.3)
    x, y = p(u, v, 17)
    s.ellipse(x + 0.8, y + 0.6, 7.2, 7.4, (126, 96, 46))
    s.ellipse(x, y, 7, 7, (222, 188, 108))
    s.ellipse(x, y, 5.2, 5.2, (244, 238, 222))
    s.ellipse(x, y, 3.6, 3.6, color)
    s.ellipse(x, y, 1.8, 1.8, (246, 214, 80))
    for dx, dy in ((1.6, -2.2), (-2.6, 1.2)):
        s.line([(x + dx, y + dy), (x + dx + 3, y + dy - 1.6)], (112, 80, 46), 0.7)
        s.line([(x + dx + 2.4, y + dy - 1.3), (x + dx + 3.4, y + dy - 2.6)], (240, 240, 230), 0.8)


def well(b: Building, u, v):
    """Puits : margelle de pierre, potence, petit toit et seau."""
    p, s = b.p, b.sheet
    st = stone_tex(90, 60, (150, 144, 132), block=(5, 3), seed=31)
    b.box(u - 4, u + 4, v - 4, v + 4, 0, 6, st, top=None, ao=False)
    s.poly([p(u - 4, v - 4, 6), p(u + 4, v - 4, 6), p(u + 4, v + 4, 6), p(u - 4, v + 4, 6)], (40, 50, 64))
    for dv in (-3.5, 3.5):
        s.line([p(u, v + dv, 6), p(u, v + dv, 17)], DARK_WOOD, 1.3)
    s.line([p(u, v - 3.5, 14), p(u, v + 3.5, 14)], DARK_WOOD, 1.0)
    roof = tiles_tex(60, 60, (130, 90, 60), seed=33)
    s.face([p(u - 5, v + 5, 16), p(u + 5, v + 5, 16), p(u + 5, v, 21), p(u - 5, v, 21)], roof,
           [(0, 30), (60, 30), (60, 0)])
    s.line([p(u - 5, v, 21), p(u + 5, v, 21)], darken((130, 90, 60), 0.6), 1.4)
    x, y = p(u, v, 9)
    s.line([(x, y - 5), (x, y)], (60, 50, 40), 0.4)
    s.poly([(x - 1.6, y), (x + 1.6, y), (x + 1.2, y + 2.6), (x - 1.2, y + 2.6)], (120, 84, 48))


def cart(b: Building, u, v):
    """Charrette à bras chargée de bois."""
    p, s = b.p, b.sheet
    wood = planks_tex(120, 60, (150, 108, 64), seed=41, vertical=False)
    b.box(u, u + 12, v, v + 7, 3, 7, wood, top=wood, ao=False)
    s.line([p(u + 12, v + 1.5, 5), p(u + 20, v + 1.5, 2)], DARK_WOOD, 1.0)
    s.line([p(u + 12, v + 5.5, 5), p(u + 20, v + 5.5, 2)], DARK_WOOD, 1.0)
    for k in range(3):
        x, y = p(u + 6, v + 1.5 + k * 2.2, 8.5 + (k % 2))
        s.line([(x - 6, y - 3), (x + 6, y + 3)], (110, 74, 44), 2.0)
    x, y = p(u + 6, v + 7.6, 3.6)
    s.ellipse(x, y, 2.4, 3.8, DARK_WOOD)
    s.ellipse(x, y, 1.6, 3.0, (150, 108, 64))
    s.ellipse(x, y, 0.6, 0.8, IRON)


def bow_rack(w: Wall, a0, a1, z):
    """Arcs accrochés à un mur."""
    w.beam(a0, z, a1, z, DARK_WOOD, 1.0)
    n = max(2, round((a1 - a0) / 6))
    for i in range(n):
        a = a0 + (i + 0.5) * (a1 - a0) / n
        pts = [w.pt(a + 1.6 * math.sin(math.pi * t / 6), z - 1 - 9 * t / 6) for t in range(7)]
        w.b.sheet.line(pts, darken((140, 96, 54), w.k), 0.9)
        w.b.sheet.line([pts[0], pts[-1]], darken((230, 226, 210), w.k), 0.35)


def fence(b: Building, pts, h=6.0, step=6.0, wood=(122, 86, 52), pointed=False, post_w=1.4):
    """Clôture (ou palissade si ``pointed``) le long d'une ligne brisée (u, v)."""
    p, s = b.p, b.sheet
    for (u0, v0), (u1, v1) in zip(pts, pts[1:]):
        n = max(1, round(math.hypot(u1 - u0, v1 - v0) / step))
        posts = [(u0 + (u1 - u0) * i / n, v0 + (v1 - v0) * i / n) for i in range(n + 1)]
        if not pointed:
            for z in (h * 0.45, h * 0.85):
                s.line([p(u0, v0, z), p(u1, v1, z)], darken(wood, 0.85), 1.0)
        for u, v in posts:
            x0, y0 = p(u, v, 0)
            x1, y1 = p(u, v, h)
            if pointed:
                s.poly([(x0 - post_w, y0), (x0 + post_w, y0), (x1 + post_w, y1), (x1, y1 - 2.4),
                        (x1 - post_w, y1)], wood)
                s.poly([(x0 + 0.2, y0), (x0 + post_w, y0), (x1 + post_w, y1), (x1, y1 - 2.4),
                        (x1 + 0.2, y1)], darken(wood, 0.72))
            else:
                s.line([(x0, y0), (x1, y1 - 0.6)], wood, post_w)
        if pointed:
            s.line([p(u0, v0, h * 0.7), p(u1, v1, h * 0.7)], darken(wood, 0.6), 0.9)


# ── Les bâtiments ────────────────────────────────────────────────────────────

def house(camp: int, size: int = 64) -> tuple[Image.Image, float]:
    """Maison : rez-de-chaussée de pierre, étage à colombages en encorbellement,
    toit de tuiles à la couleur du camp, cheminée, volets, jardinière."""
    b = Building(size, 78)
    c = CAMPS[camp]
    u0, u1, v0, v1 = 13, 47, 17, 43
    J = 2.0                                                   # encorbellement
    b.yard(4, 60, 6, 60, dirt_tex(240, 240, seed=camp), seed=camp)
    b.ground_shadow(u0, u1 + J, v0, v1 + J, 72)
    log_pile(b, u0 + 3, v0 - 6, 2, axis="u")
    b.plinth(u0 - 1.5, u1 + 1.5, v0 - 1.5, v1 + 1.5, 3)
    st = stone_tex(300, 90, (172, 162, 146), block=(8, 5), seed=camp + 60)
    b.box(u0, u1, v0, v1, 3, 15, st, stone_tex(300, 90, (172, 162, 146), block=(8, 5), seed=camp + 61),
          eave=True)
    L, R = b.wall("L", v1), b.wall("R", u1)
    L.door(u0 + 10, 3, 8, 11.5)
    L.window(u0 + 25, 6.5, 5, 5.5, shutters=c["roof"], flowers=True)
    R.window(v0 + 13, 6.5, 5, 5.5, shutters=c["roof"])
    # étage
    pl = plaster_tex(300, 120, PLASTER, seed=camp * 7)
    b.box(u0, u1 + J, v0, v1 + J, 15, 33, pl, plaster_tex(300, 120, PLASTER, seed=camp * 7 + 1), eave=True)
    L2, R2 = b.wall("L", v1 + J), b.wall("R", u1 + J)
    L2.timber(u0, u1 + J, 15, 33, seed=camp)
    R2.timber(v0, v1 + J, 15, 33, seed=camp + 5)
    for a in range(int(u0) + 2, int(u1 + J), 4):              # abouts de solives
        L2.rect(a - 0.6, a + 0.6, 14.2, 15.6, DARK_WOOD)
    for a in range(int(v0) + 2, int(v1 + J), 4):
        R2.rect(a - 0.6, a + 0.6, 14.2, 15.6, DARK_WOOD)
    L2.window(u0 + 8, 20, 5, 6.5, shutters=c["roof"])
    L2.window(u0 + 26, 20, 5, 6.5, shutters=c["roof"], flowers=True)
    R2.window(v0 + 14, 20, 5, 6.5)
    # cheminée (derrière le faîtage : le toit en cache le pied)
    ch = stone_tex(90, 120, (150, 140, 126), block=(5, 3), seed=11)
    b.box(u0 + 6, u0 + 12, v0 + 3, v0 + 9, 30, 60, ch, top=None)
    b.box(u0 + 5, u0 + 13, v0 + 2, v0 + 10, 60, 62.5, ch, top=stone_tex(90, 90, (110, 102, 92), seed=12),
          ao=False)
    x, y = b.p(u0 + 9, v0 + 6, 62.5)
    b.sheet.ellipse(x, y, 2.6, 1.3, (30, 24, 22))
    b.roof_u(u0, u1 + J, v0, v1 + J, 33, 23, tiles_tex(300, 200, c["roof"], seed=camp),
             plaster_tex(300, 120, PLASTER, seed=3), overhang=3.5)
    # devant
    barrel(b, u1 + 6, v1 - 6)
    barrel(b, u1 + 6, v1 - 1)
    sack(b, u0 + 2, v1 + 7)
    return b.result(), b.foot


def town_center(camp: int, size: int = 96) -> tuple[Image.Image, float]:
    """Forum : terrasse pavée, donjon d'angle crénelé, grande halle de pierre
    à étage de colombages, bannières, torches, puits et marchandises."""
    b = Building(size, 156, margin=30)
    c = CAMPS[camp]
    W = 600
    b.yard(0, size, 0, size, cobble_tex(400, 400, seed=camp), soft=2.0, seed=camp + 3)
    b.ground_shadow(6, size - 6, 6, size - 6, 130)
    # donjon (au fond : le toit de la halle en cache le pied)
    tw = stone_tex(300, 400, (176, 168, 152), block=(9, 6), seed=camp + 9)
    tr = stone_tex(300, 400, (176, 168, 152), block=(9, 6), seed=camp + 10)
    t0, t1 = 8, 32
    b.box(t0, t1, t0, t1, 4, 100, tw, tr)
    TL, TR = b.wall("L", t1), b.wall("R", t1)
    TL.slit((t0 + t1) / 2, 80)
    TR.slit((t0 + t1) / 2, 72)
    TL.banner((t0 + t1) / 2, 97, 8, 14, c["flag"], c["trim"])
    b.box(t0 - 1.5, t1 + 1.5, t0 - 1.5, t1 + 1.5, 98, 101, tw, top=stone_tex(300, 300, (120, 112, 100), seed=3),
          ao=False)
    for k in range(5):                                       # créneaux
        a = t0 - 1.5 + k * (t1 - t0 + 3) / 5
        w = (t1 - t0 + 3) / 10
        b.box(a, a + w, t1 - 1.5, t1 + 1.5, 101, 106, tw, top=tw, ao=False)
        b.box(t1 - 1.5, t1 + 1.5, a, a + w, 101, 106, tw, top=tw, ao=False)
    # halle
    b.plinth(4, size - 4, 4, size - 4, 4, (128, 122, 110))
    stone = stone_tex(W, 200, (166, 158, 142), seed=camp)
    b.box(12, size - 12, 12, size - 12, 4, 30, stone, stone_tex(W, 200, (166, 158, 142), seed=camp + 5), eave=True)
    L, R = b.wall("L", size - 12), b.wall("R", size - 12)
    L.door(size * 0.5, 4, 15, 20, double=True)
    for a in (22, size - 22):
        L.window(a, 13, 6, 8, shutters=c["roof"])
    L.banner(size * 0.5 - 15, 29, 7, 13, c["flag"], c["trim"])
    L.banner(size * 0.5 + 15, 29, 7, 13, c["flag"], c["trim"])
    L.torch(size * 0.5 - 10, 16)
    L.torch(size * 0.5 + 10, 16)
    for a in (28, size - 28):
        R.window(a, 13, 6, 8, shutters=c["roof"])
    R.banner(size * 0.5, 29, 7, 13, c["flag"], c["trim"])
    # galerie et étage
    pl = plaster_tex(W, 160, PLASTER, seed=4)
    b.box(18, size - 18, 18, size - 18, 30, 54, pl, plaster_tex(W, 160, PLASTER, seed=5), eave=True)
    L2, R2 = b.wall("L", size - 18), b.wall("R", size - 18)
    L2.timber(18, size - 18, 30, 54, bay=12, seed=camp + 20)
    R2.timber(18, size - 18, 30, 54, bay=12, seed=camp + 21)
    for k in (0.2, 0.5, 0.8):
        L2.window(18 + (size - 36) * k, 38, 5, 8, flowers=k != 0.5)
    for k in (0.3, 0.7):
        R2.window(18 + (size - 36) * k, 38, 5, 8)
    rail = (104, 70, 42)
    for side, at, rng_ in (("L", size - 13.5, (13, size - 13)), ("R", size - 13.5, (13, size - 13))):
        w = b.wall(side, at)
        w.beam(rng_[0], 34.5, rng_[1], 34.5, rail, 1.2)
        for i in range(13):
            a = rng_[0] + i * (rng_[1] - rng_[0]) / 12
            w.beam(a, 30, a, 34.5, rail, 0.8)
    b.roof_u(18, size - 18, 18, size - 18, 54, 32, tiles_tex(W, 300, c["roof"], seed=camp + 2),
             plaster_tex(W, 160, PLASTER, seed=6), overhang=4.5)
    b.flag((t0 + t1) / 2, (t0 + t1) / 2, 106, 24, c["flag"], 16)
    # parvis
    st = stone_tex(200, 60, (150, 144, 132), block=(8, 3), seed=44)
    b.box(size * 0.5 - 11, size * 0.5 + 11, size - 4, size - 1, 0, 2, st, top=st, ao=False)
    well(b, size - 7, size * 0.3)
    barrel(b, size - 7, size * 0.62)
    barrel(b, size - 7, size * 0.68)
    crate(b, size - 10, size * 0.72, 5, 5)
    sack(b, size - 4, size * 0.8)
    sack(b, 20, size - 6)
    sack(b, 24, size - 5)
    return b.result(), b.foot


def barracks(camp: int, size: int = 80) -> tuple[Image.Image, float]:
    """Caserne : bâtisse de pierre à pignon et porte charretière, chaînes
    d'angle, cour d'exercice fermée de pieux, mannequin et râtelier."""
    b = Building(size, 104)
    c = CAMPS[camp]
    W = 500
    u0, u1, v0, v1 = 8, 46, 10, 70
    b.yard(2, size - 2, 4, size - 2, dirt_tex(320, 320, seed=camp + 20), seed=camp + 20)
    b.ground_shadow(u0, u1, v0, v1, 84)
    pal = (120, 86, 52)
    fence(b, [(u1 + 4, 8), (size - 3, 8)], h=12, step=3, wood=pal, pointed=True)
    b.plinth(u0 - 2, u1 + 2, v0 - 2, v1 + 2, 3)
    stone = stone_tex(W, 160, (156, 146, 130), seed=camp + 20)
    b.box(u0, u1, v0, v1, 3, 36, stone, stone_tex(W, 160, (156, 146, 130), seed=camp + 21), eave=True)
    L, R = b.wall("L", v1), b.wall("R", u1)
    L.quoins(u0, 3, 36, 1)
    L.quoins(u1, 3, 36, -1)
    R.quoins(v1, 3, 36, -1)
    R.quoins(v0, 3, 36, 1)
    L.door((u0 + u1) / 2, 3, 16, 22, double=True)
    L.torch((u0 + u1) / 2 - 12, 18)
    L.torch((u0 + u1) / 2 + 12, 18)
    for a in (v0 + 12, v0 + 30, v0 + 48):
        R.window(a, 17, 4, 9, shutters=(110, 76, 46))
    R.banner(v0 + 21, 34, 7, 13, c["flag"], c["trim"])
    R.banner(v0 + 39, 34, 7, 13, c["flag"], c["trim"])
    b.roof_v(u0, u1, v0, v1, 36, 26, tiles_tex(W, 240, c["roof"], seed=camp + 4),
             plaster_tex(W, 160, PLASTER, seed=camp + 4), overhang=3.5)
    b.wall("L", v1).window((u0 + u1) / 2, 42, 4, 6)
    b.flag(u0 + 2, v0 + 2, 36, 34, c["flag"], 14)
    # cour d'exercice
    dummy(b, 62, 30)
    weapon_rack(b, 54, 52, 14, c["flag"])
    dummy(b, 66, 48)
    fence(b, [(size - 3, 8), (size - 3, size - 4)], h=11, step=3, wood=pal, pointed=True)
    fence(b, [(u1 + 4, size - 4), (size - 3, size - 4)], h=6, step=5, wood=pal)
    return b.result(), b.foot


def archery_range(camp: int, size: int = 80) -> tuple[Image.Image, float]:
    """Camp de tir : halle ouverte à toit de chaume sur poteaux, arcs au mur,
    cibles de paille et bottes de foin."""
    b = Building(size, 92)
    c = CAMPS[camp]
    W = 500
    u0, u1, v0, v1 = 10, size - 10, 10, 36
    b.yard(3, size - 3, 4, size - 2, dirt_tex(320, 320, base=(150, 128, 88), seed=camp + 30), seed=camp + 31)
    b.ground_shadow(u0, u1, v0, v1, 60)
    wood = planks_tex(W, 160, (134, 94, 58), seed=camp + 30)
    b.plinth(u0 - 1, u1 + 1, v0 - 1, v1 + 1, 2, (130, 112, 88))
    # mur du fond (vu de l'intérieur) et sol à l'ombre
    b.sheet.poly([b.p(u0, v0 + 4, 2), b.p(u1, v0 + 4, 2), b.p(u1, v1, 2), b.p(u0, v1, 2)], (92, 76, 56))
    b.box(u0, u1, v0, v0 + 4, 2, 30, wood, planks_tex(W, 160, (134, 94, 58), seed=camp + 31), ao=False)
    back = b.wall("L", v0 + 4)
    b.sheet.overlay([b.p(u0, v0 + 4, 30), b.p(u1, v0 + 4, 30), b.p(u1, v0 + 4, 2), b.p(u0, v0 + 4, 2)],
                    vgrad(28, [(0, (*SHADOW, 150)), (1, (*SHADOW, 60))]), [(0, 0), (4, 0), (4, 84)])
    bow_rack(back, u0 + 6, u0 + 26, 15)
    bow_rack(back, u0 + 36, u1 - 6, 15)
    barrel(b, u0 + 30, v0 + 9, (120, 84, 50))
    for k in range(4):                                          # flèches dans le tonneau
        x, y = b.p(u0 + 30, v0 + 9, 8)
        b.sheet.line([(x - 1.5 + k, y), (x - 2.5 + k * 1.6, y - 6)], (120, 86, 50), 0.6)
    # mur de côté (u = u1) plein, poteaux devant
    side = planks_tex(W, 160, (134, 94, 58), seed=camp + 32)
    b.sheet.face([b.p(u1, v1, 30), b.p(u1, v0, 30), b.p(u1, v0, 2), b.p(u1, v1, 2)], side,
                 [(0, 0), ((v1 - v0) * SS, 0), ((v1 - v0) * SS, 28 * SS)], 0.66)
    for a in (u0 + 1, (u0 + u1) / 2, u1 - 1.5):
        b.box(a - 1.5, a + 1.5, v1 - 3, v1, 2, 30, planks_tex(60, 200, (110, 74, 44), seed=3), ao=False)
    b.wall("L", v1).beam(u0, 29, u1, 29, DARK_WOOD, 2.0)
    b.roof_u(u0, u1, v0, v1, 30, 18, thatch_tex(W, 200, seed=camp), wood, overhang=4, frame=True)
    b.flag(u1 - 2, v0 + 2, 30, 26, c["flag"], 12)
    # pas de tir
    for u in (20, 40, 60):
        target(b, u, size - 14, c["flag"])
    hay(b, 30, size - 8)
    hay(b, 51, size - 7, 5)
    return b.result(), b.foot


def storehouse(camp: int, size: int = 64) -> tuple[Image.Image, float]:
    """Entrepôt : grange de planches à toit de chaume, porte charretière et
    lucarne de grenier au pignon, poulie, rondins, caisses, sacs, charrette."""
    b = Building(size, 78)
    c = CAMPS[camp]
    W = 400
    u0, u1, v0, v1 = 8, 40, 8, 46
    b.yard(2, size - 2, 2, size - 2, dirt_tex(260, 260, seed=camp + 40), seed=camp + 40)
    b.ground_shadow(u0, u1, v0, v1, 64)
    wood = planks_tex(W, 160, (124, 86, 52), seed=camp + 40)
    b.plinth(u0 - 1, u1 + 1, v0 - 1, v1 + 1, 2)
    b.box(u0, u1, v0, v1, 2, 28, wood, planks_tex(W, 160, (124, 86, 52), seed=camp + 41), eave=True)
    L, R = b.wall("L", v1), b.wall("R", u1)
    for w, a, d in ((L, u0, 1), (L, u1, -1), (R, v1, -1), (R, v0, 1)):
        w.beam(a + d * 0.8, 2, a + d * 0.8, 28, DARK_WOOD, 2.0)
    L.beam(u0, 15, u1, 15, DARK_WOOD, 1.4)
    R.beam(v0, 15, v1, 15, DARK_WOOD, 1.4)
    # porte charretière ouverte en grand : battants contre le mur
    m = (u0 + u1) / 2
    L.rect(m - 7, m + 7, 2, 20, (34, 26, 20))
    hay(b, m - 1, v1 - 3, 4)
    for sgn in (-1, 1):
        L.rect(min(m + sgn * 7, m + sgn * 14), max(m + sgn * 7, m + sgn * 14), 2, 20, (140, 98, 58))
        L.beam(m + sgn * 7, 3, m + sgn * 14, 19, DARK_WOOD, 0.9)
        L.beam(m + sgn * 7, 11, m + sgn * 14, 11, IRON, 0.8)
    L.rect(m - 8, m + 8, 20, 22, DARK_WOOD)
    R.window(v0 + 12, 15.5, 4, 5, shutters=(140, 98, 58))
    b.roof_v(u0, u1, v0, v1, 28, 22, thatch_tex(W, 200, seed=camp + 3), wood, overhang=4, frame=False)
    G = b.wall("L", v1)
    G.rect(m - 4, m + 4, 33, 41, (34, 26, 20))                   # lucarne du grenier
    G.rect(m - 5, m + 5, 32, 33, DARK_WOOD)
    G.beam(m, 41, m, 47, DARK_WOOD, 1.6)                          # potence et poulie
    G.beam(m, 46, m + 2, 46, DARK_WOOD, 1.2)
    x, y = b.p(m, v1 + 4, 46)
    b.sheet.line([b.p(m, v1, 46), (x, y)], DARK_WOOD, 1.2)
    b.sheet.line([(x, y), (x, y + 16)], (150, 130, 96), 0.5)
    b.sheet.ellipse(x, y, 1.2, 1.2, IRON)
    b.flag(u0 + 2, v0 + 2, 34, 24, c["flag"], 10)
    # réserves
    log_pile(b, u1 + 8, v0 + 6, 3)
    crate(b, u1 + 4, v1 - 6, 6, 6)
    crate(b, u1 + 5, v1 + 2, 5, 5, seed=8)
    barrel(b, u1 + 14, v1 - 2)
    for k, (du, dv) in enumerate(((0, 0), (3, 1), (1.5, 2.5), (-2, 3))):
        sack(b, u0 + 4 + du, v1 + 6 + dv)
    cart(b, u0 + 10, v1 + 7)
    return b.result(), b.foot


def tower(camp: int, size: int = 48) -> tuple[Image.Image, float]:
    """Tour de guet : base talutée, fût de pierre à meurtrières, hourd de bois
    sur corbeaux, toit pyramidal à épi."""
    b = Building(size, 156)
    c = CAMPS[camp]
    W = 300
    b.yard(3, size - 3, 3, size - 3, dirt_tex(200, 200, seed=camp + 50), seed=camp + 50)
    b.ground_shadow(8, size - 8, 8, size - 8, 140)
    stl = stone_tex(W, 420, (164, 156, 142), block=(9, 6), seed=camp + 50)
    str_ = stone_tex(W, 420, (164, 156, 142), block=(9, 6), seed=camp + 51)
    b.box(7, size - 7, 7, size - 7, 0, 10, stone_tex(W, 100, (140, 132, 118), block=(10, 6), seed=5),
          top=stone_tex(W, 300, (132, 124, 110), seed=6), ao=False)
    b.box(10, size - 10, 10, size - 10, 10, 92, stl, str_)
    L, R = b.wall("L", size - 10), b.wall("R", size - 10)
    L.door(size / 2, 10, 8, 13)
    for z, w in ((40, L), (64, R), (30, R), (70, L)):
        w.slit(size / 2, z)
    L.banner(size / 2 - 7, 60, 6, 11, c["flag"], c["trim"])
    for k in range(5):                                          # corbeaux
        a = 10 + k * (size - 20) / 4
        L.rect(a - 1, a + 1, 88, 92, (130, 122, 108))
        R.rect(a - 1, a + 1, 88, 92, (130, 122, 108))
    wood = planks_tex(W, 120, (124, 84, 50), seed=camp)
    b.box(6, size - 6, 6, size - 6, 92, 110, wood, planks_tex(W, 120, (124, 84, 50), seed=camp + 1), eave=True)
    H1, H2 = b.wall("L", size - 6), b.wall("R", size - 6)
    for w in (H1, H2):
        w.beam(6, 92.8, size - 6, 92.8, DARK_WOOD, 1.8)
        for k in range(4):
            a = 10 + k * (size - 20) / 3
            w.rect(a - 1.6, a + 1.6, 98, 104, (30, 26, 24))
    p = b.p
    roof = tiles_tex(W, 300, c["roof"], seed=camp + 8)
    col = mean_color(roof)
    apex = p(size / 2, size / 2, 150)
    o, z = 4.0, 110
    h = 40
    lf = [p(6 - o, size - 6 + o, z - 2), p(size - 6 + o, size - 6 + o, z - 2), apex]
    rf = [p(size - 6 + o, size - 6 + o, z - 2), p(size - 6 + o, 6 - o, z - 2), apex]
    b.sheet.face(lf, roof, [(0, h * SS * 2), ((size - 12) * SS, h * SS * 2), ((size - 12) * SS / 2, 0)], 1.0)
    b.sheet.face(rf, roof, [(0, h * SS * 2), ((size - 12) * SS, h * SS * 2), ((size - 12) * SS / 2, 0)], 0.7)
    for f in (lf, rf):
        b.sheet.overlay(f, vgrad(40, [(0, (255, 246, 220, 40)), (0.2, (255, 246, 220, 0)),
                                      (0.8, (*SHADOW, 0)), (1, (*SHADOW, 80))]),
                        [(0, 120), (4, 120), (2, 0)])
    b.sheet.line([lf[0], lf[1], rf[1]], darken(col, 0.4), 1.6)
    for corner in (lf[0], lf[1], rf[1]):
        b.sheet.line([corner, apex], darken(col, 0.6), 2.2)
        b.sheet.line([(corner[0], corner[1] - 0.8), (apex[0], apex[1] - 0.8)], shade_rgb(col, 1.2), 0.6)
    x, y = apex
    b.sheet.ellipse(x, y - 1, 1.8, 1.8, (200, 170, 80))
    b.flag(size / 2, size / 2, 151, 12, c["flag"], 12)
    return b.result(), b.foot


def farm(camp: int, size: int = 64) -> tuple[Image.Image, float]:
    """Champ : sillons de blé mûr ou en herbe, épouvantail, clôture basse."""
    b = Building(size, 30, margin=4)
    p = b.p
    soil = tint(fbm(400, 400, 10, 60 + camp), (88, 60, 34), (146, 106, 64))
    d = ImageDraw.Draw(soil, "RGBA")
    for k in range(0, 400, 18):
        d.line((k, 0, k, 400), fill=(60, 40, 22, 180), width=5)
        d.line((k + 7, 0, k + 7, 400), fill=(188, 148, 94, 90), width=3)
    b.sheet.face([p(2, 2), p(size - 2, 2), p(size - 2, size - 2), p(2, size - 2)], soil,
                 [(0, 0), (400, 0), (400, 400)], 1.0)
    rng = random.Random(camp)
    rows = [(u, v) for u in range(5, size - 4, 3) for v in range(5, size - 4, 4)]
    for u, v in sorted(rows, key=lambda t: t[0] + t[1]):       # épis, du fond vers l'avant
        ripe = (u // 3) % 6 < 4
        base = (214, 176, 84) if ripe else (110, 160, 66)
        x, y = p(u + rng.uniform(-0.6, 0.6), v + rng.uniform(-0.8, 0.8))
        hgt = rng.uniform(3.5, 5.5)
        b.sheet.line([(x, y), (x - 0.6, y - hgt)], darken(base, 0.7), 0.8)
        b.sheet.line([(x + 0.6, y), (x + 1.2, y - hgt + 0.6)], base, 0.8)
        b.sheet.ellipse(x - 0.4, y - hgt, 0.8, 1.2, shade_rgb(base, 1.15))
    # épouvantail
    x, y = p(size * 0.55, size * 0.45)
    b.sheet.line([(x, y), (x, y - 16)], DARK_WOOD, 1.2)
    b.sheet.line([(x - 5, y - 12), (x + 5, y - 11)], DARK_WOOD, 1.0)
    b.sheet.poly([(x - 3, y - 13), (x + 3, y - 13), (x + 3.4, y - 6), (x - 3.4, y - 6)], CAMPS[camp]["flag"])
    b.sheet.ellipse(x, y - 15.5, 2.2, 2.2, (214, 186, 120))
    b.sheet.poly([(x - 3.6, y - 16.5), (x + 3.6, y - 16.5), (x, y - 20)], (170, 136, 70))
    fence(b, [(2, size - 2), (size - 2, size - 2), (size - 2, 2)], h=5, step=8, wood=(126, 90, 54), post_w=1.2)
    return b.sheet.result(outline=False), b.foot


BUILDERS = {"forum": town_center, "maison": house, "caserne": barracks,
            "camp_de_tir": archery_range, "entrepot": storehouse, "tour": tower, "ferme": farm}


def palisade(camp: int, size: int = 32) -> tuple[Image.Image, float]:
    """Morceau de palissade : un bloc de pieux taillés en pointe, serrés,
    reliés par une traverse, sur un talus de terre. Carré : il se pose bout
    à bout dans les deux sens."""
    b = Building(size, 40, margin=10)
    b.yard(1, size - 1, 1, size - 1, dirt_tex(120, 120, seed=camp + 90), soft=1.5,
           seed=camp + 90)
    b.ground_shadow(2, size - 2, 2, size - 2, 60)
    lo, hi, h = 1.5, size - 1.5, 22
    wood = (128, 92, 56)
    rng = random.Random(camp * 7 + size)
    p, sheet = b.p, b.sheet
    rows = max(2, round((hi - lo) / 2.6))
    step = 2.6
    count = max(2, round((hi - lo) / step))
    for k in range(rows + 1):                                   # rangs serrés, de l'arrière à l'avant
        v = lo + (hi - lo) * k / rows
        front = k == rows
        for i in range(count + 1):
            u = lo + (hi - lo) * i / count
            top = h + rng.uniform(-2.5, 2.5)
            x0, y0 = p(u, v, 0)
            x1, y1 = p(u, v, top)
            color = darken(wood, (0.62 + 0.38 * k / rows) * rng.uniform(0.88, 1.08))
            w = 1.5
            sheet.poly([(x0 - w, y0), (x0 + w, y0), (x1 + w, y1), (x1, y1 - 4.0), (x1 - w, y1)],
                       color)
            sheet.poly([(x1 - w, y1), (x1, y1 - 4.0), (x1 + 0.2, y1)], darken(color, 1.35))
            if front:
                sheet.poly([(x0 + 0.3, y0), (x0 + w, y0), (x1 + w, y1), (x1 + 0.3, y1)],
                           darken(color, 0.75))
    for z in (6, 16):                                           # traverses de devant
        sheet.line([p(lo, hi, z), p(hi, hi, z)], darken(wood, 0.45), 1.0)
    return b.result(), b.foot


def gate(camp: int, size: int = 32) -> tuple[Image.Image, float]:
    """Porte de la palissade : deux poteaux, un linteau où flotte la couleur du
    camp, deux battants de planches ferrés."""
    b = Building(size, 52, margin=12)
    c = CAMPS[camp]
    b.yard(1, size - 1, 1, size - 1, dirt_tex(120, 120, seed=camp + 95), soft=1.5,
           seed=camp + 95)
    b.ground_shadow(2, size - 2, 2, size - 2, 60)
    fence(b, [(2, 4), (size - 2, 4)], h=24, step=3.2, wood=(128, 92, 56), pointed=True,
          post_w=1.7)
    wood = planks_tex(120, 120, (120, 84, 50), seed=camp + 96)
    for u in (3, size - 9):                                     # poteaux
        b.box(u, u + 6, size / 2 - 3, size / 2 + 3, 0, 34, wood)
    b.box(3, size - 3, size / 2 - 3, size / 2 + 3, 30, 36, wood,
          top=planks_tex(120, 60, (104, 72, 44), seed=camp + 97))
    L = b.wall("L", size / 2 + 3)
    L.rect(9, size - 9, 0, 30, (108, 74, 42))                   # battants
    L.beam(size / 2, 0, size / 2, 30, DARK_WOOD, 1.0)
    for z in (6, 22):                                           # pentures
        L.beam(9.5, z, size - 9.5, z, IRON, 0.9)
    L.banner(size / 2, 35, 7, 11, c["flag"], c["trim"])
    fence(b, [(2, size - 4), (size - 2, size - 4)], h=4, step=6, wood=(110, 80, 50))
    return b.result(), b.foot


# ── Unités ───────────────────────────────────────────────────────────────────

SKIN = (234, 186, 142)
HAIR = ((92, 60, 34), (150, 104, 52), (54, 40, 30), (176, 132, 70))


def _lit(s: Sheet, pts, color, split: float | None = None, k: float = 0.7) -> None:
    """Polygone éclairé de gauche : la part à droite de ``split`` (x) est à l'ombre."""
    s.poly(pts, color)
    if split is not None:
        right = [(max(x, split), y) for x, y in pts]
        s.poly(right, darken(color, k))


def _limb(s: Sheet, a, b, width, color) -> None:
    """Membre : trait épais à bouts ronds."""
    s.line([a, b], color, width)
    for x, y in (a, b):
        s.ellipse(x, y, width / 2, width / 2, color)


def unit(camp: int, kind: str) -> tuple[Image.Image, float]:
    """Villageois, milicien ou archer, de trois quarts face, éclairé de gauche :
    bottes, chausses, tunique à plis et ceinture, visage, coiffe, équipement ;
    la couleur du camp sur la tunique (ou le tabard) et le bouclier."""
    if kind == "moine":
        return monk(camp)
    if kind == "catapulte":
        return catapult(camp)
    if kind in ("pecheur", "galere"):
        return boat(camp, kind)
    w, h = 30, 46
    s = Sheet(w, h)
    c = CAMPS[camp]
    col, trim = c["flag"], c["trim"]
    rng = random.Random(camp * 10 + len(kind))
    cx, f = w / 2 - 0.5, h - 3                                  # f : y des pieds
    s.ellipse(cx + 1, f, 9, 2.8, (10, 14, 20, 100))

    # ── jambes et bottes ──
    hose = {"villageois": (112, 84, 56), "milicien": (74, 72, 80), "archer": (86, 92, 60)}[kind]
    boot = (70, 46, 30)
    s.poly([(cx - 4.2, f - 15), (cx - 0.6, f - 15), (cx - 1.0, f - 4), (cx - 4.0, f - 4)], hose)
    s.poly([(cx + 0.6, f - 15), (cx + 4.2, f - 15), (cx + 4.0, f - 4), (cx + 1.0, f - 4)], darken(hose, 0.72))
    for x0, k in ((cx - 4.3, 1.0), (cx + 0.7, 0.75)):
        s.poly([(x0, f - 6), (x0 + 3.6, f - 6), (x0 + 3.8, f - 0.6), (x0 - 1.2, f - 0.4), (x0 - 1.0, f - 1.8)],
               darken(boot, k))
        s.line([(x0, f - 6), (x0 + 3.6, f - 6)], darken(boot, 0.6 * k), 0.8)
        s.line([(x0 - 0.8, f - 1.2), (x0 + 0.6, f - 1.4)], shade_rgb(boot, 1.3), 0.5)

    # ── corps ──
    if kind == "villageois":
        tunic = darken(col, 0.85)
    elif kind == "milicien":
        tunic = (150, 156, 168)                                   # cotte de mailles
    else:
        tunic = (128, 108, 74)                                    # gambison
    body = [(cx - 5.6, f - 28), (cx + 5.6, f - 28), (cx + 7.4, f - 12.5), (cx - 7.6, f - 12.5)]
    _lit(s, body, tunic, cx + 1.2)
    if kind == "milicien":                                        # mailles : rangées d'anneaux
        for yy in range(int(f - 27), int(f - 13), 2):
            for xx in range(int(cx - 6), int(cx + 7), 2):
                off = 1 if (yy // 2) % 2 else 0
                s.ellipse(xx + off, yy, 0.6, 0.5, darken(tunic, 0.62 if xx + off > cx + 1 else 0.8))
        tab = [(cx - 3.4, f - 27.5), (cx + 3.4, f - 27.5), (cx + 3.8, f - 11), (cx, f - 9.6), (cx - 3.8, f - 11)]
        _lit(s, tab, col, cx + 1.2)                                # tabard aux couleurs du camp
        s.line([(cx - 3.4, f - 27.5), (cx - 3.8, f - 11), (cx, f - 9.6), (cx + 3.8, f - 11), (cx + 3.4, f - 27.5)],
               trim, 0.6)
        s.poly([(cx, f - 23.5), (cx + 1.8, f - 20.5), (cx, f - 17.5), (cx - 1.8, f - 20.5)], trim)
    elif kind == "archer":                                        # gambison matelassé, cape verte
        for yy in (f - 24, f - 20, f - 16):
            s.line([(cx - 6.4, yy), (cx + 6.6, yy)], darken(tunic, 0.7), 0.5)
        for xx in (cx - 2.5, cx + 2.5):
            s.line([(xx, f - 27.5), (xx + (xx - cx) * 0.25, f - 13)], darken(tunic, 0.7), 0.5)
        s.poly([(cx - 4.4, f - 28.5), (cx + 4.4, f - 28.5), (cx + 2.2, f - 17), (cx - 2.2, f - 17)], col)
        s.poly([(cx + 0.8, f - 28.5), (cx + 4.4, f - 28.5), (cx + 2.2, f - 17), (cx + 0.6, f - 17)],
               darken(col, 0.7))
    else:                                                         # plis de la tunique, tablier
        for xx in (cx - 3.6, cx + 0.4, cx + 4.2):
            s.line([(xx, f - 19), (xx + (xx - cx) * 0.12, f - 12.8)], darken(tunic, 0.66), 0.5)
        s.poly([(cx - 3.8, f - 17), (cx + 3.0, f - 17), (cx + 3.8, f - 11.5), (cx - 4.6, f - 11.5)], (196, 176, 136))
        s.poly([(cx + 0.6, f - 17), (cx + 3.0, f - 17), (cx + 3.8, f - 11.5), (cx + 0.8, f - 11.5)], (156, 138, 104))
    s.line([(cx - 7.6, f - 12.6), (cx + 7.4, f - 12.6)], darken(tunic, 0.55), 0.8)          # ourlet
    s.line([(cx - 6.4, f - 17.6), (cx + 6.6, f - 17.6)], (74, 50, 30), 1.4)                # ceinture
    s.poly([(cx - 1.2, f - 18.6), (cx + 0.6, f - 18.6), (cx + 0.6, f - 16.6), (cx - 1.2, f - 16.6)], (214, 184, 96))

    # ── carquois (dans le dos) ──
    if kind == "archer":
        s.poly([(cx + 3.2, f - 31), (cx + 6.4, f - 30), (cx + 6.0, f - 16), (cx + 3.0, f - 17)], (112, 72, 40))
        s.poly([(cx + 4.8, f - 30.5), (cx + 6.4, f - 30), (cx + 6.0, f - 16), (cx + 4.6, f - 16.4)], (84, 52, 30))
        for dx in (0, 1.2, 2.4):
            s.line([(cx + 3.6 + dx, f - 31), (cx + 3.2 + dx, f - 34.5)], (120, 86, 50), 0.5)
            s.poly([(cx + 2.6 + dx, f - 34.5), (cx + 3.8 + dx, f - 34.5), (cx + 3.2 + dx, f - 36.5)],
                   (236, 232, 220) if dx != 1.2 else trim)

    # ── bras ──
    sleeve = tunic if kind != "archer" else (128, 108, 74)
    if kind == "milicien":                                        # épée levée à droite, bouclier à gauche
        _limb(s, (cx + 5.6, f - 26.5), (cx + 8.4, f - 20), 3.0, darken(sleeve, 0.72))
        _limb(s, (cx + 8.4, f - 20), (cx + 9.2, f - 15.5), 2.6, darken(sleeve, 0.72))
        s.ellipse(cx + 9.3, f - 15.2, 1.6, 1.6, darken(SKIN, 0.85))
        s.line([(cx + 9.6, f - 16), (cx + 12.4, f - 31)], (214, 218, 228), 1.3)                # lame
        s.line([(cx + 10.0, f - 17), (cx + 12.6, f - 30)], (150, 156, 170), 0.5)
        s.line([(cx + 7.8, f - 17.8), (cx + 11.6, f - 16.6)], (120, 98, 56), 1.1)              # garde
        s.ellipse(cx + 9.2, f - 14.4, 0.9, 0.9, (214, 184, 96))
    elif kind == "villageois":                                    # houe sur l'épaule
        _limb(s, (cx + 5.6, f - 26.5), (cx + 8.0, f - 21), 3.0, darken(sleeve, 0.72))
        _limb(s, (cx + 8.0, f - 21), (cx + 6.4, f - 25), 2.4, darken(sleeve, 0.72))
        s.line([(cx - 2, f - 6), (cx + 9.6, f - 34)], (132, 94, 56), 1.3)
        s.poly([(cx + 8.4, f - 35.2), (cx + 12.6, f - 33.6), (cx + 12.2, f - 31.4), (cx + 9.6, f - 33)],
               (168, 172, 182))
        s.ellipse(cx + 6.6, f - 25.4, 1.6, 1.6, darken(SKIN, 0.85))
    else:                                                         # main droite qui tire une flèche
        _limb(s, (cx + 5.6, f - 26.5), (cx + 7.4, f - 20), 3.0, darken(sleeve, 0.72))
        s.ellipse(cx + 7.4, f - 19.4, 1.5, 1.5, darken(SKIN, 0.85))

    # ── tête ──
    s.poly([(cx - 1.6, f - 29.5), (cx + 1.8, f - 29.5), (cx + 1.6, f - 27.5), (cx - 1.4, f - 27.5)],
           darken(SKIN, 0.8))
    hx, hy = cx, f - 33.2
    s.ellipse(hx, hy, 4.4, 4.8, SKIN)
    s.ellipse(hx + 2.0, hy + 0.4, 2.6, 4.2, darken(SKIN, 0.84))
    s.ellipse(hx - 1.6, hy - 0.4, 0.75, 0.9, (36, 28, 30))
    s.ellipse(hx + 1.3, hy - 0.4, 0.7, 0.85, (36, 28, 30))
    s.line([(hx - 0.2, hy + 0.2), (hx - 0.6, hy + 1.6)], darken(SKIN, 0.72), 0.6)               # nez
    s.line([(hx - 1.2, hy + 2.7), (hx + 0.8, hy + 2.7)], darken(SKIN, 0.6), 0.5)                # bouche
    s.ellipse(hx - 2.6, hy + 1.2, 0.9, 0.6, (240, 150, 130, 110))                               # joue
    hair = rng.choice(HAIR)

    if kind == "villageois":
        s.poly([(hx - 4.6, hy - 1), (hx - 4.4, hy - 4), (hx + 4.4, hy - 4), (hx + 4.6, hy - 0.4)], hair)
        s.ellipse(hx, hy - 3.6, 9.4, 2.4, (176, 140, 66))                                       # bord
        s.ellipse(hx - 0.4, hy - 4.0, 8.8, 2.0, (222, 190, 108))
        s.poly([(hx - 4, hy - 4), (hx + 4, hy - 4), (hx + 2.8, hy - 7.6), (hx - 2.8, hy - 7.6)], (214, 180, 98))
        s.poly([(hx + 0.8, hy - 4), (hx + 4, hy - 4), (hx + 2.8, hy - 7.6), (hx + 0.6, hy - 7.6)], (176, 142, 70))
        s.line([(hx - 3.8, hy - 4.6), (hx + 3.8, hy - 4.6)], col, 0.9)                         # ruban
        s.poly([(cx - 9.5, f - 27), (cx - 4.8, f - 28), (cx - 4.6, f - 19), (cx - 9.0, f - 19.5)], (150, 112, 62))
        for yy in (f - 25, f - 22.5):                                                            # panier
            s.line([(cx - 9.3, yy), (cx - 4.7, yy - 0.4)], (110, 78, 42), 0.5)
        s.line([(cx - 7, f - 27.8), (cx - 7, f - 19.3)], (110, 78, 42), 0.5)
        _limb(s, (cx - 5.4, f - 26.5), (cx - 7.6, f - 18), 3.0, sleeve)
        s.ellipse(cx - 7.6, f - 17.4, 1.6, 1.6, SKIN)
    elif kind == "milicien":
        s.ellipse(hx, hy - 3.0, 4.9, 3.9, (164, 168, 180))                                       # casque
        s.ellipse(hx + 1.8, hy - 2.8, 3.1, 3.4, (124, 128, 140))
        s.ellipse(hx - 1.8, hy - 4.6, 1.4, 1.0, (226, 230, 238))
        s.poly([(hx - 5.2, hy - 2.0), (hx + 5.2, hy - 2.0), (hx + 5.2, hy - 0.8), (hx - 5.2, hy - 0.8)],
               (112, 116, 128))
        s.poly([(hx - 0.6, hy - 1.0), (hx + 0.4, hy - 1.0), (hx + 0.3, hy + 1.4), (hx - 0.5, hy + 1.4)],
               (128, 132, 144))                                                                  # nasal
        # bras gauche et bouclier en amande
        _limb(s, (cx - 5.4, f - 26.5), (cx - 7.6, f - 19), 3.0, sleeve)
        sh = [(cx - 13, f - 27), (cx - 5.6, f - 28.2), (cx - 5.0, f - 18), (cx - 8.6, f - 11.6), (cx - 12.6, f - 17)]
        s.poly(sh, darken(col, 0.6))
        inner = [(cx - 12.2, f - 26.3), (cx - 6.3, f - 27.3), (cx - 5.8, f - 18.2), (cx - 8.7, f - 12.8),
                 (cx - 11.8, f - 17.2)]
        s.poly(inner, col)
        s.poly([(cx - 9.3, f - 26.8), (cx - 6.3, f - 27.3), (cx - 5.8, f - 18.2), (cx - 8.7, f - 12.8),
                (cx - 9.0, f - 18)], darken(col, 0.82))
        s.poly([(cx - 9.1, f - 24.6), (cx - 7.3, f - 21.2), (cx - 9.1, f - 17.8), (cx - 10.9, f - 21.2)], trim)
        s.line([(cx - 12.2, f - 26.3), (cx - 6.3, f - 27.3)], shade_rgb(col, 1.35), 0.6)
        s.ellipse(cx - 9.1, f - 21.2, 0.8, 0.8, (214, 184, 96))
    else:
        s.poly([(hx - 4.4, hy - 1), (hx - 4.0, hy - 3.6), (hx + 4.0, hy - 3.6), (hx + 4.4, hy - 0.6)], hair)
        hood = (78, 104, 58)
        s.poly([(hx - 5.6, hy + 3.8), (hx - 5.4, hy - 2.6), (hx - 1.6, hy - 6.4), (hx + 2.4, hy - 6.6),
                (hx + 5.6, hy - 2.4), (hx + 5.8, hy + 3.8), (hx + 4.2, hy + 4.4), (hx + 4.4, hy - 1.4),
                (hx + 1.6, hy - 4.2), (hx - 2.0, hy - 4.0), (hx - 4.2, hy - 1.2), (hx - 4.2, hy + 4.4)], hood)
        s.poly([(hx + 1.6, hy - 4.2), (hx + 2.4, hy - 6.6), (hx + 5.6, hy - 2.4), (hx + 5.8, hy + 3.8),
                (hx + 4.2, hy + 4.4), (hx + 4.4, hy - 1.4)], darken(hood, 0.7))
        s.poly([(hx + 2.4, hy - 6.6), (hx + 4.4, hy - 8.6), (hx + 4.2, hy - 5.0)], darken(hood, 0.8))   # pointe
        s.poly([(cx - 6.4, f - 29.4), (cx + 6.4, f - 29.4), (cx + 5.0, f - 26.6), (cx - 5.0, f - 26.6)],
               darken(hood, 0.9))                                                                   # pèlerine
        # bras gauche tendu tenant l'arc, corde tirée
        _limb(s, (cx - 5.4, f - 26.5), (cx - 9.6, f - 22.6), 3.0, sleeve)
        s.ellipse(cx - 10.2, f - 22.4, 1.6, 1.6, SKIN)
        bow = [(cx - 10.2 + 3.4 * math.sin(math.pi * t / 10) - 1.2, f - 36 + 2.6 * t) for t in range(11)]
        s.line(bow, (124, 84, 44), 1.3)
        s.line([(x - 0.4, y) for x, y in bow[2:9]], (176, 128, 70), 0.4)
        s.line([bow[0], (cx + 7.0, f - 19.8), bow[-1]], (236, 232, 216), 0.4)
        s.line([(cx - 9.6, f - 22.4), (cx + 6.6, f - 20)], (130, 94, 54), 0.6)                    # flèche
        s.poly([(cx - 11.6, f - 22.6), (cx - 9.6, f - 23.4), (cx - 9.6, f - 21.6)], (200, 204, 214))
    return s.result(), 3.0


def monk(camp: int) -> tuple[Image.Image, float]:
    """Moine, de trois quarts face : bure de laine jusqu'aux pieds, capuche
    rabattue, tonsure, étole à la couleur du camp, crosse de bois à la main."""
    w, h = 30, 46
    s = Sheet(w, h)
    c = CAMPS[camp]
    col, trim = c["flag"], c["trim"]
    cx, f = w / 2 - 0.5, h - 3
    s.ellipse(cx + 1, f, 9, 2.8, (10, 14, 20, 100))
    robe = (118, 88, 58)
    body = [(cx - 5.4, f - 28), (cx + 5.4, f - 28), (cx + 8.2, f - 1), (cx - 8.4, f - 1)]
    _lit(s, body, robe, cx + 1.4)
    for xx in (cx - 4.0, cx - 0.6, cx + 3.4):                    # plis
        s.line([(xx, f - 16), (xx + (xx - cx) * 0.25, f - 1.6)], darken(robe, 0.66), 0.6)
    s.line([(cx - 6.6, f - 17.4), (cx + 6.6, f - 17.4)], (226, 214, 180), 0.9)   # cordelière
    s.line([(cx - 1.0, f - 17.4), (cx - 1.6, f - 9)], (226, 214, 180), 0.6)
    s.ellipse(cx - 1.6, f - 8.6, 0.7, 0.9, (226, 214, 180))
    for x0, x1 in ((cx - 3.4, cx - 1.6), (cx + 1.0, cx + 2.8)):  # étole du camp
        s.poly([(x0, f - 28), (x1, f - 28), (x1 + 0.4, f - 13), (x0 + 0.4, f - 13)], col)
        s.line([(x0 + 0.4, f - 14), (x1 + 0.4, f - 14)], trim, 0.6)
    s.poly([(cx - 1.4, f - 22.8), (cx - 0.4, f - 21.4), (cx - 1.4, f - 20), (cx - 2.4, f - 21.4)], trim)
    # bras droit et crosse
    _limb(s, (cx + 5.4, f - 26.5), (cx + 8.2, f - 19), 3.2, darken(robe, 0.72))
    s.ellipse(cx + 8.4, f - 18.4, 1.6, 1.6, darken(SKIN, 0.85))
    s.line([(cx + 9.0, f - 1.5), (cx + 9.2, f - 37)], (122, 86, 50), 1.2)
    s.line([(cx + 9.2, f - 37), (cx + 11.6, f - 39.4), (cx + 13.0, f - 37.2), (cx + 11.6, f - 35.4)],
           (214, 184, 96), 1.0)
    # bras gauche replié (mains jointes)
    _limb(s, (cx - 5.2, f - 26.5), (cx - 2.0, f - 20.8), 3.2, robe)
    s.ellipse(cx - 1.6, f - 20.4, 1.5, 1.5, SKIN)
    # tête
    hx, hy = cx, f - 33.2
    s.poly([(hx - 6.2, hy + 4.6), (hx - 5.8, hy - 1.4), (hx + 5.8, hy - 1.4), (hx + 6.4, hy + 4.6)],
           darken(robe, 0.8))                                     # capuche rabattue
    s.ellipse(hx, hy, 4.4, 4.8, SKIN)
    s.ellipse(hx + 2.0, hy + 0.4, 2.6, 4.2, darken(SKIN, 0.84))
    s.ellipse(hx - 1.6, hy - 0.4, 0.75, 0.9, (36, 28, 30))
    s.ellipse(hx + 1.3, hy - 0.4, 0.7, 0.85, (36, 28, 30))
    s.line([(hx - 0.2, hy + 0.2), (hx - 0.6, hy + 1.6)], darken(SKIN, 0.72), 0.6)
    s.line([(hx - 1.2, hy + 2.7), (hx + 0.8, hy + 2.7)], darken(SKIN, 0.6), 0.5)
    s.poly([(hx - 4.6, hy - 0.6), (hx - 4.4, hy - 2.6), (hx - 2.6, hy - 2.2), (hx - 2.8, hy + 0.4)],
           (104, 84, 70))                                         # couronne de la tonsure
    s.poly([(hx + 2.6, hy - 2.2), (hx + 4.4, hy - 2.6), (hx + 4.6, hy - 0.6), (hx + 2.8, hy + 0.4)],
           (84, 66, 54))
    return s.result(), 3.0


def church(camp: int, size: int = 80) -> tuple[Image.Image, float]:
    """Église : nef de pierre à contreforts, toit de tuiles du camp, clocher
    carré à flèche, portail cintré, rosace."""
    b = Building(size, 170)
    c = CAMPS[camp]
    W = 300
    b.yard(4, size - 4, 4, size - 4, cobble_tex(240, 240, seed=camp + 70), seed=camp + 70)
    b.ground_shadow(10, size - 6, 14, size - 10, 80)
    stl = stone_tex(W, 300, (176, 168, 152), block=(10, 6), seed=camp + 71)
    str_ = stone_tex(W, 300, (176, 168, 152), block=(10, 6), seed=camp + 72)
    u0, u1, v0, v1 = 10, size - 8, 20, size - 14
    # clocher, à l'arrière gauche (dessiné d'abord : la nef passe devant)
    t0, t1 = u0 - 2, u0 + 14
    s0, s1 = v0 - 6, v0 + 10
    b.box(t0, t1, s0, s1, 0, 78, stone_tex(W, 420, (168, 160, 146), block=(9, 6), seed=camp + 75),
          stone_tex(W, 420, (168, 160, 146), block=(9, 6), seed=camp + 76))
    TL, TR = b.wall("L", s1), b.wall("R", t1)
    TL.slit((t0 + t1) / 2, 40)
    for w_, a in ((TL, (t0 + t1) / 2), (TR, (s0 + s1) / 2)):    # abat-sons
        w_.rect(a - 2.4, a + 2.4, 62, 72, (40, 34, 34))
    p = b.p                                                     # flèche pyramidale
    roof = tiles_tex(W, 300, c["roof"], seed=camp + 77)
    col = mean_color(roof)
    apex = p((t0 + t1) / 2, (s0 + s1) / 2, 120)
    o, z, side = 2.5, 78, t1 - t0
    lf = [p(t0 - o, s1 + o, z), p(t1 + o, s1 + o, z), apex]
    rf = [p(t1 + o, s1 + o, z), p(t1 + o, s0 - o, z), apex]
    b.sheet.face(lf, roof, [(0, 80 * SS), (side * SS, 80 * SS), (side * SS / 2, 0)], 1.0)
    b.sheet.face(rf, roof, [(0, 80 * SS), (side * SS, 80 * SS), (side * SS / 2, 0)], 0.7)
    b.sheet.line([lf[0], lf[1], rf[1]], darken(col, 0.4), 1.4)
    for corner in (lf[0], lf[1], rf[1]):
        b.sheet.line([corner, apex], darken(col, 0.6), 1.6)
    x, y = apex
    b.sheet.line([(x, y), (x, y - 9)], (214, 184, 96), 1.0)     # croix
    b.sheet.line([(x - 3, y - 6), (x + 3, y - 6)], (214, 184, 96), 1.0)
    b.plinth(u0 - 1.5, u1 + 1.5, v0 - 1.5, v1 + 1.5, 3)
    b.box(u0, u1, v0, v1, 3, 34, stl, str_, eave=True)
    L, R = b.wall("L", v1), b.wall("R", u1)
    for a in (u0 + 12, u0 + 28, u0 + 44):                       # fenêtres hautes
        if a < u1 - 6:
            L.window(a, 16, 4, 10)
    R.door((v0 + v1) / 2, 3, 11, 18, double=True)
    x, y = b.p(u1, (v0 + v1) / 2, 27)                           # rosace
    b.sheet.ellipse(x, y, 3.6, 4.2, (70, 70, 90))
    b.sheet.ellipse(x, y, 2.6, 3.0, (90, 110, 180))
    b.sheet.ellipse(x - 0.6, y - 0.8, 0.9, 0.9, (220, 230, 255))
    R.banner((v0 + v1) / 2 - 10, 32, 6, 11, c["flag"], c["trim"])
    b.roof_u(u0, u1, v0, v1, 34, 24, tiles_tex(W, 220, c["roof"], seed=camp + 73),
             stone_tex(W, 120, (176, 168, 152), block=(10, 6), seed=camp + 74), overhang=3)
    return b.result(), b.foot


def catapult(camp: int) -> tuple[Image.Image, float]:
    """Catapulte (mangonneau), de trois quarts : châssis de poutres sur quatre
    roues, montants et traverse, bras levé et sa cuiller chargée d'une pierre,
    treuil, fanion du camp."""
    w, h = 64, 56
    s = Sheet(w, h)
    c = CAMPS[camp]
    cx, f = w / 2, h - 6
    wood, dark = (138, 98, 58), (92, 62, 36)
    s.ellipse(cx + 2, f - 1, 24, 7, (10, 14, 20, 100))
    # châssis : deux longerons (en u) et des traverses
    def P(u, v, z=0.0):                                         # point local (losange de 40 px)
        return cx + (u - v), f - 6 + (u + v) / 2 - z
    for v in (-6, 6):
        s.poly([P(-14, v - 1.2, 4), P(14, v - 1.2, 4), P(14, v + 1.2, 4), P(-14, v + 1.2, 4)],
               wood if v > 0 else darken(wood, 0.75))
        s.poly([P(-14, v + 1.2, 4), P(14, v + 1.2, 4), P(14, v + 1.2, 1.5), P(-14, v + 1.2, 1.5)],
               darken(wood, 0.6))
    for u in (-12, 0, 12):
        s.poly([P(u - 1, -6, 4.6), P(u + 1, -6, 4.6), P(u + 1, 6, 4.6), P(u - 1, 6, 4.6)],
               darken(wood, 0.85))
    for u, v in ((-11, -8), (11, -8), (-11, 8), (11, 8)):        # roues
        x, y = P(u, v, 2.5)
        s.ellipse(x, y, 3.2, 4.0, dark)
        s.ellipse(x, y, 2.2, 2.9, darken(wood, 0.9))
        s.ellipse(x, y, 0.9, 1.1, IRON)
    # montants et traverse
    for v in (-5, 5):
        s.poly([P(1, v - 1, 4), P(3, v - 1, 4), P(3, v - 1, 22), P(1, v - 1, 22)],
               wood if v > 0 else darken(wood, 0.7))
    s.line([P(2, -6, 21), P(2, 6, 21)], dark, 2.2)
    s.line([P(2, -6, 21.6), P(2, 6, 21.6)], shade_rgb(wood, 1.2), 0.6)
    # bras et cuiller
    pivot, tip = P(-2, 0, 8), P(-18, 0, 32)
    s.line([pivot, tip], darken(wood, 0.8), 2.4)
    s.line([(pivot[0] - 0.6, pivot[1] - 0.6), (tip[0] - 0.6, tip[1] - 0.6)], shade_rgb(wood, 1.2), 0.6)
    x, y = tip
    s.ellipse(x - 1, y + 0.4, 4.2, 2.4, dark)
    s.ellipse(x - 1, y - 1.8, 3.0, 2.8, (150, 146, 138))          # la pierre
    s.ellipse(x - 2, y - 2.8, 1.1, 0.9, (210, 206, 198))
    # treuil
    x, y = P(10, 0, 6)
    s.ellipse(x, y, 2.6, 2.6, dark)
    s.line([P(10, -7, 6), P(10, 7, 6)], darken(wood, 0.7), 1.2)
    s.line([P(10, 0, 6), pivot], (60, 50, 40), 0.5)               # corde
    # fanion
    s.line([P(13, 6, 4), P(13, 6, 22)], dark, 0.9)
    x, y = P(13, 6, 22)
    s.poly([(x, y), (x + 7, y + 1.6), (x, y + 3.6)], c["flag"])
    s.line([(x, y + 1.8), (x + 4, y + 1.8)], c["trim"], 0.5)
    return s.result(), 6.0


def boat(camp: int, kind: str) -> tuple[Image.Image, float]:
    """Bateau de trois quarts, sur l'eau : ``pecheur`` (barque, voile latine,
    filet, pêcheur) ou ``galere`` (longue coque, rames, voile carrée du camp,
    boucliers, archer à la proue)."""
    galley = kind == "galere"
    w, h = (84, 70) if galley else (60, 54)
    s = Sheet(w, h)
    c = CAMPS[camp]
    cx, f = w / 2, h - 10
    L = 34 if galley else 22                                    # demi-longueur de la coque
    B = 9 if galley else 7                                      # demi-largeur

    def P(u, v, z=0.0):                                         # u : long de la coque (vers la droite, en bas)
        return cx + (u - v) * 0.9, f + (u + v) * 0.45 - z

    s.ellipse(cx, f + 2, L * 1.25, L * 0.42, (20, 60, 110, 90))  # ombre et remous
    wood, dark = (142, 98, 58), (92, 60, 34)
    # coque : flanc avant (vers nous), puis le pont
    deck = [P(-L, 0, 6), P(-L * 0.6, B, 6), P(L * 0.7, B, 6), P(L, 0, 7), P(L * 0.7, -B, 6),
            P(-L * 0.6, -B, 6)]
    side = [P(-L, 0, 6), P(-L * 0.6, B, 6), P(L * 0.7, B, 6), P(L, 0, 7), P(L * 0.8, 0, 0),
            P(L * 0.6, B * 0.8, 0), P(-L * 0.5, B * 0.8, 0), P(-L * 0.85, 0, 1)]
    s.poly(side, darken(wood, 0.72))
    for z in (2.0, 4.0):                                        # bordages
        s.line([P(-L * 0.8, B * 0.85, z), P(L * 0.65, B * 0.9, z)], darken(wood, 0.5), 0.6)
    s.poly(deck, wood)
    for t in range(-int(L * 0.5), int(L * 0.65), 4):            # planches du pont
        s.line([P(t, -B * 0.85, 6.2), P(t, B * 0.85, 6.2)], darken(wood, 0.82), 0.5)
    s.line([deck[0], deck[1], deck[2], deck[3]], shade_rgb(wood, 1.25), 0.9)      # plat-bord
    s.line([deck[3], deck[4], deck[5], deck[0]], darken(wood, 0.6), 0.8)
    if galley:
        for t in range(-int(L * 0.45), int(L * 0.6), 7):        # rames
            s.line([P(t, B, 6), P(t - 3, B + 10, -1)], dark, 1.1)
            s.line([P(t, -B, 6), P(t - 3, -B - 8, -1)], darken(dark, 0.8), 1.0)
        for t in range(-int(L * 0.4), int(L * 0.6), 9):         # boucliers du camp
            x, y = P(t, B, 7)
            s.ellipse(x, y, 2.4, 2.0, c["flag"])
            s.ellipse(x - 0.4, y - 0.4, 0.8, 0.7, c["trim"])
        mx, my = P(0, 0, 6)
        s.line([(mx, my), (mx, my - 46)], dark, 1.6)
        s.poly([(mx - 16, my - 42), (mx + 14, my - 44), (mx + 15, my - 20), (mx - 15, my - 18)],
               c["flag"])
        s.poly([(mx, my - 43), (mx + 14, my - 44), (mx + 15, my - 20), (mx, my - 19)],
               darken(c["flag"], 0.78))
        s.line([(mx - 15, my - 31), (mx + 14.5, my - 32)], c["trim"], 1.0)
        s.line([(mx - 17, my - 42.5), (mx + 15, my - 44.5)], dark, 1.0)            # vergue
        x, y = P(L * 0.85, 0, 9)                                # proue relevée
        s.line([P(L, 0, 7), (x + 4, y - 6)], dark, 1.6)
        x, y = P(L * 0.55, 0, 6)                                # l'archer
        s.poly([(x - 2, y), (x + 2, y), (x + 1.6, y - 8), (x - 1.6, y - 8)], (110, 96, 64))
        s.ellipse(x, y - 10, 2.0, 2.2, SKIN)
        s.line([(x + 3, y - 14), (x + 4, y - 4)], (124, 84, 44), 0.9)
    else:
        mx, my = P(-2, 0, 6)
        s.line([(mx, my), (mx, my - 32)], dark, 1.3)
        s.poly([(mx + 1, my - 31), (mx + 16, my - 6), (mx + 1, my - 6)], (232, 222, 196))   # voile
        s.poly([(mx + 1, my - 31), (mx + 6, my - 22), (mx + 1, my - 20)], (200, 190, 166))
        s.poly([(mx, my - 33), (mx - 7, my - 31.5), (mx, my - 30)], c["flag"])            # fanion
        x, y = P(-L * 0.55, 0, 6)                               # filet et paniers
        s.ellipse(x, y - 1, 4.2, 2.0, (150, 132, 100))
        for k in range(-3, 4, 2):
            s.line([(x + k, y - 2.5), (x + k * 0.6, y + 0.6)], (110, 96, 70), 0.4)
        x, y = P(L * 0.45, 0, 6)                                # le pêcheur
        s.poly([(x - 2, y), (x + 2, y), (x + 1.6, y - 7), (x - 1.6, y - 7)], darken(c["flag"], 0.85))
        s.ellipse(x, y - 9, 2.0, 2.2, SKIN)
        s.ellipse(x, y - 10.6, 2.8, 0.9, (196, 164, 90))
    return s.result(), 10.0


def fish() -> tuple[Image.Image, float]:
    """Banc de poissons : rides claires sur l'eau, dos argentés, une nageoire."""
    w, h = 40, 22
    s = Sheet(w, h)
    cx, cy = w / 2, h / 2 + 1
    for rx in (17, 12, 7):
        pts = [(cx + rx * math.cos(a / 20 * math.tau), cy + rx * 0.45 * math.sin(a / 20 * math.tau))
               for a in range(21)]
        s.line(pts, (200, 230, 245, 130), 0.7)
    for fx, fy, d in ((-6, -1, 1), (5, 2, -1), (1, -3, 1)):
        x, y = cx + fx, cy + fy
        s.poly([(x - 3.6 * d, y), (x + 3 * d, y - 1.2), (x + 3.6 * d, y), (x + 3 * d, y + 1.0)],
               (178, 194, 210))
        s.line([(x - 2.6 * d, y - 0.4), (x + 2.6 * d, y - 0.8)], (236, 242, 248), 0.5)
        s.poly([(x - 3.6 * d, y), (x - 5.4 * d, y - 1.6), (x - 5.0 * d, y + 1.4)], (120, 140, 164))
    return s.result(outline=False), h / 2


def dock(camp: int, size: int = 80) -> tuple[Image.Image, float]:
    """Port : ponton de planches sur pilotis, petite halle de bois au toit
    du camp, cordages, caisses, filets qui sèchent, une barque amarrée."""
    b = Building(size, 100)
    c = CAMPS[camp]
    W = 300
    deck = planks_tex(W, W, (150, 108, 66), seed=camp + 101)
    for u in range(6, size - 4, 12):                            # pilotis
        for v in (size - 6,):
            x, y = b.p(u, v, 0)
            b.sheet.poly([(x - 1.2, y + 5), (x + 1.2, y + 5), (x + 1.2, y), (x - 1.2, y)], DARK_WOOD)
    for v in range(6, size - 4, 12):
        x, y = b.p(size - 6, v, 0)
        b.sheet.poly([(x - 1.2, y + 5), (x + 1.2, y + 5), (x + 1.2, y), (x - 1.2, y)], DARK_WOOD)
    b.box(4, size - 4, 4, size - 4, 0, 3, planks_tex(W, 40, (120, 84, 50), seed=camp + 102),
          planks_tex(W, 40, (120, 84, 50), seed=camp + 103), top=deck)
    u0, u1, v0, v1 = 8, size * 0.55, 8, size * 0.55              # halle, à l'arrière
    b.box(u0, u1, v0, v1, 3, 22, planks_tex(W, 160, (132, 92, 56), seed=camp + 104),
          planks_tex(W, 160, (132, 92, 56), seed=camp + 105), eave=True)
    L, R = b.wall("L", v1), b.wall("R", u1)
    L.door((u0 + u1) / 2, 3, 9, 13, double=True)
    R.window((v0 + v1) / 2, 11, 5, 5, shutters=c["roof"])
    R.banner(v1 - 4, 22, 5, 8, c["flag"], c["trim"])
    b.roof_u(u0, u1, v0, v1, 22, 16, tiles_tex(W, 200, c["roof"], seed=camp + 106),
             planks_tex(W, 120, (120, 84, 50), seed=camp + 107), overhang=2.5)
    crate(b, size - 18, 12)
    crate(b, size - 12, 18, side=5, h=5, seed=9)
    barrel(b, 14, size - 14)
    for u in (size * 0.65, size * 0.85):                        # bittes d'amarrage, cordage
        x, y = b.p(u, size - 7, 3)
        b.sheet.poly([(x - 1.4, y), (x + 1.4, y), (x + 1.4, y - 4), (x - 1.4, y - 4)], DARK_WOOD)
        b.sheet.ellipse(x, y - 4, 1.6, 0.8, (120, 90, 60))
    x0, y0 = b.p(size * 0.3, size - 5, 12)                     # filet tendu
    x1, y1 = b.p(size * 0.3, size * 0.62, 12)
    b.sheet.line([(x0, y0 + 9), (x0, y0)], DARK_WOOD, 1.0)
    b.sheet.line([(x1, y1 + 9), (x1, y1)], DARK_WOOD, 1.0)
    for k in range(5):
        b.sheet.line([(x0, y0 + k * 2), (x1, y1 + k * 2)], (170, 150, 116, 200), 0.5)
    return b.result(), b.foot


def stone_ball() -> Image.Image:
    """Boulet des catapultes."""
    s = Sheet(10, 10)
    s.ellipse(5, 5, 4, 4, (138, 134, 126))
    s.ellipse(4, 4, 1.6, 1.4, (206, 202, 194))
    return s.result()


def forge(camp: int, size: int = 80) -> tuple[Image.Image, float]:
    """Forge : atelier de pierre à toit de tuiles du camp, haute cheminée,
    auvent ouvert sur le foyer rougeoyant, enclume et tonneau d'eau devant."""
    b = Building(size, 120)
    c = CAMPS[camp]
    W = 300
    b.yard(4, size - 4, 4, size - 4, dirt_tex(240, 240, seed=camp + 90), seed=camp + 90)
    u0, u1, v0, v1 = 10, size - 12, 12, size - 22
    b.ground_shadow(u0, u1, v0, v1, 60)
    # cheminée d'abord (derrière le faîtage)
    ch = stone_tex(90, 160, (150, 140, 126), block=(5, 3), seed=camp + 91)
    b.box(u0 + 6, u0 + 14, v0 + 2, v0 + 10, 20, 72, ch, top=None)
    b.box(u0 + 5, u0 + 15, v0 + 1, v0 + 11, 72, 75, ch, top=stone_tex(90, 90, (110, 102, 92), seed=12),
          ao=False)
    x, y = b.p(u0 + 10, v0 + 6, 75)
    b.sheet.ellipse(x, y, 3.4, 1.7, (30, 24, 22))
    b.plinth(u0 - 1.5, u1 + 1.5, v0 - 1.5, v1 + 1.5, 3)
    st = stone_tex(W, 140, (164, 154, 138), block=(8, 5), seed=camp + 92)
    b.box(u0, u1, v0, v1, 3, 24, st, stone_tex(W, 140, (164, 154, 138), block=(8, 5), seed=camp + 93),
          eave=True)
    L, R = b.wall("L", v1), b.wall("R", u1)
    L.rect(u0 + 6, u0 + 30, 3, 18, (36, 26, 22))                  # foyer ouvert
    L.rect(u0 + 10, u0 + 26, 3, 8, (230, 100, 30))
    L.rect(u0 + 13, u0 + 23, 4, 7, (255, 200, 80))
    L.beam(u0 + 6, 18, u0 + 30, 18, DARK_WOOD, 1.8)
    L.window(u1 - 10, 10, 5, 6, light=True)
    R.door((v0 + v1) / 2, 3, 8, 12)
    L.banner(u1 - 4, 24, 5, 9, c["flag"], c["trim"])
    b.roof_u(u0, u1, v0, v1, 24, 20, tiles_tex(W, 200, c["roof"], seed=camp + 94),
             stone_tex(W, 120, (164, 154, 138), block=(8, 5), seed=camp + 95), overhang=3)
    # devant : enclume sur son billot, tonneau d'eau
    bx, by = b.p(u0 + 22, v1 + 9, 0)
    b.sheet.ellipse(bx, by, 4.2, 2.2, DARK_WOOD)
    b.sheet.poly([(bx - 3.6, by - 6), (bx + 3.6, by - 6), (bx + 3.6, by), (bx - 3.6, by)], (110, 74, 44))
    b.sheet.poly([(bx - 6, by - 9), (bx + 5, by - 9), (bx + 3, by - 6.5), (bx - 3, by - 6.5)], (70, 72, 80))
    b.sheet.poly([(bx - 6, by - 10.4), (bx + 5, by - 10.4), (bx + 5, by - 9), (bx - 6, by - 9)], (150, 154, 166))
    barrel(b, u1 + 6, v1 - 4)
    log_pile(b, u1 - 6, v1 + 12, 2, axis="u")
    return b.result(), b.foot


def workshop(camp: int, size: int = 80) -> tuple[Image.Image, float]:
    """Atelier de siège : grande halle de planches ouverte sur une cour,
    charpente, toit de bardeaux du camp, poutres et roues en attente."""
    b = Building(size, 110)
    c = CAMPS[camp]
    W = 300
    b.yard(4, size - 4, 4, size - 4, dirt_tex(240, 240, seed=camp + 80), seed=camp + 80)
    b.ground_shadow(8, size - 8, 10, size - 24, 70)
    u0, u1, v0, v1 = 8, size - 8, 8, size - 26
    plank = planks_tex(W, 200, (132, 92, 56), seed=camp + 81)
    b.plinth(u0 - 1, u1 + 1, v0 - 1, v1 + 1, 2)
    b.box(u0, u1, v0, v1, 2, 30, plank, planks_tex(W, 200, (132, 92, 56), seed=camp + 82),
          eave=True)
    L, R = b.wall("L", v1), b.wall("R", u1)
    L.rect(u0 + 8, u1 - 8, 2, 24, (40, 30, 26))                  # grande baie ouverte
    for a in (u0 + 8, (u0 + u1) / 2, u1 - 8):
        L.beam(a, 2, a, 26, DARK_WOOD, 1.6)
    L.beam(u0 + 8, 24, u1 - 8, 24, DARK_WOOD, 1.8)
    R.window((v0 + v1) / 2, 12, 5, 6, shutters=c["roof"])
    L.banner(u0 + 4, 28, 5, 9, c["flag"], c["trim"])
    b.roof_u(u0, u1, v0, v1, 30, 22, tiles_tex(W, 200, darken(c["roof"], 0.9), seed=camp + 83),
             planks_tex(W, 120, (120, 84, 50), seed=camp + 84), overhang=3)
    log_pile(b, u0 + 6, v1 + 10, 3, axis="u")
    for u in (u1 - 14, u1 - 6):                                  # roues posées
        x, y = b.p(u, v1 + 12, 4)
        b.sheet.ellipse(x, y, 3.4, 4.2, DARK_WOOD)
        b.sheet.ellipse(x, y, 2.2, 3.0, (132, 92, 56))
        b.sheet.ellipse(x, y, 0.9, 1.1, IRON)
    crate(b, u0 + 22, v1 + 14)
    return b.result(), b.foot


# ── Gisements et décor ───────────────────────────────────────────────────────

def pine(seed: int) -> tuple[Image.Image, float]:
    """Pin (bois) : ``(image, pieds)``."""
    rng = random.Random(seed)
    w, h = 56, 92
    s = Sheet(w, h)
    cx, base = w / 2 + rng.uniform(-2, 2), h - 6
    s.ellipse(cx + 6, base, 16, 5, (10, 20, 16, 80))
    s.poly([(cx - 2.5, base), (cx + 2.5, base), (cx + 1.8, base - 22), (cx - 1.8, base - 22)], (92, 62, 40))
    green = rng.choice([(46, 96, 52), (40, 88, 58), (56, 102, 48)])
    layers = 5
    top = 8 + rng.uniform(0, 6)
    for k in range(layers):
        t = k / (layers - 1)
        y0 = top + t * (base - 20 - top)
        half = 6 + t * 18 + rng.uniform(-1.5, 1.5)
        yb = y0 + 16 + t * 4
        s.poly([(cx, y0), (cx + half, yb), (cx - half, yb)], shade_rgb(green, 0.72))
        s.poly([(cx, y0), (cx - half * 0.15, yb - 1), (cx - half, yb)], shade_rgb(green, 1.15))
        for _ in range(6):
            x = cx + rng.uniform(-half * 0.8, half * 0.5)
            s.line([(x, yb - rng.uniform(2, 8)), (x + rng.uniform(-2, 2), yb + 0.5)],
                   shade_rgb(green, rng.choice([0.6, 1.25])), 0.9)
    return s.result(), 6.0


def oak(seed: int) -> tuple[Image.Image, float]:
    """Chêne (bois) : ``(image, pieds)``."""
    rng = random.Random(seed)
    w, h = 64, 80
    s = Sheet(w, h)
    cx, base = w / 2, h - 6
    s.ellipse(cx + 7, base, 18, 6, (10, 20, 16, 80))
    s.poly([(cx - 3.5, base), (cx + 3.5, base), (cx + 2.5, base - 30), (cx - 2.5, base - 30)], (96, 66, 42))
    green = rng.choice([(70, 120, 50), (62, 112, 56), (84, 128, 52)])
    blobs = [(cx + rng.uniform(-14, 14), base - 36 + rng.uniform(-14, 8), rng.uniform(9, 14))
             for _ in range(7)]
    for x, y, r in sorted(blobs, key=lambda b: b[1]):
        s.ellipse(x + 1.5, y + 1.5, r, r * 0.9, shade_rgb(green, 0.6))
    for x, y, r in sorted(blobs, key=lambda b: b[1]):
        s.ellipse(x, y, r * 0.92, r * 0.84, green)
        s.ellipse(x - r * 0.3, y - r * 0.3, r * 0.5, r * 0.45, shade_rgb(green, 1.2))
    return s.result(), 6.0


def mine(gold: bool, seed: int = 0) -> tuple[Image.Image, float]:
    """Mine d'or (``gold``) ou de pierre : ``(image, pieds)``."""
    rng = random.Random(seed + (100 if gold else 0))
    w, h = 76, 52
    s = Sheet(w, h)
    cx, base = w / 2, h - 10
    s.ellipse(cx + 3, base + 2, 30, 9, (10, 16, 20, 90))
    rock = (122, 116, 108) if gold else (150, 146, 140)
    rocks = [(cx + rng.uniform(-20, 20), base - rng.uniform(0, 12), rng.uniform(8, 13)) for _ in range(7)]
    for x, y, r in sorted(rocks, key=lambda b: b[1]):
        s.poly([(x - r, y + r * 0.4), (x - r * 0.6, y - r * 0.6), (x + r * 0.2, y - r * 0.85),
                (x + r, y - r * 0.1), (x + r * 0.8, y + r * 0.45)], shade_rgb(rock, 0.65))
        s.poly([(x - r, y + r * 0.4), (x - r * 0.6, y - r * 0.6), (x + r * 0.2, y - r * 0.85),
                (x + r * 0.1, y + r * 0.1)], rock)
        s.poly([(x - r * 0.6, y - r * 0.6), (x + r * 0.2, y - r * 0.85), (x, y - r * 0.3)],
               shade_rgb(rock, 1.2))
        if gold:
            for _ in range(3):
                gx, gy = x + rng.uniform(-r * 0.6, r * 0.5), y + rng.uniform(-r * 0.5, r * 0.2)
                s.ellipse(gx, gy, 1.8, 1.3, (255, 206, 60))
                s.ellipse(gx - 0.5, gy - 0.4, 0.8, 0.6, (255, 246, 180))
    return s.result(), 10.0


def berry_bush(seed: int = 0) -> tuple[Image.Image, float]:
    """Buisson de baies (nourriture) : ``(image, pieds)``."""
    rng = random.Random(seed + 7)
    w, h = 46, 38
    s = Sheet(w, h)
    cx, base = w / 2, h - 6
    s.ellipse(cx + 3, base + 1, 16, 5, (10, 16, 20, 90))
    green = (58, 110, 52)
    for x, y, r in [(cx - 8, base - 8, 9), (cx + 8, base - 8, 9), (cx, base - 14, 11)]:
        s.ellipse(x, y, r, r * 0.85, shade_rgb(green, 0.7))
        s.ellipse(x - 1, y - 1, r * 0.85, r * 0.72, green)
        s.ellipse(x - 3, y - 3, r * 0.4, r * 0.35, shade_rgb(green, 1.2))
    for _ in range(16):
        x, y = cx + rng.uniform(-14, 14), base - rng.uniform(4, 22)
        s.ellipse(x, y, 1.8, 1.8, (200, 30, 60))
        s.ellipse(x - 0.5, y - 0.5, 0.6, 0.6, (255, 160, 170))
    return s.result(), 6.0


def arrow() -> Image.Image:
    """Flèche tirée par les archers et les tours (vers la droite)."""
    s = Sheet(12, 4)
    s.line([(1, 2), (10, 2)], (120, 86, 50), 1)
    s.poly([(9, 0.5), (12, 2), (9, 3.5)], (200, 204, 214))
    s.line([(0, 0.8), (2, 2)], (240, 240, 230), 0.8)
    s.line([(0, 3.2), (2, 2)], (240, 240, 230), 0.8)
    return s.result(outline=False)
