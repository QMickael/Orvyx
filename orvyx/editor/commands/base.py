"""
orvyx/editor/commands/base.py

Une **commande** est une action de l'éditeur, indépendante de l'endroit où
on la déclenche (menu, barre d'outils, raccourci, bouton) : « enregistrer »,
« annuler », « lancer le jeu »… Elle sait s'exécuter et dire si elle est
disponible dans un contexte donné.

Deux portées :

* ``"editor"`` : agit sur un onglet d'éditeur précis (ouvrir, enregistrer,
  annuler, rétablir), à travers l'interface commune de ``BaseEditorTab`` ;
* ``"window"`` : agit sur l'application (tout enregistrer, jouer, construire…).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from PySide6.QtGui import QAction

    from orvyx.editor.ui.tabs.base import BaseEditorTab


@dataclass
class CommandContext:
    """Ce sur quoi une commande agit.

    Attributes:
        app: l'application (``OrvyxApp``).
        window: la fenêtre principale (``MainWindow``), ``None`` sans fenêtre.
        editor: l'onglet visé (commande d'éditeur), ou l'onglet affiché.
    """
    app: Any
    window: Any = None
    editor: "BaseEditorTab | None" = None


class Command:
    """Classe de base. Les sous-classes fixent :attr:`id`, :attr:`text`… et
    surchargent :meth:`run` (et au besoin :meth:`is_enabled`, :meth:`update`)."""

    #: Identifiant stable (``"file.save"``) : clé du ``CommandManager``.
    id: str = ""
    #: Texte source (anglais) et contexte de traduction.
    text: str = ""
    tr_context: str = "MainWindow"
    #: Infobulle source (sinon : le texte).
    tooltip: str | None = None
    #: Nom d'icône (``icons.ICONS``) et raccourci, pour les actions de fenêtre.
    icon: str | None = None
    shortcut: str | None = None
    #: ``"editor"`` ou ``"window"`` (voir le module).
    scope: str = "window"

    def is_enabled(self, ctx: CommandContext) -> bool:
        """La commande peut-elle s'exécuter dans ce contexte ?"""
        return True

    def run(self, ctx: CommandContext) -> None:
        """Exécute la commande (appelée seulement si :meth:`is_enabled`)."""
        raise NotImplementedError

    def update(self, action: "QAction", ctx: CommandContext) -> None:
        """Ajuste l'action à l'état courant (texte, icône…) ; rien par défaut."""
