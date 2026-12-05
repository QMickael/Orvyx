"""
quests_dialog.py — Fenêtre « Quêtes du jeu » : les quêtes de ``quests/*.json``
(voir :mod:`orvyx.runtime.quests`), éditées sans ouvrir de JSON.

À gauche la liste des quêtes (ajouter, retirer) ; à droite la quête choisie :
titre, description et étapes (ajouter, retirer, déplacer), chacun un texte ou
une clé des fichiers de langue, avec sa traduction dans la langue par défaut.
Chaque changement est enregistré tout de suite dans le fichier de la quête.
"""
from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QInputDialog, QLabel, QListWidget,
    QListWidgetItem, QMessageBox, QSplitter, QToolButton, QVBoxLayout, QWidget,
)

from orvyx.core.catalog import looks_like_key
from orvyx.core.language import LanguageDocument
from orvyx.editor.i18n import translate
from orvyx.editor.ui.common.choice_box import ChoiceBox
from orvyx.editor.ui.common.metrics import Spacing
from orvyx.editor.ui.common.theme_manager import ThemeManager
from orvyx.runtime import quests as quests_format


def _tool(icon: str, slot) -> QToolButton:
    button = QToolButton()
    button.setIcon(ThemeManager.instance().get_icon(icon))
    button.clicked.connect(slot)
    return button


