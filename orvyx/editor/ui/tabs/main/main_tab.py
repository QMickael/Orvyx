"""
orvyx/editor/ui/tabs/main/main_tab.py

Hub principal : project panel à gauche, aperçu scènes au centre,
inspector (placeholder) à droite.
"""

from PyQt6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout,
    QLabel, QSplitter
)
from PyQt6.QtCore import Qt

from orvyx.editor.ui.tabs.main.project_panel import ProjectPanel


class MainTab(QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self._build_ui()

    def _build_ui(self):
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # ── Gauche : project panel ──────────────────────────────────────
        self.project_panel = ProjectPanel(self.app)

        # ── Centre : aperçu scènes (placeholder v0.1) ───────────────────
        self._center_panel = QWidget()
        center_layout = QVBoxLayout(self._center_panel)
        center_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl = QLabel("Scene Overview\n(coming soon)")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl.setStyleSheet("color: gray; font-style: italic;")
        center_layout.addWidget(lbl)

        # ── Droite : inspector (placeholder v0.1) ───────────────────────
        self.right_panel = QWidget()
        right_layout = QVBoxLayout(self.right_panel)
        right_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_r = QLabel("Inspector\n(coming soon)")
        lbl_r.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_r.setStyleSheet("color: gray; font-style: italic;")
        right_layout.addWidget(lbl_r)

        # ── Splitter ────────────────────────────────────────────────────
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.addWidget(self.project_panel)
        self.splitter.addWidget(self._center_panel)
        self.splitter.addWidget(self.right_panel)
        self.splitter.setStretchFactor(0, 1)
        self.splitter.setStretchFactor(1, 4)
        self.splitter.setStretchFactor(2, 1)
        self.splitter.setCollapsible(0, False)

        main_layout.addWidget(self.splitter)

    def cleanup(self):
        pass