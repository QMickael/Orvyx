"""
Fenêtre de démonstration du Design System (Sprint 1, ticket 1.1).

    python -m orvyx.editor.ui.common.demo

Montre OrvyxToolBar, OrvyxStatusBar et OrvyxDockWidget ensemble, avec un
canevas peint uniquement par rôles de couleur. Le sélecteur de thème (à
droite de la barre d'outils) vérifie que tout se restyle à chaud, et le
sélecteur de langue que tout se retraduit. Outil de développement : les
textes sont repris des éditeurs existants pour être déjà traduits.
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_API", "pyside6")

from PySide6.QtCore import QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import QPainter, QPen  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication, QComboBox, QLabel, QListWidget, QMainWindow, QWidget,
)

from orvyx.editor.i18n import QT_TRANSLATE_NOOP  # noqa: E402
from orvyx.editor.i18n.language import LANGUAGES, LanguageManager  # noqa: E402
from orvyx.editor.ui.common import (  # noqa: E402
    Metrics, OrvyxDockWidget, OrvyxStatusBar, OrvyxToolBar, Spacing, ThemeManager,
)

CTX = "TileMapEd"


class _DemoCanvas(QWidget):
    """Grille peinte uniquement avec les rôles ``canvas.*`` et ``accent``."""

    TILE = 32

    def __init__(self, status: OrvyxStatusBar):
        super().__init__()
        self._status = status
        self.setMouseTracking(True)
        ThemeManager.instance().theme_changed.connect(lambda _n: self.update())

    def paintEvent(self, _event):  # noqa: N802
        tm, p = ThemeManager.instance(), QPainter(self)
        p.fillRect(self.rect(), tm.get_color("canvas.bg"))
        for i, x in enumerate(range(0, self.width(), self.TILE)):
            p.setPen(QPen(tm.get_color("canvas.grid.accent" if i % 4 == 0 else "canvas.grid")))
            p.drawLine(x, 0, x, self.height())
        for j, y in enumerate(range(0, self.height(), self.TILE)):
            p.setPen(QPen(tm.get_color("canvas.grid.accent" if j % 4 == 0 else "canvas.grid")))
            p.drawLine(0, y, self.width(), y)
        p.setPen(QPen(tm.get_color("accent"), 2))
        p.setBrush(tm.get_color("accent.soft"))
        p.drawRect(QRectF(self.TILE * 2, self.TILE * 2, self.TILE * 3, self.TILE * 2))
        p.setPen(tm.get_color("text.dim"))
        p.setFont(tm.get_font("ui.small"))
        p.drawText(QPointF(Spacing.MD, self.height() - Spacing.MD), f"{tm.name} — "
                   + ("dark" if tm.is_dark else "light"))

    def mouseMoveEvent(self, event):  # noqa: N802
        pos = event.position()
        self._status.set_field("pos", f"{int(pos.x()) // self.TILE}, {int(pos.y()) // self.TILE}")


class DemoWindow(QMainWindow):
    """Fenêtre de démonstration des composants du Design System.

    Args:
        i18n: gestionnaire de langue, pour essayer le changement de langue.
    """
    def __init__(self, i18n: LanguageManager | None = None):
        super().__init__()
        self.setWindowTitle("Orvyx — Design System")
        self.resize(1000, 640)
        tm = ThemeManager.instance()

        # ── Barre d'état ──────────────────────────────────────────────────
        self.status = OrvyxStatusBar(CTX)
        self.status.add_field("pos", "—", min_width=70)
        self.status.add_field("tool", "", min_width=90)
        self.status.add_field("zoom", "100 %", tooltip=QT_TRANSLATE_NOOP("TileMapEd", "Zoom in"))
        self.setStatusBar(self.status)

        # ── Barre d'outils ────────────────────────────────────────────────
        self.toolbar = OrvyxToolBar(CTX)
        self.toolbar.add_action("map.new", QT_TRANSLATE_NOOP("TileMapEd", "New map"), "file.new", shortcut="Ctrl+N")
        self.toolbar.add_action("map.save", QT_TRANSLATE_NOOP("TileMapEd", "Save"), "file.save", shortcut="Ctrl+S")
        self.toolbar.add_separator()
        tools = self.toolbar.add_group([
            ("tool.pencil", QT_TRANSLATE_NOOP("TileMapEd", "Pencil"),     "tool.pencil", "B"),
            ("tool.eraser", QT_TRANSLATE_NOOP("TileMapEd", "Eraser"),     "tool.eraser",     "E"),
            ("tool.fill",   QT_TRANSLATE_NOOP("TileMapEd", "Fill"),       "tool.fill",  "G"),
            ("tool.picker", QT_TRANSLATE_NOOP("TileMapEd", "Eyedropper"), "tool.picker", "I"),
        ])
        tools.triggered.connect(lambda a: self.status.set_field("tool", a.text()))
        self.status.set_field("tool", self.toolbar.action("tool.pencil").text())
        self.toolbar.add_separator()
        self.toolbar.add_action("view.grid", QT_TRANSLATE_NOOP("TileMapEd", "Show grid"), "view.grid",
                                checkable=True, checked=True, icon_role="accent")
        self.toolbar.add_stretch()

        self.theme_combo = QComboBox()
        for name, label in tm.available_themes().items():
            self.theme_combo.addItem(label, name)
        self.theme_combo.setCurrentIndex(self.theme_combo.findData(tm.name))
        self.theme_combo.currentIndexChanged.connect(
            lambda _i: tm.set_theme(self.theme_combo.currentData()))
        self.toolbar.addWidget(self.theme_combo)

        if i18n is not None:
            self.lang_combo = QComboBox()
            for code, label in LANGUAGES.items():
                self.lang_combo.addItem(label, code)
            self.lang_combo.setCurrentIndex(self.lang_combo.findData(i18n.language))
            self.lang_combo.currentIndexChanged.connect(
                lambda _i: i18n.set_language(self.lang_combo.currentData()))
            self.toolbar.addWidget(self.lang_combo)
        self.addToolBar(self.toolbar)

        # ── Canevas central ───────────────────────────────────────────────
        self.setCentralWidget(_DemoCanvas(self.status))

        # ── Panneaux ──────────────────────────────────────────────────────
        self.layers = OrvyxDockWidget("layers", QT_TRANSLATE_NOOP("TileMapEd", "Layers"), self, tr_context=CTX)
        self.layers.add_title_action("layer.add", QT_TRANSLATE_NOOP("TileMapEd", "Add layer"), "list.add",
                                     lambda: self.status.show_message(QT_TRANSLATE_NOOP("TileMapEd", "Add layer"), 2000))
        self.layers.add_title_action("layer.remove", QT_TRANSLATE_NOOP("TileMapEd", "Delete layer"), "list.remove")
        layer_list = QListWidget()
        layer_list.addItems(["Layer 1", "Layer 2", "Objects"])
        self.layers.setWidget(layer_list)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.layers)

        self.tilesets = OrvyxDockWidget("tilesets", QT_TRANSLATE_NOOP("TileMapEd", "Tilesets"), self, tr_context=CTX)
        info = QLabel(f"Metrics.ICON_MD = {Metrics.ICON_MD}\nSpacing.MD = {Spacing.MD}")
        info.setMargin(Spacing.MD)
        info.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.tilesets.setWidget(info)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.tilesets)


def main(argv: list[str] | None = None) -> int:
    """Ouvre la démonstration (``python -m orvyx.editor.ui.common.demo``).

    Returns:
        Le code de sortie de l'application.
    """
    app = QApplication.instance() or QApplication(argv if argv is not None else sys.argv)
    i18n = LanguageManager("fr")
    ThemeManager.instance().set_theme("dracula")
    window = DemoWindow(i18n)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
