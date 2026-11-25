"""
Comportement partagé par les composants du Design System :

* thème : se restyle tout seul sur ``ThemeManager.theme_changed`` ;
* langue : se retraduit tout seul sur l'événement Qt ``LanguageChange``
  (envoyé à chaque widget quand un ``QTranslator`` est installé) ;
* libellés : un texte est stocké sous sa forme source (anglais) avec un
  contexte de traduction, et traduit à l'affichage.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent
from PySide6.QtGui import QAction

from orvyx.editor.i18n import translate
from orvyx.editor.ui.common.theme_manager import ThemeManager

# Propriétés Qt posées sur les QAction créées par les composants
_SOURCE_TEXT  = "orvyx_source_text"    # texte source à traduire
_SOURCE_TIP   = "orvyx_source_tip"     # infobulle source (sinon : le texte)
_ICON_NAME    = "orvyx_icon"           # nom qtawesome
_ICON_ROLE    = "orvyx_icon_role"      # rôle de couleur de l'icône


class ThemedMixin:
    """À placer **avant** la classe Qt : ``class X(ThemedMixin, QToolBar)``.

    Les sous-classes surchargent :meth:`_apply_theme` et :meth:`_retranslate`,
    puis appellent :meth:`_init_themed` à la fin de leur constructeur.
    """

    #: Contexte de traduction (``translate(context, texte)``) ; ``None`` =
    #: textes affichés tels quels, sans traduction.
    tr_context: str | None = None

    def _init_themed(self, tr_context: str | None) -> None:
        self.tr_context = tr_context
        self.theme = ThemeManager.instance()
        self.theme.theme_changed.connect(self._on_theme_changed)
        self._apply_theme()

    # ── Traduction ────────────────────────────────────────────────────────

    def tr_text(self, source: str) -> str:
        """Traduit un texte source dans le contexte du composant."""
        return translate(self.tr_context, source) if self.tr_context and source else source

    def changeEvent(self, event: QEvent) -> None:  # noqa: N802 (API Qt)
        if event.type() == QEvent.Type.LanguageChange:
            self._retranslate()
        super().changeEvent(event)  # type: ignore[misc]

    def _retranslate(self) -> None:
        """Réapplique les textes traduits (surcharger)."""

    # ── Thème ─────────────────────────────────────────────────────────────

    def _on_theme_changed(self, _name: str) -> None:
        self._apply_theme()

    def _apply_theme(self) -> None:
        """Réapplique couleurs et icônes depuis ``self.theme`` (surcharger)."""


def configure_action(action: QAction, owner: ThemedMixin, text: str, *,
                     icon: str | None, icon_role: str, tooltip: str | None) -> None:
    """Mémorise textes sources et icône sur l'action, puis les applique."""
    action.setProperty(_SOURCE_TEXT, text)
    action.setProperty(_SOURCE_TIP, tooltip)
    action.setProperty(_ICON_NAME, icon)
    action.setProperty(_ICON_ROLE, icon_role)
    retranslate_action(action, owner)
    recolor_action(action, owner.theme)


def retranslate_action(action: QAction, owner: ThemedMixin) -> None:
    text = action.property(_SOURCE_TEXT)
    if text is None:            # action ajoutée de l'extérieur : on n'y touche pas
        return
    tip = action.property(_SOURCE_TIP)
    action.setText(owner.tr_text(text))
    shown_tip = owner.tr_text(tip) if tip else action.text().replace("&", "")
    shortcut = action.shortcut().toString()
    action.setToolTip(f"{shown_tip} ({shortcut})" if shortcut else shown_tip)


def recolor_action(action: QAction, theme: ThemeManager) -> None:
    name = action.property(_ICON_NAME)
    if name:
        action.setIcon(theme.get_icon(name, action.property(_ICON_ROLE) or "text"))
