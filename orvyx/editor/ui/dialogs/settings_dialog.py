"""Fenêtre des préférences, construite d'après le schéma des réglages.

Chaque réglage qui déclare une ``section`` (voir
:class:`orvyx.editor.backend.settings.Setting`) y a son champ, dans la
section et l'ordre du schéma : case à cocher, liste, nombre, police, couleur
ou dossier. « Enregistrer » écrit tout d'un coup ; « Valeurs par défaut »
remet celles de la section affichée (sans rien écrire avant « Enregistrer »).

    dlg = OrvyxSettingsDialog(app)
    dlg.fields["coded.tab_size"].set_value(2)
    dlg.values()["coded.tab_size"]          # 2
"""
from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QCheckBox, QColorDialog, QDialog, QDialogButtonBox, QDoubleSpinBox, QFontComboBox,
    QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QPushButton, QScrollArea,
    QSpinBox, QStackedWidget, QVBoxLayout, QWidget,
)

from orvyx.editor.backend.settings import SECTIONS, Setting
from orvyx.editor.backend.shortcuts import ShortcutRegistry
from orvyx.editor.ui.dialogs.shortcuts_page import ShortcutsPage
from orvyx.editor.i18n import translate
from orvyx.editor.ui.common.combobox import OrvyxComboBox


class ColorButton(QWidget):
    """Pastille de couleur et bouton « Automatique » (valeur ``""`` : suit le thème)."""

    changed = Signal()

    def __init__(self, app, value: str = "", parent: QWidget | None = None):
        super().__init__(parent)
        self.app = app
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        self.swatch = QPushButton()
        self.swatch.setFixedWidth(48)
        self.swatch.clicked.connect(self.pick)
        self.auto_btn = QPushButton(translate("Settings", "Automatic"))
        self.auto_btn.setToolTip(translate("Settings", "Use the theme's color"))
        self.auto_btn.clicked.connect(lambda: self.set_value(""))
        lay.addWidget(self.swatch)
        lay.addWidget(self.auto_btn)
        lay.addStretch()
        self._value = ""
        self.set_value(value)

    def value(self) -> str:
        """``#rrggbb``, ou ``""`` (automatique)."""
        return self._value

    def set_value(self, value: str) -> None:
        """Change la couleur affichée (``""`` : automatique)."""
        self._value = value or ""
        border = self.app.theme.get_css("border")
        if self._value:
            self.swatch.setText("")
            self.swatch.setStyleSheet(f"background-color: {self._value}; "
                                      f"border: 1px solid {border}; border-radius: 4px;")
        else:
            self.swatch.setText(translate("Settings", "Auto"))
            self.swatch.setStyleSheet("")
        self.auto_btn.setEnabled(bool(self._value))
        self.changed.emit()

    def pick(self) -> None:
        """Dialogue de choix de la couleur."""
        start = QColor(self._value) if self._value else self.app.theme.get_color("text")
        color = QColorDialog.getColor(start, self)
        if color.isValid():
            self.set_value(color.name())


class DirField(QWidget):
    """Chemin d'un dossier et bouton « Parcourir »."""

    def __init__(self, app, value: str = "", parent: QWidget | None = None):
        super().__init__(parent)
        self.app = app
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        self.edit = QLineEdit(value)
        self.edit.setPlaceholderText("~/projets/orvyx")
        browse = QPushButton()
        browse.setIcon(app.theme.get_icon("file.open"))
        browse.setFixedWidth(32)
        browse.setToolTip(translate("Settings", "Choose a directory"))
        browse.clicked.connect(self.browse)
        lay.addWidget(self.edit, 1)
        lay.addWidget(browse)

    def value(self) -> str:
        """Le chemin saisi."""
        return self.edit.text()

    def set_value(self, value: str) -> None:
        """Change le chemin affiché."""
        self.edit.setText(value)

    def browse(self) -> None:
        """Choisit le dossier dans un dialogue."""
        path = self.app.file_manager.choose_dir(
            self, translate("Settings", "Choose a directory"), kind="projects", start=self.value())
        if path:
            self.edit.setText(path)


