"""
console_panel.py — Panneau « Console » de ScenEd : le journal du jeu lancé.

Les messages viennent du :class:`~orvyx.editor.backend.play_controller.PlayController`
(sortie ordinaire, erreurs, journal ``logging`` avec niveau et module) et
restent lisibles une fois le jeu fermé. Filtre par niveau, recherche,
effacement à chaque lancement (option), nombre d'erreurs dans le titre (et
donc sur l'onglet du panneau). Un double-clic sur un message qui cite un
fichier (une trace Python, « scripts/coffre.py:12 »…) demande à l'ouvrir à
la bonne ligne : :attr:`ConsolePanel.open_location`.

C'est un lecteur : aucune commande n'est envoyée au jeu.
"""
from __future__ import annotations

import time
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout, QWidget,
)

from orvyx.editor.backend.game_log import LogEntry, find_location
from orvyx.editor.i18n import QT_TRANSLATE_NOOP, translate
from orvyx.editor.ui.common.combobox import OrvyxComboBox
from orvyx.editor.ui.common.dock import OrvyxDockWidget
from orvyx.editor.ui.common.metrics import Spacing

#: Filtres de niveau : (niveau le plus bas montré, libellé).
LEVEL_FILTERS = (
    (0, QT_TRANSLATE_NOOP("SceneEd", "All messages")),
    (2, QT_TRANSLATE_NOOP("SceneEd", "Warnings and errors")),
    (3, QT_TRANSLATE_NOOP("SceneEd", "Errors only")),
)
#: Rôle de couleur du thème selon le niveau.
LEVEL_ROLES = {"DEBUG": "text.dim", "INFO": "text", "WARNING": "warning",
               "ERROR": "danger", "CRITICAL": "danger"}
#: Données d'une ligne : le message (LogEntry).
ENTRY_ROLE = Qt.ItemDataRole.UserRole


