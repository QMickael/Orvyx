"""
orvyx/editor/ui/tabs/scene_editor/hierarchy_panel.py

Panneau Hiérarchie de ScenEd (panneau ancrable commun) : l'arbre des entités.

  - Icônes visibilité / verrou : un clic les bascule
  - Ajout (en-tête, menu contextuel), ajout d'un enfant, duplication, suppression
  - Renommage inline (double-clic ou F2)
  - Glisser-déposer pour changer le parent ou l'ordre (``reparent_requested`` :
    l'onglet modifie la scène, puis l'arbre est reconstruit depuis la scène)
  - Filtrage par nom ; sélection multiple (Ctrl, Maj)
  - Vue groupée (bouton de l'en-tête, par défaut) : les entités par sorte
    (monde, bâtiments, unités, ressources, personnages, objets, autres), par
    camp quand il y en a plusieurs, et les séries de même nom (« Arbre 1 »,
    « Arbre 2 »…) réunies ; l'œil d'un groupe montre ou cache tout le groupe.
    Le glisser-déposer se fait dans la vue « ordre de la scène ».

Couleurs : rôles du ThemeManager ; textes : contexte « SceneEd ».
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from PySide6.QtCore import QItemSelectionModel, Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView, QHeaderView, QLineEdit, QMenu, QTreeWidget, QTreeWidgetItem,
    QVBoxLayout, QWidget,
)

from orvyx.core.scene import EntityData, SceneDocument
from orvyx.editor.i18n import QT_TRANSLATE_NOOP, translate
from orvyx.editor.ui.common.dock import OrvyxDockWidget
from orvyx.editor.ui.common.metrics import Metrics, Spacing

# ── Colonnes ──────────────────────────────────────────────────────────────────
COL_NAME = 0
COL_VIS  = 1
COL_LOCK = 2
ICON_COL_WIDTH = 24

UID_ROLE = Qt.ItemDataRole.UserRole
#: Clé d'un groupe (vue groupée), sur ses éléments.
GROUP_ROLE = Qt.ItemDataRole.UserRole + 1

# ── Vue groupée ───────────────────────────────────────────────────────────────
#: Sortes d'entités, dans l'ordre de l'arbre : clé, nom, icône, composants
#: (la première sorte dont l'entité a un composant l'emporte).
CATEGORIES: tuple[tuple[str, str, str, tuple[str, ...]], ...] = (
    ("buildings", QT_TRANSLATE_NOOP("SceneEd", "Buildings"), "group.buildings",
     ("Building", "Tower", "BuildSpot")),
    ("units", QT_TRANSLATE_NOOP("SceneEd", "Units"), "group.units", ("Unit",)),
    ("resources", QT_TRANSLATE_NOOP("SceneEd", "Resources"), "group.resources", ("Deposit",)),
    ("characters", QT_TRANSLATE_NOOP("SceneEd", "Characters"), "group.characters",
     ("PlayerController", "Brain", "Dialogue", "RaceDriver", "Health")),
    ("objects", QT_TRANSLATE_NOOP("SceneEd", "Objects"), "group.objects",
     ("Pickup", "Chest", "Lock", "Switch", "Pushable", "Spawner", "Mover", "RaceGate")),
    ("world", QT_TRANSLATE_NOOP("SceneEd", "World"), "group.world",
     ("Camera", "Ambience", "TilemapRenderer", "Camp", "AudioSource", "Parallax", "Light",
      "ParticleEmitter", "Wave", "Race")),
)
OTHER = ("other", QT_TRANSLATE_NOOP("SceneEd", "Others"), "group.other", ())
#: Le monde d'abord (caméra, carte, camps), puis les sortes, puis le reste.
CATEGORY_ORDER = ("world", "buildings", "units", "resources", "characters", "objects", "other")
#: Sortes partagées par camp quand la scène en a plusieurs.
BY_CAMP = ("buildings", "units")
#: Des entités de même nom suivi d'un numéro sont réunies à partir de tant.
RUN_MIN = 3
_NUMBERED = re.compile(r"^(.*?)[\s_#-]*\d+$")


def category_of(entity: EntityData) -> str:
    """Sorte de ``entity`` pour la vue groupée (clé de :data:`CATEGORIES`)."""
    for key, _label, _icon, components in CATEGORIES:
        if any(entity.has_component(c) for c in components):
            return key
    return OTHER[0]


def camp_of(entity: EntityData) -> int:
    """Camp d'une unité ou d'un bâtiment (0 : aucun)."""
    for name in ("Unit", "Building"):
        component = entity.get_component(name)
        if component is not None:
            try:
                return int(component.props.get("camp", 1))
            except (TypeError, ValueError):
                return 1
    return 0


def base_name(name: str) -> str:
    """« Arbre 12 » → « Arbre » (le nom sans son numéro ; inchangé sans numéro)."""
    match = _NUMBERED.match(name.strip())
    return match.group(1).strip() if match and match.group(1).strip() else name.strip()


@dataclass
class Group:
    """Un nœud de la vue groupée : ses entités et ses sous-groupes."""

    key: str
    label: str
    icon: str
    entities: list[EntityData] = field(default_factory=list)
    groups: list[Group] = field(default_factory=list)
    expanded: bool = True

    def all_entities(self) -> list[EntityData]:
        """Les entités du groupe et de ses sous-groupes."""
        return [*self.entities, *(e for g in self.groups for e in g.all_entities())]


def _runs(parent_key: str, entities: list[EntityData]) -> tuple[list[EntityData], list[Group]]:
    """Sépare les séries de même nom (au moins :data:`RUN_MIN`) du reste."""
    by_name: dict[str, list[EntityData]] = {}
    for entity in entities:
        by_name.setdefault(base_name(entity.name), []).append(entity)
    loose, runs = [], []
    for entity in entities:
        name = base_name(entity.name)
        members = by_name.get(name)
        if members is None:
            continue
        if len(members) >= RUN_MIN and name != entity.name.strip():
            runs.append(Group(f"{parent_key}/{name}", f"{name} ×{len(members)}", "group.run",
                              members, expanded=False))
        else:
            loose.extend(members)
        del by_name[name]
    return loose, runs


def group_entities(entities: list[EntityData]) -> list[Group]:
    """Les entités du premier niveau de la scène rangées pour la vue groupée
    (leurs enfants restent sous elles) ; les groupes vides sont omis."""
    found: dict[str, list[EntityData]] = {}
    for entity in entities:
        found.setdefault(category_of(entity), []).append(entity)
    labels = {key: (label, icon) for key, label, icon, _ in (*CATEGORIES, OTHER)}
    camps_seen = {camp_of(e) for e in entities if category_of(e) in BY_CAMP} - {0}
    groups = []
    for key in CATEGORY_ORDER:
        members = found.get(key)
        if not members:
            continue
        label, icon = labels[key]
        group = Group(key, label, icon)
        if key in BY_CAMP and len(camps_seen) > 1:
            for camp in sorted({camp_of(e) for e in members}):
                sub = Group(f"{key}/camp{camp}", str(camp), "group.camp")
                sub.entities, sub.groups = _runs(sub.key, [e for e in members
                                                           if camp_of(e) == camp])
                group.groups.append(sub)
        else:
            group.entities, group.groups = _runs(key, members)
        groups.append(group)
    return groups


class _EntityTree(QTreeWidget):
    """Arbre qui signale l'entité déposée après un glisser-déposer interne."""

    entity_dropped = Signal(str)

    def dropEvent(self, event) -> None:  # noqa: N802 (API Qt)
        items = self.selectedItems()
        if len(items) != 1:                       # un seul élément à la fois
            event.ignore()
            return
        uid = items[0].data(COL_NAME, UID_ROLE)
        super().dropEvent(event)
        if uid:
            self.entity_dropped.emit(uid)


