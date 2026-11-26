"""Composants du Design System : OrvyxToolBar, OrvyxStatusBar, OrvyxDockWidget, démo."""
import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QMainWindow  # noqa: E402

from orvyx.editor.i18n import QT_TRANSLATE_NOOP  # noqa: E402
from orvyx.editor.i18n.language import LanguageManager  # noqa: E402
from orvyx.editor.ui.common import (  # noqa: E402
    Metrics, OrvyxDockWidget, OrvyxStatusBar, OrvyxToolBar, Spacing, ThemeManager,
)
from orvyx.editor.ui.common.metrics import SPACING  # noqa: E402

CTX = "TileMapEd"


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def i18n(qapp):
    tr = LanguageManager("en")
    yield tr
    tr.set_language("en")


@pytest.fixture
def theme(qapp):
    tm = ThemeManager.instance()
    tm.set_theme("dracula")
    yield tm
    tm.set_theme("dracula")


def _process():
    for _ in range(3):
        QApplication.processEvents()


# ── Metrics / Spacing ─────────────────────────────────────────────────────────

def test_spacing_et_metrics():
    assert SPACING == {"none": 0, "xs": 2, "sm": 4, "md": 8, "lg": 12, "xl": 16}
    assert Spacing.MD == ThemeManager.get_spacing("md")
    assert Metrics.ICON_SM < Metrics.ICON_MD < Metrics.ICON_LG


# ── OrvyxToolBar ──────────────────────────────────────────────────────────────

def test_toolbar_actions(theme, i18n):
    appels = []
    tb = OrvyxToolBar(CTX)
    save = tb.add_action("map.save", QT_TRANSLATE_NOOP("TileMapEd", "Save"), "file.save",
                         lambda: appels.append("save"), shortcut="Ctrl+S")
    assert tb.action("map.save") is save and save.data() == "map.save"
    assert save.text() == "Save" and save.toolTip() == "Save (Ctrl+S)"
    assert not save.icon().isNull()
    save.trigger()
    assert appels == ["save"]
    assert not tb.isMovable()
    with pytest.raises(ValueError):
        tb.add_action("map.save", "Save")
    with pytest.raises(KeyError):
        tb.action("inconnue")


def test_toolbar_groupe_exclusif(theme, i18n):
    tb = OrvyxToolBar(CTX)
    group = tb.add_group([
        ("tool.pencil", QT_TRANSLATE_NOOP("TileMapEd", "Pencil"), "tool.pencil", "B"),
        ("tool.eraser", QT_TRANSLATE_NOOP("TileMapEd", "Eraser"), "tool.eraser", "E"),
    ])
    assert group.checkedAction() is tb.action("tool.pencil")
    tb.action("tool.eraser").trigger()
    assert group.checkedAction().data() == "tool.eraser"
    assert not tb.action("tool.pencil").isChecked()
    assert tb.action_ids() == ["tool.pencil", "tool.eraser"]


def test_toolbar_groupe_coche_choisie(theme, i18n):
    tb = OrvyxToolBar(CTX)
    group = tb.add_group([("a", "A", "fa5s.square", None), ("b", "B", "fa5s.circle", None)],
                         checked="b")
    assert group.checkedAction() is tb.action("b")


def test_toolbar_se_retraduit_au_changement_de_langue(theme, i18n):
    tb = OrvyxToolBar(CTX)
    tb.add_action("map.save", QT_TRANSLATE_NOOP("TileMapEd", "Save"), "file.save",
                  shortcut="Ctrl+S")
    tb.add_action("brut", "Untranslated", "fa5s.square", tooltip="Raw tip")
    i18n.set_language("fr")
    _process()
    assert tb.action("map.save").text() == "Enregistrer"
    assert tb.action("map.save").toolTip() == "Enregistrer (Ctrl+S)"
    assert tb.action("brut").toolTip() == "Raw tip"          # pas de traduction connue
    i18n.set_language("en")
    _process()
    assert tb.action("map.save").text() == "Save"


def test_toolbar_sans_contexte_ne_traduit_pas(theme, i18n):
    tb = OrvyxToolBar()
    tb.add_action("save", "Save", "file.save")
    i18n.set_language("fr")
    _process()
    assert tb.action("save").text() == "Save"


def test_toolbar_se_restyle_au_changement_de_theme(theme):
    tb = OrvyxToolBar(CTX)
    act = tb.add_action("save", "Save", "file.save")
    icone_avant, style_avant = act.icon().cacheKey(), tb.styleSheet()
    assert theme.get_css("surface") in style_avant
    theme.set_theme("github_light")
    assert tb.styleSheet() != style_avant
    assert theme.get_css("surface") in tb.styleSheet()
    assert act.icon().cacheKey() != icone_avant


