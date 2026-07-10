f"""
orvyx/editor/ui/dialogs/newGame_dialog.py
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QComboBox, QSpinBox,
    QFileDialog, QCheckBox, QGroupBox, QGridLayout,
    QListWidget, QListWidgetItem, QAbstractItemView,
    QSizePolicy, QFrame
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap, QIcon


_LANGUAGES = [
    ("English",  "en"),
    ("Français", "fr"),
    ("Español",  "es"),
    ("Italiano", "it"),
    ("Deutsch",  "dt"),
    ("Polski",   "pl"),
]

_FPS_OPTIONS = ["30", "60", "120"]

_TEMPLATES = ["Empty", "Platformer", "Top-down", "RPG"]

# Templates qui activent la gravité par défaut
_GRAVITY_TEMPLATES = {"Platformer", "RPG"}


class NewGameDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("New Game")
        self.setMinimumWidth(480)
        self._icon_path = ""

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        layout.addWidget(self._build_general_group())
        layout.addWidget(self._build_window_group())
        layout.addWidget(self._build_engine_group())
        layout.addWidget(self._build_lang_group())
        layout.addLayout(self._build_buttons())

    # ------------------------------------------------------------------ #
    # Groupes                                                              #
    # ------------------------------------------------------------------ #
    def _build_general_group(self) -> QGroupBox:
        group = QGroupBox("General")
        grid = QGridLayout(group)
        grid.setSpacing(8)

        # Nom du projet
        grid.addWidget(QLabel("Project Name"), 0, 0)
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("my_awesome_game")
        grid.addWidget(self.name_input, 0, 1, 1, 2)

        # Titre de la fenêtre
        grid.addWidget(QLabel("Window Title"), 1, 0)
        self.title_input = QLineEdit()
        self.title_input.setPlaceholderText("My Awesome Game")
        grid.addWidget(self.title_input, 1, 1, 1, 2)

        # Auteur
        grid.addWidget(QLabel("Author"), 2, 0)
        self.author_input = QLineEdit()
        self.author_input.setPlaceholderText("Your name")
        grid.addWidget(self.author_input, 2, 1, 1, 2)

        # Dossier
        grid.addWidget(QLabel("Location"), 3, 0)
        self.path_input = QLineEdit()
        self.path_input.setPlaceholderText("Select a folder...")
        browse_btn = QPushButton("Browse")
        browse_btn.setFixedWidth(80)
        browse_btn.clicked.connect(self._browse_folder)
        grid.addWidget(self.path_input, 3, 1)
        grid.addWidget(browse_btn, 3, 2)

        # Icône
        grid.addWidget(QLabel("Icon"), 4, 0)
        self.icon_input = QLineEdit()
        self.icon_input.setPlaceholderText("icon.png (optional)")
        self.icon_input.setReadOnly(True)
        icon_btn = QPushButton("Browse")
        icon_btn.setFixedWidth(80)
        icon_btn.clicked.connect(self._browse_icon)
        grid.addWidget(self.icon_input, 4, 1)
        grid.addWidget(icon_btn, 4, 2)

        # Template
        grid.addWidget(QLabel("Template"), 5, 0)
        self.template_select = QComboBox()
        self.template_select.addItems(_TEMPLATES)
        self.template_select.currentTextChanged.connect(self._on_template_changed)
        grid.addWidget(self.template_select, 5, 1, 1, 2)

        grid.setColumnStretch(1, 1)
        return group

    def _build_window_group(self) -> QGroupBox:
        group = QGroupBox("Window")
        grid = QGridLayout(group)
        grid.setSpacing(8)

        # Résolution
        grid.addWidget(QLabel("Resolution"), 0, 0)
        res_layout = QHBoxLayout()
        self.width_input = QSpinBox()
        self.width_input.setRange(320, 3840)
        self.width_input.setValue(1280)
        self.height_input = QSpinBox()
        self.height_input.setRange(240, 2160)
        self.height_input.setValue(720)
        res_layout.addWidget(self.width_input)
        res_layout.addWidget(QLabel("×"))
        res_layout.addWidget(self.height_input)
        res_layout.addStretch()
        grid.addLayout(res_layout, 0, 1)

        # Fullscreen
        grid.addWidget(QLabel("Fullscreen"), 1, 0)
        self.fullscreen_check = QCheckBox()
        grid.addWidget(self.fullscreen_check, 1, 1)

        # Mode de rendu
        grid.addWidget(QLabel("Render mode"), 2, 0)
        self.render_mode = QComboBox()
        self.render_mode.addItems(["Smooth (linear)", "Pixel art (nearest)"])
        grid.addWidget(self.render_mode, 2, 1)

        grid.setColumnStretch(1, 1)
        return group

    def _build_engine_group(self) -> QGroupBox:
        group = QGroupBox("Engine")
        grid = QGridLayout(group)
        grid.setSpacing(8)

        # FPS cible
        grid.addWidget(QLabel("Target FPS"), 0, 0)
        self.fps_select = QComboBox()
        self.fps_select.addItems(_FPS_OPTIONS)
        self.fps_select.setCurrentText("60")
        grid.addWidget(self.fps_select, 0, 1)

        # Gravité
        grid.addWidget(QLabel("Physics gravity"), 1, 0)
        self.gravity_check = QCheckBox()
        self.gravity_check.setChecked(False)
        grid.addWidget(self.gravity_check, 1, 1)

        grid.setColumnStretch(1, 1)
        return group

    def _build_lang_group(self) -> QGroupBox:
        group = QGroupBox("Languages")
        layout = QVBoxLayout(group)

        hint = QLabel("Select supported languages (first = default):")
        hint.setStyleSheet("color: gray; font-size: 11px;")
        layout.addWidget(hint)

        self.lang_list = QListWidget()
        self.lang_list.setFixedHeight(130)
        self.lang_list.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)

        for label, code in _LANGUAGES:
            item = QListWidgetItem(f"{label}  [{code}]")
            item.setData(Qt.ItemDataRole.UserRole, code)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            # Anglais coché par défaut
            item.setCheckState(
                Qt.CheckState.Checked if code == "en" else Qt.CheckState.Unchecked
            )
            self.lang_list.addItem(item)

        layout.addWidget(self.lang_list)
        return group

    def _build_buttons(self) -> QHBoxLayout:
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        create_btn = QPushButton("Create")
        create_btn.setDefault(True)
        create_btn.clicked.connect(self._create_project)
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(create_btn)
        return btn_layout

    # ------------------------------------------------------------------ #
    # Slots                                                                #
    # ------------------------------------------------------------------ #
    def _browse_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Folder")
        if folder:
            self.path_input.setText(folder)

    def _browse_icon(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Icon", "", "Images (*.png *.ico *.jpg)"
        )
        if path:
            self._icon_path = path
            self.icon_input.setText(path)

    def _on_template_changed(self, template: str):
        """Auto-coche gravité selon le template."""
        self.gravity_check.setChecked(template in _GRAVITY_TEMPLATES)

    def _create_project(self):
        if not self.name_input.text().strip():
            self.name_input.setFocus()
            return
        if not self.path_input.text().strip():
            self.path_input.setFocus()
            return
        self.accept()

    # ------------------------------------------------------------------ #
    # Données                                                              #
    # ------------------------------------------------------------------ #
    def get_data(self) -> dict:
        # Langues cochées — la première cochée = langue par défaut
        languages = []
        for i in range(self.lang_list.count()):
            item = self.lang_list.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                languages.append(item.data(Qt.ItemDataRole.UserRole))

        return {
            "name":        self.name_input.text().strip(),
            "title":       self.title_input.text().strip() or self.name_input.text().strip(),
            "author":      self.author_input.text().strip(),
            "path":        self.path_input.text().strip(),
            "icon":        self._icon_path,
            "template":    self.template_select.currentText(),
            "width":       self.width_input.value(),
            "height":      self.height_input.value(),
            "fullscreen":  self.fullscreen_check.isChecked(),
            "render_mode": "nearest" if self.render_mode.currentIndex() == 1 else "linear",
            "fps":         int(self.fps_select.currentText()),
            "gravity":     self.gravity_check.isChecked(),
            "languages":   languages,
            "default_lang": languages[0] if languages else "en",
        }