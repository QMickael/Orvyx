"""
orvyx/editor/ui/dialogs/shortcuts_page.py

Page « Raccourcis clavier » des Préférences : chaque action inscrite au
:class:`~orvyx.editor.backend.shortcuts.ShortcutRegistry`, rangée par
éditeur, avec son raccourci. On choisit une ligne, on tape le nouveau
raccourci ; « Aucun » le retire, « Par défaut » remet celui d'origine. Un
raccourci déjà pris dans le même éditeur est signalé. Rien n'est écrit avant
« Enregistrer » (voir :meth:`value`).
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QHBoxLayout, QKeySequenceEdit, QLabel, QLineEdit, QPushButton, QTreeWidget,
    QTreeWidgetItem, QVBoxLayout, QWidget,
)

from orvyx.editor.backend.shortcuts import GLOBAL_GROUP, ShortcutRegistry, portable
from orvyx.editor.i18n import QT_TRANSLATE_NOOP, translate

ID_ROLE = Qt.ItemDataRole.UserRole
GLOBAL_LABEL = QT_TRANSLATE_NOOP("Settings", "All editors")


def native(sequence: str) -> str:
    """Raccourci tel qu'on l'affiche (``Ctrl+Maj+S`` sous Linux en français…)."""
    return QKeySequence(sequence).toString(QKeySequence.SequenceFormat.NativeText)


class ShortcutsPage(QWidget):
    """Liste des raccourcis, modifiables (copie de travail : :meth:`value`)."""

    def __init__(self, app, custom: dict[str, str], parent: QWidget | None = None):
        super().__init__(parent)
        self.app = app
        self.registry = ShortcutRegistry.instance()
        self._custom = dict(custom)
        self._items: dict[str, QTreeWidgetItem] = {}

        layout = QVBoxLayout(self)
        heading = QLabel(translate("Settings", "Keyboard shortcuts"))
        heading.setFont(app.theme.get_font("title"))
        layout.addWidget(heading)
        self.search = QLineEdit()
        self.search.setPlaceholderText(translate("Settings", "Search an action or a shortcut"))
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._filter)
        layout.addWidget(self.search)

        self.tree = QTreeWidget()
        self.tree.setColumnCount(2)
        self.tree.setHeaderLabels([translate("Settings", "Action"), translate("Settings", "Shortcut")])
        self.tree.setRootIsDecorated(True)
        self.tree.setUniformRowHeights(True)
        self.tree.currentItemChanged.connect(lambda *_: self._show_selected())
        layout.addWidget(self.tree, 1)

        row = QHBoxLayout()
        self.key_edit = QKeySequenceEdit()
        if hasattr(self.key_edit, "setMaximumSequenceLength"):          # Qt ≥ 6.5
            self.key_edit.setMaximumSequenceLength(1)
        self.key_edit.keySequenceChanged.connect(self._on_key_typed)
        self.clear_btn = QPushButton(translate("Settings", "None"))
        self.clear_btn.setToolTip(translate("Settings", "Remove the shortcut"))
        self.clear_btn.clicked.connect(lambda: self._set_selected(""))
        self.default_btn = QPushButton(translate("Settings", "Default"))
        self.default_btn.clicked.connect(self._reset_selected)
        row.addWidget(QLabel(translate("Settings", "New shortcut:")))
        row.addWidget(self.key_edit, 1)
        row.addWidget(self.clear_btn)
        row.addWidget(self.default_btn)
        layout.addLayout(row)
        self.conflict_label = QLabel()
        self.conflict_label.setWordWrap(True)
        self.conflict_label.setStyleSheet(f"color: {app.theme.get_css('danger')};")
        layout.addWidget(self.conflict_label)

        self._fill()
        self._show_selected()

    # ── Liste ─────────────────────────────────────────────────────────────

    def _fill(self) -> None:
        groups: dict[str, QTreeWidgetItem] = {}
        for entry in self.registry.entries():
            parent = groups.get(entry.group)
            if parent is None:
                label = translate("Settings", GLOBAL_LABEL) if entry.group == GLOBAL_GROUP else entry.group
                parent = QTreeWidgetItem(self.tree, [label])
                parent.setFlags(parent.flags() & ~Qt.ItemFlag.ItemIsSelectable)
                parent.setFirstColumnSpanned(True)
                groups[entry.group] = parent
            text = translate(entry.tr_context, entry.text).replace("&", "")
            item = QTreeWidgetItem(parent, [text, ""])
            item.setData(0, ID_ROLE, entry.id)
            self._items[entry.id] = item
        self.tree.expandAll()
        self.tree.resizeColumnToContents(0)
        self._refresh()

    def _refresh(self) -> None:
        """Raccourcis affichés, lignes changées en gras, conflits."""
        conflicts = self.registry.conflicts(self._custom)
        in_conflict = {i for ids in conflicts.values() for i in ids}
        for entry_id, item in self._items.items():
            item.setText(1, native(self.registry.shortcut(entry_id, self._custom)))
            font = item.font(0)
            font.setBold(entry_id in self._custom)
            item.setFont(0, font)
            item.setFont(1, font)
            color = self.app.theme.get_color("danger") if entry_id in in_conflict else None
            for col in (0, 1):
                if color is not None:
                    item.setForeground(col, color)
                else:
                    item.setData(col, Qt.ItemDataRole.ForegroundRole, None)
        self._show_conflict()

    def _filter(self, text: str) -> None:
        needle = text.strip().lower()
        for i in range(self.tree.topLevelItemCount()):
            group = self.tree.topLevelItem(i)
            visible = 0
            for j in range(group.childCount()):
                item = group.child(j)
                shown = not needle or needle in item.text(0).lower() or needle in item.text(1).lower()
                item.setHidden(not shown)
                visible += shown
            group.setHidden(visible == 0)

    # ── Ligne choisie ─────────────────────────────────────────────────────

    def selected_id(self) -> str | None:
        """Identifiant de l'action choisie (``None`` : aucune)."""
        item = self.tree.currentItem()
        return item.data(0, ID_ROLE) if item is not None else None

    def select(self, entry_id: str) -> None:
        """Choisit la ligne de ``entry_id``."""
        self.tree.setCurrentItem(self._items[entry_id])

    def _show_selected(self) -> None:
        entry_id = self.selected_id()
        for w in (self.key_edit, self.clear_btn, self.default_btn):
            w.setEnabled(entry_id is not None)
        self.key_edit.blockSignals(True)
        self.key_edit.setKeySequence(QKeySequence(self.registry.shortcut(entry_id, self._custom)
                                                  if entry_id else ""))
        self.key_edit.blockSignals(False)
        self._show_conflict()

    def _on_key_typed(self, sequence: QKeySequence) -> None:
        if not sequence.isEmpty():
            self._set_selected(portable(sequence))

    def _set_selected(self, sequence: str) -> None:
        entry_id = self.selected_id()
        if entry_id is not None:
            self.set_shortcut(entry_id, sequence)

    def _reset_selected(self) -> None:
        entry_id = self.selected_id()
        if entry_id is not None:
            self._custom.pop(entry_id, None)
            self._refresh()
            self._show_selected()

    def set_shortcut(self, entry_id: str, sequence: str) -> None:
        """Donne ``sequence`` (``""`` : aucun) à l'action ``entry_id``."""
        sequence = portable(sequence)
        if sequence == self.registry.entry(entry_id).default:
            self._custom.pop(entry_id, None)
        else:
            self._custom[entry_id] = sequence
        self._refresh()
        if entry_id == self.selected_id():
            self._show_selected()

    def _show_conflict(self) -> None:
        entry_id = self.selected_id()
        message = ""
        if entry_id is not None:
            key = self.registry.shortcut(entry_id, self._custom)
            others = [i for i in self.registry.conflicts(self._custom).get(key, []) if i != entry_id]
            if others:
                names = ", ".join(self._items[i].text(0) for i in others)
                message = translate("Settings", "{key} is also the shortcut of: {actions}").format(
                    key=native(key), actions=names)
        self.conflict_label.setText(message)

    # ── Valeur ────────────────────────────────────────────────────────────

    def value(self) -> dict[str, str]:
        """Raccourcis changés (``identifiant → raccourci`` ; ``""`` : aucun)."""
        return dict(self._custom)

    def set_value(self, custom: dict[str, str]) -> None:
        """Remplace les raccourcis changés (``{}`` : tous par défaut)."""
        self._custom = dict(custom)
        self._refresh()
        self._show_selected()