# ── OrvyxStatusBar ────────────────────────────────────────────────────────────

def test_statusbar_champs_et_messages(theme, i18n):
    sb = OrvyxStatusBar(CTX)
    sb.add_field("pos", "—", min_width=80)
    sb.add_field("zoom", "100 %", tooltip=QT_TRANSLATE_NOOP("TileMapEd", "Zoom in"))
    sb.set_field("pos", "3, 4")
    assert sb.field("pos").text() == "3, 4"
    assert sb.field("pos").minimumWidth() == 80
    assert sb.field_ids() == ["pos", "zoom"]
    assert sb.height() == Metrics.STATUSBAR_HEIGHT or sb.maximumHeight() == Metrics.STATUSBAR_HEIGHT
    with pytest.raises(ValueError):
        sb.add_field("pos")

    msg = QT_TRANSLATE_NOOP("TileMapEd", "Could not save:\n{error}")
    sb.show_message(msg, error="disque plein")
    assert sb.currentMessage() == "Could not save:\ndisque plein"

    i18n.set_language("fr")
    _process()
    assert sb.field("zoom").toolTip() != "Zoom in"
    sb.show_message(msg, error="disque plein")
    assert sb.currentMessage() == "Impossible de sauvegarder :\ndisque plein"


# ── OrvyxDockWidget ───────────────────────────────────────────────────────────

def test_dock_titre_actions_et_traduction(theme, i18n):
    appels = []
    dock = OrvyxDockWidget("layers", QT_TRANSLATE_NOOP("TileMapEd", "Layers"), tr_context=CTX)
    act = dock.add_title_action("layer.add", QT_TRANSLATE_NOOP("TileMapEd", "Add layer"),
                                "list.add", lambda: appels.append(1))
    assert dock.objectName() == dock.dock_id == "layers"
    assert dock.windowTitle() == "Layers" and dock.title_label().text() == "LAYERS"
    assert act.toolTip() == "Add layer" and not act.icon().isNull()
    act.trigger()
    assert appels == [1]
    i18n.set_language("fr")
    _process()
    assert dock.windowTitle() == "Couches" and dock.title_label().text() == "COUCHES"
    assert dock.title_action("layer.add").toolTip() == "Ajouter une couche"


def test_dock_fonctionnalites(theme):
    F = OrvyxDockWidget.DockWidgetFeature
    dock = OrvyxDockWidget("d", "D", closable=True, floatable=False, movable=False)
    assert dock.features() == F.DockWidgetClosable


def test_disposition_des_docks_sauvee_et_restauree(theme):
    """L'objectName stable permet à QMainWindow de restaurer la disposition."""
    def fenetre():
        w = QMainWindow()
        w.setCentralWidget(QMainWindow())
        a = OrvyxDockWidget("a", "A", w)
        b = OrvyxDockWidget("b", "B", w)
        w.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, a)
        w.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, b)
        return w, a, b
    w1, a1, _ = fenetre()
    w1.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, a1)
    etat = w1.saveState()
    w2, a2, _ = fenetre()
    assert w2.dockWidgetArea(a2) == Qt.DockWidgetArea.LeftDockWidgetArea
    assert w2.restoreState(etat)
    assert w2.dockWidgetArea(a2) == Qt.DockWidgetArea.RightDockWidgetArea


# ── Fenêtre de démonstration ──────────────────────────────────────────────────

def test_fenetre_de_demo(theme, i18n):
    from orvyx.editor.ui.common.demo import DemoWindow
    w = DemoWindow(i18n)
    w.show()
    _process()
    assert not w.grab().isNull()
    w.theme_combo.setCurrentIndex(w.theme_combo.findData("nord"))
    assert theme.name == "nord"
    w.lang_combo.setCurrentIndex(w.lang_combo.findData("fr"))
    _process()
    assert w.toolbar.action("tool.pencil").text() == "Crayon"
    assert w.layers.windowTitle() == "Couches"
    w.close()


def test_contenu_du_dock_sous_son_titre(qapp):
    """Le contenu commence sous l'en-tête (il recouvrait la moitié du titre)."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QLabel, QMainWindow
    from orvyx.editor.ui.common import Metrics, OrvyxDockWidget
    w = QMainWindow()
    w.setCentralWidget(QLabel("centre"))
    dock = OrvyxDockWidget("essai", "Panneau")
    dock.setWidget(QLabel("contenu"))
    w.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock)
    w.resize(600, 400)
    w.show()
    qapp.processEvents()
    try:
        assert dock.widget().geometry().top() >= Metrics.PANEL_HEADER_HEIGHT
    finally:
        w.close()
