"""Ticket 3.2 : SpritEd migré vers le Design System, et ses bugs connus."""
import re
from pathlib import Path

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QColor  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog  # noqa: E402

from orvyx.core.sprite import SpriteDocument  # noqa: E402

DOSSIER = Path(__file__).resolve().parent.parent / "orvyx" / "editor" / "ui" / "tabs" / "sprite_editor"


# ══════════════════════════════════════════════════════════════════════════════
#  Règles du Design System (analyse du code source)
# ══════════════════════════════════════════════════════════════════════════════

def _sources():
    return {p.name: p.read_text(encoding="utf-8") for p in DOSSIER.glob("*.py")}


def test_aucune_couleur_en_dur():
    motif = re.compile(r"""["']#[0-9a-fA-F]{3,8}\b|QColor\(\s*\d|rgba?\(\s*\d""")
    assert {nom: motif.findall(src) for nom, src in _sources().items() if motif.search(src)} == {}


def test_ni_ancienne_api_de_theme_ni_qtawesome_direct():
    interdit = re.compile(r"orvyx\.editor\.ui\.theme\b|get_sprited_theme|get_editor_theme|"
                          r"get_chrome_colors|icon_color|import qtawesome|qta\.")
    assert {nom: interdit.findall(src) for nom, src in _sources().items()
            if interdit.search(src)} == {}


def test_pas_d_alias_de_qt_translate_noop():
    """lupdate ignore « N = QT_TRANSLATE_NOOP » : les textes ne seraient pas traduits."""
    alias = re.compile(r"^\s*\w+\s*=\s*QT_TRANSLATE_NOOP\s*$", re.M)
    assert [nom for nom, src in _sources().items() if alias.search(src)] == []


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
    from orvyx.editor.ui.tabs.sprite_editor.sprite_editor_tab import SpriteEditorTab
    t = SpriteEditorTab(app)
    t.resize(1100, 700)
    yield t
    t._preview_win.hide()
    t.shutdown()
    t.deleteLater()


def test_composants_communs(tab):
    from orvyx.editor.ui.common import OrvyxDockWidget, OrvyxStatusBar, OrvyxToolBar
    assert isinstance(tab._toolbar, OrvyxToolBar)
    assert isinstance(tab._status, OrvyxStatusBar)
    for dock in (tab._layers, tab.palette, tab._timeline):
        assert isinstance(dock, OrvyxDockWidget)
    assert tab._window.dockWidgetArea(tab._timeline) == Qt.DockWidgetArea.BottomDockWidgetArea


def test_plus_de_boutons_zoom_moins_et_plus(tab):
    ids = tab._toolbar.action_ids()
    assert "zoom.in" not in ids and "zoom.out" not in ids
    assert "zoom.actual" in ids and "zoom.fit" in ids
    entrees = tab.menu_bar.actions()
    vue = {a.text(): a.menu() for a in entrees}["View"].actions()
    assert {"Zoom in", "Zoom out"} <= {a.text() for a in vue}       # toujours au menu


def test_outils_et_raccourcis(app, tab):
    from PySide6.QtTest import QTest
    from orvyx.editor.ui.tabs.sprite_editor.tools import EraserTool, LineTool
    tab._toolbar.action("tool.line").trigger()
    assert isinstance(tab._canvas._tool, LineTool)
    assert tab._status.field("tool").text() == "Line"
    tab.show()
    tab._canvas.setFocus()
    QApplication.processEvents()
    QTest.keyClick(tab._canvas, Qt.Key.Key_E)
    assert isinstance(tab._canvas._tool, EraserTool)
    fg, bg = QColor(tab._ctx.fg_color), QColor(tab._ctx.bg_color)
    QTest.keyClick(tab._canvas, Qt.Key.Key_X)                       # échanger les couleurs
    assert (tab._ctx.fg_color, tab._ctx.bg_color) == (bg, fg)


def test_couleurs_de_depart_du_theme(app, tab):
    assert tab._ctx.fg_color == app.theme.get_color("accent")


