"""
object_panel.py
═══════════════
Panneau « Objet » de TileMapEd : nom, position, taille, rotation et
propriétés de l'objet sélectionné (outil « Sélection d'objets »).

Les propriétés sont celles que lit le moteur : ``cible``, ``arrivee``,
``transition``, ``couleur_transition`` et ``style_transition`` (porte), ``dialogue`` (panneau), ``particules`` et ``debit`` (cheminée…),
``action``, ``action_sortie`` et ``graphe`` (zone),
ou toute autre propriété libre, lue par les scripts. Chaque changement est une
modification annulable de la carte.

La valeur d'une propriété connue se choisit dans une liste tirée du projet
(scènes, points d'arrivée de la scène visée, dialogues, effets) ; une valeur
inconnue s'écrit en rouge (voir :mod:`orvyx.core.catalog`).
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import (
    QAbstractItemView, QStyledItemDelegate, QDoubleSpinBox, QFormLayout, QHeaderView, QInputDialog, QLabel,
    QLineEdit, QMenu, QStackedWidget, QTableWidget, QTableWidgetItem, QToolButton, QVBoxLayout,
    QWidget,
)

from orvyx.core.tilemap import property_items, properties_like
from orvyx.editor.i18n import QT_TRANSLATE_NOOP, translate
from orvyx.editor.ui.common.choice_box import ChoiceBox, offer
from orvyx.editor.ui.common.dock import OrvyxDockWidget
from orvyx.editor.ui.common.metrics import Metrics, Spacing

if TYPE_CHECKING:
    from orvyx.core.tilemap import TilemapDocument, TilemapObject

#: Propriétés connues du moteur : nom → explication (infobulle et menu).
KNOWN_PROPERTIES: dict[str, str] = {
    "cible": QT_TRANSLATE_NOOP(
        "TileMapEd", "Door: scene the player goes to (e.g. scenes/house.scene)"),
    "arrivee": QT_TRANSLATE_NOOP(
        "TileMapEd", "Door: name of the map object where the player appears"),
    "transition": QT_TRANSLATE_NOOP(
        "TileMapEd", "Door: fade duration in seconds (0: no fade)"),
    "couleur_transition": QT_TRANSLATE_NOOP("TileMapEd", "Door: fade color, e.g. #000000"),
    "style_transition": QT_TRANSLATE_NOOP(
        "TileMapEd", "Door: transition style (fade, dissolve, wipe, circle, diamond, blinds)"),
    "dialogue": QT_TRANSLATE_NOOP(
        "TileMapEd", "Dialogue key read with the Action key (language file)"),
    "particules": QT_TRANSLATE_NOOP(
        "TileMapEd", "Effect: fire, smoke, snow, rain, water, sparkles or dust"),
    "debit": QT_TRANSLATE_NOOP("TileMapEd", "Particles per second"),
    "meteo": QT_TRANSLATE_NOOP(
        "TileMapEd", "Zone: weather when the player enters (snow, rain or none)"),
    "intensite": QT_TRANSLATE_NOOP(
        "TileMapEd", "Weather strength: 1 normal, 0.5 light, 2 storm"),
    "fondu": QT_TRANSLATE_NOOP("TileMapEd", "Weather fade duration in seconds"),
    "action": QT_TRANSLATE_NOOP(
        "TileMapEd", 'Zone: actions in JSON when the player enters, e.g. {"action": "save"}'),
    "action_sortie": QT_TRANSLATE_NOOP(
        "TileMapEd", "Zone: actions when the player leaves, in JSON"),
    "graphe": QT_TRANSLATE_NOOP(
        "TileMapEd", "Zone: logic graph (logic/*.graph) whose enter and exit events run "
                     "when the player enters and leaves"),
}

#: Propriété → sorte de valeur du catalogue du projet (liste de choix).
PROPERTY_SOURCES: dict[str, str] = {
    "cible": "scene", "target": "scene", "scene": "scene",
    "arrivee": "spawn", "arrivée": "spawn", "spawn": "spawn",
    "dialogue": "dialogue", "particules": "effect", "particles": "effect",
    "meteo": "weather", "météo": "weather", "weather": "weather",
    "graphe": "graph", "graph": "graph",
}
#: Propriétés qui nomment la scène d'une porte (pour les points d'arrivée).
TARGET_PROPERTIES = ("cible", "target", "scene")

#: Forme de l'objet → libellé source.
SHAPES = {
    "rect": QT_TRANSLATE_NOOP("TileMapEd", "Rectangle"),
    "ellipse": QT_TRANSLATE_NOOP("TileMapEd", "Ellipse"),
    "point": QT_TRANSLATE_NOOP("TileMapEd", "Point"),
    "polygon": QT_TRANSLATE_NOOP("TileMapEd", "Polygon"),
    "tile": QT_TRANSLATE_NOOP("TileMapEd", "Tile"),
}

FIELD_HEIGHT = 22


def _spin(minimum: float = -1e6, maximum: float = 1e6, suffix: str = "") -> QDoubleSpinBox:
    spin = QDoubleSpinBox()
    spin.setRange(minimum, maximum)
    spin.setDecimals(1)
    spin.setSuffix(suffix)
    spin.setKeyboardTracking(False)          # une valeur par saisie, pas par touche
    spin.setFixedHeight(FIELD_HEIGHT)
    spin.setMinimumWidth(56)
    return spin


def _convert(text: str, like: Any) -> Any:
    """Texte saisi → valeur du même type que l'ancienne (texte par défaut)."""
    if isinstance(like, bool):
        return text.strip().lower() in ("1", "true", "vrai", "oui", "yes")
    if isinstance(like, int):
        try:
            return int(text)
        except ValueError:
            return text
    if isinstance(like, float):
        try:
            return float(text)
        except ValueError:
            return text
    return text


