"""
orvyx/editor/ui/common/metrics.py
═════════════════════════════════
Tailles standard de l'interface, en pixels. À utiliser à la place des
``setFixedHeight(40)`` et ``setContentsMargins(6, 4, 6, 4)`` dispersés.

    from orvyx.editor.ui.common import Metrics, Spacing
    layout.setContentsMargins(Spacing.MD, Spacing.SM, Spacing.MD, Spacing.SM)
    toolbar.setIconSize(QSize(Metrics.ICON_MD, Metrics.ICON_MD))
"""
from __future__ import annotations


class Spacing:
    """Espacements : marges et écarts entre widgets."""
    NONE = 0
    XS   = 2
    SM   = 4
    MD   = 8
    LG   = 12
    XL   = 16


#: Mêmes valeurs, par nom (``ThemeManager.get_spacing("md")``).
SPACING: dict[str, int] = {
    name.lower(): value for name, value in vars(Spacing).items() if name.isupper()
}


class Metrics:
    """Dimensions des composants."""
    # Icônes
    ICON_SM = 14
    ICON_MD = 18
    ICON_LG = 24

    # Hauteurs
    TOOLBAR_HEIGHT      = 34
    STATUSBAR_HEIGHT    = 24
    PANEL_HEADER_HEIGHT = 28

    # Traits
    BORDER = 1
    RADIUS = 4
