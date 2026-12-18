"""
orvyx/editor/ui/launcher/project_form.py
════════════════════════════════════════
Formulaire de création d'un projet, partagé par le lanceur de projets et le
dialogue « Nouveau jeu » (``NewGameDialog``).

    form = ProjectForm(app)
    if not form.error():
        app.project_manager.create(**form.values())

Les modèles (``orvyx.core.project.TEMPLATES``) sont présentés en cartes
cliquables ; les autres champs sont ceux de l'ancien ``NewGameDialog``.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView, QButtonGroup, QCheckBox, QComboBox, QGridLayout, QGroupBox,
    QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPushButton,
    QSpinBox, QToolButton, QVBoxLayout, QWidget,
)

from orvyx.core.iso_template import ISOMETRIC, ISOMETRIC_TEMPLATES
from orvyx.core.project import TEMPLATES
from orvyx.editor.i18n import QT_TRANSLATE_NOOP, translate
from orvyx.editor.ui.common.metrics import Metrics, Spacing

#: Modèle → (icône, description). Les noms des modèles restent ceux du noyau.
TEMPLATE_INFO: dict[str, tuple[str, str]] = {
    "Empty":      ("template.empty",
                   QT_TRANSLATE_NOOP("ProjectLauncher", "A blank scene.")),
    "Platformer": ("template.platformer",
                   QT_TRANSLATE_NOOP("ProjectLauncher", "A player with physics and a collider, "
                                                        "and a camera.")),
    "Top-down":   ("template.top_down",
                   QT_TRANSLATE_NOOP("ProjectLauncher", "A player seen from above, and a camera.")),
    "Shmup":      ("template.shmup",
                   QT_TRANSLATE_NOOP("ProjectLauncher", "A spaceship in a scrolling level: "
                                                        "it shoots, enemies fly in, a boss "
                                                        "waits at the end.")),
    "Tower-defense": ("template.tower_defense",
                      QT_TRANSLATE_NOOP("ProjectLauncher", "Enemies walk along a road: build "
                                                           "and upgrade towers to stop them, "
                                                           "wave after wave.")),
    "Racing":     ("template.racing",
                   QT_TRANSLATE_NOOP("ProjectLauncher", "A top-down race: drive a car against "
                                                        "three rivals, laps, lap times and a "
                                                        "countdown.")),
    "Strategy":   ("template.strategy",
                   QT_TRANSLATE_NOOP("ProjectLauncher", "Real-time strategy: gather, build, "
                                                        "train an army and beat a camp led "
                                                        "by the computer.")),
    "RPG":        ("template.rpg",
                   QT_TRANSLATE_NOOP("ProjectLauncher", "A top-down player, a character to "
                                                        "talk to, and a camera.")),
}

TEMPLATE_NAMES = {
    "Empty":      QT_TRANSLATE_NOOP("ProjectLauncher", "Empty"),
    "Platformer": QT_TRANSLATE_NOOP("ProjectLauncher", "Platformer"),
    "Top-down":   QT_TRANSLATE_NOOP("ProjectLauncher", "Top-down"),
    "Shmup":      QT_TRANSLATE_NOOP("ProjectLauncher", "Shoot'em up"),
    "Tower-defense": QT_TRANSLATE_NOOP("ProjectLauncher", "Tower defense"),
    "Racing":     QT_TRANSLATE_NOOP("ProjectLauncher", "Racing"),
    "Strategy":   QT_TRANSLATE_NOOP("ProjectLauncher", "Strategy"),
    "RPG":        QT_TRANSLATE_NOOP("ProjectLauncher", "RPG"),
}

#: Vues proposées : identifiant → (nom, description).
VIEWS = {
    "orthogonal": (QT_TRANSLATE_NOOP("ProjectLauncher", "Orthogonal"),
                   QT_TRANSLATE_NOOP("ProjectLauncher", "Square tiles, seen from the side or "
                                                        "from above.")),
    ISOMETRIC:    (QT_TRANSLATE_NOOP("ProjectLauncher", "Isometric"),
                   QT_TRANSLATE_NOOP("ProjectLauncher", "Diamond tiles, seen at an angle: "
                                                        "a starter map, its tiles and the "
                                                        "player are created.")),
}

#: Langues proposées pour le jeu (code ISO 639-1).
GAME_LANGUAGES = (
    ("English",  "en"),
    ("Français", "fr"),
    ("Español",  "es"),
    ("Italiano", "it"),
    ("Deutsch",  "de"),
    ("Polski",   "pl"),
)

FPS_OPTIONS = (30, 60, 120)

#: Modèles qui activent la gravité par défaut
GRAVITY_TEMPLATES = {"Platformer", "RPG"}

#: Caractères refusés dans un nom de dossier (Windows est le plus strict)
_FORBIDDEN = set('/\\:*?"<>|')

_CARD_SIZE = QSize(116, 92)
#: Cartes de modèles par rangée.
CARDS_PER_ROW = 4


class TemplateCard(QToolButton):
    """Carte d'un modèle : icône, nom, description ; cochable."""

    def __init__(self, template: str, theme, parent: QWidget | None = None):
        super().__init__(parent)
        self.template = template
        icon, description = TEMPLATE_INFO.get(template, ("template.empty", ""))
        self.setCheckable(True)
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        self.setIcon(theme.get_icon(icon, "accent"))
        self.setIconSize(QSize(Metrics.ICON_LG + 8, Metrics.ICON_LG + 8))
        self.setText(translate("ProjectLauncher", TEMPLATE_NAMES.get(template, template)))
        self.setToolTip(translate("ProjectLauncher", description) if description else "")
        self.setFixedSize(_CARD_SIZE)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setObjectName("templateCard")


