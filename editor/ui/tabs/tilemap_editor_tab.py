from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel

class TilemapEditorTab(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()
        layout.addWidget(QLabel("Tilemap Editor"))
        self.setLayout(layout)