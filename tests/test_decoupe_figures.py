"""Découpe automatique d'une planche irrégulière (orvyx.core.sheet_cut)."""

import random

from PIL import Image, ImageDraw

from orvyx.core import sheet_cut as sc


def _planche(fond):
    """Deux lignes de figures de tailles différentes, pas sur une grille."""
    img = Image.new("RGBA", (200, 120), fond)
    d = ImageDraw.Draw(img)
    for x, y, w, h in ((10, 10, 20, 40), (45, 22, 30, 28), (90, 5, 16, 45),
                       (20, 70, 24, 36), (80, 75, 40, 30)):
        d.rectangle((x, y, x + w - 1, y + h - 1), fill=(200, 40, 40, 255))
    d.rectangle((108, 25, 110, 30), fill=(200, 40, 40, 255))      # l'arc, à 2 px de la figure
    return img


def test_figures_sur_fond_transparent():
    rows = sc.figure_rows(sc.find_figures(_planche((0, 0, 0, 0))))
    assert [len(r) for r in rows] == [3, 2]
    assert rows[0][0] == sc.Box(10, 10, 30, 50)
    assert rows[0][2] == sc.Box(90, 5, 111, 50)                    # l'arc rejoint sa figure


def test_figures_sur_un_fond_texture():
    img = _planche((0, 0, 0, 0))
    herbe = Image.new("RGBA", img.size)
    rnd = random.Random(1)
    herbe.putdata([(60 + rnd.randint(0, 20), 140 + rnd.randint(0, 25), 50, 255)
                   for _ in range(img.width * img.height)])
    herbe.alpha_composite(img)
    assert sc.background(herbe)                                   # plusieurs verts
    rows = sc.figure_rows(sc.find_figures(herbe))
    assert [len(r) for r in rows] == [3, 2]


def test_planche_reguliere_pieds_alignes():
    img = _planche((0, 0, 0, 0))
    rows = sc.figure_rows(sc.find_figures(img))
    sheet, w, h = sc.regular_sheet(img, rows)
    assert (w, h) == (40 + 2, 45 + 2) and sheet.size == (3 * w, 2 * h)
    for c in range(2):                                            # bas de chaque case : rempli
        assert sheet.getpixel((c * w + w // 2, h - 2))[3] == 255
    assert sheet.getpixel((2 * w + 1, h // 2))[3] == 0            # ligne 1 : deux figures seulement


def test_une_zone_de_la_planche():
    img = _planche((0, 0, 0, 0))
    boxes = sc.find_figures(img, region=sc.Box(0, 60, 200, 120))
    assert sorted(b.x0 for b in boxes) == [20, 80]
