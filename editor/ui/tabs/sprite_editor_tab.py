from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel

class SpriteEditorTab(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()
        layout.addWidget(QLabel("Sprite Editor"))
        self.setLayout(layout)