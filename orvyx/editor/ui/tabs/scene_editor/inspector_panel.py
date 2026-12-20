"""
orvyx/editor/ui/tabs/scene_editor/inspector_panel.py

Panneau Inspecteur de ScenEd (panneau ancrable commun) : composants de
l'entité sélectionnée.

  - En-tête entité (nom, visible, verrouillé)
  - Une section pliable par composant
  - Champs générés depuis ``editor_fields`` :
      float → QDoubleSpinBox, int → QSpinBox, str → QLineEdit, bool → QCheckBox,
      color → pastille + QColorDialog, vec2 → deux QDoubleSpinBox,
      asset → QLineEdit + bouton parcourir
  - « Ajouter un composant » (menu), suppression (sauf Transform)
  - Chaque modification enregistre un point d'annulation ; les changements
    successifs d'un même champ (frappe, flèches) n'en font qu'un.

Couleurs : rôles du ThemeManager ; textes : contextes « SceneEd » et « Components ».
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from PySide6.QtCore import QCoreApplication, QEvent, Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox, QColorDialog, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout, QFrame, QHBoxLayout,
    QLabel, QLineEdit, QMenu, QPushButton, QScrollArea, QSizePolicy, QSpinBox, QToolButton,
    QVBoxLayout, QWidget,
)

from orvyx.core.scene import (
    COMPONENT_DISPLAY_NAMES, COMPONENT_GROUPS, ComponentData, EntityData, SceneDocument,
)
from orvyx.core.shaders import SHADER_COMPONENTS, parse_uniforms
from orvyx.editor.i18n import QT_TRANSLATE_NOOP, translate
from orvyx.editor.ui.common.choice_box import ChoiceBox, offer
from orvyx.editor.ui.common.dock import OrvyxDockWidget
from orvyx.editor.ui.tabs.language_editor.dialogue_editor import ActionListEditor
from orvyx.editor.ui.tabs.scene_editor.particle_preview import ParticlePreviewDialog
from orvyx.editor.ui.common.metrics import Metrics, Spacing
from orvyx.editor.ui.common.theme_manager import ThemeManager
from orvyx.editor.ui.tabs.scene_editor.sprite_images import relative_asset, resolve_asset

#: Composants qui ont une fenêtre d'aperçu (bouton « Aperçu… » de leur section).
PREVIEWABLE = ("ParticleEmitter", "Shader", "ScreenShader")

FIELD_HEIGHT = 22
#: Largeur minimale d'un champ : sans elle, Qt réserve la place du plus grand
#: nombre de la plage (±1e9) et l'inspecteur déborde.
FIELD_MIN_WIDTH = 56


def shader_fields(comp: ComponentData, root: str | Path | None) -> list[dict]:
    """Réglages déclarés par le shader du projet d'un composant Shader ou
    ScreenShader (ses ``uniform``, voir :mod:`orvyx.core.shaders`) ; vide sinon."""
    if comp.type_id not in SHADER_COMPONENTS:
        return []
    path = resolve_asset(str(comp.props.get("asset") or ""), root)
    try:
        source = path.read_text(encoding="utf-8") if path is not None else ""
    except OSError:
        return []
    return [{k: v for k, v in f.items() if k != "glsl"} for f in parse_uniforms(source)]


def _compact(widget: QWidget) -> QWidget:
    widget.setFixedHeight(FIELD_HEIGHT)
    widget.setMinimumWidth(FIELD_MIN_WIDTH)
    widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    return widget


def _input_css(t: ThemeManager) -> str:
    """Champs de saisie et cases à cocher de l'inspecteur."""
    return f"""
        QDoubleSpinBox, QSpinBox, QLineEdit {{
            background: {t.get_css("surface")}; color: {t.get_css("text")};
            border: {Metrics.BORDER}px solid {t.get_css("border")};
            border-radius: {Metrics.RADIUS}px; padding: 0 {Spacing.XS}px;
        }}
        QDoubleSpinBox:focus, QSpinBox:focus, QLineEdit:focus {{ border-color: {t.get_css("accent")}; }}
        /* Pas de flèches (dessinées comme des traits une fois le champ stylé) :
           molette, flèches du clavier ou saisie */
        QDoubleSpinBox::up-button, QDoubleSpinBox::down-button,
        QSpinBox::up-button, QSpinBox::down-button {{ width: 0; border: none; }}
        QDoubleSpinBox:disabled, QSpinBox:disabled, QLineEdit:disabled {{ color: {t.get_css("text.dim")}; }}
        QCheckBox {{ color: {t.get_css("text")}; }}
        QCheckBox:disabled {{ color: {t.get_css("text.dim")}; }}
        QLabel {{ background: transparent; }}
    """


# ══════════════════════════════════════════════════════════════════════════════
#  Widgets de champs
# ══════════════════════════════════════════════════════════════════════════════

