"""Sprint 19 : pixel art dessiné par le code (palettes, bruit, formes, police, personnages)."""

import colorsys

import pytest

from orvyx.core import iso_template as iso
from orvyx.core import pixel_people as people
from orvyx.core import pixelart as px


def _luma(c):
    return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]


def test_un_degrade_va_du_sombre_au_clair_en_changeant_de_teinte():
    r = px.ramp("#5fa83a", 6)
    assert len(r) == 6
    assert all(_luma(a) < _luma(b) for a, b in zip(r, r[1:]))
    hues = [colorsys.rgb_to_hsv(*(v / 255 for v in c))[0] for c in (r[0], r[-1])]
    assert hues[0] != hues[-1]                         # l'ombre ne fait pas que s'assombrir


def test_le_tramage_reste_en_aplats_loin_des_limites():
    assert {px.dither(0.0, x, y, 5) for x in range(4) for y in range(4)} == {0}
    assert {px.dither(0.5, x, y, 5) for x in range(4) for y in range(4)} == {2}
    melange = {px.dither(0.625, x, y, 5) for x in range(4) for y in range(4)}
    assert melange == {2, 3}                           # à mi-chemin : tramé


def test_le_bruit_est_deterministe_et_periodique():
    assert px.noise(1.3, 2.7, seed=4) == px.noise(1.3, 2.7, seed=4)
    assert px.noise(0.4, 0.6, period=4) == pytest.approx(px.noise(4.4, 8.6, period=4))
    assert 0.0 <= px.fbm(3.2, 1.1, 3) <= 1.0


def test_formes_et_contour():
    c = px.Canvas(10, 10)
    c.rect(3, 3, 7, 7, (200, 100, 50))
    c.outline()
    assert c.get(5, 5) == (200, 100, 50, 255)
    bord = c.get(2, 5)
    assert bord[3] == 255 and _luma(bord) < _luma((200, 100, 50))
    assert c.get(0, 0)[3] == 0                         # loin : rien


def test_police():
    assert px.text_width("AB", scale=2) == (6 + 5) * 2
    c = px.Canvas(80, 20)
    px.draw_text(c, "Été !", 2, 4, px.ramp("#e8b04a", 5))
    assert any(c.opaque(x, y) for x in range(80) for y in range(20))


def test_les_tuiles_du_sol_se_raccordent():
    """Deux tuiles d'herbe voisines : les pixels de part et d'autre du bord
    commun se ressemblent (pas de couture visible)."""
    sol = iso.ground_canvas()
    tw, th = iso.TILE_W, iso.TILE_H
    ecarts = []
    for k in range(4, tw // 2 - 4):
        # bord bas-droit d'une tuile d'herbe (0) et bord haut-gauche de la même
        a = sol.get(tw // 2 + k, th // 2 + k // 2 - 1)
        b = sol.get(k, th // 2 - k // 2 - 1)
        if a[3] and b[3]:
            ecarts.append(abs(_luma(a) - _luma(b)))
    assert ecarts and sum(ecarts) / len(ecarts) < 40


def test_planches_des_personnages():
    planche = people.person_sheet(people.HERO)
    assert (planche.w, planche.h) == (people.CELL_W * 4, people.CELL_H * 4)
    # chaque image a du monde, les pieds en bas
    for ligne in range(4):
        for col in range(4):
            x0, y0 = col * people.CELL_W, ligne * people.CELL_H
            assert any(planche.opaque(x0 + x, y0 + people.CELL_H - 1) for x in range(people.CELL_W))
    loup = people.wolf_sheet()
    assert (loup.w, loup.h) == (people.WOLF_W * 2, people.WOLF_H)
