"""
outline_panel.py — Panneau « Structure du fichier » de CodEd (panneau ancrable
commun) : classes, fonctions, méthodes et constantes du fichier Python affiché.
Un clic va à la ligne. Icônes et couleurs : rôles du ThemeManager.
"""
from __future__ import annotations

import ast

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QBrush
from PySide6.QtWidgets import QTreeWidget, QTreeWidgetItem

from orvyx.editor.i18n import QT_TRANSLATE_NOOP
from orvyx.editor.ui.common.dock import OrvyxDockWidget
from orvyx.editor.ui.common.theme_manager import ThemeManager


# ═══════════════════════════════════════════════════════════════════════
#  STRUCTURE DATA  (inchangé)
# ═══════════════════════════════════════════════════════════════════════

class OutlineItem:
    """Élément de la structure : classe, fonction, méthode ou constante.

    Args:
        name: nom affiché.
        type_: ``class``, ``function``, ``async_function``, ``method``,
            ``async_method`` ou ``constant``.
        line: ligne de la définition (1-based).
        decorators: noms des décorateurs.
    """
    def __init__(self, name: str, type_: str, line: int,
                 decorators: list[str] | None = None):
        self.name       = name
        self.type       = type_
        self.line       = line
        self.decorators : list[str] = decorators or []
        self.children   : list[OutlineItem] = []

    def add_child(self, child: OutlineItem):
        """Ajoute un élément enfant (méthode d'une classe)."""
        self.children.append(child)


# ═══════════════════════════════════════════════════════════════════════
#  PARSER AST  (inchangé)
# ═══════════════════════════════════════════════════════════════════════

class PythonOutlineParser:
    """Structure d'un fichier Python, lue avec ``ast`` (sans l'exécuter)."""

    @staticmethod
    def _decorators(node: ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef) -> list[str]:
        names = []
        for d in node.decorator_list:
            if isinstance(d, ast.Name):
                names.append(d.id)
            elif isinstance(d, ast.Attribute):
                names.append(f"{d.value.id}.{d.attr}"
                             if isinstance(d.value, ast.Name) else d.attr)
            elif isinstance(d, ast.Call):
                func = d.func
                if isinstance(func, ast.Name):
                    names.append(func.id)
                elif isinstance(func, ast.Attribute):
                    names.append(func.attr)
        return names

    @staticmethod
    def _is_constant(node: ast.Assign | ast.AnnAssign) -> bool:
        if isinstance(node, ast.Assign):
            return any(
                isinstance(t, ast.Name) and t.id.isupper()
                for t in node.targets
            )
        if isinstance(node, ast.AnnAssign):
            return isinstance(node.target, ast.Name) and node.target.id.isupper()
        return False

    @classmethod
    def parse(cls, code: str) -> list[OutlineItem]:
        """Éléments de premier niveau de ``code`` (méthodes en enfants des classes).

        Code invalide : liste vide.
        """
        try:
            tree = ast.parse(code)
        except Exception:
            return []

        items: list[OutlineItem] = []

        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                decs = cls._decorators(node)
                item = OutlineItem(node.name, "class", node.lineno, decs)
                for sub in node.body:
                    if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        sub_decs = cls._decorators(sub)
                        kind     = "async_method" if isinstance(sub, ast.AsyncFunctionDef) else "method"
                        item.add_child(OutlineItem(sub.name, kind, sub.lineno, sub_decs))
                items.append(item)

            elif isinstance(node, ast.FunctionDef):
                decs = cls._decorators(node)
                items.append(OutlineItem(node.name, "function", node.lineno, decs))

            elif isinstance(node, ast.AsyncFunctionDef):
                decs = cls._decorators(node)
                items.append(OutlineItem(node.name, "async_function", node.lineno, decs))

            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                if cls._is_constant(node):
                    if isinstance(node, ast.Assign):
                        for t in node.targets:
                            if isinstance(t, ast.Name):
                                items.append(OutlineItem(t.id, "constant", node.lineno))
                    else:
                        if isinstance(node.target, ast.Name):
                            items.append(OutlineItem(node.target.id, "constant", node.lineno))

        return items


# ═══════════════════════════════════════════════════════════════════════
#  ARBRE
# ═══════════════════════════════════════════════════════════════════════

#: Type d'élément → (icône, rôle de couleur)
KINDS = {
    "class":          ("outline.class",     "symbol.class"),
    "function":       ("outline.function",  "symbol.function"),
    "async_function": ("outline.async",     "symbol.async"),
    "method":         ("outline.method",    "symbol.method"),
    "async_method":   ("outline.async",     "symbol.async"),
    "constant":       ("outline.constant",  "symbol.constant"),
    "decorator":      ("outline.decorator", "symbol.decorator"),
}