class _ColorButton(QPushButton):
    """Pastille qui ouvre un QColorDialog."""
    color_changed = Signal(str)   # "#rrggbb"

    def __init__(self, hex_value: str = "", parent=None):
        super().__init__(parent)
        self.setFixedSize(Metrics.SWATCH + Spacing.MD + Spacing.XS, Metrics.SWATCH - Spacing.XS)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._color = QColor(hex_value)
        self._refresh()
        self.clicked.connect(self._pick)

    def _refresh(self):
        border = ThemeManager.instance().get_css("border")
        self.setStyleSheet(f"background: {self._color.name()}; "
                           f"border: {Metrics.BORDER}px solid {border}; border-radius: 3px;")

    def _pick(self):
        c = QColorDialog.getColor(self._color, self, translate("SceneEd", "Choose a color"),
                                  QColorDialog.ColorDialogOption.ShowAlphaChannel)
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
    """QLineEdit + bouton parcourir pour un chemin de fichier.

    ``root`` (racine du projet) : un fichier choisi dans le projet est
    enregistré relatif à elle (``assets/heros.png``), pour que le projet
    puisse être déplacé.
    """
    value_changed = Signal(str)

    def __init__(self, value: str = "", accept: str = "*.*", root: str | None = None, parent=None):
        super().__init__(parent)
        self._accept = accept
        self._root = root
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(Spacing.XS)

        self._edit = _compact(QLineEdit(value))
        self._edit.setReadOnly(True)
        lay.addWidget(self._edit, 1)

        self._btn = QToolButton()
        self._btn.setText("…")
        self._btn.setToolTip(translate("SceneEd", "Choose a file"))
        self._btn.setFixedSize(FIELD_HEIGHT, FIELD_HEIGHT)
        self._btn.clicked.connect(self._browse)
        lay.addWidget(self._btn)
        self.setAcceptDrops(True)                  # fichier glissé depuis le panneau Projet

    def _accepts(self, path: str) -> bool:
        from fnmatch import fnmatch
        name = Path(path).name.lower()
        return any(fnmatch(name, pat.lower()) for pat in self._accept.split())

    def _dropped(self, event) -> str | None:
        mime = event.mimeData()
        for url in mime.urls() if mime.hasUrls() else []:
            if url.isLocalFile() and self._accepts(url.toLocalFile()):
                return url.toLocalFile()
        return None

    def dragEnterEvent(self, event) -> None:  # noqa: N802 (API Qt)
        if self._dropped(event):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event) -> None:  # noqa: N802 (API Qt)
        path = self._dropped(event)
        if path:
            self.choose(path)
            event.acceptProposedAction()

    def _browse(self):
        current = resolve_asset(self._edit.text(), self._root)
        start = str(current) if current is not None else (self._root or "")
        path, _ = QFileDialog.getOpenFileName(
            self, translate("SceneEd", "Choose a file"), start,
            translate("SceneEd", "Assets ({patterns})").format(patterns=self._accept))
        if path:
            self.choose(path)

    def choose(self, path: str) -> None:
        """Fichier choisi : enregistré relatif au projet s'il en fait partie."""
        value = relative_asset(path, self._root)
        self._edit.setText(value)
        self._edit.setToolTip(value)
        self.value_changed.emit(value)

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
        lay.setSpacing(Spacing.XS)
        spins = []
        for label, val in (("X", x), ("Y", y)):
            lbl = QLabel(label)
            lbl.setObjectName("inspector_field_label")
            spin = _compact(QDoubleSpinBox())
            spin.setRange(min_v, max_v)
            spin.setSingleStep(step)
            spin.setDecimals(3)
            spin.setValue(val)
            lay.addWidget(lbl)
            lay.addWidget(spin, 1)
            spins.append(spin)
        self._x, self._y = spins
        for spin in spins:
            spin.valueChanged.connect(
                lambda _: self.value_changed.emit(self._x.value(), self._y.value()))

    def set_values(self, x: float, y: float):
        for spin, v in ((self._x, x), (self._y, y)):
            spin.blockSignals(True)
            spin.setValue(v)
            spin.blockSignals(False)


# ══════════════════════════════════════════════════════════════════════════════
#  Section composant
# ══════════════════════════════════════════════════════════════════════════════

