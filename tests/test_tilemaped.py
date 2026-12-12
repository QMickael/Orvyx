"""Ticket 3.1 : TileMapEd migré vers le Design System."""
import json
import re
from pathlib import Path

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from orvyx.core.tilemap import TilemapDocument, TilesetRef  # noqa: E402

DOSSIER = Path(__file__).resolve().parent.parent / "orvyx" / "editor" / "ui" / "tabs" / "tilemap_editor"


# ══════════════════════════════════════════════════════════════════════════════
#  Règles du Design System (analyse du code source)
# ══════════════════════════════════════════════════════════════════════════════

def _sources():
    return {p.name: p.read_text(encoding="utf-8") for p in DOSSIER.glob("*.py")}


def test_aucune_couleur_en_dur():
    motif = re.compile(r"""["']#[0-9a-fA-F]{3,8}\b|QColor\(\s*\d|rgba?\(\s*\d""")
    trouvees = {nom: motif.findall(src) for nom, src in _sources().items()}
    assert {nom: c for nom, c in trouvees.items() if c} == {}


def test_ni_ancienne_api_de_theme_ni_qtawesome_direct():
    interdit = re.compile(r"orvyx\.editor\.ui\.theme\b|get_editor_theme|get_chrome_colors|"
                          r"icon_color|is_dark_theme|import qtawesome|qta\.")
    assert {nom: interdit.findall(src) for nom, src in _sources().items()
            if interdit.search(src)} == {}


# ══════════════════════════════════════════════════════════════════════════════
#  Onglet
# ══════════════════════════════════════════════════════════════════════════════

@pytest.fixture
def app(tmp_path, monkeypatch):
    QApplication.instance() or QApplication([])
    from orvyx.editor.app import OrvyxApp
    from orvyx.editor.backend import paths
    monkeypatch.setattr(paths, "SETTINGS_FILE", tmp_path / "config" / "settings.json")
    a = OrvyxApp([])
    yield a
    a.set_language("en")
    a.set_theme("dracula")


@pytest.fixture
def tab(app):
    from orvyx.editor.ui.tabs.tilemap_editor.tilemap_editor_tab import TilemapEditorTab
    t = TilemapEditorTab(app)
    t.resize(1000, 700)
    yield t
    t.shutdown()
    t.deleteLater()


def _tileset(tmp_path) -> Path:
    img = QImage(32, 16, QImage.Format.Format_ARGB32)
    p = QPainter(img)
    p.fillRect(0, 0, 16, 16, QColor(200, 30, 30))
    p.fillRect(16, 0, 16, 16, QColor(30, 30, 200))
    p.end()
    path = tmp_path / "tiles.png"
    img.save(str(path))
    return path


def _carte(tmp_path) -> TilemapDocument:
    doc = TilemapDocument(4, 3, 16, 16)
    doc.add_tileset(TilesetRef(first_gid=1, name="tiles", image=str(_tileset(tmp_path)),
                               tile_width=16, tile_height=16, image_width=32, image_height=16))
    return doc


def test_composants_communs(tab):
    from orvyx.editor.ui.common import OrvyxDockWidget, OrvyxStatusBar, OrvyxToolBar
    assert isinstance(tab._toolbar, OrvyxToolBar)
    assert isinstance(tab._status, OrvyxStatusBar)
    assert isinstance(tab._layers_panel, OrvyxDockWidget)
    assert isinstance(tab._tileset_panel, OrvyxDockWidget)
    assert tab._layers_panel.objectName() == "tilemap.layers"


def test_outils_par_la_barre(tab):
    tab._toolbar.action("tool.eraser").trigger()
    assert tab._canvas._tool == "eraser"
    assert tab._status.field("tool").text() == "Eraser"
    assert tab._toolbar.action("tool.eraser").toolTip() == "Eraser (E)"
    tab._select_tool("fill")
    assert tab._toolbar.action("tool.fill").isChecked()
    assert not tab._toolbar.action("tool.eraser").isChecked()


