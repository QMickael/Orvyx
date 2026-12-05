"""Champ texte avec une liste de choix : les noms du projet (scènes, dialogues,
objets de carte…), sans empêcher d'en taper un autre.

    from orvyx.editor.ui.common.choice_box import ChoiceBox
    box = ChoiceBox()
    box.set_choices(catalog.choices("scene"), known=lambda v: catalog.known("scene", v))

Une valeur que ``known`` ne reconnaît pas s'écrit en rouge (rôle ``danger``),
avec une infobulle : la faute de frappe se voit tout de suite. Le champ
s'utilise comme un ``QLineEdit`` (:meth:`text`, :meth:`setText`,
:attr:`editingFinished`).
"""
from __future__ import annotations

from collections.abc import Callable, Iterable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QCompleter

from orvyx.editor.i18n import translate
from orvyx.editor.ui.common.combobox import OrvyxComboBox
from orvyx.editor.ui.common.theme_manager import ThemeManager

# ``known(valeur)`` : vrai si elle existe, faux sinon, ``None`` : on ne sait pas.
KnownTest = Callable[[str], "bool | None"]


class ChoiceBox(OrvyxComboBox):
    """Liste déroulante modifiable ; une valeur inconnue est signalée.

    Signals:
        editingFinished: saisie terminée (Entrée, perte du focus) ou choix
            dans la liste.
    """

    editingFinished = Signal()  # noqa: N815 (même nom que QLineEdit)

    def __init__(self, parent=None, *, placeholder: str = "") -> None:
        super().__init__(parent)
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumContentsLength(8)
        completer = QCompleter(self.model(), self)
        completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        completer.setFilterMode(Qt.MatchFlag.MatchContains)
        completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self.setCompleter(completer)
        self._known: KnownTest | None = None
        self._hint = ""
        self._unknown = False
        if placeholder:
            self.setPlaceholderText(placeholder)
        self.lineEdit().editingFinished.connect(self.editingFinished)
        self.activated.connect(lambda _i: self.editingFinished.emit())
        self.editTextChanged.connect(lambda _t: self._update_state())
        ThemeManager.instance().theme_changed.connect(self._on_theme_changed)

    # ── API ───────────────────────────────────────────────────────────────

    def set_choices(self, items: Iterable[str], known: KnownTest | None = None,
                    hint: str = "") -> None:
        """Valeurs proposées ; ``known`` dit si une valeur existe (``None`` :
        rien n'est signalé) ; ``hint`` : infobulle d'une valeur inconnue
        (``{value}`` : la valeur). Le texte saisi est gardé."""
        text = self.currentText()
        self.blockSignals(True)
        self.clear()
        self.addItems([str(i) for i in items])
        self.setCurrentIndex(-1)
        self.setEditText(text)
        self.blockSignals(False)
        self._known = known
        self._hint = hint
        self._update_state()

    def choices(self) -> list[str]:
        """Valeurs proposées."""
        return [self.itemText(i) for i in range(self.count())]

    def text(self) -> str:
        """Texte du champ."""
        return self.currentText()

    def setText(self, text: str) -> None:  # noqa: N802 (même nom que QLineEdit)
        """Remplace le texte (sans émettre :attr:`editingFinished`)."""
        self.setEditText(str(text))
        self._update_state()

    def setPlaceholderText(self, text: str) -> None:  # noqa: N802
        """Texte grisé du champ vide."""
        self.lineEdit().setPlaceholderText(text)

    def placeholderText(self) -> str:  # noqa: N802
        """Texte grisé du champ vide."""
        return self.lineEdit().placeholderText()

    @property
    def is_unknown(self) -> bool:
        """La valeur saisie est-elle inconnue (écrite en rouge) ?"""
        return self._unknown

    # ── état ──────────────────────────────────────────────────────────────

    def _update_state(self) -> None:
        text = self.currentText().strip()
        result = self._known(text) if self._known is not None and text else True
        self._unknown = result is False
        if self._unknown:
            color = ThemeManager.instance().get_css("danger")
            # Le texte du champ d'une liste modifiable prend la couleur de la
            # liste (une feuille de style sur son QLineEdit serait ignorée).
            self.setStyleSheet(f"QComboBox {{ color: {color}; }}")
            hint = self._hint or translate("Editor", "Unknown in the project: “{value}”")
            self.setToolTip(hint.format(value=text))
        else:
            self.setStyleSheet("")
            self.setToolTip("")

    def _on_theme_changed(self, _name: str) -> None:
        self._update_state()


def offer(box: ChoiceBox, catalog, kind: str, *, scene: str | None = None,
          check: bool = True, extra: Iterable[str] = ()) -> None:
    """Remplit ``box`` avec les valeurs ``kind`` d'un catalogue du projet
    (:class:`orvyx.core.catalog.Catalog`, ``None`` : aucun projet) ; avec
    ``check``, une valeur inconnue est signalée. ``extra`` : valeurs en plus."""
    items = list(dict.fromkeys([*(catalog.choices(kind, scene) if catalog is not None else []),
                                *extra]))
    known = (lambda v: catalog.known(kind, v, scene)) if catalog is not None and check else None
    hint = translate("Editor", "No action or script sets “{value}”: "
                               "this condition would always be false.") if kind == "variable" else ""
    box.set_choices(items, known, hint)