class _ComponentSection(QWidget):
    """
    Bloc pliable pour un composant.
    En-tête : nom + bouton supprimer. Corps : champs générés depuis editor_fields.
    """
    remove_requested  = Signal(str)               # type_id
    prop_changed      = Signal(str, str, object)  # type_id, key, value
    preview_requested = Signal(str)               # type_id (aperçu des particules)

    def __init__(self, comp: ComponentData, parent=None, *, asset_root: str | None = None,
                 catalog=None):
        super().__init__(parent)
        self._asset_root = asset_root
        self._catalog = catalog
        self.setObjectName("inspector_section")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._comp       = comp
        self._expanded   = True
        self._field_widgets: dict[str, QWidget] = {}
        self._setup_ui()
        self.apply_theme()

    @property
    def type_id(self) -> str:
        return self._comp.type_id

    def _setup_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self._header_widget = QWidget()
        self._header_widget.setObjectName("inspector_section_header")
        self._header_widget.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._header_widget.setFixedHeight(Metrics.PANEL_HEADER_HEIGHT - 2)
        hlay = QHBoxLayout(self._header_widget)
        hlay.setContentsMargins(Spacing.XS, 0, Spacing.XS, 0)
        hlay.setSpacing(Spacing.XS)

        self._btn_expand = QToolButton()
        self._btn_expand.setAutoRaise(True)
        self._btn_expand.setFixedSize(Metrics.BUTTON_XS, Metrics.BUTTON_XS)
        self._btn_expand.clicked.connect(self._toggle_expand)

        self._lbl_name = QLabel()
        self._lbl_name.setObjectName("inspector_section_title")

        hlay.addWidget(self._btn_expand)
        hlay.addWidget(self._lbl_name, 1)

        self._btn_remove: QToolButton | None = None
        if self._comp.type_id != "Transform":       # Transform est obligatoire
            self._btn_remove = QToolButton()
            self._btn_remove.setAutoRaise(True)
            self._btn_remove.setFixedSize(Metrics.BUTTON_XS, Metrics.BUTTON_XS)
            self._btn_remove.clicked.connect(lambda: self.remove_requested.emit(self._comp.type_id))
            hlay.addWidget(self._btn_remove)
        root.addWidget(self._header_widget)

        self._body = QWidget()
        self._form = QFormLayout(self._body)
        self._form.setContentsMargins(Spacing.MD, Spacing.SM, Spacing.SM, Spacing.SM)
        self._form.setHorizontalSpacing(Spacing.SM)
        self._form.setVerticalSpacing(Spacing.XS)
        self._form.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self._form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self._field_labels: list[tuple[QLabel, str]] = []
        self._choice_fields: list[tuple[QComboBox, list]] = []
        self._build_fields()
        self._btn_preview: QPushButton | None = None
        if self._comp.type_id in PREVIEWABLE:
            self._btn_preview = QPushButton()
            self._btn_preview.setObjectName("inspector_preview")
            self._btn_preview.clicked.connect(lambda: self.preview_requested.emit(self._comp.type_id))
            self._form.addRow(self._btn_preview)
        root.addWidget(self._body)
        self.retranslate()

    def fields(self) -> list[dict]:
        """Champs affichés : ceux du composant, plus les réglages de son shader."""
        return self._comp.editor_fields + shader_fields(self._comp, self._asset_root)

    def _build_fields(self):
        for f in self.fields():
            key = f["key"]
            value = self._comp.props.get(key)
            if value is None:
                value = self._comp.default_value(key)
            if value is None:
                value = f.get("default")
            widget = self._make_field(f, f["type"], value, key)
            if widget:
                lbl = QLabel()
                lbl.setObjectName("inspector_field_label")
                lbl.setWordWrap(True)        # un long libellé passe à la ligne sans élargir le panneau
                self._form.addRow(lbl, widget)
                self._field_labels.append((lbl, f["label"]))
                self._field_widgets[key] = widget

    def _emit(self, key: str, value) -> None:
        self.prop_changed.emit(self._comp.type_id, key, value)

    def _make_field(self, field_def: dict, ftype: str, value, key: str) -> QWidget | None:
        if ftype == "float":
            w = _compact(QDoubleSpinBox())
            w.setRange(field_def.get("min", -1e9), field_def.get("max", 1e9))
            w.setSingleStep(field_def.get("step", 1.0))
            w.setDecimals(3)
            w.setValue(float(value))
            w.valueChanged.connect(lambda v, k=key: self._emit(k, v))
            return w
        if ftype == "int":
            w = _compact(QSpinBox())
            w.setRange(int(field_def.get("min", -999999)), int(field_def.get("max", 999999)))
            w.setValue(int(value))
            w.valueChanged.connect(lambda v, k=key: self._emit(k, v))
            return w
        if ftype == "str" and field_def.get("source"):
            # Nom à choisir dans le projet (zone, chemin de ronde, dialogue…)
            w = _compact(ChoiceBox())
            offer(w, self._catalog, field_def["source"])
            w.setText(str(value))
            w.editTextChanged.connect(lambda v, k=key: self._emit(k, v))
            return w
        if ftype == "str":
            w = _compact(QLineEdit(str(value)))
            w.textChanged.connect(lambda v, k=key: self._emit(k, v))
            return w
        if ftype == "bool":
            w = QCheckBox()
            w.setChecked(bool(value))
            w.toggled.connect(lambda v, k=key: self._emit(k, v))
            return w
        if ftype == "color":
            w = _ColorButton(str(value))
            w.color_changed.connect(lambda v, k=key: self._emit(k, v))
            return w
        if ftype == "vec2":
            if isinstance(value, (list, tuple)) and len(value) >= 2:
                x, y = float(value[0]), float(value[1])
            else:
                x, y = 0.0, 0.0
            w = _Vec2Field(x, y, min_v=field_def.get("min", -1e9),
                           max_v=field_def.get("max", 1e9), step=field_def.get("step", 1.0))
            w.value_changed.connect(lambda vx, vy, k=key: self._emit(k, [vx, vy]))
            return w
        if ftype == "asset":
            w = _AssetField(str(value), field_def.get("accept", "*.*"), self._asset_root)
            w.value_changed.connect(lambda v, k=key: self._emit(k, v))
            return w
        if ftype == "actions":
            # Liste d'actions sans script (actions à la mort…), comme dans LangEd
            w = ActionListEditor()
            w.set_catalog(self._catalog)
            w.set_actions(value if isinstance(value, list) else [])
            w.changed.connect(lambda a, k=key: self._emit(k, list(a)))
            return w
        if ftype == "choice":
            # Liste de valeurs : (valeur enregistrée, libellé traduit dans « Components »).
            w = _compact(QComboBox())
            for choice, _label in field_def.get("choices", []):
                w.addItem("", choice)
            w.setCurrentIndex(max(0, w.findData(value)))
            w.currentIndexChanged.connect(lambda i, k=key, c=w: self._emit(k, c.itemData(i)))
            self._choice_fields.append((w, field_def.get("choices", [])))
            return w
        return None

    def _toggle_expand(self):
        self._expanded = not self._expanded
        self._body.setVisible(self._expanded)
        self._update_expand_icon()

    def _update_expand_icon(self):
        t = ThemeManager.instance()
        self._btn_expand.setIcon(t.get_icon("nav.expand" if self._expanded else "nav.collapse",
                                            "text.secondary"))

    def apply_theme(self):
        t = ThemeManager.instance()
        self.setStyleSheet(f"""
            QWidget#inspector_section {{ background: {t.get_css("window.bg")}; }}
            QWidget#inspector_section_header {{
                background: {t.get_css("surface")};
                border-top: {Metrics.BORDER}px solid {t.get_css("border")};
                border-bottom: {Metrics.BORDER}px solid {t.get_css("border")};
            }}
            QLabel#inspector_section_title {{ color: {t.get_css("text")}; font-weight: bold; }}
            QLabel#inspector_field_label {{ color: {t.get_css("text.secondary")}; }}
        """ + _input_css(t))
        self._update_expand_icon()
        if self._btn_remove:
            self._btn_remove.setIcon(t.get_icon("nav.close", "danger"))
        if self._btn_preview:
            self._btn_preview.setIcon(t.get_icon("particles" if self._comp.type_id == "ParticleEmitter"
                                                 else "view.eye"))
        for w in self._field_widgets.values():
            if isinstance(w, _ColorButton):
                w._refresh()

    def retranslate(self):
        name = COMPONENT_DISPLAY_NAMES.get(self._comp.type_id, self._comp.type_id)
        self._lbl_name.setText(translate("Components", name))
        for lbl, source in self._field_labels:
            lbl.setText(translate("Components", source))
        for combo, choices in self._choice_fields:
            for i, (_value, label) in enumerate(choices):
                combo.setItemText(i, translate("Components", label))
        if self._btn_remove:
            self._btn_remove.setToolTip(translate("SceneEd", "Remove component"))
        if self._btn_preview:
            self._btn_preview.setText(translate("SceneEd", "Preview…"))
            self._btn_preview.setToolTip(
                translate("SceneEd", "Animated preview with sliders")
                if self._comp.type_id == "ParticleEmitter"
                else translate("SceneEd", "Animated preview of the shader, without running the game"))

    def sync_from_entity(self, entity: EntityData):
        """Re-lit les propriétés du composant et met à jour les champs."""
        comp = entity.get_component(self._comp.type_id)
        if not comp:
            return
        self._comp = comp
        for key, widget in self._field_widgets.items():
            value = comp.props.get(key)
            if value is None:
                value = comp.default_value(key)
            if value is None:
                continue
            widget.blockSignals(True)
            if isinstance(widget, QDoubleSpinBox):
                widget.setValue(float(value))
            elif isinstance(widget, QSpinBox):
                widget.setValue(int(value))
            elif isinstance(widget, (QLineEdit, ChoiceBox)):
                widget.setText(str(value))
            elif isinstance(widget, ActionListEditor):
                if widget.actions() != value:
                    widget.set_actions(value if isinstance(value, list) else [])
            elif isinstance(widget, QCheckBox):
                widget.setChecked(bool(value))
            elif isinstance(widget, _ColorButton):
                widget.set_color(str(value))
            elif isinstance(widget, _AssetField):
                widget.set_value(str(value))
            elif isinstance(widget, QComboBox):
                widget.setCurrentIndex(max(0, widget.findData(value)))
            elif isinstance(widget, _Vec2Field):
                if isinstance(value, (list, tuple)) and len(value) >= 2:
                    widget.set_values(float(value[0]), float(value[1]))
            widget.blockSignals(False)