def test_menus_et_barre_partagent_les_actions(tab):
    entrees = tab.menu_bar.actions()          # garder la liste en vie (wrappers PySide)
    menus = {a.text(): a.menu() for a in entrees}
    vue = menus["View"].actions()
    assert tab._toolbar.action("zoom.fit") in vue
    assert tab._toolbar.action("zoom.actual") in vue
    assert {"Zoom in", "Zoom out"} <= {a.text() for a in vue}
    assert tab._toolbar.action("file.save") in menus["File"].actions()
    assert tab._toolbar.action("view.grid") in vue
    assert tab._layers_panel.toggleViewAction() in vue
    assert tab._toolbar.action("edit.undo") in menus["Edit"].actions()


def test_annuler_retablir(tab, tmp_path):
    undo, redo = tab._toolbar.action("edit.undo"), tab._toolbar.action("edit.redo")
    assert not undo.isEnabled() and not redo.isEnabled()
    tab._load_doc(_carte(tmp_path))
    tab._doc.paint_tile(0, 1, 1, 2)
    tab._refresh_undo_redo()
    assert undo.isEnabled() and not redo.isEnabled()
    undo.trigger()
    assert tab._doc.layers[0].get(1, 1) == 0
    assert redo.isEnabled()


def test_zoom_dans_la_barre_d_etat(tab, tmp_path):
    tab._load_doc(_carte(tmp_path))
    tab._toolbar.action("zoom.fit").trigger()
    assert tab._status.field("zoom").text() == f"{round(tab._canvas.zoom * 100)} %"
    tab._toolbar.action("zoom.actual").trigger()
    assert tab._status.field("zoom").text() == "100 %"
    entrees = tab.menu_bar.actions()
    vue = {a.text(): a.menu() for a in entrees}["View"].actions()
    next(a for a in vue if a.text() == "Zoom in").trigger()
    assert tab._status.field("zoom").text() == f"{round(tab._canvas.zoom * 100)} %"
    assert tab._status.field("zoom").text() != "100 %"


# ── Grille et réglages ────────────────────────────────────────────────────────

def test_grille_suit_le_reglage(app, tab):
    grille = tab._toolbar.action("view.grid")
    assert grille.isChecked() and tab._canvas.show_grid
    grille.trigger()                                   # bouton / touche G
    assert app.settings.get("tilemap.show_grid") is False
    assert not tab._canvas.show_grid
    app.settings.set("tilemap.show_grid", True)       # dialogue des réglages
    assert grille.isChecked() and tab._canvas.show_grid


def test_couleur_de_grille(app, tab):
    app.settings.set("tilemap.grid_color", "#ff8800")
    assert tab._canvas.grid_pen_color().name() == "#ff8800"
    app.settings.set("tilemap.grid_color", "")
    auto = tab._canvas.grid_pen_color()
    assert (auto.red(), auto.green(), auto.blue()) == (255, 255, 255)     # Dracula : sombre
    app.set_theme("github_light")
    tab.apply_theme()
    auto = tab._canvas.grid_pen_color()
    assert (auto.red(), auto.green(), auto.blue()) == (0, 0, 0)           # visible sur clair


def test_reglage_couleur_valide(app):
    with pytest.raises(ValueError):
        app.settings.set("tilemap.grid_color", "orange")
    with pytest.raises(ValueError):
        app.settings.set("tilemap.grid_color", "#12")


@pytest.mark.parametrize("version", [1, 2])
def test_ancienne_couleur_par_defaut_devient_automatique(tmp_path, version):
    from orvyx.editor.backend.settings import SettingsManager
    f = tmp_path / "settings.json"
    cle = "grid_color" if version == 1 else "tilemap.grid_color"
    f.write_text(json.dumps({"version": version, cle: "#444444"}))
    assert SettingsManager(f).get("tilemap.grid_color") == ""
    f.write_text(json.dumps({"version": version, cle: "#123456"}))
    assert SettingsManager(f).get("tilemap.grid_color") == "#123456"     # vrai choix : gardé


