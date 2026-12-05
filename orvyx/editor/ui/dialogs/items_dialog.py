"""
items_dialog.py — Fenêtre « Objets du jeu » : les objets de ``items/*.json``
(voir :mod:`orvyx.runtime.items`), édités sans ouvrir de JSON.

À gauche la liste des objets (ajouter, retirer) ; à droite l'objet choisi :
nom et description (textes ou clés des fichiers de langue, avec leur
traduction dans la langue par défaut), icône, empilable, prix, se consomme,
actions quand on l'utilise (le même éditeur d'actions que LangEd). Chaque
changement est enregistré tout de suite dans le fichier de l'objet.
"""
from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QInputDialog, QLabel,
    QListWidget, QListWidgetItem, QMessageBox, QSpinBox, QSplitter, QToolButton, QVBoxLayout,
    QWidget,
)

from orvyx.core.catalog import looks_like_key
from orvyx.core.language import LanguageDocument
from orvyx.editor.i18n import translate
from orvyx.editor.ui.common.choice_box import ChoiceBox, offer
from orvyx.editor.ui.common.metrics import Spacing
from orvyx.editor.ui.common.theme_manager import ThemeManager
from orvyx.editor.ui.tabs.language_editor.dialogue_editor import ActionListEditor
from orvyx.runtime import items as items_format

# Taille de l'aperçu de l'icône (pixels, agrandie sans lissage)
ICON_PREVIEW = 48