# ══════════════════════════════════════════════════════════════════════════════
#  InspectorPanel
# ══════════════════════════════════════════════════════════════════════════════

class InspectorPanel(OrvyxDockWidget):
    """
    Panneau Inspecteur.

    Signaux vers SceneEditorTab :
        component_added(uid, type_id)
        component_removed(uid, type_id)
        prop_changed(uid, type_id, key, value)
        entity_name_changed(uid, new_name)
        entity_visible_changed(uid, bool)
        entity_locked_changed(uid, bool)

    Le panneau modifie lui-même l'entité ; ``set_document`` lui donne la scène
    pour enregistrer les points d'annulation.
    """

    component_added        = Signal(str, str)
    component_removed      = Signal(str, str)
    prop_changed           = Signal(str, str, str, object)
    entity_name_changed    = Signal(str, str)
    entity_tag_changed     = Signal(str, list)
    entity_visible_changed = Signal(str, bool)
    entity_locked_changed  = Signal(str, bool)

    def __init__(self, parent=None) -> None:
        self._content: QWidget | None = None
        self._doc: SceneDocument | None = None
        self._entity: EntityData | None = None
        self._sections: list[_ComponentSection] = []
        self._multi_count = 0
        self._asset_root: str | None = None     # racine du projet (chemins des assets)
        self._preview: ParticlePreviewDialog | None = None
        #: Taille de la vue du jeu (pixels du monde) pour l'aperçu « tout l'écran ».
        self.view_size_provider: Callable[[], tuple[float, float]] | None = None
        #: Noms du projet pour les listes de choix (voir :mod:`orvyx.core.catalog`).
        self.catalog_provider: Callable[[], Any] | None = None
        #: Image de la scène telle que ScenEd la montre (aperçu d'un shader d'écran).
        self.scene_image_provider: Callable[[], Any] | None = None
        super().__init__("scene.inspector", QT_TRANSLATE_NOOP("SceneEd", "Inspector"), parent,
                         tr_context="SceneEd", floatable=True, movable=True)
        self._build_ui()

    # ──────────────────────────────────────────────────────────────────────────
    #  Construction UI
    # ──────────────────────────────────────────────────────────────────────────

    def _build_ui(self):
        content = QWidget()
        content.setObjectName("inspector_content")
        root = QVBoxLayout(content)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # En-tête entité : nom, visible, verrouillé
        self._header = QWidget()
        self._header.setObjectName("inspector_header")
        hl = QVBoxLayout(self._header)
        hl.setContentsMargins(Spacing.SM, Spacing.SM, Spacing.SM, Spacing.SM)
        hl.setSpacing(Spacing.XS)
        name_row = QHBoxLayout()
        name_row.setSpacing(Spacing.SM)
        self._lbl_name_label = QLabel()
        self._lbl_name_label.setObjectName("inspector_field_label")
        self._edit_name = _compact(QLineEdit())
        self._edit_name.textChanged.connect(self._on_name_changed)
        name_row.addWidget(self._lbl_name_label)
        name_row.addWidget(self._edit_name, 1)
        self._chk_visible = QCheckBox()
        self._chk_locked = QCheckBox()
        self._chk_visible.toggled.connect(self._on_visible_changed)
        self._chk_locked.toggled.connect(self._on_locked_changed)
        flags_row = QHBoxLayout()
        flags_row.setSpacing(Spacing.MD)
        flags_row.addWidget(self._chk_visible)
        flags_row.addWidget(self._chk_locked)
        flags_row.addStretch()
        hl.addLayout(name_row)
        hl.addLayout(flags_row)
        root.addWidget(self._header)

        # Composants (zone défilante)
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._sections_box = QWidget()
        self._sections_box.setObjectName("inspector_sections")
        self._content_layout = QVBoxLayout(self._sections_box)
        self._content_layout.setContentsMargins(0, 0, 0, 0)
        self._content_layout.setSpacing(0)
        self._empty_lbl = QLabel()
        self._empty_lbl.setObjectName("inspector_hint")
        self._empty_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_lbl.setWordWrap(True)
        self._content_layout.addWidget(self._empty_lbl)
        self._content_layout.addStretch(1)
        self._scroll.setWidget(self._sections_box)
        root.addWidget(self._scroll, 1)

        # Ajouter un composant
        bar = QWidget()
        bar.setObjectName("inspector_footer")
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(Spacing.SM, Spacing.SM, Spacing.SM, Spacing.SM)
        self._btn_add_comp = QPushButton()
        self._btn_add_comp.setObjectName("inspector_add")
        self._btn_add_comp.clicked.connect(self._show_add_comp_menu)
        bl.addWidget(self._btn_add_comp)
        root.addWidget(bar)

        self._content = content
        self.setWidget(content)
        self._retranslate()
        self._apply_theme()
        self.set_entity(None)

    # ──────────────────────────────────────────────────────────────────────────
    #  Thème / langue
    # ──────────────────────────────────────────────────────────────────────────

    def _apply_theme(self) -> None:
        super()._apply_theme()
        if self._content is None:               # appelé par le constructeur parent
            return
        t = self.theme
        self._content.setStyleSheet(f"""
            QWidget#inspector_content, QWidget#inspector_sections, QScrollArea {{
                background: {t.get_css("window.bg")}; border: none;
            }}
            QWidget#inspector_header, QWidget#inspector_footer {{ background: {t.get_css("window.bg")}; }}
            QLabel#inspector_field_label {{ color: {t.get_css("text.secondary")}; }}
            QLabel#inspector_hint {{ color: {t.get_css("text.dim")}; padding: {Spacing.LG}px; }}
            QPushButton#inspector_add {{
                background: {t.get_css("surface")}; color: {t.get_css("text")};
                border: {Metrics.BORDER}px solid {t.get_css("border")};
                border-radius: {Metrics.RADIUS}px; padding: {Spacing.XS}px {Spacing.MD}px;
            }}
            QPushButton#inspector_add:hover {{ background: {t.get_css("surface.hover")}; }}
            QPushButton#inspector_preview {{
                background: {t.get_css("surface")}; color: {t.get_css("text")};
                border: {Metrics.BORDER}px solid {t.get_css("border")};
                border-radius: {Metrics.RADIUS}px; padding: {Spacing.XS}px {Spacing.MD}px;
            }}
            QPushButton#inspector_preview:hover {{ background: {t.get_css("surface.hover")}; }}
            QPushButton#inspector_add:disabled {{ color: {t.get_css("text.dim")}; }}
        """ + _input_css(t))
        self._btn_add_comp.setIcon(t.get_icon("list.add"))
        for section in self._sections:
            section.apply_theme()

    def _retranslate(self) -> None:
        super()._retranslate()
        if self._content is None:
            return
        self._lbl_name_label.setText(translate("SceneEd", "Name"))
        self._edit_name.setPlaceholderText(translate("SceneEd", "Entity name"))
        self._chk_visible.setText(translate("SceneEd", "Visible"))
        self._chk_locked.setText(translate("SceneEd", "Locked"))
        self._chk_locked.setToolTip(translate("SceneEd", "Cannot be selected in the view"))
        self._btn_add_comp.setText(translate("SceneEd", "Add component"))
        self._update_hint()
        for section in self._sections:
            section.retranslate()

    def _update_hint(self) -> None:
        if self._multi_count:
            self._empty_lbl.setText(
                translate("SceneEd", "{count} entities selected").format(count=self._multi_count))
        else:
            self._empty_lbl.setText(
                translate("SceneEd", "No entity selected\nSelect an entity in the hierarchy or canvas"))

    # ──────────────────────────────────────────────────────────────────────────
    #  API publique
    # ──────────────────────────────────────────────────────────────────────────

    def set_document(self, doc: SceneDocument | None) -> None:
        """Scène des entités affichées (pour enregistrer les points d'annulation)."""
        self._doc = doc

    def set_asset_root(self, root: str | None) -> None:
        """Racine du projet : les assets choisis dedans sont enregistrés relatifs à elle."""
        self._asset_root = str(root) if root else None

    def set_entity(self, entity: EntityData | None) -> None:
        """Affiche ``entity`` : nom, visibilité, verrou, une section par composant.

        ``None`` : message « aucune entité sélectionnée ».
        """
        self._entity = entity
        self._multi_count = 0
        self._clear_sections()
        self._follow_preview(entity)
        has = entity is not None
        self._header.setEnabled(has)
        self._btn_add_comp.setEnabled(has)
        self._empty_lbl.setVisible(not has)
        self._update_hint()

        for w in (self._edit_name, self._chk_visible, self._chk_locked):
            w.blockSignals(True)
        self._edit_name.setText(entity.name if has else "")
        self._chk_visible.setChecked(entity.visible if has else False)
        self._chk_locked.setChecked(entity.locked if has else False)
        for w in (self._edit_name, self._chk_visible, self._chk_locked):
            w.blockSignals(False)

        if has:
            for comp in entity.components:
                self._add_section(comp)

    def set_multi_selection(self, count: int) -> None:
        """Plusieurs entités sélectionnées : affiche seulement leur nombre."""
        self.set_entity(None)
        self._multi_count = count
        self._update_hint()

    def refresh(self, entity: EntityData | None = None) -> None:
        """Relit les valeurs (entité déplacée dans la vue…) sans reconstruire."""
        if entity is not None:
            self._entity = entity
            self._follow_preview(entity)
        if self._entity is None:
            return
        for section in self._sections:
            section.sync_from_entity(self._entity)

    # ──────────────────────────────────────────────────────────────────────────
    #  Sections composants
    # ──────────────────────────────────────────────────────────────────────────

    def _add_section(self, comp: ComponentData) -> None:
        catalog = self.catalog_provider() if self.catalog_provider is not None else None
        section = _ComponentSection(comp, asset_root=self._asset_root, catalog=catalog)
        section.remove_requested.connect(self._on_remove_comp)
        section.prop_changed.connect(self._on_prop_changed)
        section.preview_requested.connect(self.open_preview)
        self._content_layout.insertWidget(self._content_layout.count() - 1, section)  # avant l'étirement
        self._sections.append(section)

    def _rebuild_section(self, type_id: str) -> None:
        """Refait la section du composant ``type_id`` (ses champs ont changé)."""
        section = next((s for s in self._sections if s.type_id == type_id), None)
        comp = self._entity.get_component(type_id) if self._entity is not None else None
        if section is None or comp is None:
            return
        index = self._content_layout.indexOf(section)
        self._remove_section(section)
        catalog = self.catalog_provider() if self.catalog_provider is not None else None
        new = _ComponentSection(comp, asset_root=self._asset_root, catalog=catalog)
        new.remove_requested.connect(self._on_remove_comp)
        new.prop_changed.connect(self._on_prop_changed)
        new.preview_requested.connect(self.open_preview)
        self._content_layout.insertWidget(index, new)
        self._sections.append(new)

    def _remove_section(self, section: _ComponentSection) -> None:
        self._content_layout.removeWidget(section)
        section.hide()                       # sinon visible jusqu'à sa destruction différée
        section.deleteLater()
        self._sections.remove(section)

    def _clear_sections(self) -> None:
        for section in list(self._sections):
            self._remove_section(section)

    # ──────────────────────────────────────────────────────────────────────────
    #  Annulation
    # ──────────────────────────────────────────────────────────────────────────

    def _checkpoint(self, label: str, edit: tuple | None = None) -> None:
        """Point d'annulation ``label`` avant une modification. ``edit``
        identifie le champ : plusieurs modifications de suite du même champ
        n'en font qu'un (voir :meth:`SceneDocument.push_undo`)."""
        if self._doc is not None:
            self._doc.push_undo(label, None if edit is None else ("inspector", *edit))

    def end_edit_group(self) -> None:
        """La prochaine modification aura son propre point d'annulation (même
        si elle touche le même champ que la précédente)."""
        if self._doc is not None:
            self._doc.end_undo_group()

    def _field_label(self, type_id: str, key: str) -> str:
        """Nom affiché du champ ``key`` du composant ``type_id``."""
        comp = self._entity.get_component(type_id) if self._entity else None
        fields = (comp.editor_fields + shader_fields(comp, self._asset_root)) if comp else []
        field_ = next((f for f in fields if f["key"] == key), None)
        return translate("Components", field_["label"]) if field_ else key

    @staticmethod
    def _component_name(type_id: str) -> str:
        return translate("Components", COMPONENT_DISPLAY_NAMES.get(type_id, type_id))

    # ──────────────────────────────────────────────────────────────────────────
    #  Ajouter un composant
    # ──────────────────────────────────────────────────────────────────────────

    def add_component_menu(self) -> QMenu:
        """Menu des composants ajoutables (ceux déjà présents sont grisés)."""
        t = self.theme
        menu = QMenu(self)
        menu.setStyleSheet(f"""
            QMenu {{ background: {t.get_css("surface")}; color: {t.get_css("text")};
                     border: {Metrics.BORDER}px solid {t.get_css("border")}; }}
            QMenu::item:selected {{ background: {t.get_css("accent.soft")}; }}
            QMenu::item:disabled {{ color: {t.get_css("text.dim")}; }}
        """)
        # Gardés : sans référence Python, PySide peut détruire sous-menus et actions.
        self._add_menu, self._add_submenus, self._add_actions = menu, [], {}
        for theme, types in COMPONENT_GROUPS:
            sub = menu.addMenu(translate("Components", theme))
            sub.setStyleSheet(menu.styleSheet())
            self._add_submenus.append(sub)
            for type_id in types:
                name = COMPONENT_DISPLAY_NAMES.get(type_id, type_id)
                act = sub.addAction(translate("Components", name))
                act.setData(type_id)
                act.setEnabled(self._entity is not None and not self._entity.has_component(type_id))
                act.triggered.connect(lambda _=False, tid=type_id: self._on_add_comp(tid))
                self._add_actions[type_id] = act
            # Thème entièrement présent sur l'entité : grisé lui aussi.
            sub.setEnabled(any(a.isEnabled() for a in sub.actions()))
        return menu

    def component_actions(self, menu: QMenu | None = None) -> dict[str, Any]:
        """Actions « ajouter » du dernier menu créé (sous-menus compris), par
        type de composant ; ``menu`` : ce menu (créé au besoin)."""
        if menu is None:
            self.add_component_menu()
        return dict(self._add_actions)

    def _show_add_comp_menu(self) -> None:
        if self._entity is None:
            return
        menu = self.add_component_menu()
        menu.exec(self._btn_add_comp.mapToGlobal(self._btn_add_comp.rect().bottomLeft()))

    def _on_add_comp(self, type_id: str) -> None:
        if self._entity is None or self._entity.has_component(type_id):
            return
        self._checkpoint(translate("SceneEd", "Add component {name}").format(
            name=self._component_name(type_id)))
        comp = self._entity.add_component(type_id)
        if comp:
            self._add_section(comp)
            self.component_added.emit(self._entity.uid, type_id)

    def _on_remove_comp(self, type_id: str) -> None:
        if self._entity is None or not self._entity.has_component(type_id) or type_id == "Transform":
            return
        self._checkpoint(translate("SceneEd", "Remove component {name}").format(
            name=self._component_name(type_id)))
        if self._entity.remove_component(type_id):
            for section in list(self._sections):
                if section.type_id == type_id:
                    self._remove_section(section)
                    break
            if type_id == getattr(self._preview, "type_id", None):
                self.close_preview()
            self.component_removed.emit(self._entity.uid, type_id)

    # ──────────────────────────────────────────────────────────────────────────
    #  Handlers
    # ──────────────────────────────────────────────────────────────────────────

    def _on_name_changed(self, text: str) -> None:
        if self._entity and text.strip() and text.strip() != self._entity.name:
            self._checkpoint(translate("SceneEd", "Rename entity"), (self._entity.uid, "name"))
            self._entity.name = text.strip()
            self.entity_name_changed.emit(self._entity.uid, text.strip())

    def _on_visible_changed(self, checked: bool) -> None:
        if self._entity:
            self._checkpoint(translate("SceneEd", "Show / hide {name}").format(name=self._entity.name))
            self._entity.visible = checked
            self.entity_visible_changed.emit(self._entity.uid, checked)

    def _on_locked_changed(self, checked: bool) -> None:
        if self._entity:
            self._checkpoint(translate("SceneEd", "Lock / unlock {name}").format(name=self._entity.name))
            self._entity.locked = checked
            self.entity_locked_changed.emit(self._entity.uid, checked)

    def _on_prop_changed(self, type_id: str, key: str, value, from_preview: bool = False) -> None:
        if self._entity is None:
            return
        comp = self._entity.get_component(type_id)
        if comp is None:
            return
        self._checkpoint(translate("SceneEd", "Change {field}").format(
            field=self._field_label(type_id, key)), (self._entity.uid, type_id, key))
        comp.props[key] = value
        linked = comp.reset_linked(key)        # l'effet choisi donne ses réglages
        if linked or from_preview:
            for section in self._sections:
                if section.type_id == type_id:
                    section.sync_from_entity(self._entity)
        if self._preview is not None and type_id == getattr(self._preview, "type_id", None):
            self._preview.refresh()
        self.prop_changed.emit(self._entity.uid, type_id, key, value)
        if key == "asset" and type_id in SHADER_COMPONENTS:     # ses réglages changent
            QTimer.singleShot(0, lambda t=type_id: self._rebuild_section(t))
        for linked_key in linked:
            self.prop_changed.emit(self._entity.uid, type_id, linked_key,
                                   comp.default_value(linked_key))

    # ──────────────────────────────────────────────────────────────────────────
    #  Aperçu des particules
    # ──────────────────────────────────────────────────────────────────────────

    @property
    def preview(self) -> ParticlePreviewDialog | None:
        """Fenêtre d'aperçu ouverte (``None`` : aucune)."""
        return self._preview

    def open_preview(self, type_id: str = "ParticleEmitter") -> ParticlePreviewDialog | None:
        """Ouvre (ou ramène devant) l'aperçu du composant ``type_id`` de l'entité."""
        comp = self._entity.get_component(type_id) if self._entity else None
        if comp is None:
            return None
        if self._preview is not None and self._preview.entity_uid != self._entity.uid:
            self.close_preview()
        if self._preview is not None and getattr(self._preview, "type_id", type_id) != type_id:
            self.close_preview()
        if self._preview is None:
            if type_id in SHADER_COMPONENTS:
                from orvyx.editor.ui.tabs.scene_editor.shader_preview import ShaderPreviewDialog
                dialog = ShaderPreviewDialog(comp, self._entity, self._asset_root,
                                             self.scene_image_provider, self.window())
            else:
                view = self.view_size_provider() if self.view_size_provider else (320.0, 240.0)
                dialog = ParticlePreviewDialog(comp, view, self.window())
                dialog.type_id = type_id
            dialog.entity_uid = self._entity.uid
            dialog.value_changed.connect(
                lambda key, value, t=type_id: self._on_prop_changed(t, key, value, True))
            dialog.destroyed.connect(lambda *_: self._forget_preview(dialog))
            dialog.finished.connect(lambda *_: self._forget_preview(dialog))
            self._preview = dialog
        self._preview.show()
        self._preview.raise_()
        self._preview.activateWindow()
        return self._preview

    def close_preview(self) -> None:
        """Ferme la fenêtre d'aperçu (s'il y en a une)."""
        dialog, self._preview = self._preview, None
        if dialog is not None:
            dialog.close()
            # Détruite tout de suite : si l'inspecteur l'était avant la boucle
            # d'événements, Qt détruirait deux fois la fenêtre (plantage).
            QCoreApplication.sendPostedEvents(dialog, QEvent.Type.DeferredDelete)

    def _forget_preview(self, dialog: ParticlePreviewDialog) -> None:
        if self._preview is dialog:
            self._preview = None

    def _follow_preview(self, entity: EntityData | None) -> None:
        """Autre entité affichée : l'aperçu suit la même entité (après une
        annulation, l'objet change) ou se ferme."""
        if self._preview is None:
            return
        comp = None
        if entity is not None and entity.uid == self._preview.entity_uid:
            comp = entity.get_component(getattr(self._preview, "type_id", "ParticleEmitter"))
        if comp is None:
            self.close_preview()
        else:
            if hasattr(self._preview, "set_entity"):
                self._preview._entity = entity
            self._preview.set_component(comp)
