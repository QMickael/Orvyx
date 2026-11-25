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