class Field:
    """Le champ d'un réglage : son widget, lire et écrire sa valeur.

    Args:
        app: l'application.
        key: clé du réglage.
        setting: sa déclaration.
        value: valeur affichée au départ.
    """

    def __init__(self, app, key: str, setting: Setting, value: Any):
        self.key, self.setting = key, setting
        default = setting.default
        if setting.kind == "font":
            self.widget = QFontComboBox()
        elif setting.kind == "color":
            self.widget = ColorButton(app)
        elif setting.kind == "dir":
            self.widget = DirField(app)
        elif setting.choices is not None:
            self.widget = OrvyxComboBox()
            labels = setting.labels or tuple(str(c) for c in setting.choices)
            for choice, label in zip(setting.choices, labels):
                self.widget.addItem(translate("Settings", label), userData=choice)
        elif isinstance(default, bool):
            self.widget = QCheckBox()
        elif isinstance(default, int):
            self.widget = QSpinBox()
            self.widget.setRange(setting.minimum if setting.minimum is not None else -10**6,
                                 setting.maximum if setting.maximum is not None else 10**6)
            self.widget.setSuffix(setting.suffix)
        elif isinstance(default, float):
            self.widget = QDoubleSpinBox()
            self.widget.setRange(setting.minimum if setting.minimum is not None else -1e6,
                                 setting.maximum if setting.maximum is not None else 1e6)
            self.widget.setSingleStep(0.1)
            self.widget.setSuffix(setting.suffix)
        else:
            self.widget = QLineEdit()
        if setting.tooltip:
            self.widget.setToolTip(translate("Settings", setting.tooltip))
        self.set_value(value)

    def value(self) -> Any:
        """La valeur affichée, du type du réglage."""
        w = self.widget
        if isinstance(w, QFontComboBox):
            return w.currentFont().family()
        if isinstance(w, (ColorButton, DirField)):
            return w.value()
        if isinstance(w, OrvyxComboBox):
            return w.currentData()
        if isinstance(w, QCheckBox):
            return w.isChecked()
        if isinstance(w, (QSpinBox, QDoubleSpinBox)):
            return w.value()
        return w.text()

    def set_value(self, value: Any) -> None:
        """Affiche ``value``."""
        w = self.widget
        if isinstance(w, QFontComboBox):
            w.setCurrentFont(QFont(value))
        elif isinstance(w, (ColorButton, DirField)):
            w.set_value(value)
        elif isinstance(w, OrvyxComboBox):
            index = w.findData(value)
            w.setCurrentIndex(index if index >= 0 else 0)
        elif isinstance(w, QCheckBox):
            w.setChecked(bool(value))
        elif isinstance(w, (QSpinBox, QDoubleSpinBox)):
            w.setValue(value)
        else:
            w.setText(str(value))


