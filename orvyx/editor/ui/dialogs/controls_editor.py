"""
controls_editor.py — Commandes du jeu (section ``input`` du manifeste, voir
:mod:`orvyx.core.controls`), éditées sans ouvrir de JSON.

En haut, un tableau : une ligne par action (celles du moteur, puis celles du
projet), avec ses touches et sa manette ; une liaison partagée par plusieurs
actions du jeu est en rouge. En bas, l'action choisie : nom montré au joueur,
touches (« Ajouter une touche » attend qu'on l'appuie ; Échap annule),
boutons et axes de manette à cocher. Chaque changement est envoyé tout de
suite (signal :attr:`ControlsEditor.changed`, avec la nouvelle section).
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView, QFormLayout, QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QMessageBox, QPushButton, QSplitter, QTableWidget,
    QTableWidgetItem, QToolButton, QVBoxLayout, QWidget,
)

from orvyx.core import controls as fmt
from orvyx.editor.i18n import translate
from orvyx.editor.ui.common.metrics import Spacing
from orvyx.editor.ui.common.theme_manager import ThemeManager

# Touches de Qt → noms du format (les lettres, chiffres et F1–F12 sont calculés).
_QT_KEYS = {
    Qt.Key.Key_Up: "UP", Qt.Key.Key_Down: "DOWN", Qt.Key.Key_Left: "LEFT",
    Qt.Key.Key_Right: "RIGHT", Qt.Key.Key_Space: "SPACE", Qt.Key.Key_Return: "ENTER",
    Qt.Key.Key_Enter: "NUM_ENTER", Qt.Key.Key_Backspace: "BACKSPACE", Qt.Key.Key_Tab: "TAB",
    Qt.Key.Key_Backtab: "TAB", Qt.Key.Key_Escape: "ESCAPE", Qt.Key.Key_Shift: "LSHIFT",
    Qt.Key.Key_Control: "LCTRL", Qt.Key.Key_Alt: "LALT", Qt.Key.Key_AltGr: "RALT",
    Qt.Key.Key_CapsLock: "CAPSLOCK", Qt.Key.Key_Insert: "INSERT", Qt.Key.Key_Delete: "DELETE",
    Qt.Key.Key_Home: "HOME", Qt.Key.Key_End: "END", Qt.Key.Key_PageUp: "PAGEUP",
    Qt.Key.Key_PageDown: "PAGEDOWN", Qt.Key.Key_Comma: "COMMA", Qt.Key.Key_Period: "PERIOD",
    Qt.Key.Key_Minus: "MINUS", Qt.Key.Key_Equal: "EQUAL", Qt.Key.Key_Slash: "SLASH",
    Qt.Key.Key_Semicolon: "SEMICOLON", Qt.Key.Key_Apostrophe: "APOSTROPHE",
    Qt.Key.Key_BracketLeft: "BRACKETLEFT", Qt.Key.Key_BracketRight: "BRACKETRIGHT",
    Qt.Key.Key_Backslash: "BACKSLASH", Qt.Key.Key_QuoteLeft: "GRAVE",
    Qt.Key.Key_Plus: "NUM_ADD", Qt.Key.Key_Asterisk: "NUM_MULTIPLY",
}
_KEYPAD = {Qt.Key.Key_Minus: "NUM_SUBTRACT", Qt.Key.Key_Slash: "NUM_DIVIDE",
           Qt.Key.Key_Period: "NUM_DECIMAL", Qt.Key.Key_Comma: "NUM_DECIMAL"}

# Colonnes du tableau
COL_ACTION, COL_LABEL, COL_KEYS, COL_PAD = range(4)


def qt_key_name(key: int, modifiers=Qt.KeyboardModifier.NoModifier) -> str | None:
    """Nom d'une touche de Qt dans le format des commandes (``None`` : non gérée)."""
    keypad = bool(modifiers & Qt.KeyboardModifier.KeypadModifier)
    key = int(key)
    if Qt.Key.Key_A.value <= key <= Qt.Key.Key_Z.value:
        return chr(key)
    if Qt.Key.Key_0.value <= key <= Qt.Key.Key_9.value:
        return f"{'NUM_' if keypad else '_'}{key - Qt.Key.Key_0.value}"
    if Qt.Key.Key_F1.value <= key <= Qt.Key.Key_F12.value:
        return f"F{key - Qt.Key.Key_F1.value + 1}"
    qt = Qt.Key(key) if key in Qt.Key._value2member_map_ else None
    if keypad and qt in _KEYPAD:
        return _KEYPAD[qt]
    return _QT_KEYS.get(qt)