def test_dialogue_couleur_automatique(app):
    from orvyx.editor.ui.dialogs.settings_dialog import OrvyxSettingsDialog
    app.settings.set("tilemap.grid_color", "#ff8800")
    dlg = OrvyxSettingsDialog(app)
    couleur = dlg.fields["tilemap.grid_color"].widget
    assert dlg.values()["tilemap.grid_color"] == "#ff8800"
    assert couleur.auto_btn.isEnabled()
    couleur.auto_btn.click()
    assert dlg.values()["tilemap.grid_color"] == ""
    assert couleur.swatch.text() == "Auto" and not couleur.auto_btn.isEnabled()


# ── Thème et langue ───────────────────────────────────────────────────────────

def test_suit_le_theme(app, tab):
    app.set_theme("github_light")
    tab.apply_theme()
    assert tab._canvas._bg_color == app.theme.get_color("canvas.bg")
    assert app.theme.get_css("window.bg") in tab._layers_panel._content.styleSheet()
    app.set_theme("nord")
    tab.apply_theme()
    assert tab._canvas._bg_color == app.theme.get_color("canvas.bg")


def test_suit_la_langue(app, tab, tmp_path):
    tab._load_doc(_carte(tmp_path))
    app.set_language("fr")
    QApplication.processEvents()
    assert tab._toolbar.action("tool.pencil").text() == "Crayon"
    assert tab._status.field("tool").text() == "Crayon"
    assert "tuiles" in tab._status.field("size").text()
    assert tab._layers_panel.windowTitle() == "Calques"
    assert [a.text() for a in tab.menu_bar.actions()] == ["Fichier", "Édition", "Carte", "Vue"]


# ── Panneaux ──────────────────────────────────────────────────────────────────

def test_actions_des_couches(tab, tmp_path):
    panel = tab._layers_panel
    assert not panel.title_action("layer.add").isEnabled()          # pas de carte
    tab._load_doc(_carte(tmp_path))
    assert panel.title_action("layer.add").isEnabled()
    assert not panel.title_action("layer.delete").isEnabled()        # une seule couche
    tab._doc.add_tile_layer("Décor")
    panel.set_document(tab._doc)
    assert panel.title_action("layer.delete").isEnabled()
    assert not panel.title_action("layer.up").isEnabled()             # tout en haut
    panel.title_action("layer.down").trigger()
    assert panel.active_index == 1
    assert [layer.name for layer in tab._doc.layers][1] == "Layer 1"


def test_disposition_des_panneaux_restauree(app, tab):
    from orvyx.editor.ui.tabs.tilemap_editor.tilemap_editor_tab import TilemapEditorTab
    tab._window.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, tab._layers_panel)
    etat = tab.session_state()
    assert etat["docks"]
    autre = TilemapEditorTab(app)
    try:
        assert autre._window.dockWidgetArea(autre._layers_panel) == Qt.DockWidgetArea.LeftDockWidgetArea
        autre.restore_session_state(etat)
        assert autre._window.dockWidgetArea(autre._layers_panel) == Qt.DockWidgetArea.RightDockWidgetArea
    finally:
        autre.shutdown()
        autre.deleteLater()


# ── Rendu ─────────────────────────────────────────────────────────────────────

def _canevas(doc, zoom, ox, oy):
    """Canevas isolé (hors onglet, dont le layout impose la taille), vue fixée."""
    from orvyx.editor.ui.tabs.tilemap_editor.tilemap_canvas import TilemapCanvas
    c = TilemapCanvas()
    c.resize(400, 300)
    c.set_document(doc)
    c.grab()                                   # applique le redimensionnement (recentre)
    c._zoom, c._ox, c._oy = zoom, ox, oy
    return c


