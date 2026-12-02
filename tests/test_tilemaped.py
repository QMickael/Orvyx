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
    assert dlg.values()["tilemap.grid_color"] == "#ff8800"
    assert dlg.grid_auto_btn.isEnabled()
    dlg._reset_grid_color()
    assert dlg.values()["tilemap.grid_color"] == ""
    assert dlg.grid_color_btn.text() == "Auto" and not dlg.grid_auto_btn.isEnabled()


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
