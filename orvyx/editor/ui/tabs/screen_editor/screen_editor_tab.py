"""
screen_editor_tab.py — ScreenEd : l'éditeur visuel des menus du jeu (``menus/*.json``).

  ┌──────────────────────────────────────────────────────────────────────┐
  │  Menus : Fichier, Édition, Vue                                        │
  │  OrvyxToolBar : nouveau, ouvrir, enregistrer │ élément │ ↶ ↷ │ zoom ▶ │
  ├────────────┬────────────────────────────────────────┬────────────────┤
  │ Menus      │                                        │ Inspecteur     │
  │ Palette    │   le menu à la résolution du jeu       │ (texte, police,│
  │ Navigation │   (glisser pour placer)                │ couleurs,      │
  │            │                                        │ action…)       │
  ├────────────┴────────────────────────────────────────┴────────────────┤
  │  OrvyxStatusBar : menu, problèmes, zoom                               │
  └──────────────────────────────────────────────────────────────────────┘

Le format des menus est celui du moteur (:mod:`orvyx.runtime.menus`) ; le
document est :class:`~orvyx.editor.backend.menu_document.MenuDocument`.
« Aperçu dans le jeu » (Maj+F5 dans ScreenEd) enregistre le menu et lance le
jeu sur lui.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout, QInputDialog, QListWidget, QListWidgetItem, QMainWindow, QMenuBar, QMessageBox,
    QScrollArea, QToolButton, QVBoxLayout, QWidget,
)

from orvyx.editor.backend.menu_document import NAME_PATTERN, MenuDocument, menu_names
from orvyx.editor.i18n import QT_TRANSLATE_NOOP, translate
from orvyx.editor.ui.common.dock import OrvyxDockWidget
from orvyx.editor.ui.common.metrics import Spacing
from orvyx.editor.ui.common.statusbar import OrvyxStatusBar
from orvyx.editor.ui.common.toolbar import OrvyxToolBar
from orvyx.editor.ui.tabs.base import BaseEditorTab
from orvyx.editor.ui.tabs.screen_editor.menu_canvas import MenuCanvas
from orvyx.editor.ui.tabs.screen_editor.screen_inspector import TYPE_LABELS, ScreenInspector
from orvyx.runtime import menus
from orvyx.runtime.texts import BUILTIN_TEXTS, FALLBACK

CTX = "ScreenEd"

#: Palette : type d'élément → icône.
PALETTE = {"text": "dialog.line", "image": "layer.image", "button": "game.play",
           "slider": "audio.volume", "checkbox": "item.visible", "choice": "lang.add",
           "bar": "ui.health"}


class ScreenStatusBar(OrvyxStatusBar):
    """Barre d'état : menu ouvert, problèmes, zoom."""

    def __init__(self, parent=None) -> None:
        super().__init__(CTX, parent)
        self.add_field("menu", "", tooltip=QT_TRANSLATE_NOOP("ScreenEd", "Menu file"))
        self.add_field("problems", "", tooltip=QT_TRANSLATE_NOOP(
            "ScreenEd", "Errors the game would report for this menu"))
        self.add_field("zoom", "100 %", min_width=60, tooltip=QT_TRANSLATE_NOOP("ScreenEd", "Zoom"))


