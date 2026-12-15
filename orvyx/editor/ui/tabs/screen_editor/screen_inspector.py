"""
screen_inspector.py — ScreenEd : réglages de l'élément choisi, ou du menu.

Les champs dépendent du type de l'élément (texte, police, couleurs, action,
valeur réglée, condition, placement). Sans élément choisi : le fond, la
colonne et le style du menu. Chaque champ validé émet :attr:`changed` ; c'est
l'onglet qui modifie le menu (avec un point d'annulation).

Les actions et la condition se choisissent dans des listes, avec les mêmes
éditeurs que les dialogues de LangEd.

Textes : contexte « ScreenEd ».
"""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox, QColorDialog, QComboBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QSizePolicy, QToolButton, QWidget,
)

from orvyx.core.catalog import looks_like_key
from orvyx.editor.i18n import QT_TRANSLATE_NOOP, translate
from orvyx.editor.ui.common.choice_box import ChoiceBox
from orvyx.editor.ui.common.metrics import Spacing
from orvyx.editor.ui.common.theme_manager import ThemeManager
from orvyx.editor.ui.tabs.language_editor.dialogue_editor import ActionListEditor, ConditionEditor
from orvyx.runtime import menus

TYPE_LABELS = {
    "text": QT_TRANSLATE_NOOP("ScreenEd", "Text"),
    "image": QT_TRANSLATE_NOOP("ScreenEd", "Image"),
    "button": QT_TRANSLATE_NOOP("ScreenEd", "Button"),
    "slider": QT_TRANSLATE_NOOP("ScreenEd", "Slider"),
    "checkbox": QT_TRANSLATE_NOOP("ScreenEd", "Checkbox"),
    "choice": QT_TRANSLATE_NOOP("ScreenEd", "Choice"),
    "bar": QT_TRANSLATE_NOOP("ScreenEd", "Health bar"),
}
ANCHOR_LABELS = {
    "": QT_TRANSLATE_NOOP("ScreenEd", "In the column"),
    "top_left": QT_TRANSLATE_NOOP("ScreenEd", "Top left"),
    "top": QT_TRANSLATE_NOOP("ScreenEd", "Top"),
    "top_right": QT_TRANSLATE_NOOP("ScreenEd", "Top right"),
    "left": QT_TRANSLATE_NOOP("ScreenEd", "Left"),
    "center": QT_TRANSLATE_NOOP("ScreenEd", "Center"),
    "right": QT_TRANSLATE_NOOP("ScreenEd", "Right"),
    "bottom_left": QT_TRANSLATE_NOOP("ScreenEd", "Bottom left"),
    "bottom": QT_TRANSLATE_NOOP("ScreenEd", "Bottom"),
    "bottom_right": QT_TRANSLATE_NOOP("ScreenEd", "Bottom right"),
}
VALUE_LABELS = {
    "music_volume": QT_TRANSLATE_NOOP("ScreenEd", "Music volume"),
    "sound_volume": QT_TRANSLATE_NOOP("ScreenEd", "Sounds volume"),
    "fullscreen": QT_TRANSLATE_NOOP("ScreenEd", "Fullscreen"),
    "rumble": QT_TRANSLATE_NOOP("ScreenEd", "Gamepad vibrations"),
    "language": QT_TRANSLATE_NOOP("ScreenEd", "Language"),
}
OPAQUE_LABELS = (
    ("yes", QT_TRANSLATE_NOOP("ScreenEd", "Hides the game")),
    ("no", QT_TRANSLATE_NOOP("ScreenEd", "Game visible, darkened")),
    ("inherit", QT_TRANSLATE_NOOP("ScreenEd", "Like the menu below")),
)
_OPAQUE = {"yes": True, "no": False, "inherit": None}

