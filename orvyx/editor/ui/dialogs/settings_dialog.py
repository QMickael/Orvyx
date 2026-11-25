# ui/dialogs/settings_dialog.py
from orvyx.editor.i18n import translate
from PySide6.QtWidgets import (QWidget, QDialog, QHBoxLayout, QVBoxLayout,
                              QListWidget, QStackedWidget, QDialogButtonBox,
                              QLabel, QFormLayout, QCheckBox,
                              QFileDialog, QLineEdit, QPushButton, QSpinBox,
                              QColorDialog, QFontComboBox)

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont

from orvyx.editor.i18n.language import LANGUAGES
from orvyx.editor.ui.theme import ThemedComboBox, THEME_DISPLAY_NAMES


class OrvyxSettingsDialog(QDialog):
    def __init__(self, app, parent=None):
        super().__init__(parent)
        self.app = app
        self.settings = app.settings

        self.setWindowTitle(translate("Settings", "Settings"))
        self.setMinimumSize(600, 400)

        # --- Layout principal ---
        main_layout = QVBoxLayout(self)
        content_layout = QHBoxLayout()

        # --- Liste catégories (gauche) ---
        self.category_list = QListWidget()
        self.category_list.setFixedWidth(140)
        self.category_list.setSpacing(8)
        self.category_list.addItems([translate("Settings", "Interface"), 
                                    translate("Settings", "ScenEd"), 
                                    translate("Settings", "TileMapEd"), 
                                    translate("Settings", "SpritEd"), 
                                    translate("Settings", "CodEd", "settings_dialog.tab.codEd")])
        self.category_list.currentRowChanged.connect(self._on_category_changed)

        # --- Panneaux (droite) ---
        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_interface_panel())
        self.stack.addWidget(self._build_main_panel())
        self.stack.addWidget(self._build_tilemapEd_panel())
        self.stack.addWidget(self._build_spritEd_panel())
        self.stack.addWidget(self._build_codEd_panel())


        content_layout.addWidget(self.category_list)
        content_layout.addWidget(self.stack)

        # --- Boutons ---
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save |
                                   QDialogButtonBox.StandardButton.Cancel)

        buttons.button(QDialogButtonBox.StandardButton.Save).setText(
            translate("Settings", "Save"))
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(
            translate("Settings", "Cancel"))

        buttons.accepted.connect(self._on_save)
        buttons.rejected.connect(self.reject)

        main_layout.addLayout(content_layout)
        main_layout.addWidget(buttons)

        self.category_list.setCurrentRow(0)

    def _on_category_changed(self, index):
        self.stack.setCurrentIndex(index)

    def values(self) -> dict:
        """Réglages tels qu'affichés dans le dialogue (clés du SettingsManager)."""
        return {
            "ui.language":            self.lang_combo.currentData(),
            "ui.theme":               self.theme_combo.currentData(),
            "ui.font_size":           self.ui_font_size_combo.currentData(),
            "project.dir":            self.project_dir_input.text(),
            "project.autosave":       self.autosave_check.isChecked(),
            "project.autosave_min":   self.autosave_interval.value(),
            "tilemap.tile_size":      self.tile_size_combo.currentData(),
            "tilemap.show_grid":      self.grid_check.isChecked(),
            "tilemap.grid_color":     self.grid_color,
            "coded.font":             self.font_combo.currentFont().family(),
            "coded.font_size":        self.font_size_spin.value(),
            "coded.tab_size":         self.tab_size_spin.value(),
            "coded.line_numbers":     self.line_numbers_check.isChecked(),
            "coded.syntax_highlight": self.syntax_check.isChecked(),
        }

    def _on_save(self):
        # Une seule écriture ; l'application applique ce qui a changé
        # (thème, langue, polices) via SettingsManager.changed.
        self.settings.update(self.values())
        self.accept()

    @staticmethod
    def _select(combo, value) -> None:
        idx = combo.findData(value)
        combo.setCurrentIndex(idx if idx >= 0 else 0)


    def _build_interface_panel(self):
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        title = QLabel(translate("Settings", "Interface"))
        title.setStyleSheet("font-size: 14px; font-weight: bold; margin-bottom: 8px;")
        layout.addWidget(title)

        form = QFormLayout()
        form.setSpacing(12)

        s = self.settings

        # --- Langue ---
        self.lang_combo = ThemedComboBox()
        for code, nom in LANGUAGES.items():
            self.lang_combo.addItem(nom, userData=code)
        self._select(self.lang_combo, s.get("ui.language"))
        form.addRow(QLabel(translate("Settings", "Language")), self.lang_combo)

        # --- Thème ---
        self.theme_combo = ThemedComboBox()
        for key, label in THEME_DISPLAY_NAMES.items():
            self.theme_combo.addItem(label, userData=key)
        self._select(self.theme_combo, s.get("ui.theme"))
        form.addRow(QLabel(translate("Settings", "Theme")), self.theme_combo)

        # --- Taille de police interface ---
        self.ui_font_size_combo = ThemedComboBox()
        self.ui_font_size_combo.addItem(translate("Settings", "Normal"),    userData="normal")
        self.ui_font_size_combo.addItem(translate("Settings", "Large"),       userData="big")
        self.ui_font_size_combo.addItem(translate("Settings", "Very Large"),  userData="very_big")
        self._select(self.ui_font_size_combo, s.get("ui.font_size"))
        form.addRow(QLabel(translate("Settings", "Font Size")), self.ui_font_size_combo)
        
        layout.addLayout(form)
        return panel


    def _build_main_panel(self):
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        title = QLabel(translate("Settings", "ScenEd"))
        title.setStyleSheet("font-size: 14px; font-weight: bold; margin-bottom: 8px;")
        layout.addWidget(title)

        s = self.settings
        form = QFormLayout()
        form.setSpacing(12)

        # --- Répertoire projets ---
        dir_widget = QWidget()
        dir_layout = QHBoxLayout(dir_widget)
        dir_layout.setContentsMargins(0, 0, 0, 0)
        dir_layout.setSpacing(4)

        self.project_dir_input = QLineEdit()
        self.project_dir_input.setText(s.get("project.dir"))
        self.project_dir_input.setPlaceholderText("~/projets/orvyx")

        browse_btn = QPushButton()
        browse_btn.setIcon(self.app.theme.get_icon("file.open"))
        browse_btn.setFixedWidth(32)
        browse_btn.clicked.connect(self._browse_project_dir)

        dir_layout.addWidget(self.project_dir_input)
        dir_layout.addWidget(browse_btn)
        form.addRow(QLabel(translate("Settings", "Project Directory")), dir_widget)

        # --- Auto-save ---
        self.autosave_check = QCheckBox()
        self.autosave_check.setChecked(s.get("project.autosave"))
        form.addRow(QLabel(translate("Settings", "Auto Save")), self.autosave_check)

        # --- Intervalle auto-save ---
        self.autosave_interval = QSpinBox()
        self.autosave_interval.setRange(1, 60)
        self.autosave_interval.setSuffix(" min")
        self.autosave_interval.setValue(s.get("project.autosave_min"))
        self.autosave_interval.setEnabled(s.get("project.autosave"))
        form.addRow(QLabel(translate("Settings", "Interval")), self.autosave_interval)

        self.autosave_check.toggled.connect(self._on_autosave_toggled)

        layout.addLayout(form)
        return panel

    def _browse_project_dir(self):
        path = QFileDialog.getExistingDirectory(self, "Choisir un répertoire")
        if path:
            self.project_dir_input.setText(path)

    def _on_autosave_toggled(self, checked: bool):
        self.autosave_interval.setEnabled(checked)




    def _build_tilemapEd_panel(self):
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        title = QLabel(translate("Settings", "TileMapEd", "settings_dialog.tilemapEd"))
        title.setStyleSheet("font-size: 14px; font-weight: bold; margin-bottom: 8px;")
        layout.addWidget(title)

        s = self.settings
        form = QFormLayout()
        form.setSpacing(12)

        # --- Taille de tile ---
        self.tile_size_combo = ThemedComboBox()
        self.tile_size_combo.addItem("16x16", userData=16)
        self.tile_size_combo.addItem("32x32", userData=32)
        self.tile_size_combo.addItem("64x64", userData=64)
        self._select(self.tile_size_combo, s.get("tilemap.tile_size"))
        form.addRow(QLabel(translate("Settings", "Tile Size")), self.tile_size_combo)

        # --- Affichage grille ---
        self.grid_check = QCheckBox()
        self.grid_check.setChecked(s.get("tilemap.show_grid"))
        self.grid_check.toggled.connect(self._on_grid_toggled)
        form.addRow(QLabel(translate("Settings", "Show Grid")), self.grid_check)

        # --- Couleur grille ---
        self.grid_color_btn = QPushButton()
        self.grid_color_btn.setFixedWidth(48)
        self.grid_color = s.get("tilemap.grid_color")
        self._update_grid_color_btn()
        self.grid_color_btn.setEnabled(s.get("tilemap.show_grid"))
        self.grid_color_btn.clicked.connect(self._pick_grid_color)
        form.addRow(QLabel(translate("Settings", "Grid Color")), self.grid_color_btn)

        layout.addLayout(form)
        return panel

    def _on_grid_toggled(self, checked: bool):
        self.grid_color_btn.setEnabled(checked)

    def _pick_grid_color(self):
        color = QColorDialog.getColor(QColor(self.grid_color), self)
        if color.isValid():
            self.grid_color = color.name()
            self._update_grid_color_btn()

    def _update_grid_color_btn(self):
        self.grid_color_btn.setStyleSheet(
            f"background-color: {self.grid_color}; border: 1px solid #666; border-radius: 4px;"
        )



    def _build_spritEd_panel(self):
        panel = QWidget()
        # TODO: QFontComboBox, QSpinBox taille, QSpinBox tabulation, QCheckBox numéros
        return panel



    def _build_codEd_panel(self):
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        title = QLabel(translate("Settings", "CodEd"))
        title.setStyleSheet("font-size: 14px; font-weight: bold; margin-bottom: 8px;")
        layout.addWidget(title)

        s = self.settings
        form = QFormLayout()
        form.setSpacing(12)

        # --- Police ---
        self.font_combo = QFontComboBox()
        self.font_combo.setCurrentFont(QFont(s.get("coded.font")))
        form.addRow(QLabel(translate("Settings", "Font")), self.font_combo)

        # --- Taille police ---
        self.font_size_spin = QSpinBox()
        self.font_size_spin.setRange(8, 32)
        self.font_size_spin.setSuffix(" pt")
        self.font_size_spin.setValue(s.get("coded.font_size"))
        form.addRow(QLabel(translate("Settings", "Font Size")), self.font_size_spin)

        # --- Taille tabulation ---
        self.tab_size_spin = QSpinBox()
        self.tab_size_spin.setRange(1, 8)
        self.tab_size_spin.setSuffix(" spaces")
        self.tab_size_spin.setValue(s.get("coded.tab_size"))
        form.addRow(QLabel(translate("Settings", "Tab Size")), self.tab_size_spin)

        # --- Numéros de ligne ---
        self.line_numbers_check = QCheckBox()
        self.line_numbers_check.setChecked(s.get("coded.line_numbers"))
        form.addRow(QLabel(translate("Settings", "Line Numbers")), self.line_numbers_check)

        # --- Coloration syntaxique ---
        self.syntax_check = QCheckBox()
        self.syntax_check.setChecked(s.get("coded.syntax_highlight"))
        form.addRow(QLabel(translate("Settings", "Syntax Highlighting")), self.syntax_check)

        layout.addLayout(form)
        return panel