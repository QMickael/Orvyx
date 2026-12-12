"""
orvyx/editor/ui/common/toolbar.py
═════════════════════════════════
Barre d'outils commune, construite sur ``QToolBar`` + ``QAction``.

Une ``QAction`` porte texte, icône, raccourci, infobulle et état (activée,
cochée) : la même action peut figurer dans un menu et dans la barre, et
servira de base au futur ``CommandManager``.

    tb = OrvyxToolBar("TileMapEd")                      # contexte de traduction
    tb.add_action("map.save", QT_TRANSLATE_NOOP("TileMapEd", "Save"), "file.save", self._save,
                  shortcut="Ctrl+S")
    tb.add_separator()
    tools = tb.add_group([
        ("tool.pencil", QT_TRANSLATE_NOOP("TileMapEd", "Pencil"), "tool.pencil", "B"),
        ("tool.eraser", QT_TRANSLATE_NOOP("TileMapEd", "Eraser"), "tool.eraser",     "E"),
    ])
    tools.triggered.connect(lambda a: self._set_tool(a.data()))
    tb.add_stretch()
    tb.action("map.save").setEnabled(False)

Les textes sont en anglais (source) et traduits dans le contexte donné ; ils
se mettent à jour d'eux-mêmes au changement de langue, comme les icônes au
changement de thème. Les écrire ``QT_TRANSLATE_NOOP(contexte, texte)`` (nom complet :
``lupdate`` ne reconnaît pas un alias), pour qu'ils soient ajoutés au ``.ts``.
"""
from __future__ import annotations

from typing import Callable, Iterable

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QAction, QActionGroup, QKeySequence
from PySide6.QtWidgets import QSizePolicy, QToolBar, QWidget

from orvyx.editor.backend.shortcuts import ShortcutRegistry
from orvyx.editor.ui.common._themed import (
    ThemedMixin, configure_action, recolor_action, retranslate_action,
)
from orvyx.editor.ui.common.metrics import Metrics, Spacing

#: (id, texte, icône qtawesome, raccourci ou None)
GroupItem = tuple[str, str, str, "str | None"]


class OrvyxToolBar(ThemedMixin, QToolBar):
    """Barre d'outils thémée, aux actions identifiées par un id (``"map.save"``).

    Args:
        tr_context: contexte de traduction des textes (``None`` : pas de traduction).
        parent: widget parent.
        icon_size: taille des icônes (px), :attr:`Metrics.ICON_MD` par défaut.
    """

    def __init__(self, tr_context: str | None = None, parent: QWidget | None = None,
                 *, icon_size: int = Metrics.ICON_MD):
        super().__init__(parent)
        self._actions: dict[str, QAction] = {}
        self.setMovable(False)
        self.setFloatable(False)
        self.setIconSize(QSize(icon_size, icon_size))
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self.setMinimumHeight(Metrics.TOOLBAR_HEIGHT)
        self._init_themed(tr_context)
        ShortcutRegistry.instance().changed.connect(self._retranslate)     # infobulles

    # ── Construction ──────────────────────────────────────────────────────

    def add_action(self, action_id: str, text: str, icon: str | None = None,  # type: ignore[override]
                   slot: Callable | None = None, *, shortcut: str | None = None,
                   checkable: bool = False, checked: bool = False,
                   tooltip: str | None = None, icon_role: str = "text") -> QAction:
        """Crée une action, l'ajoute à la barre et la renvoie.

        Args:
            action_id: identifiant unique dans la barre (voir :meth:`action`).
            text: texte source (anglais), traduit dans ``tr_context``.
            icon: nom d'icône (``"file.save"``, voir ``icons.ICONS``), recoloré à chaque changement de thème.
            slot: appelé sur ``triggered`` (reçoit ``checked`` si l'action est cochable).
            shortcut: raccourci (``"Ctrl+S"``), ajouté à l'infobulle.
            checkable: l'action est un interrupteur (enfoncé ou non).
            checked: état initial d'une action cochable.
            tooltip: infobulle source ; par défaut le texte.
            icon_role: rôle de couleur de l'icône (``"text"``, ``"accent"``…).
        """
        if action_id in self._actions:
            raise ValueError(f"action déjà présente : {action_id!r}")
        action = QAction(self)
        action.setObjectName(action_id)
        action.setData(action_id)
        if shortcut:
            action.setShortcut(QKeySequence(shortcut))
        # Le raccourci ne vaut que dans la fenêtre de la barre (onglet actif)
        action.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        if self.tr_context and text:                    # raccourci modifiable (Préférences)
            ShortcutRegistry.instance().register(action, f"{self.tr_context}/{action_id}", shortcut,
                                                 self.tr_context, text)
        action.setCheckable(checkable)
        action.setChecked(checked)
        configure_action(action, self, text, icon=icon, icon_role=icon_role, tooltip=tooltip)
        if slot is not None:
            action.triggered.connect(slot)
        self.addAction(action)
        self._actions[action_id] = action
        return action

    def add_group(self, items: Iterable[GroupItem], *, exclusive: bool = True,
                  checked: str | None = None) -> QActionGroup:
        """Ajoute des actions cochables groupées (ex. outils de dessin).

        La première est cochée, sauf si ``checked`` désigne un autre id.
        ``group.triggered`` reçoit l'action choisie ; ``action.data()`` est son id.
        """
        group = QActionGroup(self)
        group.setExclusive(exclusive)
        for i, (action_id, text, icon, shortcut) in enumerate(items):
            is_checked = action_id == checked if checked else (exclusive and i == 0)
            group.addAction(self.add_action(action_id, text, icon, shortcut=shortcut,
                                            checkable=True, checked=is_checked))
        return group

    def add_separator(self) -> QAction:
        """Trait vertical entre deux groupes d'actions."""
        return self.addSeparator()

    def add_stretch(self) -> QWidget:
        """Espace extensible : ce qui suit est poussé à droite."""
        spacer = QWidget(self)
        spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        spacer.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.addWidget(spacer)
        return spacer

    # ── Accès ─────────────────────────────────────────────────────────────

    def action(self, action_id: str) -> QAction:
        """Action d'id ``action_id`` (``KeyError`` si absente)."""
        return self._actions[action_id]

    def action_ids(self) -> list[str]:
        """Identifiants des actions, dans l'ordre d'ajout."""
        return list(self._actions)

    # ── Thème / langue ────────────────────────────────────────────────────

    def _retranslate(self) -> None:
        for action in self._actions.values():
            retranslate_action(action, self)

    def _apply_theme(self) -> None:
        t, s = self.theme, Spacing
        self.setStyleSheet(f"""
            QToolBar {{
                background: {t.get_css("surface")};
                border: none;
                border-bottom: {Metrics.BORDER}px solid {t.get_css("border")};
                padding: {s.XS}px {s.SM}px;
                spacing: {s.XS}px;
            }}
            QToolBar::separator {{
                background: {t.get_css("border")};
                width: {Metrics.BORDER}px;
                margin: {s.SM}px {s.SM}px;
            }}
            QToolButton {{
                background: transparent;
                border: {Metrics.BORDER}px solid transparent;
                border-radius: {Metrics.RADIUS}px;
                padding: {s.XS + 1}px;
                color: {t.get_css("text")};
            }}
            QToolButton:hover   {{ background: {t.get_css("surface.hover")}; }}
            QToolButton:pressed,
            QToolButton:checked {{
                background: {t.get_css("surface.selected")};
                border-color: {t.get_css("accent")};
            }}
            QToolButton:disabled {{ color: {t.get_css("text.dim")}; }}
        """)
        for action in self._actions.values():
            recolor_action(action, self.theme)
