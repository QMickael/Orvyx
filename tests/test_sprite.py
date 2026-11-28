from orvyx.core.sprite import SpriteDocument

ROUGE = (255, 0, 0, 255)


def test_set_pixel_hors_limites_ignore():
    doc = SpriteDocument.blank(4, 4)
    doc.set_pixel(0, 0, 10, 10, ROUGE)   # ne doit pas lever d'exception
    assert doc.get_pixel(0, 0, 0, 0) == (0, 0, 0, 0)


def test_undo_redo():
    doc = SpriteDocument.blank(4, 4)
    doc.push_undo()
    doc.set_pixel(0, 0, 1, 2, ROUGE)

    assert doc.undo()
    assert doc.get_pixel(0, 0, 1, 2) == (0, 0, 0, 0)
    assert doc.redo()
    assert doc.get_pixel(0, 0, 1, 2) == ROUGE


def test_aller_retour_osprite(tmp_path):
    doc = SpriteDocument.blank(8, 6, frame_count=2)
    doc.add_layer("Dessus")
    doc.set_pixel(0, 1, 3, 4, ROUGE)
    chemin = tmp_path / "perso.osprite"
    doc.save_orvyx(chemin)

    relu = SpriteDocument.load_orvyx(chemin)
    assert (relu.width, relu.height, relu.frame_count) == (8, 6, 2)
    assert [layer.name for layer in relu.layers] == [layer.name for layer in doc.layers]
    assert relu.get_pixel(0, 1, 3, 4) == ROUGE


# ══════════════════════════════════════════════════════════════════════════════
#  Planches de sprites (découpage en images d'animation)
# ══════════════════════════════════════════════════════════════════════════════

def _planche(cols=3, rows=2, w=4, h=5, vides=0):
    """Planche dont chaque image est remplie d'une couleur propre (rouge = numéro) ;
    les ``vides`` dernières images sont transparentes."""
    from PIL import Image
    sheet = Image.new("RGBA", (cols * w, rows * h), (0, 0, 0, 0))
    for i in range(cols * rows - vides):
        sheet.paste((i * 10, 0, 0, 255), ((i % cols) * w, (i // cols) * h,
                                          (i % cols + 1) * w, (i // cols + 1) * h))
    return sheet


def test_decouper_une_planche():
    doc = SpriteDocument.from_spritesheet(_planche(), 4, 5)
    assert (doc.width, doc.height, doc.frame_count, doc.sheet_columns) == (4, 5, 6, 3)
    assert [doc.get_pixel(0, i, 3, 4)[0] for i in range(6)] == [0, 10, 20, 30, 40, 50]
    assert not doc.modified


def test_derniere_ligne_incomplete():
    doc = SpriteDocument.from_spritesheet(_planche(vides=2), 4, 5)
    assert doc.frame_count == 4


def test_planche_aller_retour_meme_disposition():
    sheet = _planche()
    doc = SpriteDocument.from_spritesheet(sheet, 4, 5)
    assert doc.to_spritesheet().tobytes() == sheet.tobytes()
    assert doc.to_spritesheet(columns=6).size == (24, 5)
    assert SpriteDocument.blank(4, 4, frame_count=3).to_spritesheet().size == (12, 4)


def test_pixels_en_trop_ignores_et_image_trop_petite():
    import pytest
    from PIL import Image
    doc = SpriteDocument.from_spritesheet(Image.new("RGBA", (10, 7), (1, 2, 3, 255)), 4, 5)
    assert (doc.frame_count, doc.sheet_columns) == (2, 2)
    with pytest.raises(ValueError):
        SpriteDocument.from_spritesheet(Image.new("RGBA", (3, 3)), 4, 5)