def test_damier_limite_a_la_carte(app, tmp_path):
    c = _canevas(_carte(tmp_path), 2.0, 10.0, 10.0)
    img = c.grab().toImage()
    fond = c._bg_color.rgb()
    largeur, hauteur = 4 * 16 * 2, 3 * 16 * 2
    assert img.pixel(10 + largeur + 3, 10 + 5) == fond          # à droite de la carte
    assert img.pixel(10 + 5, 10 + hauteur + 3) == fond          # sous la carte
    assert img.pixel(10 + 5, 10 + 5) != fond                    # dans la carte : damier


def test_export_png_seulement_la_carte(app, tab, tmp_path, monkeypatch):
    tab._load_doc(_carte(tmp_path))
    tab._doc.paint_tile(0, 0, 0, 1)
    tab._doc.paint_tile(0, 3, 2, 2)
    cible = tmp_path / "carte.png"
    monkeypatch.setattr(app.file_manager, "save_file", lambda *a, **k: str(cible))
    from PySide6.QtWidgets import QMessageBox
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    tab._on_export_png()
    img = QImage(str(cible))
    assert (img.width(), img.height()) == (64, 48)
    assert QColor(img.pixel(5, 5)).getRgb()[:3] == (200, 30, 30)
    assert QColor(img.pixel(3 * 16 + 5, 2 * 16 + 5)).getRgb()[:3] == (30, 30, 200)
    assert img.pixelColor(20, 5).alpha() == 0                   # case vide : transparente


def test_objets_translucides(app, tmp_path):
    """« #rrggbb44 » était lu par Qt comme #AARRGGBB : couleur fausse."""
    doc = _carte(tmp_path)
    layer = doc.add_object_layer("Objets")
    layer.color = "#00ff00"
    from orvyx.core.tilemap import TilemapObject
    layer.objects.append(TilemapObject(id=1, type="rect", x=0, y=0, width=32, height=32))
    c = _canevas(doc, 1.0, 0.0, 0.0)
    c.set_show_grid(False)
    img = c.grab().toImage()
    r, g, b, _ = QColor(img.pixel(10, 10)).getRgb()
    assert g > r and g > b                                     # teinte verte


def test_action_desactivee_estompee(app):
    """Une icône d'action désactivée diffère de l'icône active (couleur text.dim)."""
    from PySide6.QtGui import QIcon
    icone = app.theme.get_icon("item.up")
    actif = icone.pixmap(16, 16, QIcon.Mode.Normal).toImage()
    inactif = icone.pixmap(16, 16, QIcon.Mode.Disabled).toImage()
    assert actif != inactif
    opaques = [inactif.pixelColor(x, y) for x in range(inactif.width())
               for y in range(inactif.height()) if inactif.pixelColor(x, y).alpha() == 255]
    attendu = app.theme.get_color("text.dim")
    assert opaques and all(c.rgb() == attendu.rgb() for c in opaques)


def test_raccourcis_clavier(app, tab, tmp_path):
    """Les raccourcis des actions (outils, grille) marchent depuis le canevas."""
    from PySide6.QtTest import QTest
    tab._load_doc(_carte(tmp_path))
    tab.show()
    tab._canvas.setFocus()
    QApplication.processEvents()
    QTest.keyClick(tab._canvas, Qt.Key.Key_E)
    assert tab._canvas._tool == "eraser"
    QTest.keyClick(tab._canvas, Qt.Key.Key_G)
    assert app.settings.get("tilemap.show_grid") is False
    QTest.keyClick(tab._canvas, Qt.Key.Key_B)
    assert tab._canvas._tool == "pencil"


# ── Tuiles retournées et objets tournés (ticket 8.1) ─────────────────────────

