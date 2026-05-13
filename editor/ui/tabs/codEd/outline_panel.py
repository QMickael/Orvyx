from __future__ import annotations

import ast
from typing import List

from PyQt6.QtWidgets import QTreeWidget, QTreeWidgetItem
from PyQt6.QtCore import pyqtSignal


# ═══════════════════════════════════════════════════════════════════════
#  STRUCTURE DATA
# ═══════════════════════════════════════════════════════════════════════

class OutlineItem:
    def __init__(self, name: str, type_: str, line: int):
        self.name = name
        self.type = type_
        self.line = line
        self.children: List["OutlineItem"] = []

    def add_child(self, child: "OutlineItem"):
        self.children.append(child)


# ═══════════════════════════════════════════════════════════════════════
#  PARSER AST
# ═══════════════════════════════════════════════════════════════════════

class PythonOutlineParser:

    @staticmethod
    def parse(code: str) -> List[OutlineItem]:
        try:
            tree = ast.parse(code)
        except Exception:
            return []

        items: List[OutlineItem] = []

        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                cls = OutlineItem(node.name, "class", node.lineno)

                for sub in node.body:
                    if isinstance(sub, ast.FunctionDef):
                        method = OutlineItem(sub.name, "method", sub.lineno)
                        cls.add_child(method)

                items.append(cls)

            elif isinstance(node, ast.FunctionDef):
                fn = OutlineItem(node.name, "function", node.lineno)
                items.append(fn)

        return items


# ═══════════════════════════════════════════════════════════════════════
#  WIDGET OUTLINE
# ═══════════════════════════════════════════════════════════════════════

class OutlinePanel(QTreeWidget):
    """
    Panel affichant classes / fonctions.
    Signal: line_selected(int)
    """

    line_selected = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setHeaderHidden(True)
        self.setIndentation(14)

        self.itemClicked.connect(self._on_item_clicked)

    # ──────────────────────────────────────────────────────────────────

    def update_outline(self, code: str):
        self.clear()

        items = PythonOutlineParser.parse(code)

        for item in items:
            root = self._create_item(item)
            self.addTopLevelItem(root)

        self.expandAll()

    # ──────────────────────────────────────────────────────────────────

    def _create_item(self, item: OutlineItem) -> QTreeWidgetItem:
        label = self._format_label(item)

        tree_item = QTreeWidgetItem([label])
        tree_item.setData(0, 1, item.line)

        for child in item.children:
            tree_item.addChild(self._create_item(child))

        return tree_item

    def _format_label(self, item: OutlineItem) -> str:
        if item.type == "class":
            return f"🏛 {item.name}"
        elif item.type == "method":
            return f"🔹 {item.name}()"
        else:
            return f"ƒ {item.name}()"

    # ──────────────────────────────────────────────────────────────────

    def _on_item_clicked(self, item: QTreeWidgetItem):
        line = item.data(0, 1)
        if line:
            self.line_selected.emit(line)