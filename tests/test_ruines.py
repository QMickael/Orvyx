"""Ruines faites de l'image d'un bâtiment (orvyx.core.ruins, SpritEd)."""

from PIL import Image, ImageDraw

from orvyx.core import ruins


def _maison():
    img = Image.new("RGBA", (80, 90), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.polygon([(0, 70), (40, 50), (80, 70), (40, 90)], fill=(150, 120, 80, 255))   # emprise
    d.rectangle((15, 20, 65, 75), fill=(220, 200, 170, 255))                        # murs
    d.polygon([(10, 25), (40, 0), (70, 25)], fill=(60, 90, 160, 255))               # toit
    return img


def test_emprise_devinee():
    foot, size = ruins.guess_footprint(_maison())
    assert size == 40 * 0.9 and foot == size / 2


def test_la_ruine_garde_la_taille_et_perd_le_haut():
    img = _maison()
    ruine = ruins.ruin(img, 20, 40)
    assert ruine.size == img.size
    haut = ruine.getchannel("A").crop((0, 0, 80, 20)).getbbox()
    bas = ruine.getchannel("A").crop((0, 60, 80, 90)).getbbox()
    assert bas is not None and (haut is None or haut[3] < 20)      # toit tombé, base debout
    assert ruins.ruin(img, 20, 40, seed=1).tobytes() != ruine.tobytes()