def test_annuler_retablir(tab):
    undo, redo = tab._toolbar.action("edit.undo"), tab._toolbar.action("edit.redo")
    assert not undo.isEnabled()
    tab._doc.push_undo()
    tab._doc.set_pixel(0, 0, 1, 1, (255, 0, 0, 255))
    tab._on_canvas_changed()
    assert undo.isEnabled()
    undo.trigger()
    assert tab._doc.get_pixel(0, 0, 1, 1)[3] == 0
    assert redo.isEnabled()


def test_suit_la_langue(app, tab):
    app.set_language("fr")
    QApplication.processEvents()
    assert [a.text() for a in tab.menu_bar.actions()] == ["Fichier", "Édition", "Image", "Vue"]
    assert tab._toolbar.action("tool.pencil").text() == "Crayon"
    assert tab._status.field("tool").text() == "Crayon"
    assert tab._layers.windowTitle() == "Calques"
    assert tab._timeline._lbl_fps.text() == "Vitesse"
    assert "sans titre" in tab._status.field("doc").text()


def test_suit_le_theme(app, tab):
    app.set_theme("github_light")
    tab.apply_theme()
    assert tab._canvas._canvas_bg == app.theme.get_color("window.bg")
    assert tab._canvas._checker_a == app.theme.get_color("pixel.checker.a")
    assert app.theme.get_css("window.bg") in tab._layers._content.styleSheet()


# ── Canevas : remplir la vue ──────────────────────────────────────────────────

def _canevas(w, h, doc):
    from orvyx.editor.ui.tabs.sprite_editor.canvas_widget import CanvasWidget
    c = CanvasWidget()
    c.set_document(doc)
    c.resize(w, h)
    c.grab()
    return c


def test_le_sprite_remplit_la_vue(app):
    c = _canevas(400, 300, SpriteDocument.blank(16, 16))
    assert c.zoom == 16                               # (300 − 16) // 16 = 17 → ×16
    c.resize(800, 600)
    c.grab()
    assert c.zoom == 32                               # suit la vue
    rect = c._canvas_rect()
    assert abs(rect.center().x() - 400) <= 1 and abs(rect.center().y() - 300) <= 1


def test_zoom_manuel_puis_ajuster(app):
    c = _canevas(400, 300, SpriteDocument.blank(16, 16))
    zooms = []
    c.zoom_changed.connect(zooms.append)
    c.zoom_out()
    assert c.zoom == 12 and not c.auto_fit and zooms == [12]
    c.resize(800, 600)
    c.grab()
    assert c.zoom == 12                               # zoom choisi : gardé
    c.zoom_fit()
    assert c.zoom == 32 and c.auto_fit
    c.zoom_actual_size()
    assert c.zoom == 1


def test_zoom_au_clavier_centre_sur_la_vue(app):
    c = _canevas(400, 300, SpriteDocument.blank(16, 16))
    avant = c._to_pixel(200, 150)
    c.zoom_in()
    assert c._to_pixel(200, 150) == avant             # même pixel au centre


def test_nouveau_document_remplit_la_vue(app):
    c = _canevas(400, 300, SpriteDocument.blank(16, 16))
    c.zoom_out()
    c.set_document(SpriteDocument.blank(8, 8))
    c.grab()
    assert c.auto_fit and c.zoom == 32                # (300 − 16) // 8 = 35 → ×32


def test_apercu_d_outil_coupe_au_bord(app):
    """Le cercle en cours de tracé dépassait du canevas."""
    c = _canevas(400, 300, SpriteDocument.blank(16, 16))

    class OutilAvecApercu:
        class ctx:
            fg_color = QColor(Qt.GlobalColor.red)
        preview_pts = [(-2, 3), (17, 5), (5, 5)]
    c.set_tool(OutilAvecApercu())
    img = c.grab().toImage()
    rect, z = c._canvas_rect(), c.zoom
    fond = c._canvas_bg.rgb()
    # Aperçu = contour du carré de chaque pixel : on regarde son bord gauche
    assert img.pixel(rect.left() - 2 * z, rect.top() + 3 * z + 2) == fond
    assert img.pixel(rect.left() + 17 * z, rect.top() + 5 * z + 2) == fond
    assert QColor(img.pixel(rect.left() + 5 * z, rect.top() + 5 * z + 2)).red() > 150  # contour