def _walk(item: QTreeWidgetItem):
    """``item`` puis tous ses descendants."""
    yield item
    for i in range(item.childCount()):
        yield from _walk(item.child(i))


class HierarchyPanel(OrvyxDockWidget):
    """
    Panneau Hiérarchie.

    Signaux vers SceneEditorTab :
        selection_changed(list[uid])      — sélection (l'élément courant en dernier)
        entity_renamed(uid, new_name)
        entity_visibility_toggled(uid)
        entity_lock_toggled(uid)
        add_entity_requested()
        add_child_requested(parent_uid)
        remove_entity_requested(uid)
        duplicate_entity_requested(uid)
        save_prefab_requested(uid)        — enregistrer comme modèle d'entité
        reparent_requested(uid, new_parent_uid | None, index)

    Le panneau modifie lui-même le nom, la visibilité et le verrou (en
    enregistrant d'abord un point d'annulation) ; le reste est délégué à l'onglet.
    """

    selection_changed          = Signal(list)
    entity_renamed             = Signal(str, str)
    entity_visibility_toggled  = Signal(str)
    entity_lock_toggled        = Signal(str)
    add_entity_requested       = Signal()
    add_child_requested        = Signal(str)
    remove_entity_requested    = Signal(str)
    duplicate_entity_requested = Signal(str)
    save_prefab_requested      = Signal(str)
    reparent_requested         = Signal(str, object, int)

    def __init__(self, parent=None) -> None:
        self._content: QWidget | None = None
        self._doc: SceneDocument | None = None
        self._selected_uids: list[str] = []
        self._filter = ""
        self._block_signals = False             # évite les boucles de synchronisation
        self._grouped = True                    # vue groupée (sinon : ordre de la scène)
        self._expanded: dict[str, bool] = {}    # groupes ouverts ou fermés à la main
        super().__init__("scene.hierarchy", QT_TRANSLATE_NOOP("SceneEd", "Hierarchy"), parent,
                         tr_context="SceneEd", floatable=True, movable=True)
        self.add_title_action("entity.add", QT_TRANSLATE_NOOP("SceneEd", "Add entity"),
                              "list.add", self.add_entity_requested.emit)
        group_action = self.add_title_action(
            "hierarchy.group", QT_TRANSLATE_NOOP("SceneEd", "Group by type"), "hierarchy.group",
            tooltip=QT_TRANSLATE_NOOP(
                "SceneEd", "Group the entities by type (buildings, units, resources…) and "
                "gather numbered series; off: the scene order, where entities can be dragged."))
        group_action.setCheckable(True)
        group_action.setChecked(True)
        group_action.toggled.connect(self.set_grouped)
        self._build_ui()
        self._setup_shortcuts()

    # ──────────────────────────────────────────────────────────────────────────
    #  Construction UI
    # ──────────────────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        self._content = QWidget()
        self._content.setObjectName("scene_hierarchy_content")
        root = QVBoxLayout(self._content)
        root.setContentsMargins(0, Spacing.XS, 0, 0)
        root.setSpacing(Spacing.XS)

        self._search = QLineEdit()
        self._search.setObjectName("scene_hierarchy_search")
        self._search.setClearButtonEnabled(True)
        self._search.textChanged.connect(self._on_filter_changed)
        search_row = QVBoxLayout()
        search_row.setContentsMargins(Spacing.XS, 0, Spacing.XS, 0)
        search_row.addWidget(self._search)
        root.addLayout(search_row)

        tree = _EntityTree()
        self._tree = tree
        tree.setColumnCount(3)
        tree.setHeaderHidden(True)
        header = tree.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(COL_NAME, QHeaderView.ResizeMode.Stretch)
        for col in (COL_VIS, COL_LOCK):
            header.setSectionResizeMode(col, QHeaderView.ResizeMode.Fixed)
            tree.setColumnWidth(col, ICON_COL_WIDTH)
        tree.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        tree.setIndentation(14)
        tree.setAnimated(True)
        tree.setExpandsOnDoubleClick(False)
        tree.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        tree.setDefaultDropAction(Qt.DropAction.MoveAction)
        tree.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)

        tree.itemSelectionChanged.connect(self._on_selection_changed)
        tree.itemClicked.connect(self._on_item_clicked)
        tree.itemDoubleClicked.connect(self._on_double_click)
        tree.itemChanged.connect(self._on_item_changed)
        tree.customContextMenuRequested.connect(self._on_context_menu)
        tree.entity_dropped.connect(self._on_entity_dropped)
        tree.itemExpanded.connect(lambda item: self._remember(item, True))
        tree.itemCollapsed.connect(lambda item: self._remember(item, False))
        root.addWidget(tree, 1)

        self.setWidget(self._content)
        self._retranslate()
        self._apply_theme()

    # ──────────────────────────────────────────────────────────────────────────
    #  Thème / langue
    # ──────────────────────────────────────────────────────────────────────────

    def _apply_theme(self) -> None:
        super()._apply_theme()
        if self._content is None:              # appelé par le constructeur parent
            return
        t = self.theme
        self._content.setStyleSheet(f"""
            QWidget#scene_hierarchy_content {{ background: {t.get_css("window.bg")}; }}
            QLineEdit#scene_hierarchy_search {{
                background: {t.get_css("surface")}; color: {t.get_css("text")};
                border: {Metrics.BORDER}px solid {t.get_css("border")};
                border-radius: {Metrics.RADIUS}px; padding: 2px {Spacing.XS}px;
            }}
            QLineEdit#scene_hierarchy_search:focus {{ border-color: {t.get_css("accent")}; }}
            QTreeWidget {{
                background: {t.get_css("window.bg")}; color: {t.get_css("text")};
                border: none; outline: none;
            }}
            QTreeWidget::item {{ padding: 2px 0; }}
            QTreeWidget::item:hover {{ background: {t.get_css("surface.hover")}; }}
            QTreeWidget::item:selected {{
                background: {t.get_css("accent.soft")}; color: {t.get_css("text")};
            }}
        """)
        self._refresh_items()

    def _retranslate(self) -> None:
        super()._retranslate()
        if self._content is not None:
            self._search.setPlaceholderText(translate("SceneEd", "Search entities…"))
            self._refresh_items()                 # infobulles des icônes

    # ──────────────────────────────────────────────────────────────────────────
    #  API publique
    # ──────────────────────────────────────────────────────────────────────────

    def set_document(self, doc: SceneDocument | None) -> None:
        """Affiche les entités de ``doc`` (``None`` : arbre vide)."""
        self._doc = doc
        self._rebuild_tree()

    def set_selection(self, uids: list[str]) -> None:
        """Sélectionne les éléments de ``uids`` (le dernier devient courant),
        sans émettre ``selection_changed``."""
        self._block_signals = True
        self._selected_uids = list(uids)
        wanted = set(uids)
        current = None
        self._tree.clearSelection()
        for item in self._items():
            uid = item.data(COL_NAME, UID_ROLE)
            if uid in wanted:
                item.setSelected(True)
                if uid == uids[-1]:
                    current = item
        if current is not None:
            parent = current.parent()
            while parent is not None:                  # ouvrir les groupes qui la cachent
                parent.setExpanded(True)
                parent = parent.parent()
            self._tree.setCurrentItem(current, COL_NAME, QItemSelectionModel.SelectionFlag.NoUpdate)
            self._tree.scrollToItem(current)
        self._block_signals = False

    def set_grouped(self, grouped: bool) -> None:
        """Vue groupée par sorte (``True``) ou ordre de la scène (le glisser-déposer)."""
        self._grouped = bool(grouped)
        action = self.title_action("hierarchy.group")
        if action.isChecked() != self._grouped:
            action.setChecked(self._grouped)
        self._update_drag()
        self._rebuild_tree()

    def is_grouped(self) -> bool:
        """La vue groupée est-elle montrée ?"""
        return self._grouped

    def set_selected(self, uid: str | None) -> None:
        """Compatibilité : sélection d'une seule entité."""
        self.set_selection([uid] if uid else [])

    def refresh(self) -> None:
        """Re-synchronise l'arbre avec la scène (après une annulation…)."""
        self._rebuild_tree()

    def item_for(self, uid: str) -> QTreeWidgetItem | None:
        """Élément de l'arbre de l'entité ``uid`` (``None`` : absent ou filtré)."""
        return next((i for i in self._items() if i.data(COL_NAME, UID_ROLE) == uid), None)

    # ──────────────────────────────────────────────────────────────────────────
    #  Construction de l'arbre
    # ──────────────────────────────────────────────────────────────────────────

    def _items(self):
        root = self._tree.invisibleRootItem()
        for i in range(root.childCount()):
            yield from _walk(root.child(i))

    def _rebuild_tree(self) -> None:
        self._block_signals = True
        self._tree.clear()
        if self._doc is not None and self._grouped:
            for group in group_entities(self._doc.entities):
                self._add_group_item(self._tree.invisibleRootItem(), group)
        elif self._doc is not None:
            for entity in self._doc.entities:
                self._add_entity_item(self._tree.invisibleRootItem(), entity)
        self._block_signals = False
        if self._selected_uids:
            self.set_selection(self._selected_uids)

    def _add_entity_item(self, parent_item: QTreeWidgetItem, entity: EntityData) -> None:
        if not self._matches_filter(entity):
            return
        item = QTreeWidgetItem()
        item.setData(COL_NAME, UID_ROLE, entity.uid)
        item.setText(COL_NAME, entity.name)
        item.setFlags(item.flags() | Qt.ItemFlag.ItemIsEditable
                      | Qt.ItemFlag.ItemIsDragEnabled | Qt.ItemFlag.ItemIsDropEnabled)
        self._style_item(item, entity)
        parent_item.addChild(item)
        for child in entity.children:
            self._add_entity_item(item, child)
        item.setExpanded(True)

    def _add_group_item(self, parent_item: QTreeWidgetItem, group: Group) -> None:
        """Un groupe de la vue groupée (rien s'il n'a aucune entité qui passe le filtre)."""
        entities = group.all_entities()
        if not any(self._matches_filter(e) for e in entities):
            return
        item = QTreeWidgetItem()
        item.setData(COL_NAME, GROUP_ROLE, group.key)
        item.setFlags(Qt.ItemFlag.ItemIsEnabled)
        font = item.font(COL_NAME)
        font.setBold(group.icon != "group.run")
        item.setFont(COL_NAME, font)
        parent_item.addChild(item)
        for sub in group.groups:
            self._add_group_item(item, sub)
        for entity in group.entities:
            self._add_entity_item(item, entity)
        self._style_group(item, group.label, group.icon, entities)
        item.setExpanded(bool(self._filter) or self._expanded.get(group.key, group.expanded))

    def _style_group(self, item: QTreeWidgetItem, label: str, icon: str,
                     entities: list[EntityData]) -> None:
        t = self.theme
        if icon == "group.camp":
            text = translate("SceneEd", "Camp {camp}").format(camp=label)
            if label == "1":
                text = translate("SceneEd", "Camp 1 (player)")
        elif icon == "group.run":
            text = label
        else:
            text = translate("SceneEd", label)
        item.setText(COL_NAME, f"{text}  ({len(entities)})" if icon != "group.run" else text)
        item.setData(COL_NAME, Qt.ItemDataRole.UserRole + 2, (label, icon))
        item.setIcon(COL_NAME, t.get_icon(icon, "text.secondary"))
        shown = all(e.visible for e in entities)
        item.setIcon(COL_VIS, t.get_icon("item.visible" if shown else "item.hidden",
                                         "text" if shown else "text.dim"))
        item.setToolTip(COL_VIS, translate("SceneEd", "Show / hide the whole group"))
        item.setForeground(COL_NAME, t.get_color("text.secondary"))

    def _group_entities(self, item: QTreeWidgetItem) -> list[EntityData]:
        """Entités d'un élément de groupe (ses descendants)."""
        found = []
        for child in _walk(item):
            uid = child.data(COL_NAME, UID_ROLE)
            entity = self._doc.find_entity(uid) if uid and self._doc is not None else None
            if entity is not None and child.parent() is not None \
                    and child.parent().data(COL_NAME, UID_ROLE) is None:
                found.append(entity)                    # (pas les enfants des entités)
        return found

    def _remember(self, item: QTreeWidgetItem, expanded: bool) -> None:
        key = item.data(COL_NAME, GROUP_ROLE)
        if key and not self._block_signals and not self._filter:
            self._expanded[key] = expanded

    def _update_drag(self) -> None:
        # Arbre filtré ou groupé : l'ordre affiché n'est pas celui de la scène
        self._tree.setDragDropMode(QAbstractItemView.DragDropMode.NoDragDrop
                                   if self._filter or self._grouped
                                   else QAbstractItemView.DragDropMode.InternalMove)

    def _style_item(self, item: QTreeWidgetItem, entity: EntityData) -> None:
        """Icônes visibilité / verrou et couleur du nom (estompé si masqué)."""
        t = self.theme
        blocked, self._block_signals = self._block_signals, True
        item.setIcon(COL_VIS, t.get_icon("item.visible" if entity.visible else "item.hidden",
                                         "text" if entity.visible else "text.dim"))
        item.setIcon(COL_LOCK, t.get_icon("item.locked" if entity.locked else "item.unlocked",
                                          "text" if entity.locked else "text.dim"))
        item.setToolTip(COL_VIS, translate("SceneEd", "Show / hide in the editor"))
        item.setToolTip(COL_LOCK, translate("SceneEd", "Lock (cannot be selected in the view)"))
        role = "text.dim" if not entity.visible else "text.secondary" if entity.locked else "text"
        item.setForeground(COL_NAME, t.get_color(role))
        self._block_signals = blocked

    def _refresh_items(self) -> None:
        if self._doc is None:
            return
        for item in self._items():
            uid = item.data(COL_NAME, UID_ROLE)
            entity = self._doc.find_entity(uid) if uid else None
            if entity is not None:
                self._style_item(item, entity)
            elif item.data(COL_NAME, GROUP_ROLE):
                label, icon = item.data(COL_NAME, Qt.ItemDataRole.UserRole + 2)
                self._style_group(item, label, icon, self._group_entities(item))

    # ──────────────────────────────────────────────────────────────────────────
    #  Filtrage
    # ──────────────────────────────────────────────────────────────────────────

    def _on_filter_changed(self, text: str) -> None:
        self._filter = text.lower().strip()
        self._update_drag()
        self._rebuild_tree()

    def _matches_filter(self, entity: EntityData) -> bool:
        if not self._filter or self._filter in entity.name.lower():
            return True
        return any(self._matches_filter(c) for c in entity.children)   # un descendant correspond

    # ──────────────────────────────────────────────────────────────────────────
    #  Handlers de l'arbre
    # ──────────────────────────────────────────────────────────────────────────

    def _on_selection_changed(self) -> None:
        if self._block_signals:
            return
        uids = [u for i in self._tree.selectedItems() if (u := i.data(COL_NAME, UID_ROLE))]
        current = self._tree.currentItem()
        if current is not None and current.isSelected():
            cur = current.data(COL_NAME, UID_ROLE)
            uids = [u for u in uids if u != cur] + [cur]
        self._selected_uids = uids
        self.selection_changed.emit(uids)

    def _on_item_clicked(self, item: QTreeWidgetItem, column: int) -> None:
        if column not in (COL_VIS, COL_LOCK) or self._doc is None:
            return
        if item.data(COL_NAME, GROUP_ROLE):
            if column == COL_VIS:
                self._toggle_group(item)
            return
        uid = item.data(COL_NAME, UID_ROLE)
        entity = self._doc.find_entity(uid)
        if entity is None:
            return
        text = (QT_TRANSLATE_NOOP("SceneEd", "Show / hide {name}") if column == COL_VIS
                else QT_TRANSLATE_NOOP("SceneEd", "Lock / unlock {name}"))
        self._doc.push_undo(translate("SceneEd", text).format(name=entity.name))
        if column == COL_VIS:
            entity.visible = not entity.visible
            self._style_item(item, entity)
            self.entity_visibility_toggled.emit(uid)
        else:
            entity.locked = not entity.locked
            self._style_item(item, entity)
            self.entity_lock_toggled.emit(uid)

    def _toggle_group(self, item: QTreeWidgetItem) -> None:
        """Montre (ou cache) toutes les entités d'un groupe, en une annulation."""
        entities = self._group_entities(item)
        if not entities:
            return
        show = not all(e.visible for e in entities)
        self._doc.push_undo(translate("SceneEd", "Show / hide {name}").format(
            name=item.text(COL_NAME)))
        for entity in entities:
            if entity.visible != show:
                entity.visible = show
                self.entity_visibility_toggled.emit(entity.uid)
        self._refresh_items()

    def select_group(self, item: QTreeWidgetItem) -> None:
        """Choisit toutes les entités d'un groupe."""
        uids = [e.uid for e in self._group_entities(item)]
        if uids:
            self.set_selection(uids)
            self.selection_changed.emit(uids)

    def _on_double_click(self, item: QTreeWidgetItem, column: int) -> None:
        if item.data(COL_NAME, GROUP_ROLE):
            item.setExpanded(not item.isExpanded())
            return
        if column == COL_NAME:
            self._tree.editItem(item, COL_NAME)

    def _on_item_changed(self, item: QTreeWidgetItem, column: int) -> None:
        if self._block_signals or column != COL_NAME or self._doc is None:
            return
        uid = item.data(COL_NAME, UID_ROLE)
        entity = self._doc.find_entity(uid) if uid else None
        if entity is None:
            return
        new_name = item.text(COL_NAME).strip()
        if not new_name:                              # nom vide : refusé
            self._block_signals = True
            item.setText(COL_NAME, entity.name)
            self._block_signals = False
        elif new_name != entity.name:
            self._doc.push_undo(translate("SceneEd", "Rename entity"))
            entity.name = new_name
            self.entity_renamed.emit(uid, new_name)

    def _on_entity_dropped(self, uid: str) -> None:
        """Après un glisser-déposer : nouveau parent et position de l'entité."""
        item = self.item_for(uid)
        if item is None:
            return
        parent = item.parent()
        holder = parent if parent is not None else self._tree.invisibleRootItem()
        parent_uid = parent.data(COL_NAME, UID_ROLE) if parent is not None else None
        self.reparent_requested.emit(uid, parent_uid, holder.indexOfChild(item))

    # ──────────────────────────────────────────────────────────────────────────
    #  Menu contextuel
    # ──────────────────────────────────────────────────────────────────────────

    def _on_context_menu(self, pos) -> None:
        item = self._tree.itemAt(pos)
        uid = item.data(COL_NAME, UID_ROLE) if item else None
        t = self.theme
        menu = QMenu(self)
        menu.setStyleSheet(f"""
            QMenu {{ background: {t.get_css("surface")}; color: {t.get_css("text")};
                     border: {Metrics.BORDER}px solid {t.get_css("border")}; }}
            QMenu::item:selected {{ background: {t.get_css("accent.soft")}; }}
            QMenu::separator {{ background: {t.get_css("border")}; height: 1px; }}
        """)
        if item is not None and item.data(COL_NAME, GROUP_ROLE):
            menu.addAction(t.get_icon("hierarchy.group"), translate("SceneEd", "Select the group"),
                           lambda: self.select_group(item))
            menu.addSeparator()
        menu.addAction(t.get_icon("list.add"), translate("SceneEd", "Add entity"),
                       self.add_entity_requested.emit)
        if uid:
            menu.addAction(t.get_icon("entity.child"), translate("SceneEd", "Add child entity"),
                           lambda: self.add_child_requested.emit(uid))
            menu.addSeparator()
            menu.addAction(t.get_icon("item.rename"), translate("SceneEd", "Rename"),
                           lambda: self._tree.editItem(item, COL_NAME))
            menu.addAction(t.get_icon("file.copy"), translate("SceneEd", "Duplicate"),
                           lambda: self.duplicate_entity_requested.emit(uid))
            menu.addAction(t.get_icon("file.prefab"),
                           translate("SceneEd", "Save as entity template…"),
                           lambda: self.save_prefab_requested.emit(uid))
            menu.addSeparator()
            menu.addAction(t.get_icon("edit.delete", "danger"), translate("SceneEd", "Delete"),
                           lambda: self.remove_entity_requested.emit(uid))
        menu.exec(self._tree.viewport().mapToGlobal(pos))

    # ──────────────────────────────────────────────────────────────────────────
    #  Raccourcis (Suppr et Ctrl+D sont ceux de l'onglet : un doublon ici les
    #  rendait ambigus, et Qt n'en déclenchait aucun)
    # ──────────────────────────────────────────────────────────────────────────

    def _setup_shortcuts(self) -> None:
        sc = QShortcut(QKeySequence("F2"), self._tree)
        sc.setContext(Qt.ShortcutContext.WidgetShortcut)
        sc.activated.connect(self._rename_current)

    def _rename_current(self) -> None:
        item = self._tree.currentItem()
        if item is not None:
            self._tree.editItem(item, COL_NAME)
