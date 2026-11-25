"""
orvyx/editor/ui/tabs/scene_editor/hierarchy_panel.py

Panneau Hiérarchie de SceneEd.
Affiche l'arbre des entités de la scène courante.

Fonctionnalités :
  - Arbre QTreeWidget avec icônes visibilité / verrou
  - Ajout / suppression / duplication d'entité
  - Renommage inline (double-clic ou F2)
  - Drag-and-drop pour re-parenter
  - Filtrage par nom (barre de recherche)
  - Sync bidirectionnelle avec SceneEditorTab
"""

from __future__ import annotations

import qtawesome as qta

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QTreeWidget, QTreeWidgetItem, QLineEdit,
    QToolButton, QLabel, QMenu, QAbstractItemView,
)
from PySide6.QtGui import QKeySequence, QShortcut, QColor
from PySide6.QtCore import Qt, QSize, Signal

from orvyx.editor.ui.tabs.scene_editor.scene_document import (
    SceneDocument, EntityData,
)
from orvyx.editor.ui.theme import get_editor_theme, icon_color, is_dark_theme


# ── Colonnes ──────────────────────────────────────────────────────────────────
COL_NAME    = 0
COL_VIS     = 1
COL_LOCK    = 2


# ══════════════════════════════════════════════════════════════════════════════
#  HierarchyPanel
# ══════════════════════════════════════════════════════════════════════════════

