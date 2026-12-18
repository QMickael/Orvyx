"""Bords des images en filtrage linéaire : pas de liseré noir."""

from PIL import Image
from pyglet.image import ImageData

from orvyx.runtime.managers.resources import bleed_edges


def _data(img: Image.Image) -> ImageData:
    return ImageData(img.width, img.height, "RGBA", img.tobytes(), pitch=-img.width * 4)


def _pil(data: ImageData) -> Image.Image:
    w, h = data.width, data.height
    return Image.frombytes("RGBA", (w, h), bytes(data.get_bytes("RGBA", -w * 4)))


def test_les_pixels_transparents_prennent_la_couleur_du_bord():
    img = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    img.paste((40, 160, 60, 255), (2, 2, 6, 6))
    out = _pil(bleed_edges(_data(img)))
    # Voisin direct du carré vert : vert, mais toujours transparent.
    assert out.getpixel((1, 3)) == (40, 160, 60, 0)
    assert out.getpixel((3, 6)) == (40, 160, 60, 0)
    # À deux pixels aussi (zoom arrière, voisins en diagonale).
    assert out.getpixel((0, 3))[:3] == (40, 160, 60)
    assert out.getpixel((1, 1))[:3] == (40, 160, 60)
    # Le visible ne bouge pas.
    assert out.getpixel((3, 3)) == (40, 160, 60, 255)


def test_le_semi_transparent_garde_sa_couleur():
    img = Image.new("RGBA", (4, 1), (0, 0, 0, 0))
    img.putpixel((1, 0), (200, 10, 10, 255))
    img.putpixel((2, 0), (10, 10, 200, 128))
    out = _pil(bleed_edges(_data(img)))
    assert out.getpixel((2, 0)) == (10, 10, 200, 128)
    assert out.getpixel((0, 0)) == (200, 10, 10, 0)


def test_image_opaque_ou_vide_rendue_telle_quelle():
    opaque = _data(Image.new("RGBA", (3, 3), (9, 9, 9, 255)))
    assert bleed_edges(opaque) is opaque
    empty = _data(Image.new("RGBA", (3, 3), (0, 0, 0, 0)))
    assert bleed_edges(empty) is empty


def test_largeur_visible_d_une_case_de_planche():
    from orvyx.runtime.managers.resources import _opaque_width

    sheet = Image.new("RGBA", (80, 20), (0, 0, 0, 0))
    sheet.paste((200, 30, 30, 255), (15, 5, 25, 20))     # case 1 : 10 px de 40
    sheet.paste((30, 30, 200, 255), (40, 0, 80, 20))     # case 2 : pleine
    data = _data(sheet)
    assert _opaque_width(data, (0, 0, 40, 20)) == 0.25
    assert _opaque_width(data, (40, 0, 40, 20)) == 1.0
    assert _opaque_width(data, None) == 65 / 80
    assert _opaque_width(_data(Image.new("RGBA", (4, 4))), None) == 0.0
    assert _opaque_width(None, None) is None