# ── Nouveau sprite ────────────────────────────────────────────────────────────

def test_dialogue_nouveau_sprite(app):
    from orvyx.editor.ui.tabs.sprite_editor.new_sprite_dialog import NewSpriteDialog
    dlg = NewSpriteDialog(width=16, height=16, frames=1, bg_color=QColor("#123456"))
    assert dlg.preset_buttons[16].isChecked()
    dlg.preset_buttons[64].click()
    dlg.frames_spin.setValue(4)
    assert dlg.values() == {"width": 64, "height": 64, "frames": 4, "fill": None}
    assert dlg.preset_buttons[64].isChecked() and not dlg.preset_buttons[16].isChecked()
    assert "64×64" in dlg.summary.text()
    dlg.fill_radio.setChecked(True)
    assert dlg.values()["fill"] == QColor("#123456")


def test_creer_un_sprite(tab, monkeypatch):
    from orvyx.editor.ui.tabs.sprite_editor import new_sprite_dialog
    monkeypatch.setattr(new_sprite_dialog.NewSpriteDialog, "exec",
                        lambda self: (self.set_size(32, 24), self.frames_spin.setValue(3),
                                      self.fill_radio.setChecked(True),
                                      QDialog.DialogCode.Accepted)[-1])
    tab._ctx.bg_color = QColor(10, 200, 30)
    tab._new_sprite()
    doc = tab._doc
    assert (doc.width, doc.height, doc.frame_count) == (32, 24, 3)
    assert doc.get_pixel(0, 2, 31, 23) == (10, 200, 30, 255)
    assert not doc.modified                          # rien à enregistrer
    assert "32×24" in tab._status.field("doc").text()


def test_creation_annulee(tab, monkeypatch):
    from orvyx.editor.ui.tabs.sprite_editor import new_sprite_dialog
    monkeypatch.setattr(new_sprite_dialog.NewSpriteDialog, "exec",
                        lambda self: QDialog.DialogCode.Rejected)
    doc = tab._doc
    tab._new_sprite()
    assert tab._doc is doc


# ── Panneaux ──────────────────────────────────────────────────────────────────

def test_pas_de_ligne_fantome_dans_les_calques(tab):
    tab._add_layer()
    tab._add_layer()
    tab._layers.refresh()
    visibles = [w for w in tab._layers._list_widget.findChildren(QWidget_type())
                if w.objectName() == "sprite_layer_item" and w.isVisibleTo(tab._layers)]
    assert len(visibles) == len(tab._doc.layers) == 3


def QWidget_type():
    from PySide6.QtWidgets import QWidget
    return QWidget


def test_vitesse_dans_la_timeline(tab):
    tab._timeline._spin_fps.setValue(15)
    assert tab._doc.frame_rate == 15
    tab._doc = SpriteDocument.blank(8, 8, 2)
    tab._doc.frame_rate = 4
    tab._sync_document()
    assert tab._timeline.fps == 4


def test_bouton_apercu_suit_la_fenetre(tab):
    action = tab._toolbar.action("view.preview")
    action.trigger()
    assert tab._preview_win.isVisible() and action.isChecked()
    tab._preview_win.close()                       # croix de la fenêtre
    assert not action.isChecked()


def test_palette(tab, monkeypatch):
    from PySide6.QtWidgets import QColorDialog
    from orvyx.editor.ui.tabs.sprite_editor import favorite_colors
    vide = tab.palette.colors.index(None)
    monkeypatch.setattr(QColorDialog, "getColor", lambda *a, **k: QColor("#abcdef"))
    tab.palette._on_select(vide)                   # case vide : on choisit sa couleur
    assert tab.palette.colors[vide] == "#ABCDEF"
    assert "#ABCDEF" in favorite_colors.load_favorites()
    tab.palette._on_select(vide)                   # case remplie : couleur de dessin
    assert tab._ctx.fg_color == QColor("#abcdef")


