"""
orvyx/editor/ui/tabs/scene_editor/inspector_panel.py

Panneau Inspecteur de ScenEd.
Affiche et édite les composants de l'entité sélectionnée.

Fonctionnalités :
  - En-tête entité (nom, tags, visible, locked)
  - Section par composant avec header pliable
  - Champs dynamiques générés depuis __editor_fields__ :
      float  → QDoubleSpinBox
      int    → QSpinBox
      str    → QLineEdit
      bool   → QCheckBox
      color  → bouton swatch + QColorDialog
      vec2   → deux QDoubleSpinBox côte à côte
      asset  → QLineEdit + bouton browse
  - Bouton "Add Component" avec menu
  - Suppression de composant (sauf Transform)
  - Signaux vers SceneEditorTab pour mutation du document
"""

from __future__ import annotations
from orvyx.editor.i18n import translate

import qtawesome as qta

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLabel, QLineEdit, QPushButton, QCheckBox,
    QDoubleSpinBox, QSpinBox, QScrollArea, QFrame,
    QToolButton, QColorDialog, QFileDialog, QMenu,
)
from PySide6.QtGui import QColor
from PySide6.QtCore import Qt, Signal

from orvyx.core.scene import (
    EntityData, ComponentData,
    ADDABLE_COMPONENTS, COMPONENT_DISPLAY_NAMES,
)
from orvyx.editor.ui.theme import get_editor_theme, icon_color


# ══════════════════════════════════════════════════════════════════════════════
#  Widgets de champs
# ══════════════════════════════════════════════════════════════════════════════

class _ColorButton(QPushButton):
    """Bouton swatch qui ouvre un QColorDialog."""
    color_changed = Signal(str)   # hex string

    def __init__(self, hex_value: str = "#ffffff", parent=None):
        super().__init__(parent)
        self.setFixedSize(32, 20)
        self._color = QColor(hex_value)
        self._refresh()
        self.clicked.connect(self._pick)

    def _refresh(self):
        self.setStyleSheet(
            f"background: {self._color.name()}; "
            f"border: 1px solid #555; border-radius: 3px;"
        )

    def _pick(self):
        c = QColorDialog.getColor(
            self._color, self,
            options=QColorDialog.ColorDialogOption.ShowAlphaChannel,
        )
        if c.isValid():
            self._color = c
            self._refresh()
            self.color_changed.emit(c.name())

    def set_color(self, hex_value: str):
        self._color = QColor(hex_value)
        self._refresh()

    @property
    def hex_value(self) -> str:
        return self._color.name()


class _AssetField(QWidget):
    """QLineEdit + bouton browse pour un chemin de fichier."""
    value_changed = Signal(str)

    def __init__(self, value: str = "", accept: str = "*.*", parent=None):
        super().__init__(parent)
        self._accept = accept
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)

        self._edit = QLineEdit(value)
        self._edit.setReadOnly(True)
        self._edit.setFixedHeight(22)
        lay.addWidget(self._edit, 1)

        self._btn = QToolButton()
        self._btn.setText("…")
        self._btn.setFixedSize(22, 22)
        self._btn.clicked.connect(self._browse)
        lay.addWidget(self._btn)

    def _browse(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "", self._edit.text(),
            f"Assets ({self._accept})"
        )
        if path:
            self._edit.setText(path)
            self.value_changed.emit(path)

    def set_value(self, v: str):
        self._edit.setText(v)

    @property
    def value(self) -> str:
        return self._edit.text()


class _Vec2Field(QWidget):
    """Deux QDoubleSpinBox X / Y côte à côte."""
    value_changed = Signal(float, float)

    def __init__(self, x: float = 0.0, y: float = 0.0,
                 min_v: float = -1e9, max_v: float = 1e9,
                 step: float = 1.0, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)

        for label, val in (("X", x), ("Y", y)):
            lbl = QLabel(label)
            lbl.setFixedWidth(10)
            lbl.setStyleSheet("color: #888; font-size: 10px;")
            spin = QDoubleSpinBox()
            spin.setRange(min_v, max_v)
            spin.setSingleStep(step)
            spin.setValue(val)
            spin.setFixedHeight(22)
            spin.setDecimals(3)
            lay.addWidget(lbl)
            lay.addWidget(spin, 1)
            if label == "X":
                self._x = spin
            else:
                self._y = spin

        self._x.valueChanged.connect(
            lambda _: self.value_changed.emit(self._x.value(), self._y.value())
        )
        self._y.valueChanged.connect(
            lambda _: self.value_changed.emit(self._x.value(), self._y.value())
        )

    def set_values(self, x: float, y: float):
        self._x.blockSignals(True)
        self._y.blockSignals(True)
        self._x.setValue(x)
        self._y.setValue(y)
        self._x.blockSignals(False)
        self._y.blockSignals(False)