# Champs : (clé, sorte, libellé). Une clé « a.b » est le réglage b du dictionnaire a.
FIELDS: dict[str, list[tuple[str, str, str]]] = {
    "text": [("text", "text_key", QT_TRANSLATE_NOOP("ScreenEd", "Text")), ("size", "number", QT_TRANSLATE_NOOP("ScreenEd", "Size")),
             ("color", "color", QT_TRANSLATE_NOOP("ScreenEd", "Color")), ("font", "line", QT_TRANSLATE_NOOP("ScreenEd", "Font"))],
    "image": [("image", "file", QT_TRANSLATE_NOOP("ScreenEd", "Image")),
              ("width", "number", QT_TRANSLATE_NOOP("ScreenEd", "Width")),
              ("height", "number", QT_TRANSLATE_NOOP("ScreenEd", "Height"))],
    "button": [("text", "text_key", QT_TRANSLATE_NOOP("ScreenEd", "Text")),
               ("action", "actions", QT_TRANSLATE_NOOP("ScreenEd", "Action")),
               ("hide_if_failed", "check", QT_TRANSLATE_NOOP("ScreenEd", "Hide if the action fails")),
               ("size", "number", QT_TRANSLATE_NOOP("ScreenEd", "Size")), ("color", "color", QT_TRANSLATE_NOOP("ScreenEd", "Color")),
               ("selected_color", "color", QT_TRANSLATE_NOOP("ScreenEd", "Selected color")),
               ("font", "line", QT_TRANSLATE_NOOP("ScreenEd", "Font"))],
    "bar": [("entity", "line", QT_TRANSLATE_NOOP("ScreenEd", "Entity (player: the player)")),
            ("width", "number", QT_TRANSLATE_NOOP("ScreenEd", "Width")),
            ("height", "number", QT_TRANSLATE_NOOP("ScreenEd", "Height")),
            ("color", "color", QT_TRANSLATE_NOOP("ScreenEd", "Color")),
            ("back", "color", QT_TRANSLATE_NOOP("ScreenEd", "Background color"))],
    "control": [("text", "text_key", QT_TRANSLATE_NOOP("ScreenEd", "Text")), ("value", "value", QT_TRANSLATE_NOOP("ScreenEd", "Sets")),
                ("size", "number", QT_TRANSLATE_NOOP("ScreenEd", "Size")), ("color", "color", QT_TRANSLATE_NOOP("ScreenEd", "Color")),
                ("selected_color", "color", QT_TRANSLATE_NOOP("ScreenEd", "Selected color")),
                ("font", "line", QT_TRANSLATE_NOOP("ScreenEd", "Font"))],
    "place": [("anchor", "anchor", QT_TRANSLATE_NOOP("ScreenEd", "Anchor")), ("x", "length", "X"),
              ("y", "length", "Y"), ("margin", "number", QT_TRANSLATE_NOOP("ScreenEd", "Space after")),
              ("if", "condition", QT_TRANSLATE_NOOP("ScreenEd", "Shown if")), ("id", "line", "Id")],
    "menu": [("background.color", "color", QT_TRANSLATE_NOOP("ScreenEd", "Background color")),
             ("background.image", "file", QT_TRANSLATE_NOOP("ScreenEd", "Background image")),
             ("opaque", "opaque", QT_TRANSLATE_NOOP("ScreenEd", "Background")),
             ("back", "check_true", QT_TRANSLATE_NOOP("ScreenEd", "Back key closes it")),
             ("close_on_pause", "check", QT_TRANSLATE_NOOP("ScreenEd", "Pause key closes it")),
             ("flow.anchor", "anchor", QT_TRANSLATE_NOOP("ScreenEd", "Column anchor")),
             ("flow.y", "length", QT_TRANSLATE_NOOP("ScreenEd", "Column Y")),
             ("flow.spacing", "number", QT_TRANSLATE_NOOP("ScreenEd", "Column spacing")),
             ("size", "number", QT_TRANSLATE_NOOP("ScreenEd", "Text size")),
             ("color", "color", QT_TRANSLATE_NOOP("ScreenEd", "Text color")),
             ("selected_color", "color", QT_TRANSLATE_NOOP("ScreenEd", "Selected color")),
             ("font", "line", QT_TRANSLATE_NOOP("ScreenEd", "Font"))],
}


def get_value(data: dict, key: str) -> Any:
    """Réglage ``key`` (``"flow.y"`` : ``data["flow"]["y"]``)."""
    if "." in key:
        outer, inner = key.split(".", 1)
        value = data.get(outer)
        if outer == "background" and isinstance(value, str):
            value = {"color": value}
        return value.get(inner) if isinstance(value, dict) else None
    return data.get(key)