class ItemsDialog(QDialog):
    """Objets du projet.

    Signals:
        saved(str): l'objet ``id`` vient d'être enregistré (ou retiré).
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
        t = ThemeManager.instance()
        self.btn_add = QToolButton()
        self.btn_add.setIcon(t.get_icon("list.add"))
        self.btn_add.clicked.connect(self._on_add)
        self.btn_remove = QToolButton()
        self.btn_remove.setIcon(t.get_icon("list.remove"))
        self.btn_remove.clicked.connect(self._on_remove)
        bar.addWidget(self.btn_add)
        bar.addWidget(self.btn_remove)
        bar.addStretch(1)
        ll.addLayout(bar)
        split.addWidget(left)

        self.form = QWidget()
        form = QFormLayout(self.form)
        form.setSpacing(Spacing.SM)
        self.name = ChoiceBox()
        self.name.editingFinished.connect(lambda: self._set("name", self.name.text().strip()))
        self.name_preview = QLabel()
        self.description = ChoiceBox()
        self.description.editingFinished.connect(
            lambda: self._set("description", self.description.text().strip()))
        self.description_preview = QLabel()
        self.description_preview.setWordWrap(True)
        self.icon = ChoiceBox()
        self.icon.editingFinished.connect(lambda: self._set("icon", self.icon.text().strip()))
        self.icon_preview = QLabel()
        self.icon_preview.setFixedSize(ICON_PREVIEW, ICON_PREVIEW)
        self.stack = QCheckBox()
        self.stack.toggled.connect(lambda on: self._set("stack", bool(on)))
        self.price = QSpinBox()
        self.price.setRange(0, 999999)
        self.price.valueChanged.connect(lambda v: self._set("price", int(v)))
        self.consume = QCheckBox()
        self.consume.toggled.connect(lambda on: self._set("consume", bool(on)))
        self.use = ActionListEditor()
        self.use.changed.connect(lambda a: self._set("use", list(a)))
        self._labels: dict[str, QLabel] = {}
        for key, widget in (("name", self.name), ("", self.name_preview),
                            ("description", self.description), (" ", self.description_preview),
                            ("icon", self.icon), ("  ", self.icon_preview),
                            ("stack", self.stack), ("price", self.price),
                            ("consume", self.consume), ("use", self.use)):
            label = QLabel()
            self._labels[key] = label
            form.addRow(label, widget)
        split.addWidget(self.form)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 2)

        lay = QVBoxLayout(self)
        lay.setSpacing(Spacing.MD)
        self.status = QLabel()
        lay.addWidget(split, 1)
        buttons = QDialogButtonBox()
        close = buttons.addButton(QDialogButtonBox.StandardButton.Close)
        close.clicked.connect(self.hide)
        foot = QHBoxLayout()
        foot.addWidget(self.status, 1)
        foot.addWidget(buttons)
        lay.addLayout(foot)
        self._retranslate()
        ThemeManager.instance().theme_changed.connect(self._on_theme_changed)

    # ── Projet ────────────────────────────────────────────────────────────

    def open(self, root: str | Path) -> None:
        """Montre les objets du projet ``root``."""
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
        """Dossier ``items`` du projet."""
        return self._root / items_format.FOLDER if self._root is not None else None

    def ids(self) -> list[str]:
        """Identifiants des objets, dans l'ordre de la liste."""
        return [self.list.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.list.count())]

    def select(self, item_id: str) -> None:
        """Choisit l'objet ``item_id`` dans la liste."""
        for i in range(self.list.count()):
            if self.list.item(i).data(Qt.ItemDataRole.UserRole) == item_id:
                self.list.setCurrentRow(i)
                return

    def current(self) -> str | None:
        """Objet choisi."""
        item = self.list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item is not None else None

    def add_item(self, item_id: str) -> bool:
        """Crée l'objet ``item_id`` (fichier ``items/<id>.json``) et le choisit ;
        ``False`` si l'identifiant n'est pas valide ou déjà pris."""
        folder = self.folder
        if folder is None or not items_format.ID_PATTERN.match(item_id) \
                or (folder / f"{item_id}.json").exists():
            return False
        folder.mkdir(parents=True, exist_ok=True)
        self._write(item_id, {"name": item_id})
        self._fill(select=item_id)
        return True

    def remove_item(self, item_id: str) -> bool:
        """Supprime le fichier de l'objet ``item_id``."""
        folder = self.folder
        path = folder / f"{item_id}.json" if folder is not None else None
        if path is None or not path.is_file():
            return False
        path.unlink()
        self.saved.emit(item_id)
        self._fill()
        return True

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

    def _show(self) -> None:
        item_id = self.current()
        self.form.setEnabled(item_id is not None)
        self.btn_remove.setEnabled(item_id is not None)
        data = self._read(item_id) if item_id else {}
        self._data = data
        spec = items_format.item(data)
        catalog = self.app.project_manager.catalog() if self.app.project_manager.is_open else None
        self._filling = True
        texts = (lambda v: True if not looks_like_key(v) else catalog.known("text", v)) \
            if catalog is not None else None
        for box, key in ((self.name, "name"), (self.description, "description")):
            box.set_choices(catalog.choices("text") if catalog is not None else [], texts)
            box.setText(str(spec[key]))
        offer(self.icon, catalog, "image")
        self.icon.setText(str(spec["icon"]))
        self.stack.setChecked(bool(spec["stack"]))
        self.price.setValue(int(spec["price"] or 0))
        self.consume.setChecked(bool(spec["consume"]))
        self.use.set_catalog(catalog)
        self.use.set_actions(spec["use"])
        self._filling = False
        self._show_previews(spec)

    def _show_previews(self, spec: dict) -> None:
        self.name_preview.setText(self._translated(spec["name"]))
        self.description_preview.setText(self._translated(spec["description"]))
        icon = str(spec["icon"] or "")
        pixmap = QPixmap(str(self._root / icon)) if icon and self._root is not None else QPixmap()
        if not pixmap.isNull():
            pixmap = pixmap.scaled(ICON_PREVIEW, ICON_PREVIEW, Qt.AspectRatioMode.KeepAspectRatio,
                                   Qt.TransformationMode.FastTransformation)
        self.icon_preview.setPixmap(pixmap)

    def _translated(self, text: str) -> str:
        """Texte dans la langue par défaut du jeu (une clé : sa traduction)."""
        doc = self._languages
        if not text or doc is None or text not in doc.text_keys():
            return ""
        return "→ " + doc.text(doc.default, text)

    # ── Modifications ─────────────────────────────────────────────────────

    def _set(self, key: str, value) -> None:
        item_id = self.current()
        if self._filling or item_id is None:
            return
        data = dict(self._data)
        default = items_format.DEFAULTS.get(key)
        if value in (None, "") or (key != "name" and value == default):
            data.pop(key, None)                  # valeur par défaut : pas écrite
        else:
            data[key] = value
        if data == self._data:
            return
        self._data = data
        self._write(item_id, data)
        self._show_previews(items_format.item(data))

    def _read(self, item_id: str) -> dict:
        path = self.folder / f"{item_id}.json"
        try:
            return items_format.read(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _write(self, item_id: str, data: dict) -> None:
        path = self.folder / f"{item_id}.json"
        ordered = {k: data[k] for k in items_format.KEYS if k in data}
        path.write_text(json.dumps(ordered, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self.status.setText(translate("MainWindow", "Saved: {file}").format(
            file=f"{items_format.FOLDER}/{path.name}"))
        self.saved.emit(item_id)

    def _on_add(self) -> None:
        title = translate("MainWindow", "New item")
        item_id, ok = QInputDialog.getText(self, title, translate(
            "MainWindow", "Identifier (letters, digits, _ and -):"))
        if ok and item_id.strip() and not self.add_item(item_id.strip()):
            QMessageBox.information(self, title, translate(
                "MainWindow", "This identifier is not valid or already used."))

    def _on_remove(self) -> None:
        item_id = self.current()
        if item_id is None:
            return
        answer = QMessageBox.question(self, translate("MainWindow", "Remove the item"), translate(
            "MainWindow", "Delete the file of the item “{item}”?").format(item=item_id))
        if answer == QMessageBox.StandardButton.Yes:
            self.remove_item(item_id)

    # ── Thème / langue ────────────────────────────────────────────────────

    def _on_theme_changed(self, _name: str) -> None:
        t = ThemeManager.instance()
        self.btn_add.setIcon(t.get_icon("list.add"))
        self.btn_remove.setIcon(t.get_icon("list.remove"))

    def _retranslate(self) -> None:
        self.setWindowTitle(translate("MainWindow", "Game items"))
        self.btn_add.setToolTip(translate("MainWindow", "Add an item"))
        self.btn_remove.setToolTip(translate("MainWindow", "Remove the item"))
        texts = {"name": translate("MainWindow", "Name"),
                 "description": translate("MainWindow", "Description"),
                 "icon": translate("MainWindow", "Icon"),
                 "stack": translate("MainWindow", "Stackable"),
                 "price": translate("MainWindow", "Price"),
                 "consume": translate("MainWindow", "Used up when used"),
                 "use": translate("MainWindow", "When used")}
        for key, label in self._labels.items():
            label.setText(texts.get(key, ""))
        self.use.retranslate()

    def changeEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : retraduit la fenêtre au changement de langue."""
        from PySide6.QtCore import QEvent
        if event.type() == QEvent.Type.LanguageChange:
            self._retranslate()
        super().changeEvent(event)