class OrvyxSettingsDialog(QDialog):
    """Fenêtre des préférences, par sections ; « Enregistrer » applique tout d'un coup.

    Args:
        app: l'application (réglages ``app.settings``).
        parent: fenêtre parente.

    Attributes:
        fields: champ de chaque réglage affiché, par clé.
    """

    def __init__(self, app, parent=None):
        super().__init__(parent)
        self.app = app
        self.settings = app.settings
        self.fields: dict[str, Field] = {}
        self._labels: dict[str, QLabel] = {}

        self.setWindowTitle(translate("Settings", "Settings"))
        self.setMinimumSize(680, 460)

        main_layout = QVBoxLayout(self)
        content_layout = QHBoxLayout()
        self.category_list = QListWidget()
        self.category_list.setFixedWidth(170)
        self.category_list.setSpacing(4)
        self.stack = QStackedWidget()
        self.sections: list[str] = []
        self.shortcuts: ShortcutsPage | None = None
        for section, title in SECTIONS.items():
            if section == "keys":
                if not ShortcutRegistry.instance().entries():
                    continue
                self.shortcuts = ShortcutsPage(app, self.settings.get("keys.custom"))
                self.sections.append(section)
                self.category_list.addItem(translate("Settings", title))
                self.stack.addWidget(self.shortcuts)
                continue
            keys = [k for k, s in self.settings.schema.items() if s.section == section]
            if not keys:
                continue
            self.sections.append(section)
            self.category_list.addItem(translate("Settings", title))
            self.stack.addWidget(self._build_section(title, keys))
        self.category_list.currentRowChanged.connect(self.stack.setCurrentIndex)
        content_layout.addWidget(self.category_list)
        content_layout.addWidget(self.stack, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save |
                                   QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Save).setText(translate("Settings", "Save"))
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(translate("Settings", "Cancel"))
        self.defaults_btn = buttons.addButton(translate("Settings", "Restore defaults"),
                                              QDialogButtonBox.ButtonRole.ResetRole)
        self.defaults_btn.setToolTip(translate("Settings", "Default values for this section"))
        self.defaults_btn.clicked.connect(self.restore_defaults)
        buttons.accepted.connect(self._on_save)
        buttons.rejected.connect(self.reject)

        main_layout.addLayout(content_layout)
        main_layout.addWidget(buttons)
        self.category_list.setCurrentRow(0)

    # ── Construction ──────────────────────────────────────────────────────

    def _build_section(self, title: str, keys: list[str]) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        heading = QLabel(translate("Settings", title))
        heading.setFont(self.app.theme.get_font("title"))
        layout.addWidget(heading)
        form = QFormLayout()
        form.setSpacing(12)
        for key in keys:
            setting = self.settings.schema[key]
            field = Field(self.app, key, setting, self.settings.get(key))
            self.fields[key] = field
            label = QLabel(translate("Settings", setting.label))
            if setting.tooltip:
                label.setToolTip(translate("Settings", setting.tooltip))
            self._labels[key] = label
            form.addRow(label, field.widget)
        layout.addLayout(form)
        for key in keys:                                  # champs dépendants
            requires = self.settings.schema[key].requires
            master = self.fields.get(requires)
            if master is not None and isinstance(master.widget, QCheckBox):
                master.widget.toggled.connect(lambda _on, k=key: self._update_enabled(k))
                self._update_enabled(key)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidget(panel)
        return scroll

    def _update_enabled(self, key: str) -> None:
        master = self.fields[self.settings.schema[key].requires]
        on = bool(master.value())
        self.fields[key].widget.setEnabled(on)
        self._labels[key].setEnabled(on)

    # ── Valeurs ───────────────────────────────────────────────────────────

    def values(self) -> dict:
        """Réglages tels qu'affichés dans le dialogue (clés du SettingsManager)."""
        values = {key: field.value() for key, field in self.fields.items()}
        if self.shortcuts is not None:
            values["keys.custom"] = self.shortcuts.value()
        return values

    def show_section(self, section: str) -> None:
        """Affiche la section ``section`` (identifiant de :data:`SECTIONS`)."""
        if section in self.sections:
            self.category_list.setCurrentRow(self.sections.index(section))

    def restore_defaults(self) -> None:
        """Valeurs par défaut des réglages de la section affichée (pas encore écrites)."""
        section = self.sections[self.category_list.currentRow()]
        if section == "keys" and self.shortcuts is not None:
            self.shortcuts.set_value({})
        for key, field in self.fields.items():
            if field.setting.section == section:
                field.set_value(self.settings.default(key))

    def _on_save(self) -> None:
        # Une seule écriture ; l'application applique ce qui a changé
        # (thème, langue, polices…) via SettingsManager.changed.
        self.settings.update(self.values())
        self.accept()