class ScreenEditorTab(BaseEditorTab):
    """ScreenEd : les menus du jeu, placés à la souris."""

    session_key = "screened"
    tr_context = CTX

    def __init__(self, app) -> None:
        super().__init__(app)
        self._doc: MenuDocument | None = None
        self._current = -1
        self._texts: dict[str, str] = {}
        self._language = FALLBACK

        lo = QVBoxLayout(self)
        lo.setContentsMargins(0, 0, 0, 0)
        lo.setSpacing(0)
        self.menu_bar = QMenuBar()
        self.menu_bar.setNativeMenuBar(False)
        lo.addWidget(self.menu_bar)
        self._window = QMainWindow()
        self._window.setWindowFlags(Qt.WindowType.Widget)
        lo.addWidget(self._window, 1)

        self.canvas = MenuCanvas()
        self.canvas.text_of = self._preview_text
        self.canvas.selected.connect(self.select)
        self.canvas.moved.connect(self._on_moved)
        self.canvas.drag_finished.connect(self._on_drag_finished)
        self.canvas.zoom_changed.connect(
            lambda z: self._status.set_field("zoom", f"{round(z * 100)} %"))
        self._window.setCentralWidget(self.canvas)
        self._toolbar = self._build_toolbar()
        self._window.addToolBar(Qt.ToolBarArea.TopToolBarArea, self._toolbar)

        self.menus_list = QListWidget()
        self.menus_list.itemActivated.connect(lambda item: self.open_menu(item.data(Qt.ItemDataRole.UserRole)))
        self._menus_dock = self._dock("screen.menus", QT_TRANSLATE_NOOP("ScreenEd", "Menus"),
                                      self.menus_list, Qt.DockWidgetArea.LeftDockWidgetArea)
        self.palette = QListWidget()
        self.palette.itemActivated.connect(
            lambda item: self.add_element(item.data(Qt.ItemDataRole.UserRole)))
        for kind, icon in PALETTE.items():
            item = QListWidgetItem(app.theme.get_icon(icon), "")
            item.setData(Qt.ItemDataRole.UserRole, kind)
            self.palette.addItem(item)
        self._palette_dock = self._dock("screen.palette", QT_TRANSLATE_NOOP("ScreenEd", "Elements"),
                                        self.palette, Qt.DockWidgetArea.LeftDockWidgetArea)
        nav = QWidget()
        nl = QVBoxLayout(nav)
        nl.setContentsMargins(0, 0, 0, 0)
        nl.setSpacing(Spacing.XS)
        self.navigation = QListWidget()
        self.navigation.currentRowChanged.connect(self._on_navigation_row)
        nl.addWidget(self.navigation, 1)
        row = QHBoxLayout()
        self._nav_up, self._nav_down = QToolButton(), QToolButton()
        self._nav_up.setIcon(app.theme.get_icon("item.up"))
        self._nav_down.setIcon(app.theme.get_icon("item.down"))
        self._nav_up.clicked.connect(lambda: self.move_in_navigation(-1))
        self._nav_down.clicked.connect(lambda: self.move_in_navigation(1))
        row.addWidget(self._nav_up)
        row.addWidget(self._nav_down)
        row.addStretch(1)
        nl.addLayout(row)
        self._nav_dock = self._dock("screen.navigation",
                                    QT_TRANSLATE_NOOP("ScreenEd", "Navigation order"), nav,
                                    Qt.DockWidgetArea.LeftDockWidgetArea)
        self.inspector = ScreenInspector(lambda: self._root())
        self.inspector.catalog_provider = self.catalog
        self.inspector.changed.connect(self._on_inspector)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.inspector)
        self._inspector_dock = self._dock("screen.inspector",
                                          QT_TRANSLATE_NOOP("ScreenEd", "Inspector"), scroll,
                                          Qt.DockWidgetArea.RightDockWidgetArea)
        self._inspector_dock.setMinimumWidth(280)
        self._status = ScreenStatusBar()
        self._window.setStatusBar(self._status)

        pm = app.project_manager
        pm.project_opened.connect(lambda _root: self._on_project_opened())
        pm.project_closed.connect(lambda: self.set_document(None))
        self._build_menu()
        self.retranslate("")
        if pm.is_open:
            self._on_project_opened()
        else:
            self.set_document(None)

    # ── Construction ──────────────────────────────────────────────────────

    def _dock(self, dock_id: str, title: str, widget: QWidget, area) -> OrvyxDockWidget:
        dock = OrvyxDockWidget(dock_id, title, self._window, tr_context=CTX)
        dock.setWidget(widget)
        self._window.addDockWidget(area, dock)
        return dock

    def _build_toolbar(self) -> OrvyxToolBar:
        tb = OrvyxToolBar(CTX, self._window)
        tb.setObjectName("screen.toolbar")
        cmd = self.app.commands
        tb.add_action("file.new", QT_TRANSLATE_NOOP("ScreenEd", "New menu…"), "file.new",
                      self._on_new_menu, shortcut="Ctrl+N")
        tb.add_action("file.open", QT_TRANSLATE_NOOP("ScreenEd", "Open menu…"), "file.open",
                      cmd.slot("file.open", self), shortcut="Ctrl+O")
        tb.add_action("file.save", QT_TRANSLATE_NOOP("ScreenEd", "Save menu"), "file.save",
                      cmd.slot("file.save", self), shortcut="Ctrl+S")
        tb.add_separator()
        tb.add_action("element.duplicate", QT_TRANSLATE_NOOP("ScreenEd", "Duplicate element"),
                      "file.copy", self.duplicate_element, shortcut="Ctrl+D")
        tb.add_action("element.up", QT_TRANSLATE_NOOP("ScreenEd", "Move up in the column"),
                      "item.up", lambda: self.move_element(-1))
        tb.add_action("element.down", QT_TRANSLATE_NOOP("ScreenEd", "Move down in the column"),
                      "item.down", lambda: self.move_element(1))
        tb.add_action("element.delete", QT_TRANSLATE_NOOP("ScreenEd", "Delete element"),
                      "edit.delete", self.remove_element, shortcut="Delete")
        tb.add_separator()
        tb.add_action("edit.undo", QT_TRANSLATE_NOOP("ScreenEd", "Undo"), "edit.undo",
                      cmd.slot("edit.undo", self), shortcut="Ctrl+Z")
        tb.add_action("edit.redo", QT_TRANSLATE_NOOP("ScreenEd", "Redo"), "edit.redo",
                      cmd.slot("edit.redo", self), shortcut="Ctrl+Y")
        tb.add_stretch()
        tb.add_action("zoom.actual", QT_TRANSLATE_NOOP("ScreenEd", "Actual size"), "zoom.actual",
                      lambda: self.canvas.set_zoom(1.0), shortcut="Ctrl+1")
        tb.add_action("zoom.fit", QT_TRANSLATE_NOOP("ScreenEd", "Fit to view"), "zoom.fit",
                      self.canvas.zoom_to_fit, shortcut="Ctrl+0")
        tb.add_action("menu.preview", QT_TRANSLATE_NOOP("ScreenEd", "Preview in the game"),
                      "run", self.preview_in_game, icon_role="success")   # Maj+F5 : la commande
        for action_id in tb.action_ids():
            self.addAction(tb.action(action_id))
        return tb

    def _build_menu(self) -> None:
        self.reset_menu_actions()
        tb = self._toolbar
        fm = self.menu_bar.addMenu(translate("ScreenEd", "File"))
        for action_id in ("file.new", "file.open", "file.save"):
            fm.addAction(tb.action(action_id))
        fm.addAction(self.add_menu_action(QT_TRANSLATE_NOOP("ScreenEd", "Save as…"),
                                          self.app.commands.slot("file.save_as", self),
                                          "Ctrl+Shift+S"))
        fm.addSeparator()
        fm.addAction(tb.action("menu.preview"))
        em = self.menu_bar.addMenu(translate("ScreenEd", "Edit"))
        for action_id in ("edit.undo", "edit.redo", None, "element.duplicate", "element.up",
                          "element.down", "element.delete"):
            if action_id is None:
                em.addSeparator()
            else:
                em.addAction(tb.action(action_id))
        vm = self.menu_bar.addMenu(translate("ScreenEd", "View"))
        for action_id in ("zoom.actual", "zoom.fit"):
            vm.addAction(tb.action(action_id))
        vm.addSeparator()
        for dock in (self._menus_dock, self._palette_dock, self._nav_dock, self._inspector_dock):
            vm.addAction(dock.toggleViewAction())   # rouvrir un panneau fermé ou détaché

    # ── Thème et langue ───────────────────────────────────────────────────

    def apply_theme(self, theme_name: str | None = None) -> None:
        """Barre de menus et zone de placement."""
        t = self.app.theme
        self.menu_bar.setStyleSheet(f"""
            QMenuBar {{ background: {t.get_css("surface")}; color: {t.get_css("text")}; }}
            QMenuBar::item:selected {{ background: {t.get_css("surface.hover")}; }}
        """)
        self.canvas.update()

    def retranslate(self, lang: str) -> None:
        """Menus, palette et listes dans la nouvelle langue."""
        self.menu_bar.clear()
        self._build_menu()
        for row in range(self.palette.count()):
            item = self.palette.item(row)
            item.setText(translate("ScreenEd", TYPE_LABELS[item.data(Qt.ItemDataRole.UserRole)]))
        self.palette.setToolTip(translate("ScreenEd", "Double-click: add after the chosen element"))
        self._nav_up.setToolTip(translate("ScreenEd", "Earlier in the navigation"))
        self._nav_down.setToolTip(translate("ScreenEd", "Later in the navigation"))
        self.refresh()

    # ── Projet et document ────────────────────────────────────────────────

    def _root(self) -> Path | None:
        pm = self.app.project_manager
        return Path(pm.root) if pm.is_open else None

    def _on_project_opened(self) -> None:
        self._load_texts()
        self.set_document(None)
        self._fill_menus()
        if self._root() is not None:
            self.open_menu("title", ask=False)

    def _load_texts(self) -> None:
        """Textes de la langue par défaut du projet (aperçu des menus)."""
        root, pm = self._root(), self.app.project_manager
        self._texts = {}
        data = pm.data if pm.is_open else {}
        i18n = data.get("i18n") or {}
        self._language = str(i18n.get("default") or FALLBACK)
        path = root / "lang" / f"{self._language}.json" if root else None
        if path is not None and path.is_file():
            try:
                texts = json.loads(path.read_text(encoding="utf-8")).get("texts") or {}
                self._texts = {str(k): str(v) for k, v in texts.items() if v}
            except (OSError, ValueError, AttributeError):
                pass

    def _view_size(self) -> tuple[float, float]:
        pm = self.app.project_manager
        engine = pm.data.get("engine", {}) if pm.is_open else {}
        return float(engine.get("width", 1280)), float(engine.get("height", 720))

    @property
    def document(self) -> MenuDocument | None:
        """Le menu ouvert."""
        return self._doc

    def set_document(self, doc: MenuDocument | None) -> None:
        """Affiche ``doc`` (``None`` : rien)."""
        self._doc = doc
        self._current = -1
        self._window.setEnabled(doc is not None or self._root() is not None)
        self.refresh()

    def open_menu(self, name: str, *, ask: bool = True) -> bool:
        """Ouvre le menu ``name`` du projet (ou celui du moteur, à remplacer)."""
        root = self._root()
        if root is None or (ask and not self.maybe_save()):
            return False
        try:
            self.set_document(MenuDocument.open(root, name))
        except (OSError, ValueError) as e:
            QMessageBox.warning(self, translate("ScreenEd", "Error"), translate(
                "ScreenEd", "Could not read the menu:\n{error}").format(error=e))
            return False
        self._fill_menus()
        return True

    def new_menu(self, name: str) -> bool:
        """Crée le menu ``name`` (vide), sans l'enregistrer encore."""
        root = self._root()
        name = name.strip()
        if root is None or not NAME_PATTERN.match(name) or name in menu_names(root):
            return False
        if not self.maybe_save():
            return False
        self.set_document(MenuDocument(root, name, {"elements": []}))
        self._doc._saved = None                          # un nouveau menu est à enregistrer
        self._fill_menus()
        return True

    def _fill_menus(self) -> None:
        root = self._root()
        self.menus_list.clear()
        if root is None:
            return
        names = menu_names(root)
        if self._doc is not None and self._doc.name not in names:
            names.append(self._doc.name)
        for name in names:
            own = (root / "menus" / f"{name}.json").is_file()
            label = name if own else translate("ScreenEd", "{name} (engine)").format(name=name)
            if self._doc is not None and name == self._doc.name and not own and \
                    name not in menus.DEFAULT_MENUS:
                label = translate("ScreenEd", "{name} (new)").format(name=name)
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, name)
            self.menus_list.addItem(item)
            if self._doc is not None and name == self._doc.name:
                self.menus_list.setCurrentItem(item)

    # ── Affichage ─────────────────────────────────────────────────────────

    def _preview_text(self, element: dict, index: int) -> str:
        """Texte d'un élément dans la langue par défaut du jeu (valeurs d'exemple)."""
        text = str(element.get("text", ""))
        if not text:
            return ""
        text = self._texts.get(text) or BUILTIN_TEXTS.get(self._language, {}).get(text) \
            or BUILTIN_TEXTS[FALLBACK].get(text) or text
        pm = self.app.project_manager
        title = str(pm.data.get("title") or pm.data.get("name") or "") if pm.is_open else ""
        values = {"title": self._texts.get(title, title), "value": {
            "slider": "100",
            "checkbox": BUILTIN_TEXTS.get(self._language, BUILTIN_TEXTS[FALLBACK])["common.no"],
            "choice": self._language}.get(element.get("type"), "")}
        try:
            return text.format(**values)
        except (KeyError, IndexError, ValueError):
            return text

    def refresh(self) -> None:
        """Relit le menu : zone de placement, inspecteur, navigation, état."""
        doc = self._doc
        if doc is not None and not 0 <= self._current < len(doc.elements):
            self._current = -1
        self.canvas.set_menu(doc.data if doc else {"elements": []}, self._view_size(),
                             self._root(), str((self.app.project_manager.data.get("engine") or {})
                                               .get("font", "")) if self._root() else "")
        self.canvas.set_current(self._current)
        self._show_inspector()
        self._fill_navigation()
        self._refresh_actions()

    def _show_inspector(self) -> None:
        doc = self._doc
        if doc is None:
            self.inspector.show_element(-1, {})
            self.inspector.setEnabled(False)
            return
        self.inspector.setEnabled(True)
        self.inspector.set_variables(self._variables())
        if self._current >= 0:
            self.inspector.show_element(self._current, doc.elements[self._current])
        else:
            self.inspector.show_element(-1, doc.data)

    def catalog(self):
        """Noms du projet pour les listes de choix (voir :mod:`orvyx.core.catalog`)."""
        pm = getattr(self.app, "project_manager", None)
        return pm.catalog() if pm is not None and pm.is_open else None

    def _variables(self) -> list[str]:
        found: set[str] = set()
        for element in self._doc.elements if self._doc else []:
            for action in menus_actions(element):
                if isinstance(action.get("var"), str):
                    found.add(action["var"])
        return sorted(found)

    def _fill_navigation(self) -> None:
        self.navigation.blockSignals(True)
        self.navigation.clear()
        doc = self._doc
        for index in doc.navigation() if doc else []:
            element = doc.elements[index]
            label = self._preview_text(element, index) or translate(
                "ScreenEd", TYPE_LABELS.get(element.get("type"), "?"))
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, index)
            self.navigation.addItem(item)
            if index == self._current:
                self.navigation.setCurrentItem(item)
        self.navigation.blockSignals(False)

    def _refresh_actions(self) -> None:
        tb, doc = self._toolbar, self._doc
        has_project = self._root() is not None
        on, chosen = doc is not None, doc is not None and self._current >= 0
        for action_id in ("file.new", "file.open"):
            tb.action(action_id).setEnabled(has_project)
        for action_id in ("file.save", "menu.preview"):
            tb.action(action_id).setEnabled(on)
        for action_id in ("element.duplicate", "element.up", "element.down", "element.delete"):
            tb.action(action_id).setEnabled(chosen)
        tb.action("edit.undo").setEnabled(bool(doc and doc.can_undo))
        tb.action("edit.redo").setEnabled(bool(doc and doc.can_redo))
        self.palette.setEnabled(on)
        if doc is None:
            self._status.set_field("menu", "")
            self._status.set_field("problems", "")
            return
        mark = " •" if doc.modified else ""
        self._status.set_field("menu", f"menus/{doc.name}.json{mark}")
        problems = doc.problems()
        self._status.set_field("problems", translate("ScreenEd", "No problem") if not problems
                               else translate("ScreenEd", "{n} problem(s)").format(n=len(problems)))
        self._status._fields["problems"].setToolTip("\n".join(problems))

    # ── Sélection et édition ──────────────────────────────────────────────

    @property
    def current(self) -> int:
        """Élément choisi (-1 : le menu)."""
        return self._current

    def select(self, index: int) -> None:
        """Choisit l'élément ``index`` (-1 : le menu)."""
        if self._doc is None:
            return
        self._current = index if 0 <= index < len(self._doc.elements) else -1
        self.canvas.set_current(self._current)
        self._show_inspector()
        self._fill_navigation()
        self._refresh_actions()

    def _changed(self, select: int | None = None) -> None:
        if select is not None:
            self._current = select
        self.refresh()

    def add_element(self, kind: str, **props) -> int | None:
        """Ajoute un élément (palette) après l'élément choisi ; le choisit."""
        if self._doc is None:
            return None
        index = self._doc.add_element(kind, self._current if self._current >= 0 else None,
                                      **props)
        self._changed(index)
        return index

    def remove_element(self) -> None:
        """Supprime l'élément choisi."""
        if self._doc is not None and self._current >= 0:
            self._doc.remove_element(self._current)
            self._changed(-1)

    def duplicate_element(self) -> None:
        """Copie l'élément choisi."""
        if self._doc is not None and self._current >= 0:
            self._changed(self._doc.duplicate_element(self._current))

    def move_element(self, delta: int) -> None:
        """Monte ou descend l'élément choisi dans la colonne."""
        if self._doc is not None and self._current >= 0:
            self._changed(self._doc.move_element(self._current, delta))

    def move_in_navigation(self, delta: int) -> None:
        """Avance ou recule l'élément choisi dans l'ordre de navigation."""
        if self._doc is not None and self._current >= 0:
            self._doc.move_in_navigation(self._current, delta)
            self._changed()

    def set_property(self, key: str, value: Any, index: int | None = None) -> None:
        """Change un réglage de l'élément ``index`` (défaut : le choisi ; -1 : le menu)."""
        doc = self._doc
        if doc is None:
            return
        index = self._current if index is None else index
        if index < 0:
            self._set_menu(key, value)
        else:
            if key == "anchor" and value is None:          # retour dans la colonne
                for k in ("anchor", "x", "y"):
                    doc.set_element(index, k, None)
            else:
                doc.set_element(index, key, value)
        self._changed()

    def _set_menu(self, key: str, value: Any) -> None:
        doc = self._doc
        if "." not in key:
            doc.set_menu(key, value, keep_none=key == "opaque")
            return
        outer, inner = key.split(".", 1)
        current = doc.data.get(outer)
        group = dict(current) if isinstance(current, dict) else (
            {"color": current} if outer == "background" and current else {})
        if value is None:
            group.pop(inner, None)
        else:
            group[inner] = value
        doc.set_menu(outer, group or None)

    def _on_inspector(self, index: int, key: str, value: Any) -> None:
        self.set_property(key, value, index)

    def _on_moved(self, index: int, anchor: str, x: float, y: float) -> None:
        if self._doc is not None:
            self._doc.set_position(index, anchor, x, y, merge=True)
            self.canvas.relayout()

    def _on_drag_finished(self) -> None:
        if self._doc is not None:
            self._doc.end_merge()
            self.refresh()

    def _on_navigation_row(self, row: int) -> None:
        item = self.navigation.item(row)
        if item is not None:
            self.select(item.data(Qt.ItemDataRole.UserRole))

    # ── Aperçu dans le jeu ────────────────────────────────────────────────

    def preview_in_game(self) -> bool:
        """Enregistre le menu et lance le jeu sur lui."""
        if self._doc is None:
            return False
        if self._doc.modified or not self._doc.path.is_file():
            self.save_document()
        window = self.window()
        controller = getattr(window, "play_controller", None)
        if controller is None or not controller.play(menu=self._doc.name):
            QMessageBox.warning(self, translate("ScreenEd", "Preview in the game"), translate(
                "ScreenEd", "Cannot run the game: main.py is missing from the project."))
            return False
        return True

    # ── Commandes standard (BaseEditorTab) ────────────────────────────────

    def _on_new_menu(self) -> None:
        if self._root() is None:
            return
        title = translate("ScreenEd", "New menu")
        name, ok = QInputDialog.getText(self, title, translate(
            "ScreenEd", "Menu name (letters, digits, - and _):"))
        if ok and name.strip() and not self.new_menu(name):
            QMessageBox.information(self, title, translate(
                "ScreenEd", "Invalid name, or a menu with this name already exists."))

    def open_document(self) -> None:
        """Ouvre un menu (liste)."""
        root = self._root()
        if root is None:
            return
        names = menu_names(root)
        name, ok = QInputDialog.getItem(self, translate("ScreenEd", "Open menu"),
                                        translate("ScreenEd", "Menu:"), names, 0, False)
        if ok and name:
            self.open_menu(name)

    def save_document(self) -> None:
        """Écrit ``menus/<nom>.json``."""
        if self._doc is None:
            return
        try:
            self._doc.save()
        except OSError as e:
            QMessageBox.critical(self, translate("ScreenEd", "Error"),
                                 translate("ScreenEd", "Could not save:\n{error}").format(error=e))
        self._fill_menus()
        self._refresh_actions()

    def save_document_as(self) -> None:
        """Enregistre le menu sous un autre nom (un autre fichier de ``menus/``)."""
        if self._doc is None:
            return
        name, ok = QInputDialog.getText(self, translate("ScreenEd", "Save as"),
                                        translate("ScreenEd", "Menu name:"), text=self._doc.name)
        if not ok or not NAME_PATTERN.match(name.strip()):
            return
        self._doc.name = name.strip()
        self.save_document()

    def has_unsaved_changes(self) -> bool:
        """Le menu a-t-il des modifications non enregistrées ?"""
        return self._doc is not None and self._doc.modified

    def undo_edit(self) -> None:
        """Annule la dernière modification."""
        if self._doc is not None and self._doc.undo():
            self.refresh()

    def redo_edit(self) -> None:
        """Rétablit la dernière modification annulée."""
        if self._doc is not None and self._doc.redo():
            self.refresh()

    def reveal(self, path, ref: tuple = ()) -> bool:
        """Ouvre le menu du fichier ``path`` (``menus/<nom>.json``) ; ``ref``
        ``("element", index)`` y choisit l'élément."""
        name = Path(path).stem
        if (self._doc is None or self._doc.name != name) and not self.open_menu(name):
            return False
        if len(ref) == 2 and ref[0] == "element":
            self.select(ref[1])
        return True

    def maybe_save(self) -> bool:
        """Menu modifié : propose de l'enregistrer. ``False`` = annulé."""
        if not self.has_unsaved_changes():
            return True
        choice = self.ask_save_changes(self._doc.name)
        if choice == "cancel":
            return False
        if choice == "save":
            self.save_document()
            return not self.has_unsaved_changes()
        return True

    def can_close(self) -> bool:
        """Voir :meth:`maybe_save`."""
        return self.maybe_save()

    def can_leave_project(self) -> bool:
        """Voir :meth:`maybe_save`."""
        return self.maybe_save()


def menus_actions(element: dict) -> list[dict]:
    """Actions d'un bouton, en liste."""
    action = element.get("action")
    items = action if isinstance(action, list) else [action] if action else []
    return [a for a in items if isinstance(a, dict)]