class HierarchyPanel(QWidget):
    """
    Panneau latéral gauche de SceneEd.

    Signaux émis vers SceneEditorTab :
        entity_selected(uid | None)
        entity_renamed(uid, new_name)
        entity_visibility_toggled(uid)
        entity_lock_toggled(uid)
        add_entity_requested()
        remove_entity_requested(uid)
        duplicate_entity_requested(uid)
        reparent_requested(uid, new_parent_uid | None)
    """

    entity_selected           = Signal(object)   # uid str | None
    entity_renamed            = Signal(str, str)  # uid, new_name
    entity_visibility_toggled = Signal(str)
    entity_lock_toggled       = Signal(str)
    add_entity_requested      = Signal()
    remove_entity_requested   = Signal(str)
    duplicate_entity_requested= Signal(str)
    reparent_requested        = Signal(str, object)  # uid, parent_uid | None

    def __init__(self, i18n, theme_name: str = "dark", parent=None) -> None:
        super().__init__(parent)
        self.i18n        = i18n
        self._theme_name = theme_name
        self._doc:  SceneDocument | None = None
        self._selected_uid: str | None   = None
        self._filter: str                = ""
        self._block_signals: bool        = False   # évite les boucles de sync

        self._setup_ui()
        self._setup_shortcuts()
        self.apply_theme(theme_name)

    # ──────────────────────────────────────────────────────────────────────────
    #  i18n
    # ──────────────────────────────────────────────────────────────────────────

    def _t(self, key: str) -> str:
        return self.i18n.t(key)

    # ──────────────────────────────────────────────────────────────────────────
    #  Construction UI
    # ──────────────────────────────────────────────────────────────────────────

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_header())
        root.addWidget(self._build_search())
        root.addWidget(self._build_tree(), 1)

    def _build_header(self) -> QWidget:
        bar = QWidget()
        self._header = bar
        bar.setFixedHeight(30)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(8, 0, 4, 0)
        lay.setSpacing(4)

        lbl = QLabel(self._t("sceneed.hierarchy.title"))
        self._lbl_title = lbl
        lay.addWidget(lbl)
        lay.addStretch()

        color = icon_color(self._theme_name)

        self._btn_add = QToolButton()
        self._btn_add.setIcon(qta.icon("fa5s.plus", color=color))
        self._btn_add.setIconSize(QSize(12, 12))
        self._btn_add.setFixedSize(22, 22)
        self._btn_add.setToolTip(self._t("sceneed.toolbar.add_entity"))
        self._btn_add.clicked.connect(self.add_entity_requested.emit)
        lay.addWidget(self._btn_add)

        return bar

    def _build_search(self) -> QWidget:
        container = QWidget()
        self._search_bar = container
        lay = QHBoxLayout(container)
        lay.setContentsMargins(4, 3, 4, 3)
        lay.setSpacing(0)

        self._search = QLineEdit()
        self._search.setPlaceholderText(self._t("sceneed.hierarchy.search"))
        self._search.setClearButtonEnabled(True)
        self._search.setFixedHeight(24)
        self._search.textChanged.connect(self._on_filter_changed)
        lay.addWidget(self._search)

        return container

    def _build_tree(self) -> QTreeWidget:
        tree = QTreeWidget()
        self._tree = tree

        tree.setColumnCount(3)
        tree.setHeaderHidden(True)
        tree.setColumnWidth(COL_NAME, 140)
        tree.setColumnWidth(COL_VIS,   20)
        tree.setColumnWidth(COL_LOCK,  20)

        tree.setIndentation(14)
        tree.setAnimated(True)
        tree.setExpandsOnDoubleClick(False)
        tree.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        tree.setDefaultDropAction(Qt.DropAction.MoveAction)
        tree.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)

        tree.itemSelectionChanged.connect(self._on_selection_changed)
        tree.itemDoubleClicked.connect(self._on_double_click)
        tree.itemChanged.connect(self._on_item_changed)
        tree.customContextMenuRequested.connect(self._on_context_menu)
        tree.model().rowsMoved.connect(self._on_rows_moved)

        return tree

    # ──────────────────────────────────────────────────────────────────────────
    #  Thème
    # ──────────────────────────────────────────────────────────────────────────

    def apply_theme(self, theme_name: str) -> None:
        self._theme_name = theme_name
        color = icon_color(theme_name)
        et    = get_editor_theme(theme_name)
        app_t = et["app"]
        ed_t  = et["editor"]

        self._btn_add.setIcon(qta.icon("fa5s.plus", color=color))

        btn_style = (
            f"QToolButton {{ background: transparent; border: none; border-radius: 3px; }}"
            f"QToolButton:hover {{ background: {app_t['hover']}; }}"
        )
        self._btn_add.setStyleSheet(btn_style)

        self._lbl_title.setStyleSheet(
            f"font-size: 10px; font-weight: bold; color: {app_t['fg_dim']}; "
            f"background: transparent;"
        )

        self.setStyleSheet(f"""
            QWidget#hierarchy_header {{
                background: {app_t['surface']};
                border-bottom: 1px solid {app_t['border']};
            }}
            QWidget#hierarchy_search {{
                background: {app_t['surface']};
                border-bottom: 1px solid {app_t['border']};
            }}
            QLineEdit {{
                background: {ed_t['bg']}; color: {ed_t['fg']};
                border: 1px solid {app_t['border']}; border-radius: 3px;
                padding: 0 4px; font-size: 11px;
            }}
            QTreeWidget {{
                background: {app_t['bg']}; color: {ed_t['fg']};
                border: none; outline: none;
            }}
            QTreeWidget::item {{
                padding: 2px 4px; color: {ed_t['fg']};
            }}
            QTreeWidget::item:selected {{
                background: {app_t['checked']}; color: {ed_t['fg']};
            }}
            QTreeWidget::item:hover {{
                background: {app_t['hover']};
            }}
            QScrollArea {{ background: {app_t['bg']}; border: none; }}
        """)

    def _refresh_icons(self) -> None:
        """Met à jour les icônes visibilité/verrou de tous les items."""
        def walk(item: QTreeWidgetItem) -> None:
            uid = item.data(COL_NAME, Qt.ItemDataRole.UserRole)
            if uid and self._doc:
                entity = self._doc.find_entity(uid)
                if entity:
                    self._set_item_icons(item, entity)
            for i in range(item.childCount()):
                walk(item.child(i))

        root = self._tree.invisibleRootItem()
        for i in range(root.childCount()):
            walk(root.child(i))

    # ──────────────────────────────────────────────────────────────────────────
    #  API publique
    # ──────────────────────────────────────────────────────────────────────────

    def set_document(self, doc: SceneDocument | None) -> None:
        self._doc = doc
        self._rebuild_tree()

    def set_selected(self, uid: str | None) -> None:
        """Sélectionne l'item correspondant à uid (appelé depuis SceneEditorTab)."""
        self._block_signals = True
        self._selected_uid  = uid

        def walk(item: QTreeWidgetItem) -> bool:
            if item.data(COL_NAME, Qt.ItemDataRole.UserRole) == uid:
                self._tree.setCurrentItem(item)
                self._tree.scrollToItem(item)
                return True
            for i in range(item.childCount()):
                if walk(item.child(i)):
                    return True
            return False

        if uid is None:
            self._tree.clearSelection()
        else:
            root = self._tree.invisibleRootItem()
            for i in range(root.childCount()):
                if walk(root.child(i)):
                    break

        self._block_signals = False

    def refresh(self) -> None:
        """Re-synchronise l'arbre avec le document (après undo/redo etc.)."""
        self._rebuild_tree()
        if self._selected_uid:
            self.set_selected(self._selected_uid)

    # ──────────────────────────────────────────────────────────────────────────
    #  Construction de l'arbre
    # ──────────────────────────────────────────────────────────────────────────

    def _rebuild_tree(self) -> None:
        self._block_signals = True
        self._tree.clear()

        if self._doc is None:
            self._block_signals = False
            return

        for entity in self._doc.entities:
            if self._matches_filter(entity):
                item = self._make_item(entity)
                self._tree.addTopLevelItem(item)
                self._populate_children(item, entity)
                item.setExpanded(True)

        self._block_signals = False

    def _populate_children(self, parent_item: QTreeWidgetItem,
                            entity: EntityData) -> None:
        for child in entity.children:
            if self._matches_filter(child):
                child_item = self._make_item(child)
                parent_item.addChild(child_item)
                self._populate_children(child_item, child)
                child_item.setExpanded(True)

    def _make_item(self, entity: EntityData) -> QTreeWidgetItem:
        item = QTreeWidgetItem()
        item.setData(COL_NAME, Qt.ItemDataRole.UserRole, entity.uid)
        item.setText(COL_NAME, entity.name)
        item.setFlags(
            item.flags()
            | Qt.ItemFlag.ItemIsEditable
            | Qt.ItemFlag.ItemIsDragEnabled
            | Qt.ItemFlag.ItemIsDropEnabled
        )
        self._set_item_icons(item, entity)
        self._update_item_style(item, entity)
        return item

    def _set_item_icons(self, item: QTreeWidgetItem,
                         entity: EntityData) -> None:
        color = icon_color(self._theme_name)
        dim   = "#44445a" if is_dark_theme(self._theme_name) else "#aaaacc"

        vis_icon  = qta.icon("fa5s.eye",        color=color if entity.visible else dim)
        lock_icon = qta.icon("fa5s.lock",       color=color if entity.locked  else dim)
        item.setIcon(COL_VIS,  vis_icon)
        item.setIcon(COL_LOCK, lock_icon)

    def _update_item_style(self, item: QTreeWidgetItem,
                            entity: EntityData) -> None:
        """Grise les entités invisibles ou verrouillées."""
        is_dark = is_dark_theme(self._theme_name)
        if not entity.visible:
            fg = QColor("#44445a" if is_dark else "#aaaacc")
        elif entity.locked:
            fg = QColor("#7777aa" if is_dark else "#8888bb")
        else:
            fg = QColor("#ccccdd" if is_dark else "#222233")
        item.setForeground(COL_NAME, fg)

    # ──────────────────────────────────────────────────────────────────────────
    #  Filtrage
    # ──────────────────────────────────────────────────────────────────────────

    def _on_filter_changed(self, text: str) -> None:
        self._filter = text.lower().strip()
        self._rebuild_tree()

    def _matches_filter(self, entity: EntityData) -> bool:
        if not self._filter:
            return True
        if self._filter in entity.name.lower():
            return True
        # Un parent matche si un descendant matche
        return any(self._matches_filter(c) for c in entity.children)

    # ──────────────────────────────────────────────────────────────────────────
    #  Handlers QTreeWidget
    # ──────────────────────────────────────────────────────────────────────────

    def _on_selection_changed(self) -> None:
        if self._block_signals:
            return
        items = self._tree.selectedItems()
        if items:
            uid = items[0].data(COL_NAME, Qt.ItemDataRole.UserRole)
            self._selected_uid = uid
            self.entity_selected.emit(uid)
        else:
            self._selected_uid = None
            self.entity_selected.emit(None)

    def _on_double_click(self, item: QTreeWidgetItem, column: int) -> None:
        if column == COL_VIS:
            uid = item.data(COL_NAME, Qt.ItemDataRole.UserRole)
            if uid:
                self.entity_visibility_toggled.emit(uid)
                if self._doc:
                    entity = self._doc.find_entity(uid)
                    if entity:
                        entity.visible = not entity.visible
                        self._set_item_icons(item, entity)
                        self._update_item_style(item, entity)
        elif column == COL_LOCK:
            uid = item.data(COL_NAME, Qt.ItemDataRole.UserRole)
            if uid:
                self.entity_lock_toggled.emit(uid)
                if self._doc:
                    entity = self._doc.find_entity(uid)
                    if entity:
                        entity.locked = not entity.locked
                        self._set_item_icons(item, entity)
                        self._update_item_style(item, entity)
        else:
            # Renommage inline
            self._tree.editItem(item, COL_NAME)

    def _on_item_changed(self, item: QTreeWidgetItem, column: int) -> None:
        if self._block_signals or column != COL_NAME:
            return
        uid = item.data(COL_NAME, Qt.ItemDataRole.UserRole)
        if not uid:
            return
        new_name = item.text(COL_NAME).strip()
        if not new_name:
            # Empêche le nom vide
            if self._doc:
                entity = self._doc.find_entity(uid)
                if entity:
                    self._block_signals = True
                    item.setText(COL_NAME, entity.name)
                    self._block_signals = False
            return
        if self._doc:
            entity = self._doc.find_entity(uid)
            if entity and entity.name != new_name:
                entity.name = new_name
                self.entity_renamed.emit(uid, new_name)

    def _on_rows_moved(self, *_) -> None:
        """Détecte un drag-and-drop interne et émet reparent_requested."""
        if self._block_signals or self._doc is None:
            return

        def walk(parent_item: QTreeWidgetItem | None,
                 parent_uid: str | None) -> None:
            root = self._tree.invisibleRootItem() if parent_item is None else parent_item
            for i in range(root.childCount()):
                child_item = root.child(i)
                uid = child_item.data(COL_NAME, Qt.ItemDataRole.UserRole)
                if uid:
                    # Vérifie si le parent a changé dans le doc
                    self.reparent_requested.emit(uid, parent_uid)
                walk(child_item, uid)

        walk(None, None)

    # ──────────────────────────────────────────────────────────────────────────
    #  Menu contextuel
    # ──────────────────────────────────────────────────────────────────────────

    def _on_context_menu(self, pos) -> None:
        item = self._tree.itemAt(pos)
        uid  = item.data(COL_NAME, Qt.ItemDataRole.UserRole) if item else None

        menu = QMenu(self)
        is_dark = is_dark_theme(self._theme_name)
        menu.setStyleSheet(
            f"QMenu {{ background: {'#1e1e28' if is_dark else '#f0f0f4'}; "
            f"color: {'#ccccdd' if is_dark else '#222233'}; "
            f"border: 1px solid {'#2a2a36' if is_dark else '#c0c0cc'}; }}"
            f"QMenu::item:selected {{ background: {'#2d2d44' if is_dark else '#c8c8de'}; }}"
        )

        act_add = menu.addAction(
            qta.icon("fa5s.plus", color=icon_color(self._theme_name)),
            self._t("sceneed.hierarchy.ctx.add")
        )
        act_add.triggered.connect(self.add_entity_requested.emit)

        if uid:
            act_add_child = menu.addAction(
                qta.icon("fa5s.plus-circle", color=icon_color(self._theme_name)),
                self._t("sceneed.hierarchy.ctx.add_child")
            )
            act_add_child.triggered.connect(
                lambda: self._on_add_child(uid)
            )
            menu.addSeparator()

            act_rename = menu.addAction(
                qta.icon("fa5s.pen", color=icon_color(self._theme_name)),
                self._t("sceneed.hierarchy.ctx.rename")
            )
            act_rename.triggered.connect(lambda: self._tree.editItem(item, COL_NAME))

            act_dup = menu.addAction(
                qta.icon("fa5s.copy", color=icon_color(self._theme_name)),
                self._t("sceneed.hierarchy.ctx.duplicate")
            )
            act_dup.triggered.connect(lambda: self.duplicate_entity_requested.emit(uid))

            menu.addSeparator()

            act_del = menu.addAction(
                qta.icon("fa5s.trash", color="#cc4444"),
                self._t("sceneed.hierarchy.ctx.delete")
            )
            act_del.triggered.connect(lambda: self.remove_entity_requested.emit(uid))

        menu.exec(self._tree.viewport().mapToGlobal(pos))

    def _on_add_child(self, parent_uid: str) -> None:
        """Signale au tab d'ajouter une entité comme enfant."""
        # Le tab gère la logique ; on émet add_entity_requested
        # et on laisse SceneEditorTab utiliser parent_uid via _selected_uid
        self.entity_selected.emit(parent_uid)
        self.add_entity_requested.emit()

    # ──────────────────────────────────────────────────────────────────────────
    #  Raccourcis
    # ──────────────────────────────────────────────────────────────────────────

    def _setup_shortcuts(self) -> None:
        def _del():
            if self._selected_uid:
                self.remove_entity_requested.emit(self._selected_uid)

        def _dup():
            if self._selected_uid:
                self.duplicate_entity_requested.emit(self._selected_uid)

        def _rename():
            item = self._tree.currentItem()
            if item:
                self._tree.editItem(item, COL_NAME)

        pairs = [
            ("Delete", _del),
            ("Ctrl+D", _dup),
            ("F2",     _rename),
        ]
        for key, slot in pairs:
            sc = QShortcut(QKeySequence(key), self)
            sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            sc.activated.connect(slot)

    # ──────────────────────────────────────────────────────────────────────────
    #  Refresh i18n
    # ──────────────────────────────────────────────────────────────────────────

    def refresh_i18n(self) -> None:
        self._lbl_title.setText(self._t("sceneed.hierarchy.title"))
        self._search.setPlaceholderText(self._t("sceneed.hierarchy.search"))
        self._btn_add.setToolTip(self._t("sceneed.toolbar.add_entity"))