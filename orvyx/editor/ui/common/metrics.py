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
    ICON_XS = 10        # croix de fermeture d'un onglet
    ICON_SM = 14
    ICON_MD = 18
    ICON_LG = 24

    # Boutons et cases (côté, en pixels)
    BUTTON_XS = 18      # dans l'en-tête d'une ligne : déplier, retirer, fermer un onglet
    BUTTON_SM = 22      # icône d'une ligne de panneau : visibilité, verrou ; fermer une barre
    BUTTON_MD = 26      # bouton d'une barre secondaire (recherche)
    SWATCH    = 22      # case de couleur (palette, couleurs avant / arrière-plan)

    # Hauteurs
    TOOLBAR_HEIGHT      = 34
    STATUSBAR_HEIGHT    = 24
    PANEL_HEADER_HEIGHT = 28
    ROW_HEIGHT          = 40    # ligne d'une liste de panneau (calque), barre secondaire
    INPUT_HEIGHT        = 28    # champ de saisie d'une barre secondaire

    # Largeurs
    SLIDER_SM = 56      # petit curseur dans une ligne (opacité d'un calque)

    # Vignettes
    THUMB_MD   = 48     # image d'une animation (SpritEd)
    PREVIEW_MD = 128    # aperçu animé (panneau d'animations de SpritEd)

    # Traits
    BORDER = 1
    RADIUS = 4