def test_disposition_des_panneaux_restauree(app, tab):
    from orvyx.editor.ui.tabs.sprite_editor.sprite_editor_tab import SpriteEditorTab
    tab._window.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, tab.palette)
    etat = tab.session_state()
    autre = SpriteEditorTab(app)
    try:
        autre.restore_session_state(etat)
        assert autre._window.dockWidgetArea(autre.palette) == Qt.DockWidgetArea.LeftDockWidgetArea
    finally:
        autre.shutdown()
        autre.deleteLater()


# ══════════════════════════════════════════════════════════════════════════════
#  Dessin : les outils modifient vraiment les pixels
#  (ils passaient des QColor au modèle, qui attend des tuples RGBA : rien ne
#  se dessinait, l'exception était avalée par Qt)
# ══════════════════════════════════════════════════════════════════════════════

ROUGE = (255, 0, 0, 255)
VIDE = (0, 0, 0, 0)


@pytest.fixture
def dessin(tab):
    """Onglet avec un sprite 16×16 vide et un canevas dimensionné."""
    tab.create_sprite(16, 16)
    tab._ctx.fg_color = QColor(*ROUGE)
    c = tab._canvas
    c.resize(400, 300)
    c.grab()
    return tab, c


def _clic(c, x, y, *, vers=None):
    """Clic (ou glissé jusqu'à ``vers``) au centre des pixels donnés."""
    from PySide6.QtTest import QTest
    z = c.zoom

    def pos(px, py):
        from PySide6.QtCore import QPoint
        return QPoint(c._ox + px * z + z // 2, c._oy + py * z + z // 2)
    QTest.mousePress(c, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pos(x, y))
    if vers is not None:
        from PySide6.QtGui import QMouseEvent
        from PySide6.QtCore import QPointF, QEvent
        p = QPointF(pos(*vers))
        c.mouseMoveEvent(QMouseEvent(QEvent.Type.MouseMove, p, p, Qt.MouseButton.NoButton,
                                     Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))
        x, y = vers
    QTest.mouseRelease(c, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pos(x, y))


def _px(tab, x, y):
    return tab._doc.get_pixel(0, 0, x, y)


def _choisir(tab, outil):
    from orvyx.editor.ui.tabs.sprite_editor.tools import ToolId
    tab._set_tool(getattr(ToolId, outil))


def test_crayon_dessine(dessin):
    tab, c = dessin
    _choisir(tab, "PENCIL")
    _clic(c, 3, 4)
    assert _px(tab, 3, 4) == ROUGE
    _clic(c, 0, 0, vers=(5, 0))
    assert [_px(tab, x, 0) for x in range(7)] == [ROUGE] * 6 + [VIDE]
    assert tab._doc.modified
    tab._undo()
    assert _px(tab, 3, 0) == VIDE and _px(tab, 3, 4) == ROUGE


def test_gomme(dessin):
    tab, c = dessin
    _choisir(tab, "PENCIL")
    _clic(c, 2, 2)
    _choisir(tab, "ERASER")
    _clic(c, 2, 2)
    assert _px(tab, 2, 2) == VIDE


def test_remplissage_et_pipette(dessin):
    tab, c = dessin
    _choisir(tab, "FILL")
    _clic(c, 8, 8)
    assert {_px(tab, x, y) for x in range(16) for y in range(16)} == {ROUGE}
    tab._ctx.fg_color = QColor(Qt.GlobalColor.blue)
    _choisir(tab, "EYEDROPPER")
    _clic(c, 1, 1)
    assert tab._ctx.fg_color.getRgb() == ROUGE


def test_ligne_rectangle_cercle(dessin):
    tab, c = dessin
    _choisir(tab, "LINE")
    _clic(c, 0, 15, vers=(3, 15))
    assert [_px(tab, x, 15) for x in range(5)] == [ROUGE] * 4 + [VIDE]
    _choisir(tab, "RECT")
    _clic(c, 5, 5, vers=(7, 7))
    assert _px(tab, 5, 5) == _px(tab, 7, 7) == _px(tab, 7, 5) == ROUGE
    assert _px(tab, 6, 6) == VIDE
    _choisir(tab, "CIRCLE")
    _clic(c, 11, 3, vers=(13, 3))
    assert _px(tab, 13, 3) == _px(tab, 9, 3) == _px(tab, 11, 1) == ROUGE
    assert _px(tab, 11, 3) == VIDE


def test_selection_couper_coller(dessin):
    tab, c = dessin
    _choisir(tab, "PENCIL")
    _clic(c, 1, 1)
    _choisir(tab, "SELECT")
    _clic(c, 0, 0, vers=(2, 2))
    outil = tab._get_select_tool()
    outil.cut()
    assert _px(tab, 1, 1) == VIDE
    outil.sel_rect.moveTo(10, 10)
    outil.paste()
    assert _px(tab, 11, 11) == ROUGE
    _clic(c, 10, 10, vers=(12, 12))
    outil.delete_selection()
    assert _px(tab, 11, 11) == VIDE


def test_le_canevas_affiche_le_dessin(dessin):
    tab, c = dessin
    _choisir(tab, "PENCIL")
    _clic(c, 4, 4)
    z = c.zoom
    assert c.grab().toImage().pixelColor(c._ox + 4 * z + z // 2,
                                         c._oy + 4 * z + z // 2).getRgb() == ROUGE


# ══════════════════════════════════════════════════════════════════════════════
#  Planches de sprites
#  (une planche s'ouvrait comme une seule image, et « Enregistrer » n'écrivait
#  que l'image affichée : les autres images de l'animation étaient perdues)
# ══════════════════════════════════════════════════════════════════════════════

def _planche_png(path, cols=3, rows=4, taille=16):
    from PIL import Image
    sheet = Image.new("RGBA", (cols * taille, rows * taille), (0, 0, 0, 0))
    for i in range(cols * rows):
        x, y = (i % cols) * taille, (i // cols) * taille
        sheet.paste((i * 20, 100, 0, 255), (x, y, x + taille, y + taille))
    sheet.save(path)
    return path


def test_taille_d_image_devinee():
    from orvyx.editor.ui.tabs.sprite_editor.import_sheet_dialog import guess_frame_size
    assert guess_frame_size(48, 64) == (16, 16)          # 3 × 4 images de 16
    assert guess_frame_size(128, 32) == (32, 32)         # une ligne
    assert guess_frame_size(24, 96) == (24, 24)          # une colonne
    assert guess_frame_size(30, 20) == (30, 20)          # rien de probable : l'image


def test_dialogue_importer_une_planche(app):
    from orvyx.editor.ui.tabs.sprite_editor.import_sheet_dialog import ImportSheetDialog
    dlg = ImportSheetDialog(48, 64)
    assert dlg.frame_size() == (16, 16) and dlg.preset_buttons[16].isChecked()
    assert "3 × 4 = 12" in dlg.summary.text()
    assert not dlg.preset_buttons[64].isEnabled()          # plus grand que la planche
    dlg.set_frame_size(32, 32)
    assert "1 × 2 = 2" in dlg.summary.text() and "\n" in dlg.summary.text()   # pixels en trop


def test_importer_puis_enregistrer_la_planche(app, tab, tmp_path, monkeypatch):
    from PIL import Image
    from orvyx.editor.ui.tabs.sprite_editor import import_sheet_dialog
    png = _planche_png(tmp_path / "heros_marche.png")
    avant = Image.open(png).convert("RGBA").tobytes()
    monkeypatch.setattr(app.file_manager, "open_file", lambda *a, **k: str(png))
    monkeypatch.setattr(import_sheet_dialog.ImportSheetDialog, "exec",
                        lambda self: QDialog.DialogCode.Accepted)
    tab._import_sheet()
    doc = tab._doc
    assert (doc.width, doc.height, doc.frame_count) == (16, 16, 12)
    assert doc.get_pixel(0, 5, 0, 0) == (100, 100, 0, 255)
    assert "12 frame(s)" in tab._status.field("doc").text()
    doc.push_undo()
    doc.set_pixel(0, 11, 0, 0, (1, 2, 3, 255))           # dernière image modifiée
    monkeypatch.setattr(app.file_manager, "save_file", lambda *a, **k: pytest.fail("dialogue"))
    tab.save_document()
    relu = Image.open(png).convert("RGBA")
    assert relu.size == (48, 64)                           # même disposition, toutes les images
    assert relu.getpixel((32, 48)) == (1, 2, 3, 255)
    assert relu.getpixel((16, 16)) == (80, 100, 0, 255)
    assert relu.tobytes() != avant and not doc.modified


def test_plusieurs_images_enregistrees_en_planche(app, tab, tmp_path, monkeypatch):
    """Sprite animé créé dans SpritEd : « Enregistrer » écrit une ligne d'images."""
    from PIL import Image
    tab.create_sprite(8, 8, frames=3)
    chemin = tmp_path / "anim.png"
    monkeypatch.setattr(app.file_manager, "save_file", lambda *a, **k: str(chemin))
    tab.save_document()
    assert Image.open(chemin).size == (24, 8)
    assert tab.session_state()["frame"] == [8, 8]


def test_la_planche_est_redecoupee_a_la_session_suivante(app, tab, tmp_path):
    from orvyx.editor.ui.tabs.sprite_editor.sprite_editor_tab import SpriteEditorTab
    png = _planche_png(tmp_path / "p.png")
    assert tab.load_sheet(str(png), 16, 16)
    etat = tab.session_state()
    autre = SpriteEditorTab(app)
    try:
        autre.restore_session_state(etat)
        assert (autre._doc.width, autre._doc.frame_count) == (16, 12)
        autre.restore_session_state({**etat, "frame": [999, 999]})   # plus valable : image entière
        assert (autre._doc.width, autre._doc.frame_count) == (48, 1)
    finally:
        autre._preview_win.hide()
        autre.shutdown()
        autre.deleteLater()


def test_importer_une_planche_irreguliere(app, tab, tmp_path, monkeypatch):
    from PIL import Image, ImageDraw

    from orvyx.editor.ui.tabs.sprite_editor import import_sheet_dialog as dialogue
    png = tmp_path / "troupe.png"
    img = Image.new("RGBA", (100, 60), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for x, w, h in ((5, 10, 30), (30, 20, 40), (70, 14, 20)):
        d.rectangle((x, 50 - h, x + w - 1, 49), fill=(10, 200, 10, 255))
    img.save(png)
    monkeypatch.setattr(app.file_manager, "open_file", lambda *a, **k: str(png))

    def accepte(self):
        self.set_mode(dialogue.FIGURES)
        assert "3 figure(s) in 1 row(s)" in self.summary.text()
        return QDialog.DialogCode.Accepted
    monkeypatch.setattr(dialogue.ImportSheetDialog, "exec", accepte)
    tab._import_sheet()
    doc = tab._doc
    assert (doc.width, doc.height, doc.frame_count) == (22, 42, 3)
    assert doc.modified and tab._current_path == ""                # la planche d'origine intacte


def test_faire_des_ruines(app, tab, monkeypatch):
    from PIL import Image, ImageDraw

    from orvyx.editor.ui.tabs.sprite_editor import ruins_dialog
    img = Image.new("RGBA", (80, 90), (0, 0, 0, 0))
    ImageDraw.Draw(img).rectangle((15, 20, 65, 89), fill=(220, 200, 170, 255))
    tab.open_image(img)
    monkeypatch.setattr(ruins_dialog.RuinsDialog, "exec", lambda self: QDialog.DialogCode.Accepted)
    monkeypatch.setattr(tab, "maybe_save", lambda: True)
    tab._make_ruins()
    doc = tab._doc
    assert (doc.width, doc.height, doc.frame_count) == (80, 90, 1)
    assert doc.modified and tab._current_path == ""
    assert doc.composite(0).tobytes() != img.tobytes()