class KeyButton(QPushButton):
    """Bouton « Ajouter une touche » : cliqué, il attend la touche suivante.

    Signals:
        key_chosen(str): nom de la touche appuyée (format des commandes).
    """

    key_chosen = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.waiting = False
        self.clicked.connect(self.start)
        self._retranslate()

    def start(self) -> None:
        """Attend la prochaine touche."""
        self.waiting = True
        self.setText(translate("MainWindow", "Press a key… (Esc: cancel)"))
        self.grabKeyboard()

    def stop(self) -> None:
        """N'attend plus de touche."""
        if self.waiting:
            self.waiting = False
            self.releaseKeyboard()
        self._retranslate()

    def press(self, key: int, modifiers=Qt.KeyboardModifier.NoModifier) -> str | None:
        """Traite une touche attendue ; Échap annule. Renvoie le nom retenu."""
        if not self.waiting:
            return None
        self.stop()
        name = qt_key_name(key, modifiers)
        if name is None or name == "ESCAPE":
            return None
        self.key_chosen.emit(name)
        return name

    def keyPressEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : la touche attendue."""
        if self.waiting:
            if not event.isAutoRepeat():
                self.press(event.key(), event.modifiers())
            return
        super().keyPressEvent(event)

    def focusOutEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : quitter le bouton annule l'attente."""
        self.stop()
        super().focusOutEvent(event)

    def _retranslate(self) -> None:
        if not self.waiting:
            self.setText(translate("MainWindow", "Add a key…"))

    def changeEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : retraduit le bouton au changement de langue."""
        if event.type() == QEvent.Type.LanguageChange:
            self._retranslate()
        super().changeEvent(event)


class ControlsEditor(QWidget):
    """Tableau des commandes et détail de l'action choisie.

    Signals:
        changed(dict): la nouvelle section ``input`` (seulement ce qui diffère
            du moteur).
    """

    changed = Signal(dict)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.controls: dict[str, fmt.Control] = fmt.resolve()
        self._filling = False

        self.table = QTableWidget(0, 4)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(COL_PAD, QHeaderView.ResizeMode.Stretch)
        self.table.currentCellChanged.connect(lambda *_: self._show())

        t = ThemeManager.instance()
        self.btn_add = QToolButton()
        self.btn_add.setIcon(t.get_icon("list.add"))
        self.btn_add.clicked.connect(self._on_add)
        self.btn_remove = QToolButton()
        self.btn_remove.setIcon(t.get_icon("list.remove"))
        self.btn_remove.clicked.connect(self._on_remove)
        self.btn_reset = QPushButton()
        self.btn_reset.clicked.connect(lambda: self.reset_action(self.current()))
        bar = QHBoxLayout()
        bar.setSpacing(Spacing.XS)
        bar.addWidget(self.btn_add)
        bar.addWidget(self.btn_remove)
        bar.addStretch(1)
        bar.addWidget(self.btn_reset)

        top = QWidget()
        tl = QVBoxLayout(top)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.setSpacing(Spacing.XS)
        tl.addWidget(self.table, 1)
        tl.addLayout(bar)

        self.detail = QWidget()
        form = QFormLayout(self.detail)
        form.setSpacing(Spacing.SM)
        self.label = QLineEdit()
        self.label.editingFinished.connect(self._on_label)
        self.keys = QListWidget()
        self.keys.setMaximumHeight(96)
        self.key_button = KeyButton()
        self.key_button.key_chosen.connect(lambda name: self.add_key(self.current(), name))
        self.btn_remove_key = QPushButton()
        self.btn_remove_key.clicked.connect(self._on_remove_key)
        keys_bar = QHBoxLayout()
        keys_bar.addWidget(self.key_button)
        keys_bar.addWidget(self.btn_remove_key)
        keys_bar.addStretch(1)
        keys_box = QVBoxLayout()
        keys_box.addWidget(self.keys)
        keys_box.addLayout(keys_bar)
        self.pad = QListWidget()
        self.pad.setFlow(QListWidget.Flow.LeftToRight)
        self.pad.setWrapping(True)
        self.pad.setMaximumHeight(120)
        for kind, names in (("buttons", fmt.BUTTONS), ("axes", fmt.AXES)):
            for name in names:
                item = QListWidgetItem(fmt.pad_label(name))
                item.setData(Qt.ItemDataRole.UserRole, (kind, name))
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(Qt.CheckState.Unchecked)
                self.pad.addItem(item)
        self.pad.itemChanged.connect(self._on_pad_changed)
        self._labels: dict[str, QLabel] = {}
        for key, widget in (("label", self.label), ("keys", keys_box), ("pad", self.pad)):
            label = QLabel()
            self._labels[key] = label
            form.addRow(label, widget)

        split = QSplitter(Qt.Orientation.Vertical)
        split.addWidget(top)
        split.addWidget(self.detail)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        self.conflict_label = QLabel()
        self.conflict_label.setWordWrap(True)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(split, 1)
        lay.addWidget(self.conflict_label)
        self._retranslate()
        ThemeManager.instance().theme_changed.connect(self._on_theme_changed)

    # ── Données ───────────────────────────────────────────────────────────

    def set_section(self, section) -> None:
        """Montre la section ``input`` d'un manifeste (``None`` : celle du moteur)."""
        keep = self.current()
        self.controls = fmt.resolve(section if isinstance(section, dict) else None)
        self._fill(keep)

    def section(self) -> dict:
        """Section ``input`` à écrire."""
        return fmt.section_of(self.controls)

    def current(self) -> str | None:
        """Action choisie."""
        row = self.table.currentRow()
        item = self.table.item(row, COL_ACTION) if row >= 0 else None
        return item.data(Qt.ItemDataRole.UserRole) if item is not None else None

    def select(self, action: str) -> None:
        """Choisit ``action`` dans le tableau."""
        for row in range(self.table.rowCount()):
            if self.table.item(row, COL_ACTION).data(Qt.ItemDataRole.UserRole) == action:
                self.table.setCurrentCell(row, COL_ACTION)
                return

    def conflicts(self) -> dict[tuple[str, str], list[str]]:
        """Liaisons partagées par plusieurs actions du jeu (voir :func:`orvyx.core.controls.conflicts`)."""
        return fmt.conflicts(self.controls)

    # ── Modifications ─────────────────────────────────────────────────────

    def add_action(self, name: str) -> bool:
        """Ajoute l'action ``name`` (sans liaison) et la choisit ; ``False`` si le
        nom n'est pas valide ou déjà pris."""
        if not fmt.ACTION_PATTERN.match(name) or name in self.controls:
            return False
        self.controls[name] = fmt.Control(name)
        self._changed(select=name)
        return True

    def remove_action(self, name: str | None) -> bool:
        """Retire une action du projet (pas une action du moteur)."""
        control = self.controls.get(name or "")
        if control is None or control.builtin:
            return False
        del self.controls[name]
        self._changed()
        return True

    def reset_action(self, name: str | None) -> bool:
        """Rend à une action du moteur ses liaisons par défaut."""
        default = fmt.DEFAULT_CONTROLS.get(name or "")
        if default is None:
            return False
        control = self.controls[name]
        for f in fmt.FIELDS:
            setattr(control, f, list(default[f]))
        control.label = ""
        self._changed(select=name)
        return True

    def add_key(self, action: str | None, name: str) -> bool:
        """Lie la touche ``name`` à ``action``."""
        control = self.controls.get(action or "")
        name = fmt.key_name(name)
        if control is None or name is None or name in control.keys:
            return False
        control.keys.append(name)
        self._changed(select=action)
        return True

    def remove_key(self, action: str | None, name: str) -> bool:
        """Délie la touche ``name`` de ``action``."""
        control = self.controls.get(action or "")
        if control is None or name not in control.keys:
            return False
        control.keys.remove(name)
        self._changed(select=action)
        return True

    def set_pad(self, action: str | None, kind: str, name: str, on: bool) -> bool:
        """Lie (ou délie) un bouton (``kind="buttons"``) ou un axe (``"axes"``)."""
        control = self.controls.get(action or "")
        if control is None or kind not in ("buttons", "axes"):
            return False
        values = getattr(control, kind)
        if on == (name in values):
            return False
        if on:
            values.append(name)
        else:
            values.remove(name)
        self._changed(select=action)
        return True

    def set_label(self, action: str | None, label: str) -> bool:
        """Nom montré au joueur (texte ou clé ; vide : celui du moteur)."""
        control = self.controls.get(action or "")
        if control is None or control.label == label.strip():
            return False
        control.label = label.strip()
        self._changed(select=action)
        return True

    def _changed(self, select: str | None = None) -> None:
        self._fill(select or self.current())
        self.changed.emit(self.section())

    # ── Affichage ─────────────────────────────────────────────────────────

    def _fill(self, select: str | None = None) -> None:
        conflicts = self.conflicts()
        shared = {entry for entry in conflicts}
        danger = QColor(ThemeManager.instance().get_color("danger"))
        self.table.blockSignals(True)
        self.table.setRowCount(len(self.controls))
        for row, (name, control) in enumerate(self.controls.items()):
            pad = [*(("buttons", b) for b in control.buttons), *(("axes", a) for a in control.axes)]
            cells = (name, control.label,
                     ", ".join(fmt.key_label(k) for k in control.keys),
                     ", ".join(fmt.pad_label(n) for _, n in pad))
            for col, text in enumerate(cells):
                item = QTableWidgetItem(text)
                if col == COL_ACTION:
                    item.setData(Qt.ItemDataRole.UserRole, name)
                bad = (col == COL_KEYS and any(("keys", k) in shared for k in control.keys)) \
                    or (col == COL_PAD and any(entry in shared for entry in pad))
                if bad:
                    item.setForeground(danger)
                    item.setToolTip(translate("MainWindow", "Also used by another action"))
                self.table.setItem(row, col, item)
        self.table.blockSignals(False)
        if select is not None:
            self.select(select)
        if self.table.currentRow() < 0 and self.table.rowCount():
            self.table.setCurrentCell(0, COL_ACTION)
        lines = [translate("MainWindow", "“{input}” is bound to several actions: {actions}").format(
            input=fmt.input_label(kind, name), actions=", ".join(actions))
            for (kind, name), actions in sorted(conflicts.items())]
        self.conflict_label.setText("\n".join(lines))
        self.conflict_label.setStyleSheet(f"color: {danger.name()};" if lines else "")
        self._show()

    def _show(self) -> None:
        name = self.current()
        control = self.controls.get(name or "")
        self.detail.setEnabled(control is not None)
        self.btn_remove.setEnabled(control is not None and not control.builtin)
        self.btn_reset.setEnabled(control is not None and control.builtin)
        self._filling = True
        self.label.setText(control.label if control is not None else "")
        self.label.setPlaceholderText(fmt.label_key(name) if name else "")
        self.keys.clear()
        for key in control.keys if control is not None else ():
            item = QListWidgetItem(fmt.key_label(key))
            item.setData(Qt.ItemDataRole.UserRole, key)
            self.keys.addItem(item)
        for i in range(self.pad.count()):
            item = self.pad.item(i)
            kind, pad_name = item.data(Qt.ItemDataRole.UserRole)
            on = control is not None and pad_name in getattr(control, kind)
            item.setCheckState(Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)
        self._filling = False

    # ── Interface ─────────────────────────────────────────────────────────

    def _on_label(self) -> None:
        if not self._filling:
            self.set_label(self.current(), self.label.text())

    def _on_remove_key(self) -> None:
        item = self.keys.currentItem()
        if item is not None:
            self.remove_key(self.current(), item.data(Qt.ItemDataRole.UserRole))

    def _on_pad_changed(self, item: QListWidgetItem) -> None:
        if self._filling:
            return
        kind, name = item.data(Qt.ItemDataRole.UserRole)
        self.set_pad(self.current(), kind, name, item.checkState() == Qt.CheckState.Checked)

    def _on_add(self) -> None:
        title = translate("MainWindow", "New action")
        name, ok = QInputDialog.getText(self, title, translate(
            "MainWindow", "Action name (letters, digits and _):"))
        if ok and name.strip() and not self.add_action(name.strip()):
            QMessageBox.information(self, title, translate(
                "MainWindow", "This name is not valid or already used."))

    def _on_remove(self) -> None:
        name = self.current()
        if name is None:
            return
        answer = QMessageBox.question(self, translate("MainWindow", "Remove the action"),
                                      translate("MainWindow", "Remove the action “{action}”?")
                                      .format(action=name))
        if answer == QMessageBox.StandardButton.Yes:
            self.remove_action(name)

    def _on_theme_changed(self, _name: str) -> None:
        t = ThemeManager.instance()
        self.btn_add.setIcon(t.get_icon("list.add"))
        self.btn_remove.setIcon(t.get_icon("list.remove"))
        self._fill(self.current())

    def _retranslate(self) -> None:
        self.table.setHorizontalHeaderLabels([
            translate("MainWindow", "Action"), translate("MainWindow", "Name shown"),
            translate("MainWindow", "Keys"), translate("MainWindow", "Gamepad")])
        self.btn_add.setToolTip(translate("MainWindow", "Add an action"))
        self.btn_remove.setToolTip(translate("MainWindow", "Remove the action"))
        self.btn_reset.setText(translate("MainWindow", "Default bindings"))
        self.btn_remove_key.setText(translate("MainWindow", "Remove the key"))
        texts = {"label": translate("MainWindow", "Name shown to the player"),
                 "keys": translate("MainWindow", "Keys"),
                 "pad": translate("MainWindow", "Gamepad")}
        for key, label in self._labels.items():
            label.setText(texts[key])
        self.label.setToolTip(translate(
            "MainWindow", "A text or a key of the language files; empty: the engine's name"))

    def changeEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : retraduit au changement de langue."""
        if event.type() == QEvent.Type.LanguageChange:
            self._retranslate()
            self._fill(self.current())
        super().changeEvent(event)
