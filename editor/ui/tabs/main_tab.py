from PyQt6.QtWidgets import QWidget, QHBoxLayout, QVBoxLayout, QLabel, QSplitter
from PyQt6.QtCore import Qt


class MainTab(QWidget):
    def __init__(self):
        super().__init__()
        self._build_ui()

    def _build_ui(self):
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        self.left_panel = QWidget()
        self.left_panel.setMinimumWidth(80)
        left_layout = QVBoxLayout(self.left_panel)
        left_layout.addWidget(QLabel("Gauche"))
        left_layout.addStretch()

        self._center_panel = QWidget()

        self.right_panel = QWidget()
        self.right_panel.setMinimumWidth(80)
        right_layout = QVBoxLayout(self.right_panel)
        right_layout.addWidget(QLabel("Droite"))
        right_layout.addStretch()

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.addWidget(self.left_panel)
        self.splitter.addWidget(self._center_panel)
        self.splitter.addWidget(self.right_panel)

        self.splitter.setStretchFactor(0, 1)
        self.splitter.setStretchFactor(1, 4)
        self.splitter.setStretchFactor(2, 1)

        main_layout.addWidget(self.splitter)

    def cleanup(self):
        pass