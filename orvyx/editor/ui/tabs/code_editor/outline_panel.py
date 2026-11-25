from __future__ import annotations
from orvyx.editor.i18n import translate

import ast

import qtawesome as qta
from PySide6.QtWidgets import (
    QTreeWidget, QTreeWidgetItem, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton,
)
from PySide6.QtCore import Signal, Qt
from PySide6.QtGui import QColor, QBrush

from orvyx.editor.ui.theme import get_outline_theme, icon_color


# ═══════════════════════════════════════════════════════════════════════
#  STRUCTURE DATA  (inchangé)
# ═══════════════════════════════════════════════════════════════════════

class OutlineItem:
    def __init__(self, name: str, type_: str, line: int,
                 decorators: list[str] | None = None):
        self.name       = name
        self.type       = type_
        self.line       = line
        self.decorators : list[str] = decorators or []
        self.children   : list[OutlineItem] = []

    def add_child(self, child: OutlineItem):
        self.children.append(child)


# ═══════════════════════════════════════════════════════════════════════
#  PARSER AST  (inchangé)
# ═══════════════════════════════════════════════════════════════════════

class PythonOutlineParser:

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
#  ARBRE INTERNE (ex-OutlinePanel)
# ═══════════════════════════════════════════════════════════════════════

class _OutlineTree(QTreeWidget):
    line_selected = Signal(int)

    _ICONS = {
        "class":          "🏛",
        "function":       "ƒ",
        "async_function": "⚡ƒ",
        "method":         "🔹",
        "async_method":   "⚡🔹",
        "constant":       "📌",
        "decorator":      "@",
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setHeaderHidden(True)
        self.setIndentation(14)
        self.setObjectName("outline_panel")
        self._theme = get_outline_theme("dark")
        self._apply_theme()
        self.itemClicked.connect(self._on_item_clicked)

    def apply_theme(self, theme_name: str) -> None:
        self._theme = get_outline_theme(theme_name)
        self._apply_theme()
        self._recolor(self.invisibleRootItem())

    def _apply_theme(self) -> None:
        t = self._theme
        self.setStyleSheet(f"""
            QTreeWidget {{
                background: {t['bg']};
                color: {t['fg']};
                border: none;
                outline: none;
            }}
            QTreeWidget::item:selected {{
                background: {t['select_bg']};
                color: {t['fg']};
            }}
            QTreeWidget::item:hover {{
                background: {t['select_bg']};
            }}
        """)

    def _recolor(self, parent: QTreeWidgetItem) -> None:
        for i in range(parent.childCount()):
            item = parent.child(i)
            kind = item.data(0, Qt.ItemDataRole.UserRole)
            if kind:
                item.setForeground(0, QBrush(QColor(self._color_for(kind))))
            self._recolor(item)

    def _color_for(self, kind: str) -> str:
        t = self._theme
        return {
            "class":          t["class_fg"],
            "function":       t["function_fg"],
            "async_function": t["async_fg"],
            "method":         t["method_fg"],
            "async_method":   t["async_fg"],
            "constant":       t["constant_fg"],
            "decorator":      t["decorator_fg"],
        }.get(kind, t["fg"])

    def update_outline(self, code: str):
        self.clear()
        for item in PythonOutlineParser.parse(code):
            self.addTopLevelItem(self._create_item(item))
        self.expandAll()

    def clear_outline(self): self.clear()

    def _create_item(self, item: OutlineItem) -> QTreeWidgetItem:
        tree_item = QTreeWidgetItem([self._format_label(item)])
        tree_item.setData(0, Qt.ItemDataRole.UserRole + 1, item.line)
        tree_item.setData(0, Qt.ItemDataRole.UserRole,     item.type)
        tree_item.setForeground(0, QBrush(QColor(self._color_for(item.type))))

        for dec in item.decorators:
            dec_item = QTreeWidgetItem([f"@ {dec}"])
            dec_item.setData(0, Qt.ItemDataRole.UserRole, "decorator")
            dec_item.setForeground(0, QBrush(QColor(self._theme["decorator_fg"])))
            f = dec_item.font(0)
            f.setItalic(True)
            dec_item.setFont(0, f)
            tree_item.addChild(dec_item)

        for child in item.children:
            tree_item.addChild(self._create_item(child))

        return tree_item

    def _format_label(self, item: OutlineItem) -> str:
        icon = self._ICONS.get(item.type, "•")
        if item.type in ("function", "async_function", "method", "async_method"):
            return f"{icon} {item.name}()"
        return f"{icon} {item.name}"

    def _on_item_clicked(self, item: QTreeWidgetItem):
        line = item.data(0, Qt.ItemDataRole.UserRole + 1)
        if line:
            self.line_selected.emit(line)


# ═══════════════════════════════════════════════════════════════════════
#  PANEL COMPOSITE (en-tête + arbre)
# ═══════════════════════════════════════════════════════════════════════

class OutlinePanel(QWidget):
    """
    Panel composite : barre de titre (titre + flèche + croix) + arbre outline.
    Conserve la même API publique que l'ancien OutlinePanel(QTreeWidget) :
    update_outline(), clear_outline(), apply_theme(), line_selected signal.
    """

    line_selected     = Signal(int)
    close_requested   = Signal()   # croix → fermeture complète
    shrink_requested  = Signal()   # flèche → rétrécissement

    def __init__(self, app, parent=None):
        super().__init__(parent)
        self.app  = app
        self.i18n = app.i18n

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # ── En-tête ───────────────────────────────────────────────
        self._header = QWidget()
        self._header.setFixedHeight(28)
        h_lo = QHBoxLayout(self._header)
        h_lo.setContentsMargins(8, 0, 4, 0)
        h_lo.setSpacing(2)

        self._title_label = QLabel(translate("CodEd", "File structure"))
        self._title_label.setStyleSheet("font-size: 11px; font-weight: 600;")

        self._shrink_btn = QPushButton()
        self._shrink_btn.setFixedSize(22, 22)
        self._shrink_btn.setObjectName("icon_btn")
        self._shrink_btn.setToolTip(translate("CodEd", "Shrink panel"))
        self._shrink_btn.clicked.connect(self.shrink_requested.emit)

        self._close_btn = QPushButton()
        self._close_btn.setFixedSize(22, 22)
        self._close_btn.setObjectName("icon_btn")
        self._close_btn.setToolTip(translate("CodEd", "Close panel"))
        self._close_btn.clicked.connect(self.close_requested.emit)

        h_lo.addWidget(self._title_label)
        h_lo.addStretch()
        h_lo.addWidget(self._shrink_btn)
        h_lo.addWidget(self._close_btn)

        # ── Arbre ─────────────────────────────────────────────────
        self._tree = _OutlineTree()
        self._tree.line_selected.connect(self.line_selected.emit)

        layout.addWidget(self._header)
        layout.addWidget(self._tree)

        self._theme_name = "dark"
        self.apply_theme(self._theme_name)

    # ── API forwardée vers l'arbre ───────────────────────────────────

    def update_outline(self, code: str):
        self._tree.update_outline(code)

    def clear_outline(self):
        self._tree.clear_outline()

    # ── Thème ─────────────────────────────────────────────────────────

    def apply_theme(self, theme_name: str) -> None:
        self._theme_name = theme_name
        self._tree.apply_theme(theme_name)
        t = get_outline_theme(theme_name)
        color = icon_color(theme_name)

        self._header.setStyleSheet(f"background: {t['bg']}; border-bottom: 1px solid {t['fg_dim']};")
        self._title_label.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {t['fg_dim']};")

        for btn in (self._shrink_btn, self._close_btn):
            btn.setStyleSheet("")

        self._shrink_btn.setIcon(qta.icon("fa5s.chevron-left", color=color))
        self._close_btn.setIcon(qta.icon("fa5s.times", color=color))

    def retranslate(self) -> None:
        self._title_label.setText(translate("CodEd", "File structure"))
        self._shrink_btn.setToolTip(translate("CodEd", "Shrink panel"))
        self._close_btn.setToolTip(translate("CodEd", "Close panel"))