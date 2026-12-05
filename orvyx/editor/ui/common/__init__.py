"""Design System d'Orvyx : composants et services d'apparence partagés par les éditeurs.

Démonstration : ``python -m orvyx.editor.ui.common.demo``.
"""
from orvyx.editor.ui.common.choice_box import ChoiceBox
from orvyx.editor.ui.common.combobox import OrvyxComboBox
from orvyx.editor.ui.common.dock import OrvyxDockWidget
from orvyx.editor.ui.common.fonts import FontProvider
from orvyx.editor.ui.common.icons import ICONS, IconProvider
from orvyx.editor.ui.common.metrics import Metrics, Spacing
from orvyx.editor.ui.common.statusbar import OrvyxStatusBar
from orvyx.editor.ui.common.theme_manager import ROLES, ThemeManager
from orvyx.editor.ui.common.toolbar import OrvyxToolBar

__all__ = [
    "ThemeManager", "ROLES", "Metrics", "Spacing", "IconProvider", "ICONS", "FontProvider",
    "OrvyxToolBar", "OrvyxStatusBar", "OrvyxDockWidget", "OrvyxComboBox",
    "ChoiceBox",
]