def _carte_bicolore(tmp_path) -> TilemapDocument:
    """Carte 4 × 3 ; tuile 1 : moitié gauche rouge, moitié droite bleue."""
    image = QImage(16, 16, QImage.Format.Format_ARGB32)
    image.fill(QColor(30, 60, 220))
    QPainter(image).fillRect(0, 0, 8, 16, QColor(220, 30, 30))
    path = tmp_path / "bicolore.png"
    image.save(str(path))
    doc = TilemapDocument(4, 3, 16, 16)
    doc.add_tileset(TilesetRef(first_gid=1, name="b", image=str(path), tile_width=16,
                               tile_height=16, image_width=16, image_height=16))
    return doc


def _rendu(canevas, doc):
    img = QImage(doc.pixel_width, doc.pixel_height, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    painter = QPainter(img)
    canevas.render_map(painter)
    painter.end()
    return img


def _rouge(img, x, y):
    return img.pixelColor(x, y).red() > 150


def test_tuile_retournee_dessinee_comme_dans_tiled(app, tmp_path):
    from orvyx.core.tilemap import FLIP_DIAGONAL, FLIP_HORIZONTAL
    from orvyx.editor.ui.tabs.scene_editor.tilemap_images import render_tilemap
    doc = _carte_bicolore(tmp_path)
    doc.layers[0].set(0, 0, 1)
    doc.layers[0].set(1, 0, 1 | FLIP_HORIZONTAL)                    # rouge à droite
    doc.layers[0].set(2, 0, 1 | FLIP_HORIZONTAL | FLIP_DIAGONAL)    # quart de tour : rouge en haut
    images = {"TileMapEd": _rendu(_canevas(doc, 1.0, 0, 0), doc),
              "ScenEd": render_tilemap(doc, tmp_path / "carte.tmj")[0]}
    for nom, img in images.items():
        assert _rouge(img, 2, 8) and not _rouge(img, 13, 8), nom
        assert not _rouge(img, 16 + 2, 8) and _rouge(img, 16 + 13, 8), nom
        assert _rouge(img, 32 + 8, 2) and not _rouge(img, 32 + 8, 13), nom


def test_objet_tourne_dessine_autour_de_son_coin(app, tmp_path):
    from orvyx.core.tilemap import TilemapObject
    doc = _carte_bicolore(tmp_path)
    calque = doc.add_object_layer("Collisions")
    calque.add_object(TilemapObject(0, "", "rect", 20, 0, 40, 10, rotation=90))
    img = _rendu(_canevas(doc, 1.0, 0, 0), doc)
    assert img.pixelColor(15, 30).alpha() > 0                    # x 10..20, y 0..40
    assert img.pixelColor(40, 5).alpha() == 0                    # sa place sans rotation


# ══════════════════════════════════════════════════════════════════════════════
#  Objets (ticket 8.2)
# ══════════════════════════════════════════════════════════════════════════════

from PySide6.QtCore import QEvent, QPointF  # noqa: E402
from PySide6.QtGui import QMouseEvent  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

GAUCHE = Qt.MouseButton.LeftButton
AUCUNE = Qt.KeyboardModifier.NoModifier


def _objets(tab, tmp_path, outil):
    """Carte 4 × 3 (tuiles de 16 px) avec un calque d'objets actif, vue au zoom 2."""
    doc = _carte(tmp_path)
    doc.add_object_layer("Collisions")
    tab._load_doc(doc)
    tab._layers_panel.set_document(doc)
    c = tab._canvas
    c._zoom, c._ox, c._oy = 2.0, 10.0, 10.0
    tab._select_tool(outil)
    assert c.active_layer == 1                     # passé de lui-même au calque d'objets
    return doc, c


def _ecran(c, mx, my):
    return c.map_to_widget(mx, my).toPoint()


def _souris(c, kind, mx, my, mods=AUCUNE):
    pos = QPointF(c.map_to_widget(mx, my))
    buttons = Qt.MouseButton.NoButton if kind == QEvent.Type.MouseMove else GAUCHE
    held = GAUCHE if kind != QEvent.Type.MouseButtonRelease else Qt.MouseButton.NoButton
    QApplication.sendEvent(c, QMouseEvent(kind, pos, c.mapToGlobal(pos), buttons, held, mods))


def _glisser(c, a, b, mods=AUCUNE):
    _souris(c, QEvent.Type.MouseButtonPress, *a, mods)
    _souris(c, QEvent.Type.MouseMove, *b, mods)
    _souris(c, QEvent.Type.MouseButtonRelease, *b, mods)


def _clic(c, mx, my, mods=AUCUNE):
    _glisser(c, (mx, my), (mx, my), mods)


def test_creer_un_rectangle_cale_sur_la_grille(tab, tmp_path):
    from orvyx.editor.ui.tabs.tilemap_editor.object_tools import TOOL_OBJECT_RECT
    doc, c = _objets(tab, tmp_path, TOOL_OBJECT_RECT)
    _glisser(c, (17, 14), (46, 35))
    (obj,) = doc.layers[1].objects
    assert (obj.type, obj.x, obj.y, obj.width, obj.height) == ("rect", 16, 16, 32, 16)
    assert c.objects.selected == (1, obj.id)
    assert tab._object_panel.current_object() is obj              # le panneau le montre
    _clic(c, 40, 40)                                              # un clic : une tuile
    assert (doc.layers[1].objects[1].x, doc.layers[1].objects[1].width) == (32, 16)
    _glisser(c, (3, 3), (21, 9), Qt.KeyboardModifier.ControlModifier)   # Ctrl : sans grille
    sans = doc.layers[1].objects[2]
    assert (sans.x, sans.y, sans.width, sans.height) == (3, 3, 18, 6)
    tab._toolbar.action("edit.undo").trigger()
    assert len(doc.layers[1].objects) == 2


def test_ellipse_point_et_polygone(tab, tmp_path):
    from orvyx.editor.ui.tabs.tilemap_editor import object_tools as ot
    doc, c = _objets(tab, tmp_path, ot.TOOL_OBJECT_ELLIPSE)
    _glisser(c, (0, 0), (32, 16))
    tab._select_tool(ot.TOOL_OBJECT_POINT)
    _clic(c, 20, 20)
    tab._select_tool(ot.TOOL_OBJECT_POLYGON)
    for point in ((0, 32), (32, 32), (16, 48)):
        _clic(c, *point)
    QTest.keyClick(c, Qt.Key.Key_Return)
    ellipse, point, polygone = doc.layers[1].objects
    assert (ellipse.shape, ellipse.width, ellipse.height) == ("ellipse", 32, 16)
    assert (point.shape, point.x, point.y) == ("point", 24, 24)    # centre de la tuile
    assert polygone.shape == "polygon" and (polygone.x, polygone.y) == (0, 32)
    assert polygone.polygon == [{"x": 0, "y": 0}, {"x": 32, "y": 0}, {"x": 16, "y": 16}]
    # Échap abandonne un polygone commencé
    _clic(c, 0, 0)
    QTest.keyClick(c, Qt.Key.Key_Escape)
    QTest.keyClick(c, Qt.Key.Key_Return)
    assert len(doc.layers[1].objects) == 3


def test_selectionner_deplacer_et_annuler(tab, tmp_path):
    from orvyx.core.tilemap import TilemapObject
    from orvyx.editor.ui.tabs.tilemap_editor.object_tools import TOOL_OBJECT_SELECT
    doc, c = _objets(tab, tmp_path, TOOL_OBJECT_SELECT)
    mur = doc.layers[1].add_object(TilemapObject(0, "Mur", "rect", 16, 16, 16, 16))
    _clic(c, 5, 5)
    assert c.objects.selected is None
    _glisser(c, (20, 20), (37, 21))                               # +17 px → une tuile
    assert (mur.x, mur.y) == (32, 16)
    assert tab._object_panel._x.value() == 32
    tab._toolbar.action("edit.undo").trigger()
    assert (mur.x, mur.y) == (16, 16)
    tab._toolbar.action("edit.redo").trigger()
    assert mur.x == 32
    QTest.keyClick(c, Qt.Key.Key_Right)                           # 1 px
    QTest.keyClick(c, Qt.Key.Key_Down, Qt.KeyboardModifier.ShiftModifier)   # une tuile
    assert (mur.x, mur.y) == (33, 32)
    QTest.keyClick(c, Qt.Key.Key_Delete)
    assert doc.layers[1].objects == [] and c.objects.selected is None
    tab._toolbar.action("edit.undo").trigger()
    assert doc.layers[1].objects == [mur]


def test_poignees_redimensionner_et_tourner(tab, tmp_path):
    from orvyx.core.tilemap import TilemapObject
    from orvyx.editor.ui.tabs.tilemap_editor.object_tools import ROTATE_OFFSET, TOOL_OBJECT_SELECT
    doc, c = _objets(tab, tmp_path, TOOL_OBJECT_SELECT)
    zone = doc.layers[1].add_object(TilemapObject(0, "Zone", "rect", 16, 16, 16, 16))
    c.select_object(1, zone.id)
    _glisser(c, (32, 32), (47, 45))                               # coin bas-droit
    assert (zone.x, zone.y, zone.width, zone.height) == (16, 16, 32, 32)
    # Poignée de rotation au-dessus du milieu ; tirée vers la droite, Maj : pas de 15°
    poignee = (32, 16 - ROTATE_OFFSET / c.zoom)
    centre = (32, 32)
    _glisser(c, poignee, (centre[0] + 40, centre[1] + 1), Qt.KeyboardModifier.ShiftModifier)
    assert zone.rotation == 90
    assert c.objects._centre(zone) == pytest.approx(centre)       # tourne sur son centre
    tab._toolbar.action("edit.undo").trigger()
    assert (zone.rotation, zone.x, zone.y) == (0, 16, 16)


def test_outil_d_objets_sans_calque_d_objets(tab, tmp_path):
    from orvyx.editor.ui.tabs.tilemap_editor.object_tools import TOOL_OBJECT_RECT
    doc = _carte(tmp_path)
    tab._load_doc(doc)
    tab._select_tool(TOOL_OBJECT_RECT)
    _glisser(tab._canvas, (0, 0), (32, 32))
    assert "object layer" in tab._status.currentMessage()
    assert not any(hasattr(layer, "objects") for layer in doc.layers)


def test_panneau_nom_position_et_proprietes(tab, tmp_path):
    from orvyx.core.tilemap import TilemapObject
    doc, c = _objets(tab, tmp_path, "objselect")
    porte = doc.layers[1].add_object(TilemapObject(0, "", "rect", 0, 0, 16, 16))
    c.select_object(1, porte.id)
    panel = tab._object_panel
    panel._name.setText("Porte")
    panel._name.editingFinished.emit()
    panel._rotation.setValue(45)
    panel.add_property("cible")
    panel._table.item(0, 1).setText("scenes/maison.scene")
    panel.add_property("arrivee", "Entrée")
    assert porte.name == "Porte" and porte.rotation == 45
    assert porte.properties == {"cible": "scenes/maison.scene", "arrivee": "Entrée"}
    assert panel.title_action("object.delete").isEnabled()
    tab._toolbar.action("edit.undo").trigger()
    assert porte.properties == {"cible": "scenes/maison.scene"}
    assert panel._table.rowCount() == 1                          # le panneau suit l'annulation
    panel._table.setCurrentCell(0, 0)
    panel.title_action("property.remove").trigger()
    assert porte.properties == {}
    panel.title_action("object.delete").trigger()
    assert doc.layers[1].objects == [] and c.objects.selected is None
    assert panel.current_object() is None


def test_proprietes_au_format_de_tiled_gardees():
    from orvyx.core.tilemap import properties_like, property_items
    tiled = [{"name": "cible", "type": "file", "value": "a.scene"}]
    assert property_items(tiled) == [("cible", "a.scene")]
    nouveau = properties_like(tiled, [("cible", "b.scene"), ("debit", 4), ("", "x")])
    assert nouveau == [{"name": "cible", "type": "file", "value": "b.scene"},
                       {"name": "debit", "type": "int", "value": 4}]
    assert properties_like({}, [("a", 1)]) == {"a": 1}


def test_magnetisme_suit_le_reglage(app, tab):
    action = tab._toolbar.action("view.snap")
    assert action.isChecked() and tab._canvas.snap
    action.trigger()
    assert app.settings.get("tilemap.snap") is False and not tab._canvas.snap
    action.trigger()
    assert tab._canvas.snap


def test_carte_faite_aux_outils_lue_par_le_moteur(tab, tmp_path):
    """Critère du ticket 8.2 : murs, porte et cheminée faits dans TileMapEd,
    sans script ; un mur tourné l'est aussi dans le jeu."""
    from orvyx.core import project as core_project
    from orvyx.core.scene import EntityData, SceneDocument
    from orvyx.core.tilemap import TilemapDocument
    from orvyx.editor.ui.tabs.tilemap_editor import object_tools as ot
    from orvyx.runtime.engine import Engine
    from orvyx.runtime.project import Project

    root, _ = core_project.create_project("Jeu", tmp_path, template="Empty",
                                          width=320, height=240)
    doc = TilemapDocument(20, 15, 16, 16)
    doc.add_object_layer("Collisions")
    doc.add_object_layer("Événements")
    tab._load_doc(doc)
    c, panel = tab._canvas, tab._object_panel
    c._zoom, c._ox, c._oy = 1.0, 0.0, 0.0

    tab._layers_panel.set_active_layer(1)
    tab._select_tool(ot.TOOL_OBJECT_RECT)
    _glisser(c, (80, 0), (112, 240))                               # mur vertical
    panel._name.setText("Mur")
    panel._name.editingFinished.emit()
    _glisser(c, (160, 96), (224, 112))                             # mur tourné : 64 × 16
    panel._rotation.setValue(90)

    tab._layers_panel.set_active_layer(2)
    _glisser(c, (32, 64), (48, 80))                                # porte
    panel._name.setText("Porte")
    panel._name.editingFinished.emit()
    panel.add_property("cible", "scenes/maison.scene")
    panel.add_property("arrivee", "Entrée")
    tab._select_tool(ot.TOOL_OBJECT_POINT)
    _clic(c, 250, 20)                                              # cheminée
    panel.add_property("particules", "fumée")

    (root / "maps").mkdir()
    doc.save(root / "maps" / "village.tmj")
    scene = SceneDocument.blank("village", 320, 240)
    carte = EntityData.create("Carte")
    carte.add_component("TilemapRenderer").props["asset"] = "maps/village.tmj"
    scene.add_entity(carte)
    scene.save(root / core_project.MAIN_SCENE)

    engine = Engine(Project.load(str(root)))
    engine.start()
    physique = engine.physics
    assert [x.name for x in physique.collidables_at(96, 120)] == ["Mur"]
    # Mur tourné de 90° autour de (160, 96) : x 144..160, y 96..160
    assert physique.collidables_at(152, 150) and not physique.collidables_at(200, 104)
    porte = next(x for x in physique.map_collidables if x.name == "Porte")
    assert porte.sensor and porte.properties == {"cible": "scenes/maison.scene",
                                                 "arrivee": "Entrée"}
    fumees = [e for e in engine.particles.emitters if e.effect == "smoke"]
    assert [(e.x, e.y) for e in fumees] == [(248, 24)]