# ══════════════════════════════════════════════════════════════════════════════
#  Section composant
# ══════════════════════════════════════════════════════════════════════════════

class _ComponentSection(QWidget):
    """
    Bloc pliable pour un composant.
    Header : nom + bouton supprimer.
    Body   : champs générés depuis editor_fields.
    """
    remove_requested = Signal(str)   # type_id
    prop_changed     = Signal(str, str, object)  # type_id, key, value

    def __init__(self, comp: ComponentData, i18n,
                 theme_name: str = "dark", parent=None):
        super().__init__(parent)
        self.i18n        = i18n
        self._theme_name = theme_name
        self._comp       = comp
        self._expanded   = True
        self._field_widgets: dict[str, QWidget] = {}

        self._setup_ui()
        self.apply_theme(theme_name)

    def _t(self, source: str) -> str:
        """Traduit un libellé de composant (marqué QT_TRANSLATE_NOOP("Components", ...))."""
        return translate("Components", source)

    # ------------------------------------------------------------------
    def _setup_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Header
        self._header_widget = QWidget()
        self._header_widget.setFixedHeight(26)
        hlay = QHBoxLayout(self._header_widget)
        hlay.setContentsMargins(6, 0, 4, 0)
        hlay.setSpacing(4)

        self._btn_expand = QToolButton()
        self._btn_expand.setFixedSize(16, 16)
        self._btn_expand.clicked.connect(self._toggle_expand)

        name_key = COMPONENT_DISPLAY_NAMES.get(self._comp.type_id, self._comp.type_id)
        self._lbl_name = QLabel(self._t(name_key))
        self._lbl_name.setStyleSheet("font-size: 11px; font-weight: bold;")

        hlay.addWidget(self._btn_expand)
        hlay.addWidget(self._lbl_name, 1)

        if self._comp.type_id != "Transform":
            self._btn_remove = QToolButton()
            self._btn_remove.setFixedSize(16, 16)
            self._btn_remove.clicked.connect(
                lambda: self.remove_requested.emit(self._comp.type_id)
            )
            hlay.addWidget(self._btn_remove)
        else:
            self._btn_remove = None

        root.addWidget(self._header_widget)

        # Séparateur
        self._sep = QFrame()
        self._sep.setFrameShape(QFrame.Shape.HLine)
        self._sep.setFixedHeight(1)
        root.addWidget(self._sep)

        # Body
        self._body = QWidget()
        body_lay = QFormLayout(self._body)
        body_lay.setContentsMargins(10, 4, 6, 6)
        body_lay.setSpacing(4)
        body_lay.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        self._build_fields(body_lay)
        root.addWidget(self._body)

    def _build_fields(self, form: QFormLayout):
        for f in self._comp.editor_fields:
            key     = f["key"]
            label   = self._t(f["label"])
            ftype   = f["type"]
            value   = self._comp.props.get(key, f["default"])
            widget  = self._make_field(f, ftype, value, key)
            if widget:
                lbl = QLabel(label)
                lbl.setStyleSheet("font-size: 10px;")
                form.addRow(lbl, widget)
                self._field_widgets[key] = widget

    def _make_field(self, field_def: dict, ftype: str,
                    value, key: str) -> QWidget | None:
        if ftype == "float":
            w = QDoubleSpinBox()
            w.setRange(field_def.get("min", -1e9), field_def.get("max", 1e9))
            w.setSingleStep(field_def.get("step", 1.0))
            w.setDecimals(3)
            w.setValue(float(value))
            w.setFixedHeight(22)
            w.valueChanged.connect(
                lambda v, k=key: self.prop_changed.emit(self._comp.type_id, k, v)
            )
            return w

        elif ftype == "int":
            w = QSpinBox()
            w.setRange(int(field_def.get("min", -999999)),
                       int(field_def.get("max",  999999)))
            w.setValue(int(value))
            w.setFixedHeight(22)
            w.valueChanged.connect(
                lambda v, k=key: self.prop_changed.emit(self._comp.type_id, k, v)
            )
            return w

        elif ftype == "str":
            w = QLineEdit(str(value))
            w.setFixedHeight(22)
            w.textChanged.connect(
                lambda v, k=key: self.prop_changed.emit(self._comp.type_id, k, v)
            )
            return w

        elif ftype == "bool":
            w = QCheckBox()
            w.setChecked(bool(value))
            w.toggled.connect(
                lambda v, k=key: self.prop_changed.emit(self._comp.type_id, k, v)
            )
            return w

        elif ftype == "color":
            w = _ColorButton(str(value))
            w.color_changed.connect(
                lambda v, k=key: self.prop_changed.emit(self._comp.type_id, k, v)
            )
            return w

        elif ftype == "vec2":
            # valeur attendue : [x, y] ou (x, y)
            if isinstance(value, (list, tuple)) and len(value) >= 2:
                x, y = float(value[0]), float(value[1])
            else:
                x, y = 0.0, 0.0
            w = _Vec2Field(x, y,
                           min_v=field_def.get("min", -1e9),
                           max_v=field_def.get("max",  1e9),
                           step =field_def.get("step", 1.0))
            w.value_changed.connect(
                lambda vx, vy, k=key: self.prop_changed.emit(
                    self._comp.type_id, k, [vx, vy]
                )
            )
            return w

        elif ftype == "asset":
            w = _AssetField(str(value), field_def.get("accept", "*.*"))
            w.value_changed.connect(
                lambda v, k=key: self.prop_changed.emit(self._comp.type_id, k, v)
            )
            return w

        return None

    # ------------------------------------------------------------------
    def _toggle_expand(self):
        self._expanded = not self._expanded
        self._body.setVisible(self._expanded)
        self._update_expand_icon()

    def _update_expand_icon(self):
        color = icon_color(self._theme_name)
        name  = "fa5s.chevron-down" if self._expanded else "fa5s.chevron-right"
        self._btn_expand.setIcon(qta.icon(name, color=color))

    # ------------------------------------------------------------------
    def apply_theme(self, theme_name: str):
        self._theme_name = theme_name
        color = icon_color(theme_name)
        et    = get_editor_theme(theme_name)
        app_t = et["app"]
        ed_t  = et["editor"]

        self._header_widget.setStyleSheet(
            f"background: {app_t['surface']}; border-bottom: 1px solid {app_t['border']};"
        )
        self._lbl_name.setStyleSheet(
            f"font-size: 11px; font-weight: bold; color: {app_t['fg']}; background: transparent;"
        )
        self._sep.setStyleSheet(f"background: {app_t['border']};")

        btn_style = (
            f"QToolButton {{ background: transparent; border: none; border-radius: 3px; }}"
            f"QToolButton:hover {{ background: {app_t['hover']}; }}"
        )
        self._btn_expand.setStyleSheet(btn_style)
        self._update_expand_icon()

        if self._btn_remove:
            self._btn_remove.setIcon(qta.icon("fa5s.times", color="#cc4444"))
            self._btn_remove.setStyleSheet(btn_style)
            self._btn_remove.setToolTip(translate("SceneEd", "Remove component"))

        spin_style = (
            f"QDoubleSpinBox, QSpinBox, QLineEdit {{"
            f"  background: {ed_t['bg']}; color: {ed_t['fg']};"
            f"  border: 1px solid {app_t['border']}; border-radius: 3px; padding: 0 3px;"
            f"  font-size: 11px;"
            f"}}"
        )
        cb_style = (
            f"QCheckBox {{ color: {ed_t['fg']}; font-size: 11px; }}"
            f"QCheckBox::indicator {{"
            f"  width: 14px; height: 14px;"
            f"  border: 1px solid {app_t['accent']};"
            f"  border-radius: 2px; background: {ed_t['bg']};"
            f"}}"
            f"QCheckBox::indicator:checked {{ background: {app_t['accent']}; }}"
        )
        self._body.setStyleSheet(spin_style + cb_style)

        for lbl in self._body.findChildren(QLabel):
            lbl.setStyleSheet(f"font-size: 10px; color: {app_t['fg_dim']};")

    # ------------------------------------------------------------------
    def sync_from_entity(self, entity: EntityData):
        """Re-lit les props du composant et met à jour les widgets."""
        comp = entity.get_component(self._comp.type_id)
        if not comp:
            return
        for key, widget in self._field_widgets.items():
            value = comp.props.get(key)
            if value is None:
                continue
            widget.blockSignals(True)
            if isinstance(widget, QDoubleSpinBox):
                widget.setValue(float(value))
            elif isinstance(widget, QSpinBox):
                widget.setValue(int(value))
            elif isinstance(widget, QLineEdit):
                widget.setText(str(value))
            elif isinstance(widget, QCheckBox):
                widget.setChecked(bool(value))
            elif isinstance(widget, _ColorButton):
                widget.set_color(str(value))
            elif isinstance(widget, _AssetField):
                widget.set_value(str(value))
            elif isinstance(widget, _Vec2Field):
                if isinstance(value, (list, tuple)) and len(value) >= 2:
                    widget.set_values(float(value[0]), float(value[1]))
            widget.blockSignals(False)