def parse_length(text: str) -> Any:
    """``"12"`` → 12, ``"8%"`` → ``"8%"``, vide → ``None``."""
    text = text.strip().replace(",", ".")
    if not text:
        return None
    if text.endswith("%"):
        try:
            float(text[:-1])
        except ValueError:
            return None
        return text
    try:
        number = float(text)
    except ValueError:
        return None
    return int(number) if number.is_integer() else number


def _hex(color: QColor) -> str:
    return color.name()


class ColorField(QWidget):
    """Une couleur (pastille + choix), ou aucune (valeur par défaut)."""

    changed = Signal(object)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(Spacing.XS)
        self.button = QPushButton()
        self.button.clicked.connect(self._choose)
        self.clear = QToolButton()
        self.clear.setIcon(ThemeManager.instance().get_icon("nav.close"))
        self.clear.clicked.connect(lambda: self.changed.emit(None))
        lay.addWidget(self.button, 1)
        lay.addWidget(self.clear)
        self.value: str | None = None

    def set_value(self, value: Any) -> None:
        """Affiche ``value`` (``None`` : par défaut)."""
        self.value = str(value) if value else None
        self.button.setText(self.value or translate("ScreenEd", "(default)"))
        if self.value:
            rgba = menus.color(self.value)
            text = "black" if sum(rgba[:3]) > 380 else "white"
            self.button.setStyleSheet(f"background: rgba{rgba}; color: {text};")
        else:
            self.button.setStyleSheet("")
        self.clear.setToolTip(translate("ScreenEd", "Default color"))

    def _choose(self) -> None:
        start = QColor(*menus.color(self.value)) if self.value else QColor()
        color = QColorDialog.getColor(start, self, translate("ScreenEd", "Color"))
        if color.isValid():
            self.changed.emit(_hex(color))


class FileField(QWidget):
    """Un fichier du projet (chemin relatif), tapé ou choisi."""

    changed = Signal(object)

    def __init__(self, root_getter, parent=None) -> None:
        super().__init__(parent)
        self._root = root_getter
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(Spacing.XS)
        self.edit = QLineEdit()
        self.edit.editingFinished.connect(lambda: self.changed.emit(self.edit.text().strip() or None))
        self.browse = QToolButton()
        self.browse.setText("…")
        self.browse.clicked.connect(self._browse)
        lay.addWidget(self.edit, 1)
        lay.addWidget(self.browse)

    def set_value(self, value: Any) -> None:
        """Affiche le chemin ``value``."""
        self.edit.setText(str(value or ""))

    def _browse(self) -> None:
        root = self._root()
        path, _ = QFileDialog.getOpenFileName(self, translate("ScreenEd", "Choose an image"),
                                              str(root or ""),
                                              translate("ScreenEd", "Images (*.png *.jpg)"))
        if path:
            try:
                value = Path(path).resolve().relative_to(Path(root).resolve()).as_posix()
            except (TypeError, ValueError):
                value = path
            self.edit.setText(value)
            self.changed.emit(value)


