from orvyx.core.tilemap import TilemapDocument, TileLayer


def _doc_peint():
    doc = TilemapDocument(width=5, height=4, tile_width=16, tile_height=16)
    doc.paint_tile(0, 1, 1, 7)
    doc.paint_tile(0, 4, 3, 2)
    return doc


def test_paint_undo_redo():
    doc = _doc_peint()
    couche = doc.layers[0]
    assert couche.get(1, 1) == 7

    doc.undo()
    doc.undo()
    assert couche.get(1, 1) == 0 and couche.get(4, 3) == 0
    assert not doc.can_undo

    doc.redo()
    assert couche.get(1, 1) == 7
    assert doc.can_redo


def test_flood_fill_remplit_la_zone():
    doc = TilemapDocument(width=3, height=3)
    doc.flood_fill(0, 0, 0, 5)
    couche = doc.layers[0]
    assert all(couche.get(x, y) == 5 for x in range(3) for y in range(3))


def _cellules(doc):
    couche = doc.layers[0]
    assert isinstance(couche, TileLayer)
    return [couche.get(x, y) for y in range(doc.height) for x in range(doc.width)]


def test_aller_retour_tiled(tmp_path):
    doc = _doc_peint()
    chemin = tmp_path / "carte.tmj"
    doc.save(chemin)

    relu = TilemapDocument.load(chemin)
    assert (relu.width, relu.height) == (5, 4)
    assert _cellules(relu) == _cellules(doc)


def test_aller_retour_orvyx(tmp_path):
    doc = _doc_peint()
    doc.add_object_layer("Objets")
    chemin = tmp_path / "carte.omap"
    doc.save_orvyx(chemin)

    relu = TilemapDocument.load_orvyx(chemin)
    assert [layer.name for layer in relu.layers] == [layer.name for layer in doc.layers]
    assert _cellules(relu) == _cellules(doc)


def test_charger_selon_l_extension(tmp_path):
    """Le composant TilemapRenderer lit les cartes de TileMapEd (.tmj) comme
    le format natif (.omap)."""
    from orvyx.core.scene import ComponentData
    doc = _doc_peint()
    doc.save(tmp_path / "carte.tmj")
    doc.save_orvyx(tmp_path / "carte.omap")
    for nom in ("carte.tmj", "carte.omap"):
        assert _cellules(TilemapDocument.load_file(tmp_path / nom)) == _cellules(doc)
    champ = next(f for f in ComponentData.REGISTRY["TilemapRenderer"] if f["key"] == "asset")
    assert {"*.tmj", "*.omap"} <= set(champ["accept"].split())
