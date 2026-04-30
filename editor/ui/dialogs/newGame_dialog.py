from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QComboBox, QSpinBox,
    QFileDialog
)
from PyQt6.QtCore import Qt


class NewGameDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowTitle("New Game")
        self.setMinimumWidth(400)

        layout = QVBoxLayout()

        # 🎮 Game name
        layout.addWidget(QLabel("Game Name"))
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("My Awesome Game")
        layout.addWidget(self.name_input)

        # 📁 Project directory
        layout.addWidget(QLabel("Project Location"))
        path_layout = QHBoxLayout()

        self.path_input = QLineEdit()
        self.path_input.setPlaceholderText("Select a folder...")
        path_layout.addWidget(self.path_input)

        browse_btn = QPushButton("Browse")
        browse_btn.clicked.connect(self.browse_folder)
        path_layout.addWidget(browse_btn)

        layout.addLayout(path_layout)

        # 🧱 Resolution
        layout.addWidget(QLabel("Resolution"))

        res_layout = QHBoxLayout()
        self.width_input = QSpinBox()
        self.width_input.setRange(320, 3840)
        self.width_input.setValue(1280)

        self.height_input = QSpinBox()
        self.height_input.setRange(240, 2160)
        self.height_input.setValue(720)

        res_layout.addWidget(self.width_input)
        res_layout.addWidget(QLabel("x"))
        res_layout.addWidget(self.height_input)

        layout.addLayout(res_layout)

        # 🎨 Template
        layout.addWidget(QLabel("Template"))
        self.template_select = QComboBox()
        self.template_select.addItems([
            "Empty",
            "Platformer",
            "Top-down",
            "RPG"
        ])
        layout.addWidget(self.template_select)

        # ✅ Buttons
        btn_layout = QHBoxLayout()

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)

        create_btn = QPushButton("Create")
        create_btn.clicked.connect(self.create_project)

        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(create_btn)

        layout.addLayout(btn_layout)

        self.setLayout(layout)

    # 📁 Browse folder
    def browse_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Folder")
        if folder:
            self.path_input.setText(folder)

    # ✅ Validation + accept
    def create_project(self):
        if not self.name_input.text().strip():
            self.name_input.setFocus()
            return

        if not self.path_input.text().strip():
            self.path_input.setFocus()
            return

        self.accept()

    # 📦 Get data
    def get_data(self):
        return {
            "name": self.name_input.text(),
            "path": self.path_input.text(),
            "width": self.width_input.value(),
            "height": self.height_input.value(),
            "template": self.template_select.currentText()
        }