class ConsolePanel(OrvyxDockWidget):
    """Journal du jeu lancé.

    Signals:
        open_location(object, int): ouvrir ce fichier (``Path``) à cette ligne.
    """

    open_location = Signal(object, int)

    def __init__(self, parent=None) -> None:
        self._entries: list[LogEntry] = []
        self._controller = None
        #: Dossier du projet : chemins relatifs des messages.
        self.root: Path | None = None
        super().__init__("scene.console", QT_TRANSLATE_NOOP("SceneEd", "Console"), parent,
                         tr_context="SceneEd", floatable=True, movable=True)
        self.add_title_action("console.clear", QT_TRANSLATE_NOOP("SceneEd", "Clear the console"),
                              "edit.clear", self.clear)
        self._build_ui()
        self._retranslate()

    # --- construction -------------------------------------------------------

    def _build_ui(self) -> None:
        content = QWidget()
        root = QVBoxLayout(content)
        root.setContentsMargins(Spacing.SM, Spacing.SM, Spacing.SM, Spacing.SM)
        root.setSpacing(Spacing.SM)
        bar = QHBoxLayout()
        bar.setSpacing(Spacing.SM)
        self.level_box = OrvyxComboBox()
        for _, label in LEVEL_FILTERS:
            self.level_box.addItem(label)
        self.level_box.currentIndexChanged.connect(lambda _i: self._refill())
        self.search = QLineEdit()
        self.search.setClearButtonEnabled(True)
        self.search.setMinimumWidth(140)
        self.search.textChanged.connect(lambda _t: self._refill())
        self.clear_on_play = QCheckBox()
        self.clear_on_play.setChecked(True)
        self.clear_on_play.toggled.connect(self._on_clear_on_play)
        bar.addWidget(self.level_box)
        bar.addWidget(self.search, 1)
        bar.addWidget(self.clear_on_play)
        root.addLayout(bar)
        self.list = QListWidget()
        self.list.setObjectName("scene_console_list")
        self.list.setWordWrap(True)
        self.list.setUniformItemSizes(False)
        self.list.itemDoubleClicked.connect(self._on_double_click)
        root.addWidget(self.list, 1)
        self.setWidget(content)

    def _retranslate(self) -> None:
        super()._retranslate()
        if not hasattr(self, "list"):
            return                                     # constructeur pas fini
        for i, (_, label) in enumerate(LEVEL_FILTERS):
            self.level_box.setItemText(i, translate("SceneEd", label))
        self.search.setPlaceholderText(translate("SceneEd", "Search the messages"))
        self.clear_on_play.setText(translate("SceneEd", "Clear on launch"))
        self.clear_on_play.setToolTip(translate(
            "SceneEd", "Empty the console each time the game is launched"))
        self._update_title()

    def _apply_theme(self) -> None:
        super()._apply_theme()
        if hasattr(self, "list"):
            self.list.setFont(self.theme.get_font("code"))
            self._refill()

    # --- jeu ----------------------------------------------------------------

    def set_controller(self, controller) -> None:
        """Suit le journal de ``controller`` (un PlayController)."""
        if controller is self._controller:
            return
        self._controller = controller
        controller.log_added.connect(self.add_entries)
        controller.log_cleared.connect(self._on_cleared)
        controller.clear_on_play = self.clear_on_play.isChecked()
        self._entries = list(controller.log)
        self._refill()

    def _on_clear_on_play(self, on: bool) -> None:
        if self._controller is not None:
            self._controller.clear_on_play = bool(on)

    def clear(self) -> None:
        """Efface la console (et le journal du jeu)."""
        if self._controller is not None:
            self._controller.clear_log()
        else:
            self._on_cleared()

    def _on_cleared(self) -> None:
        self._entries = []
        self._refill()

    # --- messages -----------------------------------------------------------

    @property
    def entries(self) -> list[LogEntry]:
        """Tous les messages reçus (même ceux que le filtre cache)."""
        return list(self._entries)

    @property
    def error_count(self) -> int:
        """Nombre d'erreurs reçues."""
        return sum(1 for e in self._entries if e.is_error)

    def add_entries(self, entries: list[LogEntry]) -> None:
        """Ajoute des messages (en bas ; la liste suit s'il y était déjà)."""
        self._entries.extend(entries)
        bar = self.list.verticalScrollBar()
        at_bottom = bar.value() >= bar.maximum() - 2
        for entry in entries:
            if self._shown(entry):
                self.list.addItem(self._item(entry))
        if at_bottom:
            self.list.scrollToBottom()
        self._update_title()

    def visible_entries(self) -> list[LogEntry]:
        """Messages montrés (filtre et recherche appliqués)."""
        return [self.list.item(i).data(ENTRY_ROLE) for i in range(self.list.count())]

    def _shown(self, entry: LogEntry) -> bool:
        minimum = LEVEL_FILTERS[max(0, self.level_box.currentIndex())][0]
        if entry.severity < minimum:
            return False
        needle = self.search.text().strip().lower()
        return not needle or needle in entry.message.lower() or needle in entry.module.lower()

    def _item(self, entry: LogEntry) -> QListWidgetItem:
        stamp = time.strftime("%H:%M:%S", time.localtime(entry.time))
        module = entry.module.rsplit(".", 1)[-1] if entry.module.startswith("orvyx.") else entry.module
        item = QListWidgetItem(f"{stamp}  {module}  {entry.message}")
        item.setData(ENTRY_ROLE, entry)
        item.setForeground(self.theme.get_color(LEVEL_ROLES.get(entry.level, "text")))
        location = find_location(entry.message, self.root)
        tip = f"{entry.level} · {entry.module}"
        if location is not None:
            tip += "\n" + translate("SceneEd", "Double-click: open {file}, line {line}").format(
                file=location[0].name, line=location[1])
        item.setToolTip(tip)
        return item

    def _refill(self) -> None:
        self.list.clear()
        for entry in self._entries:
            if self._shown(entry):
                self.list.addItem(self._item(entry))
        self.list.scrollToBottom()
        self._update_title()

    def _update_title(self) -> None:
        """Titre (et onglet) : « Console », ou « Console (3) » avec 3 erreurs."""
        title = self.tr_text(self._title_source)
        count = self.error_count if hasattr(self, "list") else 0
        if count:
            title = translate("SceneEd", "{title} ({count})").format(title=title, count=count)
        self.setWindowTitle(title)
        self.title_label().setText(title.upper())

    def _on_double_click(self, item: QListWidgetItem) -> None:
        entry = item.data(ENTRY_ROLE)
        location = find_location(entry.message, self.root) if entry is not None else None
        if location is not None:
            self.open_location.emit(location[0], location[1])