class ProjectForm(QWidget):
    """Champs d'un nouveau projet.

    Signal ``changed`` : un champ a changé (pour effacer un message d'erreur).
    """

    changed = Signal()

    def __init__(self, app, parent: QWidget | None = None):
        super().__init__(parent)
        self.app = app
        self.theme = app.theme
        self._icon_path = ""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(Spacing.LG)
        layout.addWidget(self._build_templates())
        layout.addWidget(self._build_general_group())
        row = QHBoxLayout()
        row.setSpacing(Spacing.LG)
        row.addWidget(self._build_window_group())
        row.addWidget(self._build_engine_group())
        layout.addLayout(row)
        layout.addWidget(self._build_lang_group())
        self._apply_theme()

        for edit in (self.name_input, self.path_input):
            edit.textChanged.connect(self.changed)
        self.select_template(TEMPLATES[0])

    # ── Construction ──────────────────────────────────────────────────────

    def _build_templates(self) -> QGroupBox:
        box = QGroupBox(translate("ProjectLauncher", "Template"))
        column = QVBoxLayout(box)
        row = QGridLayout()
        row.setSpacing(Spacing.MD)
        self.template_group = QButtonGroup(self)
        self.template_group.setExclusive(True)
        self.template_cards: dict[str, TemplateCard] = {}
        for i, name in enumerate(TEMPLATES):
            card = TemplateCard(name, self.theme)
            self.template_group.addButton(card)
            self.template_cards[name] = card
            row.addWidget(card, *divmod(i, CARDS_PER_ROW))
        row.setColumnStretch(CARDS_PER_ROW, 1)
        self.template_group.buttonToggled.connect(self._on_template_toggled)
        self.template_description = QLabel()
        self.template_description.setWordWrap(True)
        column.addLayout(row)
        column.addWidget(self.template_description)
        view_row = QHBoxLayout()
        view_row.setSpacing(Spacing.MD)
        view_row.addWidget(QLabel(translate("ProjectLauncher", "View")))
        self.view_select = QComboBox()
        for key, (label, _description) in VIEWS.items():
            self.view_select.addItem(translate("ProjectLauncher", label), key)
        self.view_select.currentIndexChanged.connect(self._on_view_changed)
        view_row.addWidget(self.view_select)
        self.view_description = QLabel()
        self.view_description.setWordWrap(True)
        view_row.addWidget(self.view_description, 1)
        column.addLayout(view_row)
        return box

    def _build_general_group(self) -> QGroupBox:
        group = QGroupBox(translate("ProjectLauncher", "General"))
        grid = QGridLayout(group)
        grid.setSpacing(Spacing.MD)

        grid.addWidget(QLabel(translate("ProjectLauncher", "Project name")), 0, 0)
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("my_awesome_game")
        grid.addWidget(self.name_input, 0, 1, 1, 2)

        grid.addWidget(QLabel(translate("ProjectLauncher", "Window title")), 1, 0)
        self.title_input = QLineEdit()
        self.title_input.setPlaceholderText(translate("ProjectLauncher", "Same as the project name"))
        grid.addWidget(self.title_input, 1, 1, 1, 2)

        grid.addWidget(QLabel(translate("ProjectLauncher", "Author")), 2, 0)
        self.author_input = QLineEdit()
        self.author_input.setPlaceholderText(translate("ProjectLauncher", "Your name"))
        grid.addWidget(self.author_input, 2, 1, 1, 2)

        grid.addWidget(QLabel(translate("ProjectLauncher", "Location")), 3, 0)
        self.path_input = QLineEdit(self._default_location())
        self.path_input.setPlaceholderText(translate("ProjectLauncher", "Folder that will contain the project"))
        browse = QPushButton(translate("ProjectLauncher", "Browse…"))
        browse.clicked.connect(self._browse_folder)
        grid.addWidget(self.path_input, 3, 1)
        grid.addWidget(browse, 3, 2)

        grid.addWidget(QLabel(translate("ProjectLauncher", "Icon")), 4, 0)
        self.icon_input = QLineEdit()
        self.icon_input.setPlaceholderText(translate("ProjectLauncher", "Optional"))
        self.icon_input.setReadOnly(True)
        icon_btn = QPushButton(translate("ProjectLauncher", "Browse…"))
        icon_btn.clicked.connect(self._browse_icon)
        grid.addWidget(self.icon_input, 4, 1)
        grid.addWidget(icon_btn, 4, 2)

        self.target_label = QLabel()          # « Le projet sera créé dans … »
        self.target_label.setWordWrap(True)
        grid.addWidget(self.target_label, 5, 1, 1, 2)
        self.name_input.textChanged.connect(self._update_target)
        self.path_input.textChanged.connect(self._update_target)
        self._update_target()

        grid.setColumnStretch(1, 1)
        return group

    def _build_window_group(self) -> QGroupBox:
        group = QGroupBox(translate("ProjectLauncher", "Window"))
        grid = QGridLayout(group)
        grid.setSpacing(Spacing.MD)

        grid.addWidget(QLabel(translate("ProjectLauncher", "Resolution")), 0, 0)
        res = QHBoxLayout()
        self.width_input = QSpinBox()
        self.width_input.setRange(320, 3840)
        self.width_input.setValue(1280)
        self.height_input = QSpinBox()
        self.height_input.setRange(240, 2160)
        self.height_input.setValue(720)
        res.addWidget(self.width_input)
        res.addWidget(QLabel("×"))
        res.addWidget(self.height_input)
        res.addStretch()
        grid.addLayout(res, 0, 1)

        grid.addWidget(QLabel(translate("ProjectLauncher", "Fullscreen")), 1, 0)
        self.fullscreen_check = QCheckBox()
        grid.addWidget(self.fullscreen_check, 1, 1)

        grid.addWidget(QLabel(translate("ProjectLauncher", "Render mode")), 2, 0)
        self.render_mode = QComboBox()
        # Les images des modèles sont du pixel art : net par défaut.
        self.render_mode.addItem(translate("ProjectLauncher", "Pixel art (nearest)"), "nearest")
        self.render_mode.addItem(translate("ProjectLauncher", "Smooth (linear)"), "linear")
        grid.addWidget(self.render_mode, 2, 1)

        grid.setColumnStretch(1, 1)
        return group

    def _build_engine_group(self) -> QGroupBox:
        group = QGroupBox(translate("ProjectLauncher", "Engine"))
        grid = QGridLayout(group)
        grid.setSpacing(Spacing.MD)

        grid.addWidget(QLabel(translate("ProjectLauncher", "Target FPS")), 0, 0)
        self.fps_select = QComboBox()
        for fps in FPS_OPTIONS:
            self.fps_select.addItem(str(fps), fps)
        self.fps_select.setCurrentIndex(FPS_OPTIONS.index(60))
        grid.addWidget(self.fps_select, 0, 1)

        grid.addWidget(QLabel(translate("ProjectLauncher", "Physics gravity")), 1, 0)
        self.gravity_check = QCheckBox()
        grid.addWidget(self.gravity_check, 1, 1)

        grid.setColumnStretch(1, 1)
        grid.setRowStretch(2, 1)
        return group

    def _build_lang_group(self) -> QGroupBox:
        group = QGroupBox(translate("ProjectLauncher", "Game languages"))
        layout = QVBoxLayout(group)
        self.lang_hint = QLabel(translate("ProjectLauncher", "The first checked language is the default one."))
        layout.addWidget(self.lang_hint)

        self.lang_list = QListWidget()
        self.lang_list.setFlow(QListWidget.Flow.LeftToRight)
        self.lang_list.setWrapping(True)
        self.lang_list.setSpacing(Spacing.SM)
        self.lang_list.setFixedHeight(64)
        self.lang_list.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        for label, code in GAME_LANGUAGES:
            item = QListWidgetItem(f"{label} [{code}]")
            item.setData(Qt.ItemDataRole.UserRole, code)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if code == "en" else Qt.CheckState.Unchecked)
            self.lang_list.addItem(item)
        layout.addWidget(self.lang_list)
        return group

    def _apply_theme(self) -> None:
        t = self.theme
        dim = f"color: {t.get_css('text.secondary')};"
        for label in (self.template_description, self.view_description, self.target_label,
                      self.lang_hint):
            label.setStyleSheet(dim)
        self.setStyleSheet(f"""
            QToolButton#templateCard {{
                background: {t.get_css('surface')};
                border: {Metrics.BORDER}px solid {t.get_css('border')};
                border-radius: {Metrics.RADIUS * 2}px;
                padding: {Spacing.MD}px;
            }}
            QToolButton#templateCard:hover {{ background: {t.get_css('surface.hover')}; }}
            QToolButton#templateCard:checked {{
                background: {t.get_css('accent.soft')};
                border: 2px solid {t.get_css('accent')};
            }}
        """)

    # ── Modèles ───────────────────────────────────────────────────────────

    @property
    def template(self) -> str:
        """Modèle de projet choisi (``Empty``, ``Platformer``…)."""
        btn = self.template_group.checkedButton()
        return btn.template if btn is not None else TEMPLATES[0]

    def select_template(self, template: str) -> None:
        """Coche la carte du modèle ``template``."""
        self.template_cards[template].setChecked(True)

    def _on_template_toggled(self, card: TemplateCard, checked: bool) -> None:
        if not checked:
            return
        _icon, description = TEMPLATE_INFO.get(card.template, ("", ""))
        self.template_description.setText(translate("ProjectLauncher", description) if description else "")
        isometric_ok = card.template in ISOMETRIC_TEMPLATES
        if not isometric_ok:
            self.select_view("orthogonal")
        self.view_select.setEnabled(isometric_ok)
        self.view_select.setToolTip("" if isometric_ok else translate(
            "ProjectLauncher", "A platformer is always seen from the side."))
        self._on_view_changed()
        self.changed.emit()

    # ── Vue ──────────────────────────────────────────────────────────────

    @property
    def view(self) -> str:
        """Vue choisie : ``"orthogonal"`` ou ``"isometric"``."""
        return self.view_select.currentData() or "orthogonal"

    def select_view(self, view: str) -> None:
        """Choisit la vue ``view`` (ignorée si le modèle ne la permet pas)."""
        if view == ISOMETRIC and self.template not in ISOMETRIC_TEMPLATES:
            return
        self.view_select.setCurrentIndex(max(0, self.view_select.findData(view)))

    def _on_view_changed(self, *_args) -> None:
        _label, description = VIEWS.get(self.view, ("", ""))
        self.view_description.setText(translate("ProjectLauncher", description))
        isometric = self.view == ISOMETRIC
        self.gravity_check.setEnabled(not isometric)
        self.gravity_check.setChecked(not isometric and self.template in GRAVITY_TEMPLATES)
        self.changed.emit()

    # ── Dossiers ──────────────────────────────────────────────────────────

    def _default_location(self) -> str:
        """Dossier des projets des réglages, sinon le dernier emplacement choisi."""
        candidates = (self.app.settings.get("project.dir"),
                      self.app.settings.get("files.last_dirs").get("projects", ""))
        from orvyx.core.project import outside_projects

        for folder in candidates:
            if folder and Path(folder).expanduser().is_dir():
                return str(outside_projects(Path(folder).expanduser()))   # pas dans un projet
        return ""

    def _browse_folder(self) -> None:
        folder = self.app.file_manager.choose_dir(
            self, translate("ProjectLauncher", "Choose where to create the project"),
            kind="projects", start=self.path_input.text())
        if folder:
            self.path_input.setText(folder)

    def _browse_icon(self) -> None:
        path = self.app.file_manager.open_file(
            self, translate("ProjectLauncher", "Choose an icon"), translate("ProjectLauncher", "Images (*.png *.ico *.jpg)"), kind="image")
        if path:
            self._icon_path = path
            self.icon_input.setText(path)

    def target_dir(self) -> Path | None:
        """Dossier qui sera créé (``emplacement/nom``), ou ``None`` si incomplet."""
        name, location = self.name_input.text().strip(), self.path_input.text().strip()
        if not name or not location:
            return None
        return Path(location).expanduser() / name

    def _update_target(self) -> None:
        target = self.target_dir()
        self.target_label.setText(
            translate("ProjectLauncher", "The project will be created in {path}").format(path=target) if target else "")

    # ── Validation et valeurs ─────────────────────────────────────────────

    def _check(self) -> tuple[str, QWidget | None]:
        name = self.name_input.text().strip()
        if not name:
            return translate("ProjectLauncher", "Enter a project name."), self.name_input
        if name in (".", "..") or any(c in _FORBIDDEN for c in name):
            return translate("ProjectLauncher", 'The project name cannot contain / \\ : * ? " < > |'), self.name_input
        if not self.path_input.text().strip():
            return translate("ProjectLauncher", "Choose a location."), self.path_input
        target = self.target_dir()
        if target.exists() and (not target.is_dir() or any(target.iterdir())):
            # Le noyau écrirait par-dessus un projet existant : on refuse
            return translate("ProjectLauncher", "{path} already exists and is not empty.").format(path=target), self.name_input
        return "", None

    def error(self) -> str:
        """Message d'erreur à afficher, ou ``""`` si le projet peut être créé."""
        return self._check()[0]

    def focus_error(self) -> None:
        """Place le curseur dans le champ à corriger."""
        widget = self._check()[1]
        if widget is not None:
            widget.setFocus()

    def languages(self) -> list[str]:
        """Langues du jeu cochées (codes ``"fr"``, ``"en"``…)."""
        return [self.lang_list.item(i).data(Qt.ItemDataRole.UserRole)
                for i in range(self.lang_list.count())
                if self.lang_list.item(i).checkState() == Qt.CheckState.Checked]

    def values(self) -> dict:
        """Arguments de ``ProjectManager.create``."""
        name = self.name_input.text().strip()
        languages = self.languages()
        return {
            "name":         name,
            "location":     str(Path(self.path_input.text().strip()).expanduser()),
            "width":        self.width_input.value(),
            "height":       self.height_input.value(),
            "template":     self.template,
            "title":        self.title_input.text().strip() or name,
            "author":       self.author_input.text().strip(),
            "icon":         self._icon_path,
            "fullscreen":   self.fullscreen_check.isChecked(),
            "render_mode":  self.render_mode.currentData(),
            "fps":          self.fps_select.currentData(),
            "gravity":      self.gravity_check.isChecked(),
            "languages":    languages,
            "default_lang": languages[0] if languages else "en",
            "view":         self.view,
        }
