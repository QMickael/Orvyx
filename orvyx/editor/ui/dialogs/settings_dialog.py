# ui/dialogs/settings_dialog.py
from PySide6.QtWidgets import (QWidget, QDialog, QHBoxLayout, QVBoxLayout,
                              QListWidget, QStackedWidget, QDialogButtonBox,
                              QLabel, QFormLayout, QComboBox, QCheckBox,
                              QFileDialog, QLineEdit, QPushButton, QSpinBox,
                              QColorDialog, QFontComboBox)

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont

import qtawesome as qta
from orvyx.editor.backend.config import load_config, save_config
from orvyx.editor.ui.theme import ThemedComboBox, icon_color, THEME_DISPLAY_NAMES
from orvyx.editor.i18n.i18n import I18n


class OrvyxSettingsDialog(QDialog):
    def __init__(self, app, parent=None):
        super().__init__(parent)
        self.app = app
        self.i18n = app.i18n

        self.setWindowTitle(self.i18n.t("settings_dialog.title"))
        self.setMinimumSize(600, 400)

        # --- Layout principal ---
        main_layout = QVBoxLayout(self)
        content_layout = QHBoxLayout()

        # --- Liste catégories (gauche) ---
        self.category_list = QListWidget()
        self.category_list.setFixedWidth(140)
        self.category_list.setSpacing(8)
        self.category_list.addItems([self.i18n.t("settings_dialog.tab.interface"), 
                                    self.i18n.t("settings_dialog.tab.scenEd"), 
                                    self.i18n.t("settings_dialog.tab.tilemapEd"), 
                                    self.i18n.t("settings_dialog.tab.spritEd"), 
                                    self.i18n.t("settings_dialog.tab.codEd")])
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
            self.i18n.t("settings_dialog.button.save"))
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(
            self.i18n.t("settings_dialog.button.cancel"))

        buttons.accepted.connect(self._on_save)
        buttons.rejected.connect(self.reject)

        main_layout.addLayout(content_layout)
        main_layout.addWidget(buttons)

        self.category_list.setCurrentRow(0)

    def _on_category_changed(self, index):
        self.stack.setCurrentIndex(index)

    def _on_save(self):
        lang      = self.lang_combo.currentData()
        theme     = self.theme_combo.currentData()
        font_size = self.ui_font_size_combo.currentData()

        save_config({
            "language":          lang,  # "en" | "fr"
            "theme":             theme, # ex: "dracula" | "nord" | ...
            "ui_font_size":      font_size, #
            "project_dir":       self.project_dir_input.text(),
            "autosave":          self.autosave_check.isChecked(),
            "autosave_interval": self.autosave_interval.value(),
            "tile_size":   self.tile_size_combo.currentData(),
            "show_grid":   self.grid_check.isChecked(),
            "grid_color":  self.grid_color,
            "codEd_font":             self.font_combo.currentFont().family(),
            "codEd_font_size":        self.font_size_spin.value(),
            "codEd_tab_size":         self.tab_size_spin.value(),
            "codEd_line_numbers":     self.line_numbers_check.isChecked(),
            "codEd_syntax_highlight": self.syntax_check.isChecked(),
        })
        self.app.set_language(lang)
        self.app.set_theme(theme)
        self.app.set_ui_font_size(font_size)
        self.accept()


    def _build_interface_panel(self):
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        title = QLabel(self.i18n.t("settings_dialog.interface"))
        title.setStyleSheet("font-size: 14px; font-weight: bold; margin-bottom: 8px;")
        layout.addWidget(title)

        form = QFormLayout()
        form.setSpacing(12)

        config = load_config()

        # --- Langue ---
        self.lang_combo = ThemedComboBox()
        self.lang_combo.addItem("English", userData="en")
        self.lang_combo.addItem("Français", userData="fr")
        self.lang_combo.setCurrentIndex(0 if config["language"] == "en" else 1)
        form.addRow(QLabel(self.i18n.t("settings_dialog.interface.label.lang")), self.lang_combo)

        # --- Thème ---
        self.theme_combo = ThemedComboBox()
        for key, label in THEME_DISPLAY_NAMES.items():
            self.theme_combo.addItem(label, userData=key)
        current_theme = config.get("theme", "dracula")
        idx = self.theme_combo.findData(current_theme)
        self.theme_combo.setCurrentIndex(idx if idx >= 0 else 0)
        form.addRow(QLabel(self.i18n.t("settings_dialog.interface.label.theme")), self.theme_combo)

        # --- Taille de police interface ---
        self.ui_font_size_combo = ThemedComboBox()
        self.ui_font_size_combo.addItem(self.i18n.t("settings_dialog.interface.combo.item.normal"),    userData="normal")
        self.ui_font_size_combo.addItem(self.i18n.t("settings_dialog.interface.combo.item.big"),       userData="big")
        self.ui_font_size_combo.addItem(self.i18n.t("settings_dialog.interface.combo.item.vbig"),  userData="very_big")
        sizes = ["normal", "big", "very_big"]
        self.ui_font_size_combo.setCurrentIndex(sizes.index(config.get("ui_font_size", "normal")))
        form.addRow(QLabel(self.i18n.t("settings_dialog.interface.label.font_size")), self.ui_font_size_combo)
        
        layout.addLayout(form)
        return panel


    def _build_main_panel(self):
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        title = QLabel(self.i18n.t("settings_dialog.main"))
        title.setStyleSheet("font-size: 14px; font-weight: bold; margin-bottom: 8px;")
        layout.addWidget(title)

        config = load_config()
        form = QFormLayout()
        form.setSpacing(12)

        # --- Répertoire projets ---
        dir_widget = QWidget()
        dir_layout = QHBoxLayout(dir_widget)
        dir_layout.setContentsMargins(0, 0, 0, 0)
        dir_layout.setSpacing(4)

        self.project_dir_input = QLineEdit()
        self.project_dir_input.setText(config.get("project_dir", ""))
        self.project_dir_input.setPlaceholderText("~/projets/orvyx")

        browse_btn = QPushButton()
        browse_btn.setIcon(qta.icon("fa5s.folder-open", color=icon_color(self.app.current_theme)))
        browse_btn.setFixedWidth(32)
        browse_btn.clicked.connect(self._browse_project_dir)

        dir_layout.addWidget(self.project_dir_input)
        dir_layout.addWidget(browse_btn)
        form.addRow(QLabel(self.i18n.t("settings_dialog.main.project_dir")), dir_widget)

        # --- Auto-save ---
        self.autosave_check = QCheckBox()
        self.autosave_check.setChecked(config.get("autosave", True))
        form.addRow(QLabel(self.i18n.t("settings_dialog.main.autosave")), self.autosave_check)

        # --- Intervalle auto-save ---
        self.autosave_interval = QSpinBox()
        self.autosave_interval.setRange(1, 60)
        self.autosave_interval.setSuffix(" min")
        self.autosave_interval.setValue(config.get("autosave_interval", 5))
        self.autosave_interval.setEnabled(config.get("autosave", True))
        form.addRow(QLabel(self.i18n.t("settings_dialog.main.autosave_interval")), self.autosave_interval)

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

        title = QLabel(self.i18n.t("settings_dialog.tilemapEd"))
        title.setStyleSheet("font-size: 14px; font-weight: bold; margin-bottom: 8px;")
        layout.addWidget(title)

        config = load_config()
        form = QFormLayout()
        form.setSpacing(12)

        # --- Taille de tile ---
        self.tile_size_combo = ThemedComboBox()
        self.tile_size_combo.addItem("16x16", userData=16)
        self.tile_size_combo.addItem("32x32", userData=32)
        self.tile_size_combo.addItem("64x64", userData=64)
        sizes = [16, 32, 64]
        self.tile_size_combo.setCurrentIndex(sizes.index(config.get("tile_size", 32)))
        form.addRow(QLabel(self.i18n.t("settings_dialog.tilemapEd.tile_size")), self.tile_size_combo)

        # --- Affichage grille ---
        self.grid_check = QCheckBox()
        self.grid_check.setChecked(config.get("show_grid", True))
        self.grid_check.toggled.connect(self._on_grid_toggled)
        form.addRow(QLabel(self.i18n.t("settings_dialog.tilemapEd.show_grid")), self.grid_check)

        # --- Couleur grille ---
        self.grid_color_btn = QPushButton()
        self.grid_color_btn.setFixedWidth(48)
        self.grid_color = config.get("grid_color", "#444444")
        self._update_grid_color_btn()
        self.grid_color_btn.setEnabled(config.get("show_grid", True))
        self.grid_color_btn.clicked.connect(self._pick_grid_color)
        form.addRow(QLabel(self.i18n.t("settings_dialog.tilemapEd.grid_color")), self.grid_color_btn)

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

        title = QLabel(self.i18n.t("settings_dialog.codEd"))
        title.setStyleSheet("font-size: 14px; font-weight: bold; margin-bottom: 8px;")
        layout.addWidget(title)

        config = load_config()
        form = QFormLayout()
        form.setSpacing(12)

        # --- Police ---
        self.font_combo = QFontComboBox()
        self.font_combo.setCurrentFont(QFont(config.get("codEd_font", "Monospace")))
        form.addRow(QLabel(self.i18n.t("settings_dialog.codEd.font")), self.font_combo)

        # --- Taille police ---
        self.font_size_spin = QSpinBox()
        self.font_size_spin.setRange(8, 32)
        self.font_size_spin.setSuffix(" px")
        self.font_size_spin.setValue(config.get("codEd_font_size", 13))
        form.addRow(QLabel(self.i18n.t("settings_dialog.codEd.font_size")), self.font_size_spin)

        # --- Taille tabulation ---
        self.tab_size_spin = QSpinBox()
        self.tab_size_spin.setRange(2, 8)
        self.tab_size_spin.setSuffix(" spaces")
        self.tab_size_spin.setValue(config.get("codEd_tab_size", 4))
        form.addRow(QLabel(self.i18n.t("settings_dialog.codEd.tab_size")), self.tab_size_spin)

        # --- Numéros de ligne ---
        self.line_numbers_check = QCheckBox()
        self.line_numbers_check.setChecked(config.get("codEd_line_numbers", True))
        form.addRow(QLabel(self.i18n.t("settings_dialog.codEd.line_numbers")), self.line_numbers_check)

        # --- Coloration syntaxique ---
        self.syntax_check = QCheckBox()
        self.syntax_check.setChecked(config.get("codEd_syntax_highlight", True))
        form.addRow(QLabel(self.i18n.t("settings_dialog.codEd.syntax_highlight")), self.syntax_check)

        layout.addLayout(form)
        return panel