KIND_ROLE = Qt.ItemDataRole.UserRole
LINE_ROLE = Qt.ItemDataRole.UserRole + 1


class _OutlineTree(QTreeWidget):
    line_selected = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setHeaderHidden(True)
        self.setIndentation(14)
        self.setObjectName("outline_panel")
        self.itemClicked.connect(self._on_item_clicked)
        self.apply_theme()

    def apply_theme(self, theme_name: str | None = None) -> None:
        t = ThemeManager.instance()
        self.setStyleSheet(f"""
            QTreeWidget {{
                background: {t.get_css("window.bg")}; color: {t.get_css("text")};
                border: none; outline: none;
            }}
            QTreeWidget::item {{ padding: 1px 0; }}
            QTreeWidget::item:hover {{ background: {t.get_css("surface.hover")}; }}
            QTreeWidget::item:selected {{ background: {t.get_css("accent.soft")}; color: {t.get_css("text")}; }}
        """)
        self._restyle(self.invisibleRootItem())

    def _style_item(self, item: QTreeWidgetItem) -> None:
        kind = item.data(0, KIND_ROLE)
        if kind not in KINDS:
            return
        icon, role = KINDS[kind]
        t = ThemeManager.instance()
        item.setIcon(0, t.get_icon(icon, role))
        item.setForeground(0, QBrush(t.get_color(role)))

    def _restyle(self, parent: QTreeWidgetItem) -> None:
        for i in range(parent.childCount()):
            item = parent.child(i)
            self._style_item(item)
            self._restyle(item)

    def update_outline(self, code: str):
        self.clear()
        for item in PythonOutlineParser.parse(code):
            self.addTopLevelItem(self._create_item(item))
        self.expandAll()

    def clear_outline(self):
        self.clear()

    def _create_item(self, item: OutlineItem) -> QTreeWidgetItem:
        callable_ = item.type in ("function", "async_function", "method", "async_method")
        tree_item = QTreeWidgetItem([f"{item.name}()" if callable_ else item.name])
        tree_item.setData(0, LINE_ROLE, item.line)
        tree_item.setData(0, KIND_ROLE, item.type)
        self._style_item(tree_item)

        for dec in item.decorators:
            dec_item = QTreeWidgetItem([dec])
            dec_item.setData(0, KIND_ROLE, "decorator")
            dec_item.setData(0, LINE_ROLE, item.line)
            f = dec_item.font(0)
            f.setItalic(True)
            dec_item.setFont(0, f)
            self._style_item(dec_item)
            tree_item.addChild(dec_item)

        for child in item.children:
            tree_item.addChild(self._create_item(child))
        return tree_item

    def _on_item_clicked(self, item: QTreeWidgetItem):
        line = item.data(0, LINE_ROLE)
        if line:
            self.line_selected.emit(line)


# ═══════════════════════════════════════════════════════════════════════
#  PANNEAU
# ═══════════════════════════════════════════════════════════════════════

class OutlinePanel(OrvyxDockWidget):
    """Panneau « Structure du fichier ». Signal ``line_selected(ligne)`` (1-based)."""

    line_selected = Signal(int)

    def __init__(self, app=None, parent=None):
        self._tree: _OutlineTree | None = None
        super().__init__("code.outline", QT_TRANSLATE_NOOP("CodEd", "File structure"), parent,
                         tr_context="CodEd", closable=True, floatable=True, movable=True)
        self._tree = _OutlineTree()
        self._tree.line_selected.connect(self.line_selected.emit)
        self.setWidget(self._tree)

    def update_outline(self, code: str):
        """Affiche la structure de ``code``."""
        self._tree.update_outline(code)

    def clear_outline(self):
        """Vide la structure (aucun fichier affiché)."""
        self._tree.clear_outline()

    def tree(self) -> _OutlineTree:
        """L'arbre de la structure (tests, inspection)."""
        return self._tree

    def _apply_theme(self) -> None:
        super()._apply_theme()
        if self._tree is not None:             # appelé par le constructeur parent
            self._tree.apply_theme()

    def apply_theme(self, theme_name: str | None = None) -> None:
        """Compatibilité : le panneau suit déjà le ThemeManager tout seul."""
        self._apply_theme()

    def retranslate(self) -> None:
        """Compatibilité : le panneau se retraduit tout seul."""
