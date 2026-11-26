"""
orvyx/editor/ui/tabs/code_editor/commands/actions.py

Barre d'outils et menus de CodEd. Ouvrir, enregistrer, annuler et rétablir
passent par les commandes de l'application (``app.commands``) ; les autres
actions appellent l'onglet. Les menus sont reconstruits à chaque traduction.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence

from orvyx.editor.i18n import QT_TRANSLATE_NOOP, translate
from orvyx.editor.ui.common.toolbar import OrvyxToolBar


def build_toolbar(tab) -> OrvyxToolBar:
    """Barre d'outils commune ; ses actions servent aussi aux menus."""
    tb = OrvyxToolBar("CodEd", tab._window)
    tb.setObjectName("code.toolbar")
    tb.add_action("file.new", QT_TRANSLATE_NOOP("CodEd", "New file"), "file.new",
                  tab._on_new, shortcut="Ctrl+N")
    cmd = tab.app.commands                  # ouvrir, enregistrer, annuler : commandes
    tb.add_action("file.open", QT_TRANSLATE_NOOP("CodEd", "Open file…"), "file.open",
                  cmd.slot("file.open", tab), shortcut="Ctrl+O")
    tb.add_action("file.save", QT_TRANSLATE_NOOP("CodEd", "Save"), "file.save",
                  cmd.slot("file.save", tab), shortcut="Ctrl+S")
    tb.add_separator()
    tb.add_action("edit.undo", QT_TRANSLATE_NOOP("CodEd", "Undo"), "edit.undo",
                  cmd.slot("edit.undo", tab), shortcut="Ctrl+Z")
    tb.add_action("edit.redo", QT_TRANSLATE_NOOP("CodEd", "Redo"), "edit.redo",
                  cmd.slot("edit.redo", tab), shortcut="Ctrl+Y")
    tb.add_separator()
    tb.add_action("edit.find", QT_TRANSLATE_NOOP("CodEd", "Find / Replace"), "edit.find",
                  tab._on_find, shortcut="Ctrl+F")
    tb.add_action("edit.format", QT_TRANSLATE_NOOP("CodEd", "Format file"), "edit.format",
                  tab.format_file_with_ruff, shortcut="Ctrl+Shift+F")
    tb.add_stretch()
    tb.add_action("view.outline", QT_TRANSLATE_NOOP("CodEd", "File structure"), "view.outline",
                  tab._toggle_outline, shortcut="Ctrl+Shift+O", checkable=True, checked=True)
    # Raccourcis valables dans tout l'onglet, pas seulement dans la barre
    for action_id in tb.action_ids():
        tab.addAction(tb.action(action_id))
    return tb


def _menu_action(tab, text: str, slot, shortcut: str | None = None) -> QAction:
    """Action de menu seule (absente de la barre d'outils)."""
    a = QAction(translate("CodEd", text), tab)
    if shortcut:
        a.setShortcut(QKeySequence(shortcut))
        a.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
    a.triggered.connect(slot)
    tab.addAction(a)
    tab._menu_actions.append(a)
    return a


def build_menu(tab) -> None:
    # Actions propres aux menus : recréées à chaque traduction
    """Menus Fichier, Édition et Vue de l'onglet (actions de menu recréées à chaque traduction)."""
    for a in getattr(tab, "_menu_actions", []):
        tab.removeAction(a)
        a.deleteLater()
    tab._menu_actions: list[QAction] = []
    tb, mb = tab._toolbar, tab.menu_bar

    fm = mb.addMenu(translate("CodEd", "File"))
    for action_id in ("file.new", "file.open", "file.save"):
        fm.addAction(tb.action(action_id))
    fm.addSeparator()
    fm.addAction(_menu_action(tab, QT_TRANSLATE_NOOP("CodEd", "Open folder…"),
                                   tab._on_open_folder, "Ctrl+K, Ctrl+O"))
    tab._act_close_folder = _menu_action(tab, QT_TRANSLATE_NOOP("CodEd", "Close folder"),
                                               tab._on_close_folder)
    fm.addAction(tab._act_close_folder)
    fm.addSeparator()
    fm.addAction(_menu_action(tab, QT_TRANSLATE_NOOP("CodEd", "Close tab"),
                                   tab._on_close_current, "Ctrl+W"))

    em = mb.addMenu(translate("CodEd", "Edit"))
    em.addAction(tb.action("edit.undo"))
    em.addAction(tb.action("edit.redo"))
    em.addSeparator()
    em.addAction(tb.action("edit.find"))
    em.addAction(tb.action("edit.format"))

    vm = mb.addMenu(translate("CodEd", "View"))
    vm.addAction(tab._explorer.toggleViewAction())
    vm.addAction(tb.action("view.outline"))
    tab._refresh_actions()