class _ValueDelegate(QStyledItemDelegate):
    """Colonne « Valeur » : une liste de choix pour les propriétés connues."""

    def __init__(self, panel: ObjectPanel) -> None:
        super().__init__(panel._table)
        self._panel = panel

    def createEditor(self, parent, option, index):  # noqa: N802 (API Qt)
        """Qt : une :class:`ChoiceBox` si la propriété a une liste, sinon le champ habituel."""
        kind = self._panel.source_of(index.row())
        if kind is None:
            return super().createEditor(parent, option, index)
        box = ChoiceBox(parent)
        offer(box, self._panel.catalog(), kind, scene=self._panel.target_scene())
        box.activated.connect(lambda _i, b=box: self.commitData.emit(b))
        return box

    def setEditorData(self, editor, index) -> None:  # noqa: N802
        """Qt : valeur de la cellule dans le champ."""
        if isinstance(editor, ChoiceBox):
            editor.setText(str(index.data() or ""))
        else:
            super().setEditorData(editor, index)

    def setModelData(self, editor, model, index) -> None:  # noqa: N802
        """Qt : valeur du champ dans la cellule."""
        if isinstance(editor, ChoiceBox):
            model.setData(index, editor.text())
        else:
            super().setModelData(editor, model, index)


class ObjectPanel(OrvyxDockWidget):
    """Panneau ancrable de l'objet sélectionné.

    Signals:
        edited: une modification de l'objet a été enregistrée (annulable).
    """

    edited = Signal()

    def __init__(self, app, parent=None):
        self.app = app
        self._doc: TilemapDocument | None = None
        self._key: tuple[int, int] | None = None
        self._loading = False
        self._labels: dict[str, QLabel] = {}
        self._stack: QStackedWidget | None = None
        super().__init__("tilemap.object", QT_TRANSLATE_NOOP("TileMapEd", "Object"), parent,
                         tr_context="TileMapEd", floatable=True, movable=True)

        self.add_title_action("property.add", QT_TRANSLATE_NOOP("TileMapEd", "Add property"),
                              "list.add", self._on_add_menu)
        self.add_title_action("property.remove",
                              QT_TRANSLATE_NOOP("TileMapEd", "Remove property"),
                              "list.remove", self._on_remove_property)
        self.add_title_action("object.delete", QT_TRANSLATE_NOOP("TileMapEd", "Delete object"),
                              "edit.delete", self._on_delete_object)

        self._stack = QStackedWidget()
        self._empty = QLabel()
        self._empty.setObjectName("object_empty")
        self._empty.setWordWrap(True)
        self._empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._stack.addWidget(self._empty)

        body = QWidget()
        lay = QVBoxLayout(body)
        lay.setContentsMargins(Spacing.MD, Spacing.SM, Spacing.SM, Spacing.SM)
        lay.setSpacing(Spacing.SM)
        form = QFormLayout()
        form.setHorizontalSpacing(Spacing.SM)
        form.setVerticalSpacing(Spacing.XS)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)

        self._name = QLineEdit()
        self._name.setFixedHeight(FIELD_HEIGHT)
        self._name.editingFinished.connect(self._on_name)
        self._shape = QLabel()
        self._x, self._y = _spin(), _spin()
        self._w, self._h = _spin(0.0), _spin(0.0)
        self._rotation = _spin(-360.0, 360.0, " °")
        for field, spin in (("x", self._x), ("y", self._y), ("width", self._w),
                            ("height", self._h), ("rotation", self._rotation)):
            spin.valueChanged.connect(lambda value, field=field: self._on_number(field, value))
        rows = (("name", QT_TRANSLATE_NOOP("TileMapEd", "Name"), self._name),
                ("shape", QT_TRANSLATE_NOOP("TileMapEd", "Shape"), self._shape),
                ("x", "X", self._x), ("y", "Y", self._y),
                ("width", QT_TRANSLATE_NOOP("TileMapEd", "Width"), self._w),
                ("height", QT_TRANSLATE_NOOP("TileMapEd", "Height"), self._h),
                ("rotation", QT_TRANSLATE_NOOP("TileMapEd", "Rotation"), self._rotation))
        self._row_sources = {key: text for key, text, _ in rows}
        for key, _text, widget in rows:
            label = QLabel()
            self._labels[key] = label
            form.addRow(label, widget)
        lay.addLayout(form)

        self._props_title = QLabel()
        self._props_title.setObjectName("object_section")
        lay.addWidget(self._props_title)
        self._table = QTableWidget(0, 2)
        self._table.verticalHeader().hide()
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self._table.horizontalHeader().setStretchLastSection(True)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.itemChanged.connect(self._on_property_changed)
        self._table.setItemDelegateForColumn(1, _ValueDelegate(self))
        lay.addWidget(self._table, 1)
        self._stack.addWidget(body)
        self.setWidget(self._stack)

        self._retranslate()
        self._apply_theme()
        self._show_empty()

    # ── thème et langue ──────────────────────────────────────────────────

    def _apply_theme(self) -> None:
        super()._apply_theme()
        if self._stack is None:
            return                                  # constructeur pas fini
        t = self.theme
        self._stack.setStyleSheet(f"""
            QWidget {{ background: {t.get_css("surface")}; color: {t.get_css("text")}; }}
            QLabel {{ background: transparent; }}
            QLabel#object_empty {{ color: {t.get_css("text.dim")}; padding: {Spacing.MD}px; }}
            QLabel#object_section {{ color: {t.get_css("text.secondary")}; font-weight: bold; }}
            QDoubleSpinBox, QLineEdit {{
                background: {t.get_css("surface")}; color: {t.get_css("text")};
                border: {Metrics.BORDER}px solid {t.get_css("border")};
                border-radius: {Metrics.RADIUS}px; padding: 0 {Spacing.XS}px;
            }}
            QDoubleSpinBox:focus, QLineEdit:focus {{ border-color: {t.get_css("accent")}; }}
            QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{ width: 0; border: none; }}
            QDoubleSpinBox:disabled {{ color: {t.get_css("text.dim")}; }}
            QTableWidget {{
                border: {Metrics.BORDER}px solid {t.get_css("border")};
                gridline-color: {t.get_css("border")};
            }}
            QTableWidget::item:selected {{ background: {t.get_css("surface.hover")};
                                           color: {t.get_css("text")}; }}
            QHeaderView::section {{
                background: {t.get_css("surface")}; color: {t.get_css("text.secondary")};
                border: none; border-bottom: {Metrics.BORDER}px solid {t.get_css("border")};
                padding: {Spacing.XS}px;
            }}
        """)

    def _retranslate(self) -> None:
        super()._retranslate()
        if self._stack is None:
            return
        for key, label in self._labels.items():
            source = self._row_sources[key]
            label.setText(translate("TileMapEd", source) if source not in ("X", "Y") else source)
        self._props_title.setText(translate("TileMapEd", "Properties"))
        self._table.setHorizontalHeaderLabels([translate("TileMapEd", "Name"),
                                               translate("TileMapEd", "Value")])
        self._empty.setText(translate(
            "TileMapEd", "No object selected.\nUse the object tools on an object layer."))
        self._load()

    # ── affichage ─────────────────────────────────────────────────────────

    def set_document(self, doc: TilemapDocument | None) -> None:
        """Carte dont on montre les objets."""
        self._doc = doc
        self.show_object(None)

    def show_object(self, layer_idx: int | None, obj_id: int | None = None) -> None:
        """Montre l'objet ``obj_id`` du calque ``layer_idx`` (``None`` : aucun)."""
        self._key = None if layer_idx is None or obj_id is None or layer_idx < 0 \
            else (layer_idx, obj_id)
        self._load()

    def refresh(self) -> None:
        """Relit l'objet (déplacé à la souris, annulation…)."""
        self._load()

    def current_object(self) -> TilemapObject | None:
        """L'objet affiché."""
        if self._doc is None or self._key is None:
            return None
        return self._doc.map_object(*self._key)

    def catalog(self):
        """Noms du projet ouvert (listes de choix des valeurs)."""
        pm = getattr(self.app, "project_manager", None)
        return pm.catalog() if pm is not None and pm.is_open else None

    def source_of(self, row: int) -> str | None:
        """Sorte de valeur de la propriété de la ligne ``row`` (``None`` : libre)."""
        item = self._table.item(row, 0)
        return PROPERTY_SOURCES.get(item.text()) if item is not None else None

    def target_scene(self) -> str | None:
        """Scène visée par la porte affichée (pour ses points d'arrivée)."""
        obj = self.current_object()
        props = dict(property_items(obj.properties)) if obj is not None else {}
        return next((str(props[k]) for k in TARGET_PROPERTIES if props.get(k)), None)

    def _show_empty(self) -> None:
        self._stack.setCurrentIndex(0)
        for action_id in ("property.add", "property.remove", "object.delete"):
            self.title_action(action_id).setEnabled(False)

    def _load(self) -> None:
        if self._stack is None:
            return
        obj = self.current_object()
        if obj is None:
            self._show_empty()
            return
        self._loading = True
        try:
            self._stack.setCurrentIndex(1)
            for action_id in ("property.add", "property.remove", "object.delete"):
                self.title_action(action_id).setEnabled(True)
            if not self._name.hasFocus():
                self._name.setText(obj.name)
            self._shape.setText(translate("TileMapEd", SHAPES.get(obj.shape, SHAPES["rect"])))
            for spin, value in ((self._x, obj.x), (self._y, obj.y), (self._w, obj.width),
                                (self._h, obj.height), (self._rotation, obj.rotation)):
                spin.setValue(float(value))
            sized = obj.shape in ("rect", "ellipse")
            self._w.setEnabled(sized)
            self._h.setEnabled(sized)
            self._rotation.setEnabled(obj.shape not in ("point", "tile"))
            self._fill_table(obj)
        finally:
            self._loading = False

    def _fill_table(self, obj: TilemapObject) -> None:
        items = property_items(obj.properties)
        catalog, target = self.catalog(), self.target_scene()
        self._table.blockSignals(True)
        self._table.setRowCount(len(items))
        for row, (name, value) in enumerate(items):
            key = QTableWidgetItem(name)
            tip = KNOWN_PROPERTIES.get(name)
            if tip:
                key.setToolTip(translate("TileMapEd", tip))
            self._table.setItem(row, 0, key)
            cell = QTableWidgetItem("" if value is None else str(value))
            cell.setData(Qt.ItemDataRole.UserRole, value)
            kind = PROPERTY_SOURCES.get(name)
            if catalog is not None and kind is not None \
                    and catalog.known(kind, value, target) is False:
                cell.setForeground(self.theme.get_color("danger"))
                cell.setToolTip(translate("Editor", "Unknown in the project: “{value}”")
                                .format(value=value))
            self._table.setItem(row, 1, cell)
        self._table.blockSignals(False)

    # ── modifications ─────────────────────────────────────────────────────

    def _commit(self, state: TilemapObject, text: str) -> None:
        if self._doc is None or self._key is None:
            return
        self._doc.set_map_object(*self._key, state, text=text)
        self.edited.emit()

    def _on_name(self) -> None:
        obj = self.current_object()
        if self._loading or obj is None or self._name.text() == obj.name:
            return
        state = obj.copy()
        state.name = self._name.text()
        self._commit(state, "Rename object")

    def _on_number(self, field: str, value: float) -> None:
        obj = self.current_object()
        if self._loading or obj is None or abs(float(getattr(obj, field)) - value) < 1e-6:
            return
        state = obj.copy()
        setattr(state, field, value % 360.0 if field == "rotation" else value)
        self._commit(state, "Edit object")

    def _table_items(self) -> list[tuple[str, Any]]:
        items = []
        for row in range(self._table.rowCount()):
            key, cell = self._table.item(row, 0), self._table.item(row, 1)
            name = key.text() if key is not None else ""
            old = cell.data(Qt.ItemDataRole.UserRole) if cell is not None else ""
            text = cell.text() if cell is not None else ""
            items.append((name, _convert(text, old)))
        return items

    def _on_property_changed(self, _item: QTableWidgetItem) -> None:
        obj = self.current_object()
        if self._loading or obj is None:
            return
        self.set_properties(self._table_items())

    def set_properties(self, items: list[tuple[str, Any]]) -> None:
        """Remplace les propriétés de l'objet (annulable)."""
        obj = self.current_object()
        if obj is None:
            return
        state = obj.copy()
        state.properties = properties_like(obj.properties, items)
        self._commit(state, "Edit properties")
        self._load()

    def add_property(self, name: str, value: Any = "") -> None:
        """Ajoute la propriété ``name`` (ou la garde si elle existe), puis
        place le curseur sur sa valeur."""
        obj = self.current_object()
        if obj is None or not name.strip():
            return
        items = property_items(obj.properties)
        if name not in (n for n, _ in items):
            self.set_properties(items + [(name.strip(), value)])
        row = next((r for r in range(self._table.rowCount())
                    if self._table.item(r, 0).text() == name.strip()), None)
        if row is not None:
            self._table.setCurrentCell(row, 1)
            self._table.editItem(self._table.item(row, 1))

    def _on_add_menu(self) -> None:
        menu = QMenu(self)
        for name, tip in KNOWN_PROPERTIES.items():
            action = menu.addAction(name)
            action.setToolTip(translate("TileMapEd", tip))
            action.setStatusTip(translate("TileMapEd", tip))
            action.triggered.connect(lambda _=False, name=name: self.add_property(name))
        menu.setToolTipsVisible(True)
        menu.addSeparator()
        other = menu.addAction(translate("TileMapEd", "Other property…"))
        other.triggered.connect(self._add_free_property)
        action = self.title_action("property.add")
        button = next((b for b in self.findChildren(QToolButton) if b.defaultAction() is action),
                      None)
        menu.exec(button.mapToGlobal(button.rect().bottomLeft()) if button is not None
                  else QCursor.pos())

    def _add_free_property(self) -> None:
        name, ok = QInputDialog.getText(self, translate("TileMapEd", "Add property"),
                                        translate("TileMapEd", "Property name:"))
        if ok and name.strip():
            self.add_property(name.strip())

    def _on_remove_property(self) -> None:
        row = self._table.currentRow()
        if row < 0:
            return
        items = self._table_items()
        del items[row]
        self.set_properties(items)

    def _on_delete_object(self) -> None:
        if self._doc is None or self._key is None:
            return
        self._doc.remove_map_object(*self._key)
        self._key = None
        self._load()
        self.edited.emit()