class QuestsDialog(QDialog):
    """Quêtes du projet.

    Signals:
        saved(str): la quête ``id`` vient d'être enregistrée (ou retirée).
    """

    saved = Signal(str)

    def __init__(self, app, parent=None) -> None:
        super().__init__(parent)
        self.app = app
        self.setModal(False)
        self.setMinimumSize(760, 460)
        self._root: Path | None = None
        self._data: dict = {}
        self._filling = False
        self._languages: LanguageDocument | None = None

        split = QSplitter(Qt.Orientation.Horizontal)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(Spacing.XS)
        self.list = QListWidget()
        self.list.currentItemChanged.connect(lambda *_: self._show())
        ll.addWidget(self.list, 1)
        bar = QHBoxLayout()
        bar.setSpacing(Spacing.XS)
        self.btn_add = _tool("list.add", self._on_add)
        self.btn_remove = _tool("list.remove", self._on_remove)
        bar.addWidget(self.btn_add)
        bar.addWidget(self.btn_remove)
        bar.addStretch(1)
        ll.addLayout(bar)
        split.addWidget(left)

        self.form = QWidget()
        form = QFormLayout(self.form)
        form.setSpacing(Spacing.SM)
        self.title = ChoiceBox()
        self.title.editingFinished.connect(lambda: self._set("title", self.title.text().strip()))
        self.title_preview = QLabel()
        self.description = ChoiceBox()
        self.description.editingFinished.connect(
            lambda: self._set("description", self.description.text().strip()))
        self.description_preview = QLabel()
        self.description_preview.setWordWrap(True)
        steps = QWidget()
        sl = QVBoxLayout(steps)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.setSpacing(Spacing.XS)
        self.steps = QListWidget()
        self.steps.itemChanged.connect(lambda _i: self._on_steps_edited())
        self.steps.currentRowChanged.connect(lambda _r: self._show_step_preview())
        sl.addWidget(self.steps, 1)
        sbar = QHBoxLayout()
        sbar.setSpacing(Spacing.XS)
        self.btn_add_step = _tool("list.add", self.add_step)
        self.btn_remove_step = _tool("list.remove", self.remove_step)
        self.btn_up = _tool("item.up", lambda: self.move_step(-1))
        self.btn_down = _tool("item.down", lambda: self.move_step(1))
        for b in (self.btn_add_step, self.btn_remove_step, self.btn_up, self.btn_down):
            sbar.addWidget(b)
        sbar.addStretch(1)
        sl.addLayout(sbar)
        self.step_preview = QLabel()
        self.step_preview.setWordWrap(True)
        sl.addWidget(self.step_preview)
        self._labels: dict[str, QLabel] = {}
        for key, widget in (("title", self.title), ("", self.title_preview),
                            ("description", self.description), (" ", self.description_preview),
                            ("steps", steps)):
            label = QLabel()
            self._labels[key] = label
            form.addRow(label, widget)
        split.addWidget(self.form)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 2)

        lay = QVBoxLayout(self)
        lay.setSpacing(Spacing.MD)
        lay.addWidget(split, 1)
        self.status = QLabel()
        buttons = QDialogButtonBox()
        buttons.addButton(QDialogButtonBox.StandardButton.Close).clicked.connect(self.hide)
        foot = QHBoxLayout()
        foot.addWidget(self.status, 1)
        foot.addWidget(buttons)
        lay.addLayout(foot)
        self._retranslate()

    # ── Projet ────────────────────────────────────────────────────────────

    def open(self, root: str | Path) -> None:
        """Montre les quêtes du projet ``root``."""
        self._root = Path(root)
        try:
            self._languages = LanguageDocument.load(self._root)
        except (OSError, ValueError):
            self._languages = None
        self._fill()
        self.show()
        self.raise_()

    @property
    def folder(self) -> Path | None:
        """Dossier ``quests`` du projet."""
        return self._root / quests_format.FOLDER if self._root is not None else None

    def ids(self) -> list[str]:
        """Identifiants des quêtes, dans l'ordre de la liste."""
        return [self.list.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.list.count())]

    def select(self, quest_id: str) -> None:
        """Choisit la quête ``quest_id``."""
        for i in range(self.list.count()):
            if self.list.item(i).data(Qt.ItemDataRole.UserRole) == quest_id:
                self.list.setCurrentRow(i)
                return

    def current(self) -> str | None:
        """Quête choisie."""
        item = self.list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item is not None else None

    def add_quest(self, quest_id: str) -> bool:
        """Crée la quête ``quest_id`` et la choisit ; ``False`` si l'identifiant
        n'est pas valide ou déjà pris."""
        folder = self.folder
        if folder is None or not quests_format.ID_PATTERN.match(quest_id) \
                or (folder / f"{quest_id}.json").exists():
            return False
        folder.mkdir(parents=True, exist_ok=True)
        self._write(quest_id, {"title": quest_id, "steps": []})
        self._fill(select=quest_id)
        return True

    def remove_quest(self, quest_id: str) -> bool:
        """Supprime le fichier de la quête ``quest_id``."""
        path = self.folder / f"{quest_id}.json" if self.folder is not None else None
        if path is None or not path.is_file():
            return False
        path.unlink()
        self.saved.emit(quest_id)
        self._fill()
        return True

    # ── Étapes ────────────────────────────────────────────────────────────

    def step_texts(self) -> list[str]:
        """Étapes affichées, dans l'ordre."""
        return [self.steps.item(i).text() for i in range(self.steps.count())]

    def add_step(self, text: str = "") -> None:
        """Ajoute une étape après celle choisie, et l'ouvre à la saisie."""
        steps = self.step_texts()
        row = self.steps.currentRow() + 1 if self.steps.currentRow() >= 0 else len(steps)
        steps.insert(row, text or translate("MainWindow", "New step"))
        self._set("steps", steps)
        self._fill_steps(steps, row)
        if not text:
            self.steps.editItem(self.steps.item(row))

    def remove_step(self) -> None:
        """Retire l'étape choisie."""
        row = self.steps.currentRow()
        steps = self.step_texts()
        if 0 <= row < len(steps):
            del steps[row]
            self._set("steps", steps)
            self._fill_steps(steps, min(row, len(steps) - 1))

    def move_step(self, delta: int) -> None:
        """Déplace l'étape choisie de ``delta`` rangs."""
        row = self.steps.currentRow()
        steps = self.step_texts()
        if 0 <= row < len(steps) and 0 <= row + delta < len(steps):
            steps[row], steps[row + delta] = steps[row + delta], steps[row]
            self._set("steps", steps)
            self._fill_steps(steps, row + delta)

    def _on_steps_edited(self) -> None:
        if not self._filling:
            self._set("steps", [s.strip() for s in self.step_texts()])
            self._show_step_preview()

    # ── Affichage ─────────────────────────────────────────────────────────

    def _fill(self, select: str | None = None) -> None:
        keep = select or self.current()
        self.list.blockSignals(True)
        self.list.clear()
        folder = self.folder
        for path in sorted(folder.glob("*.json")) if folder is not None and folder.is_dir() else ():
            entry = QListWidgetItem(path.stem)
            entry.setData(Qt.ItemDataRole.UserRole, path.stem)
            self.list.addItem(entry)
        self.list.blockSignals(False)
        if keep is not None:
            self.select(keep)
        if self.list.currentRow() < 0 and self.list.count():
            self.list.setCurrentRow(0)
        self._show()

    def _fill_steps(self, steps: list[str], row: int = -1) -> None:
        was, self._filling = self._filling, True
        self.steps.clear()
        for text in steps:
            item = QListWidgetItem(text)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsEditable)
            self.steps.addItem(item)
        self.steps.setCurrentRow(row)
        self._filling = was
        self._show_step_preview()

    def _show(self) -> None:
        quest_id = self.current()
        self.form.setEnabled(quest_id is not None)
        self.btn_remove.setEnabled(quest_id is not None)
        self._data = self._read(quest_id) if quest_id else {}
        spec = quests_format.quest(self._data)
        catalog = self.app.project_manager.catalog() if self.app.project_manager.is_open else None
        texts = (lambda v: True if not looks_like_key(v) else catalog.known("text", v)) \
            if catalog is not None else None
        self._filling = True
        for box, key in ((self.title, "title"), (self.description, "description")):
            box.set_choices(catalog.choices("text") if catalog is not None else [], texts)
            box.setText(str(spec[key]))
        self._fill_steps(spec["steps"], 0 if spec["steps"] else -1)
        self._filling = False
        self.title_preview.setText(self._translated(spec["title"]))
        self.description_preview.setText(self._translated(spec["description"]))

    def _show_step_preview(self) -> None:
        item = self.steps.currentItem()
        self.step_preview.setText(self._translated(item.text()) if item is not None else "")

    def _translated(self, text: str) -> str:
        doc = self._languages
        if not text or doc is None or text not in doc.text_keys():
            return ""
        return "→ " + doc.text(doc.default, text)

    # ── Modifications ─────────────────────────────────────────────────────

    def _set(self, key: str, value) -> None:
        quest_id = self.current()
        if self._filling or quest_id is None:
            return
        data = dict(self._data)
        if value in (None, "") and key != "title":
            data.pop(key, None)
        else:
            data[key] = value
        if data == self._data:
            return
        self._data = data
        self._write(quest_id, data)
        spec = quests_format.quest(data)
        self.title_preview.setText(self._translated(spec["title"]))
        self.description_preview.setText(self._translated(spec["description"]))

    def _read(self, quest_id: str) -> dict:
        try:
            return quests_format.read((self.folder / f"{quest_id}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _write(self, quest_id: str, data: dict) -> None:
        path = self.folder / f"{quest_id}.json"
        ordered = {k: data[k] for k in quests_format.KEYS if k in data}
        path.write_text(json.dumps(ordered, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self.status.setText(translate("MainWindow", "Saved: {file}").format(
            file=f"{quests_format.FOLDER}/{path.name}"))
        self.saved.emit(quest_id)

    def _on_add(self) -> None:
        title = translate("MainWindow", "New quest")
        quest_id, ok = QInputDialog.getText(self, title, translate(
            "MainWindow", "Identifier (letters, digits, _ and -):"))
        if ok and quest_id.strip() and not self.add_quest(quest_id.strip()):
            QMessageBox.information(self, title, translate(
                "MainWindow", "This identifier is not valid or already used."))

    def _on_remove(self) -> None:
        quest_id = self.current()
        if quest_id is None:
            return
        answer = QMessageBox.question(self, translate("MainWindow", "Remove the quest"), translate(
            "MainWindow", "Delete the file of the quest “{quest}”?").format(quest=quest_id))
        if answer == QMessageBox.StandardButton.Yes:
            self.remove_quest(quest_id)

    # ── Langue ────────────────────────────────────────────────────────────

    def _retranslate(self) -> None:
        self.setWindowTitle(translate("MainWindow", "Game quests"))
        self.btn_add.setToolTip(translate("MainWindow", "Add a quest"))
        self.btn_remove.setToolTip(translate("MainWindow", "Remove the quest"))
        self.btn_add_step.setToolTip(translate("MainWindow", "Add a step"))
        self.btn_remove_step.setToolTip(translate("MainWindow", "Remove the step"))
        texts = {"title": translate("MainWindow", "Title"),
                 "description": translate("MainWindow", "Description"),
                 "steps": translate("MainWindow", "Steps")}
        for key, label in self._labels.items():
            label.setText(texts.get(key, ""))

    def changeEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : retraduit la fenêtre au changement de langue."""
        from PySide6.QtCore import QEvent
        if event.type() == QEvent.Type.LanguageChange:
            self._retranslate()
        super().changeEvent(event)