# ══════════════════════════════════════════════════════════════════════════════
#  InspectorPanel
# ══════════════════════════════════════════════════════════════════════════════

class InspectorPanel(QWidget):
    """
    Panneau latéral droit de SceneEd.

    Signaux vers SceneEditorTab :
        component_added(uid, type_id)
        component_removed(uid, type_id)
        prop_changed(uid, type_id, key, value)
        entity_name_changed(uid, new_name)
        entity_tag_changed(uid, tags)
        entity_visible_changed(uid, bool)
        entity_locked_changed(uid, bool)
    """

    component_added       = Signal(str, str)          # uid, type_id
    component_removed     = Signal(str, str)          # uid, type_id
    prop_changed          = Signal(str, str, str, object)  # uid, type_id, key, value
    entity_name_changed   = Signal(str, str)          # uid, new_name
    entity_tag_changed    = Signal(str, list)         # uid, tags
    entity_visible_changed= Signal(str, bool)
    entity_locked_changed = Signal(str, bool)

    def __init__(self, i18n, theme_name: str = "dark", parent=None) -> None:
        super().__init__(parent)
        self.i18n        = i18n
        self._theme_name = theme_name
        self._entity: EntityData | None = None
        self._sections: list[_ComponentSection] = []

        self._setup_ui()
        self.apply_theme(theme_name)


    # ──────────────────────────────────────────────────────────────────────────
    #  Construction UI
    # ──────────────────────────────────────────────────────────────────────────

    def _setup_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_header())

        # Zone scrollable pour les composants
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)

        self._content = QWidget()
        self._content_layout = QVBoxLayout(self._content)
        self._content_layout.setContentsMargins(0, 0, 0, 0)
        self._content_layout.setSpacing(0)
        self._content_layout.addStretch(1)

        self._scroll.setWidget(self._content)
        root.addWidget(self._scroll, 1)

        root.addWidget(self._build_add_comp_bar())

        self._show_empty_state()

    def _build_header(self) -> QWidget:
        self._header = QWidget()
        self._header.setFixedHeight(80)
        lay = QVBoxLayout(self._header)
        lay.setContentsMargins(8, 6, 8, 6)
        lay.setSpacing(4)

        # Ligne 1 : nom
        name_row = QHBoxLayout()
        name_row.setSpacing(4)
        self._lbl_name_label = QLabel(translate("SceneEd", "Name"))
        self._lbl_name_label.setFixedWidth(40)
        self._edit_name = QLineEdit()
        self._edit_name.setFixedHeight(22)
        self._edit_name.setPlaceholderText("Entity")
        self._edit_name.textChanged.connect(self._on_name_changed)
        name_row.addWidget(self._lbl_name_label)
        name_row.addWidget(self._edit_name, 1)

        # Visible / Locked
        self._chk_visible = QCheckBox(translate("SceneEd", "Visible"))
        self._chk_locked  = QCheckBox(translate("SceneEd", "Locked"))
        self._chk_visible.toggled.connect(self._on_visible_changed)
        self._chk_locked.toggled.connect(self._on_locked_changed)
        flags_row = QHBoxLayout()
        flags_row.addWidget(self._chk_visible)
        flags_row.addWidget(self._chk_locked)
        flags_row.addStretch()

        lay.addLayout(name_row)
        lay.addLayout(flags_row)

        return self._header

    def _build_add_comp_bar(self) -> QWidget:
        bar = QWidget()
        self._add_comp_bar = bar
        bar.setFixedHeight(36)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(8, 4, 8, 4)

        self._btn_add_comp = QPushButton(translate("SceneEd", "Add Component"))
        self._btn_add_comp.setFixedHeight(26)
        self._btn_add_comp.clicked.connect(self._show_add_comp_menu)
        self._btn_add_comp.setEnabled(False)
        lay.addWidget(self._btn_add_comp)

        return bar

    # ──────────────────────────────────────────────────────────────────────────
    #  Thème
    # ──────────────────────────────────────────────────────────────────────────

    def apply_theme(self, theme_name: str):
        self._theme_name = theme_name
        et    = get_editor_theme(theme_name)
        app_t = et["app"]
        ed_t  = et["editor"]

        self._lbl_name_label.setStyleSheet(
            f"font-size: 10px; font-weight: bold; color: {app_t['fg_dim']}; background: transparent;"
        )

        chk_style = (
            f"QCheckBox {{ color: {ed_t['fg']}; font-size: 11px; }}"
            f"QCheckBox::indicator {{"
            f"  width: 14px; height: 14px;"
            f"  border: 1px solid {app_t['accent']};"
            f"  border-radius: 2px; background: {ed_t['bg']};"
            f"}}"
            f"QCheckBox::indicator:checked {{ background: {app_t['accent']}; }}"
        )
        self._chk_visible.setStyleSheet(chk_style)
        self._chk_locked.setStyleSheet(chk_style)

        self.setStyleSheet(f"""
            QWidget#inspector_header {{
                background: {app_t['surface']};
                border-bottom: 1px solid {app_t['border']};
            }}
            QLineEdit {{
                background: {ed_t['bg']}; color: {ed_t['fg']};
                border: 1px solid {app_t['border']}; border-radius: 3px;
                padding: 0 4px; font-size: 11px;
            }}
            QScrollArea {{ background: {app_t['bg']}; border: none; }}
            QWidget {{ background: {app_t['bg']}; }}
        """)

        for comp_widget in getattr(self, "_sections", []):
            comp_widget.apply_theme(theme_name)

    # ──────────────────────────────────────────────────────────────────────────
    #  API publique
    # ──────────────────────────────────────────────────────────────────────────

    def set_entity(self, entity: EntityData | None) -> None:
        if hasattr(self, "_multi_lbl"):
            self._multi_lbl.setVisible(False)
        self._entity = entity
        self._clear_sections()

        if entity is None:
            self._show_empty_state()
            self._header.setEnabled(False)
            self._btn_add_comp.setEnabled(False)
            return

        self._header.setEnabled(True)
        self._btn_add_comp.setEnabled(True)
        self._hide_empty_state()

        # Header
        self._edit_name.blockSignals(True)
        self._chk_visible.blockSignals(True)
        self._chk_locked.blockSignals(True)
        self._edit_name.setText(entity.name)
        self._chk_visible.setChecked(entity.visible)
        self._chk_locked.setChecked(entity.locked)
        self._edit_name.blockSignals(False)
        self._chk_visible.blockSignals(False)
        self._chk_locked.blockSignals(False)

        # Sections composants
        for comp in entity.components:
            self._add_section(comp)

    def set_multi_selection(self, count: int) -> None:
        if hasattr(self, "_multi_lbl"):
            pass
        self._entity = None
        self._clear_sections()
        self._header.setEnabled(False)
        self._btn_add_comp.setEnabled(False)
        self._hide_empty_state()

        self._multi_count = count
        if not hasattr(self, "_multi_lbl"):
            self._multi_lbl = QLabel("")
            self._multi_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._multi_lbl.setStyleSheet("color: #44445a; font-size: 11px;")
            self._content_layout.insertWidget(0, self._multi_lbl)
        self._multi_lbl.setText(translate("SceneEd", "{count} entities selected").format(count=count))
        self._multi_lbl.setVisible(True)

    def refresh(self, entity: EntityData | None = None) -> None:
        """Rafraîchit les valeurs sans reconstruire entièrement."""
        if entity:
            self._entity = entity
        if self._entity is None:
            return
        for section in self._sections:
            section.sync_from_entity(self._entity)

    # ──────────────────────────────────────────────────────────────────────────
    #  Sections composants
    # ──────────────────────────────────────────────────────────────────────────

    def _add_section(self, comp: ComponentData) -> None:
        section = _ComponentSection(
            comp, self.i18n, self._theme_name
        )
        section.remove_requested.connect(self._on_remove_comp)
        section.prop_changed.connect(self._on_prop_changed)

        # Insère avant le stretch
        idx = self._content_layout.count() - 1
        self._content_layout.insertWidget(idx, section)
        self._sections.append(section)

    def _clear_sections(self) -> None:
        for section in self._sections:
            self._content_layout.removeWidget(section)
            section.deleteLater()
        self._sections.clear()

    def _show_empty_state(self) -> None:
        if not hasattr(self, "_empty_lbl"):
            self._empty_lbl = QLabel(translate("SceneEd", "No entity selected\nSelect an entity in the hierarchy or canvas"))
            self._empty_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._empty_lbl.setStyleSheet("color: #44445a; font-size: 11px;")
            self._content_layout.insertWidget(0, self._empty_lbl)
        self._empty_lbl.setVisible(True)

    def _hide_empty_state(self) -> None:
        if hasattr(self, "_empty_lbl"):
            self._empty_lbl.setVisible(False)

    # ──────────────────────────────────────────────────────────────────────────
    #  Add Component menu
    # ──────────────────────────────────────────────────────────────────────────

    def _show_add_comp_menu(self) -> None:
        if self._entity is None:
            return

        menu = QMenu(self)

        et = get_editor_theme(self._theme_name)
        app_t = et["app"]
        ed_t = et["editor"]

        menu.setStyleSheet(
            f"""
            QMenu {{
                background: {ed_t['bg']};
                color: {ed_t['fg']};
                border: 1px solid {app_t['border']};
            }}

            QMenu::item:selected {{
                background: {app_t['hover']};
            }}

            QMenu::item:disabled {{
                color: {app_t['fg_dim']};
            }}
            """
        )

        for type_id in ADDABLE_COMPONENTS:
            name_key = COMPONENT_DISPLAY_NAMES.get(type_id, type_id)
            act = menu.addAction(self._t(name_key))

            already = self._entity.has_component(type_id)
            act.setEnabled(not already)

            act.triggered.connect(
                lambda checked=False, t=type_id: self._on_add_comp(t)
            )

        menu.exec(
            self._btn_add_comp.mapToGlobal(
                self._btn_add_comp.rect().topLeft()
            )
        )

    def _on_add_comp(self, type_id: str) -> None:
        if self._entity is None:
            return
        comp = self._entity.add_component(type_id)
        if comp:
            self._add_section(comp)
            self.component_added.emit(self._entity.uid, type_id)

    def _on_remove_comp(self, type_id: str) -> None:
        if self._entity is None:
            return
        if self._entity.remove_component(type_id):
            # Retire la section correspondante
            for section in list(self._sections):
                if section._comp.type_id == type_id:
                    self._content_layout.removeWidget(section)
                    section.deleteLater()
                    self._sections.remove(section)
                    break
            self.component_removed.emit(self._entity.uid, type_id)

    # ──────────────────────────────────────────────────────────────────────────
    #  Handlers header entité
    # ──────────────────────────────────────────────────────────────────────────

    def _on_name_changed(self, text: str) -> None:
        if self._entity and text.strip():
            self._entity.name = text.strip()
            self.entity_name_changed.emit(self._entity.uid, text.strip())

    def _on_visible_changed(self, checked: bool) -> None:
        if self._entity:
            self._entity.visible = checked
            self.entity_visible_changed.emit(self._entity.uid, checked)

    def _on_locked_changed(self, checked: bool) -> None:
        if self._entity:
            self._entity.locked = checked
            self.entity_locked_changed.emit(self._entity.uid, checked)

    def _on_prop_changed(self, type_id: str, key: str, value) -> None:
        if self._entity is None:
            return
        comp = self._entity.get_component(type_id)
        if comp:
            comp.props[key] = value
        if self._entity:
            self.prop_changed.emit(self._entity.uid, type_id, key, value)

    # ──────────────────────────────────────────────────────────────────────────
    #  Refresh i18n
    # ──────────────────────────────────────────────────────────────────────────

    def refresh_i18n(self) -> None:
        self._lbl_name_label.setText(translate("SceneEd", "Name"))
        self._chk_visible.setText(translate("SceneEd", "Visible"))
        self._chk_locked.setText(translate("SceneEd", "Locked"))
        self._btn_add_comp.setText(translate("SceneEd", "Add Component"))
        if hasattr(self, "_empty_lbl"):
            self._empty_lbl.setText(translate("SceneEd", "No entity selected\nSelect an entity in the hierarchy or canvas"))
        if hasattr(self, "_multi_lbl") and self._multi_lbl.isVisible():
            self._multi_lbl.setText(
                translate("SceneEd", "{count} entities selected").format(count=self._multi_count)
            )