class ScreenInspector(QWidget):
    """Réglages de l'élément choisi (ou du menu).

    Signals:
        changed(int, str, object): élément (-1 : le menu), réglage, valeur
            (``None`` : retiré).
    """

    changed = Signal(int, str, object)

    def __init__(self, root_getter, parent=None) -> None:
        super().__init__(parent)
        self._root = root_getter
        self._form = QFormLayout(self)
        self._form.setContentsMargins(Spacing.SM, Spacing.SM, Spacing.SM, Spacing.SM)
        self.fields: dict[str, QWidget] = {}
        self.index = -1
        self._variables: list[str] = []
        #: Noms du projet pour les listes de choix (voir :mod:`orvyx.core.catalog`).
        self.catalog_provider: Callable[[], Any] | None = None
        self._catalog = None
        self.show_element(-1, {})

    def set_variables(self, names: list[str]) -> None:
        """Variables proposées dans les conditions et les actions."""
        self._variables = list(names)

    def show_element(self, index: int, data: dict) -> None:
        """Affiche les réglages de l'élément ``index`` (-1 : du menu ``data``)."""
        self.index = index
        self._catalog = self.catalog_provider() if self.catalog_provider is not None else None
        while self._form.rowCount():
            self._form.removeRow(0)
        self.fields.clear()
        if index < 0:
            title = translate("ScreenEd", "Menu")
            specs = FIELDS["menu"]
        else:
            kind = data.get("type", "")
            title = translate("ScreenEd", TYPE_LABELS.get(kind, kind))
            group = "control" if kind in menus.BINDINGS else kind
            specs = [*FIELDS.get(group, []), *FIELDS["place"]]
            if kind == "slider":
                specs.insert(2, ("step", "number", QT_TRANSLATE_NOOP("ScreenEd", "Step")))
        header = QLabel(title)
        header.setStyleSheet("font-weight: bold;")
        self._form.addRow(header)
        for key, sort, label in specs:
            widget = self._make(key, sort, data)
            self._form.addRow(translate("ScreenEd", label) if label not in ("X", "Y", "Id")
                              else label, widget)
            self.fields[key] = widget

    @staticmethod
    def _choice(sort: str, combo: QComboBox) -> Any:
        data = combo.currentData()
        if sort == "anchor":
            return data or None
        if sort == "opaque":
            return _OPAQUE[data]
        return data

    def _emit(self, key: str, value: Any) -> None:
        self.changed.emit(self.index, key, value)

    def _make(self, key: str, sort: str, data: dict) -> QWidget:
        value = get_value(data, key)
        if sort == "text_key":
            # Clé de texte du projet (traduite) ou texte affiché tel quel :
            # seul un texte qui ressemble à une clé inconnue est signalé.
            w = ChoiceBox()
            catalog = self._catalog
            known = (lambda v: catalog.known("text", v) if looks_like_key(v) else True) \
                if catalog is not None else None
            w.set_choices(catalog.choices("text") if catalog is not None else [], known,
                          translate("ScreenEd", "No text has the key “{value}”: "
                                                "it will be shown as is."))
            w.setText("" if value is None else str(value))
            w.editingFinished.connect(lambda k=key, e=w: self._emit(k, e.text().strip() or None))
            return w
        if sort in ("line", "length", "number"):
            w = QLineEdit("" if value is None else str(value))
            if sort == "line":
                w.editingFinished.connect(lambda k=key, e=w: self._emit(k, e.text().strip() or None))
            else:
                w.setPlaceholderText(translate("ScreenEd", "(default)"))
                w.editingFinished.connect(lambda k=key, e=w: self._emit(k, parse_length(e.text())))
            return w
        if sort == "color":
            w = ColorField()
            w.set_value(value)
            w.changed.connect(lambda v, k=key: self._emit(k, v))
            return w
        if sort == "file":
            w = FileField(self._root)
            w.set_value(value)
            w.changed.connect(lambda v, k=key: self._emit(k, v))
            return w
        if sort in ("check", "check_true"):
            w = QCheckBox()
            on = value is not False if sort == "check_true" else bool(value)
            w.setChecked(on)
            if sort == "check_true":
                w.toggled.connect(lambda c, k=key: self._emit(k, None if c else False))
            else:
                w.toggled.connect(lambda c, k=key: self._emit(k, True if c else None))
            return w
        if sort in ("anchor", "value", "opaque"):
            w = QComboBox()
            if sort == "anchor":
                options = list(ANCHOR_LABELS.items())
            elif sort == "value":
                options = [(v, VALUE_LABELS[v]) for v in menus.BINDINGS.get(data.get("type"), ())]
            else:
                options = list(OPAQUE_LABELS)
            for option, label in options:
                w.addItem(translate("ScreenEd", label), option)
            current = value if not (sort == "anchor" and value is None) else ""
            if sort == "opaque":
                current = "no" if "opaque" not in data else \
                    {True: "yes", False: "no", None: "inherit"}.get(value, "no")
            w.setCurrentIndex(max(0, w.findData(current)))
            w.activated.connect(lambda _i, k=key, c=w, s=sort: self._emit(k, self._choice(s, c)))
            return w
        if sort == "actions":
            w = ActionListEditor()
            w.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
            w.set_variables(self._variables)
            w.set_catalog(self._catalog)
            w.set_actions(value)
            w.changed.connect(lambda a, k=key: self._emit(
                k, None if not a else a[0] if len(a) == 1 else a))
            return w
        if sort == "condition":
            w = ConditionEditor()
            w.set_variables(self._variables)
            w.set_catalog(self._catalog)
            w.set_condition(value)
            w.changed.connect(lambda c, k=key: self._emit(k, c))
            return w
        return QLabel("?")
