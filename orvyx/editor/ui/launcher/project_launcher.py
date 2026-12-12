"""
orvyx/editor/ui/launcher/project_launcher.py
════════════════════════════════════════════
Lanceur de projets, à la manière du gestionnaire de projets de Godot ou
d'Unity Hub : choisir ou créer un projet avant d'ouvrir l'éditeur.

    launcher = ProjectLauncher(app, startup=True)
    if launcher.exec() == QDialog.DialogCode.Accepted:
        ...   # app.project_manager est ouvert (ou l'utilisateur a choisi
              # de continuer sans projet : launcher.continued_without_project)

Trois pages :

* **Projets récents** (``app.project_manager.recent_projects()``) : recherche,
  Nouveau / Exemples / Ouvrir / Retirer de la liste ; un projet dont le
  manifeste a disparu est signalé et ne peut pas être ouvert ;
* **Nouveau projet** : :class:`ProjectForm` ;
* **Exemples** : les démos livrées (:mod:`orvyx.core.examples`) ; « Copier et
  ouvrir » en fait une copie dans un dossier choisi, puis l'ouvre.

Le dialogue est accepté dès qu'un projet est ouvert ou créé.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QDateTime, QLocale, QSize, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QPushButton, QScrollArea, QStackedWidget, QVBoxLayout, QWidget,
)

from orvyx.core.examples import copy_example, list_examples
from orvyx.editor.backend.constants import APP_NAME, APP_VERSION
from orvyx.editor.i18n import translate
from orvyx.editor.ui.common.metrics import Metrics, Spacing
from orvyx.editor.ui.launcher.project_form import ProjectForm

PATH_ROLE = Qt.ItemDataRole.UserRole          # manifeste .orvyx de l'entrée
MISSING_ROLE = Qt.ItemDataRole.UserRole + 1   # True si le manifeste a disparu
SEARCH_ROLE = Qt.ItemDataRole.UserRole + 2    # texte cherché : nom et chemin

PAGE_RECENT, PAGE_CREATE, PAGE_EXAMPLES = 0, 1, 2
EXAMPLE_ROLE = Qt.ItemDataRole.UserRole + 3   # nom (dossier) d'un exemple


def format_date(iso: str) -> str:
    """Date ISO → date courte dans la langue de l'interface ("" si illisible)."""
    dt = QDateTime.fromString(iso, Qt.DateFormat.ISODate)
    return QLocale().toString(dt, QLocale.FormatType.ShortFormat) if dt.isValid() else ""


class _RecentRow(QWidget):
    """Ligne d'un projet récent : nom, chemin, date ; projet disparu signalé."""

    def __init__(self, entry: dict, missing: bool, theme, parent: QWidget | None = None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(Spacing.MD, Spacing.SM, Spacing.MD, Spacing.SM)
        lay.setSpacing(Spacing.MD)

        icon = QLabel()
        icon.setPixmap(theme.icons.pixmap("project.missing" if missing else "project",
                                          Metrics.ICON_LG, "warning" if missing else "accent"))
        lay.addWidget(icon)

        text = QVBoxLayout()
        text.setSpacing(Spacing.XS)
        self.name_label = QLabel(entry["name"] or Path(entry["path"]).stem)
        self.name_label.setFont(theme.get_font("ui.bold"))
        folder = str(Path(entry["path"]).parent)
        self.path_label = QLabel(
            translate("ProjectLauncher", "Not found: {path}").format(path=folder) if missing else folder)
        self.path_label.setStyleSheet(
            f"color: {theme.get_css('danger' if missing else 'text.secondary')};")
        text.addWidget(self.name_label)
        text.addWidget(self.path_label)
        lay.addLayout(text, 1)

        self.date_label = QLabel(format_date(entry.get("opened", "")))
        self.date_label.setStyleSheet(f"color: {theme.get_css('text.secondary')};")
        lay.addWidget(self.date_label)


class _ExampleRow(QWidget):
    """Ligne d'un exemple : titre du jeu, ce qu'il montre."""

    def __init__(self, example, theme, parent: QWidget | None = None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(Spacing.MD, Spacing.SM, Spacing.MD, Spacing.SM)
        lay.setSpacing(Spacing.MD)
        icon = QLabel()
        icon.setPixmap(theme.icons.pixmap("project.examples", Metrics.ICON_LG, "accent"))
        lay.addWidget(icon)
        text = QVBoxLayout()
        text.setSpacing(Spacing.XS)
        self.title_label = QLabel(example.title)
        self.title_label.setFont(theme.get_font("ui.bold"))
        self.description_label = QLabel(translate("Examples", example.description))
        self.description_label.setWordWrap(True)
        self.description_label.setStyleSheet(f"color: {theme.get_css('text.secondary')};")
        text.addWidget(self.title_label)
        text.addWidget(self.description_label)
        lay.addLayout(text, 1)


class ProjectLauncher(QDialog):
    """Args:
        app: ``OrvyxApp``.
        startup: au démarrage, le bouton du bas propose de continuer sans
            projet (sinon il ferme simplement le lanceur).
    """

    def __init__(self, app, parent: QWidget | None = None, *, startup: bool = False):
        super().__init__(parent)
        self.app = app
        self.pm = app.project_manager
        self.theme = app.theme
        self.startup = startup
        #: True si l'utilisateur a choisi « Continuer sans projet »
        self.continued_without_project = False

        self.setWindowTitle(translate("ProjectLauncher", "{app} – Projects").format(app=APP_NAME))
        self.setMinimumSize(760, 520)
        self.resize(900, 620)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(Spacing.XL, Spacing.XL, Spacing.XL, Spacing.LG)
        layout.setSpacing(Spacing.LG)
        layout.addLayout(self._build_header())

        self.pages = QStackedWidget()
        self.pages.addWidget(self._build_recent_page())
        self.pages.addWidget(self._build_create_page())
        self.pages.addWidget(self._build_examples_page())
        layout.addWidget(self.pages, 1)

        self.status_label = QLabel()                 # erreurs (ouverture, création)
        self.status_label.setWordWrap(True)
        self.status_label.setStyleSheet(f"color: {self.theme.get_css('danger')};")
        self.status_label.hide()
        layout.addWidget(self.status_label)

        self.pm.recent_changed.connect(self.refresh)
        self.refresh()
        self.show_recent()

    # ── Construction ──────────────────────────────────────────────────────

    def _build_header(self) -> QHBoxLayout:
        row = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(self.app.qt_app.windowIcon().pixmap(QSize(48, 48)))
        row.addWidget(logo)
        title = QLabel(APP_NAME)
        title.setFont(self.theme.get_font("title"))
        row.addWidget(title)
        version = QLabel(f"v{APP_VERSION}")
        version.setStyleSheet(f"color: {self.theme.get_css('text.secondary')};")
        row.addWidget(version, 0, Qt.AlignmentFlag.AlignBottom)
        row.addStretch()
        return row

    def _button(self, text: str, icon: str, slot) -> QPushButton:
        """``text`` : déjà traduit (lupdate ne voit pas un texte passé en variable)."""
        btn = QPushButton(self.theme.get_icon(icon), text)
        btn.setIconSize(QSize(Metrics.ICON_SM, Metrics.ICON_SM))
        btn.setAutoDefault(False)
        btn.clicked.connect(slot)
        return btn

    def _style_list(self, widget: QListWidget) -> None:
        """Liste du lanceur : cadre arrondi, survol et sélection discrets."""
        name = widget.objectName()
        widget.setStyleSheet(f"""
            QListWidget#{name} {{
                background: {self.theme.get_css('surface')};
                border: {Metrics.BORDER}px solid {self.theme.get_css('border')};
                border-radius: {Metrics.RADIUS}px;
            }}
            QListWidget#{name}::item:hover {{ background: {self.theme.get_css('surface.hover')}; }}
            QListWidget#{name}::item:selected {{
                background: {self.theme.get_css('accent.soft')};
            }}
        """)

    def _build_recent_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(Spacing.MD)

        bar = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(translate("ProjectLauncher", "Search projects"))
        self.search_input.setClearButtonEnabled(True)
        self.search_input.addAction(self.theme.get_icon("search", "text.secondary"),
                                    QLineEdit.ActionPosition.LeadingPosition)
        self.search_input.textChanged.connect(self._apply_filter)
        bar.addWidget(self.search_input, 1)
        self.new_btn = self._button(translate("ProjectLauncher", "New"),
                                    "project.new", self.show_create)
        self.examples_btn = self._button(translate("ProjectLauncher", "Examples"),
                                         "project.examples", self.show_examples)
        self.import_btn = self._button(translate("ProjectLauncher", "Open…"),
                                       "file.open", self._browse_project)
        self.remove_btn = self._button(translate("ProjectLauncher", "Remove from list"),
                                       "edit.delete", self.remove_selected)
        for b in (self.new_btn, self.examples_btn, self.import_btn, self.remove_btn):
            bar.addWidget(b)
        lay.addLayout(bar)

        self.recent_list = QListWidget()
        self.recent_list.setObjectName("recentProjects")
        self._style_list(self.recent_list)
        self.recent_list.itemDoubleClicked.connect(lambda _item: self.open_selected())
        self.recent_list.currentItemChanged.connect(lambda *_: self._update_buttons())
        QShortcut(QKeySequence(QKeySequence.StandardKey.Delete), self.recent_list,
                  activated=self.remove_selected)
        lay.addWidget(self.recent_list, 1)

        self.empty_label = QLabel()
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.setWordWrap(True)
        self.empty_label.setStyleSheet(f"color: {self.theme.get_css('text.secondary')};")
        lay.addWidget(self.empty_label, 1)

        bottom = QHBoxLayout()
        self.startup_check = QCheckBox(translate("ProjectLauncher", "Show at startup"))
        self.startup_check.setChecked(self.app.settings.get("ui.show_launcher"))
        self.startup_check.toggled.connect(
            lambda on: self.app.settings.set("ui.show_launcher", on))
        bottom.addWidget(self.startup_check)
        bottom.addStretch()
        self.skip_btn = QPushButton(translate("ProjectLauncher", "Continue without a project") if self.startup
                                    else translate("ProjectLauncher", "Close"))
        self.skip_btn.setAutoDefault(False)
        self.skip_btn.clicked.connect(self._skip)
        self.open_btn = QPushButton(translate("ProjectLauncher", "Open"))
        self.open_btn.setDefault(True)
        self.open_btn.clicked.connect(self.open_selected)
        bottom.addWidget(self.skip_btn)
        bottom.addWidget(self.open_btn)
        lay.addLayout(bottom)
        return page

    def _build_create_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(Spacing.MD)

        title = QLabel(translate("ProjectLauncher", "New project"))
        title.setFont(self.theme.get_font("title"))
        lay.addWidget(title)

        self.form = ProjectForm(self.app)
        self.form.changed.connect(self._clear_status)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidget(self.form)
        lay.addWidget(scroll, 1)

        bottom = QHBoxLayout()
        back = QPushButton(self.theme.get_icon("nav.prev"), translate("ProjectLauncher", "Back"))
        back.setAutoDefault(False)
        back.clicked.connect(self.show_recent)
        bottom.addWidget(back)
        bottom.addStretch()
        self.create_btn = QPushButton(translate("ProjectLauncher", "Create and open"))
        self.create_btn.clicked.connect(self.create_project)
        bottom.addWidget(self.create_btn)
        lay.addLayout(bottom)
        return page

    def _build_examples_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(Spacing.MD)
        title = QLabel(translate("ProjectLauncher", "Examples"))
        title.setFont(self.theme.get_font("title"))
        lay.addWidget(title)
        hint = QLabel(translate("ProjectLauncher", "Games made with Orvyx, without game scripts. "
                                "Copy one into a folder of your choice to play it (F5) and see "
                                "how it is made."))
        hint.setWordWrap(True)
        hint.setStyleSheet(f"color: {self.theme.get_css('text.secondary')};")
        lay.addWidget(hint)

        self.examples_list = QListWidget()
        self.examples_list.setObjectName("examples")
        self._style_list(self.examples_list)
        for example in list_examples():
            item = QListWidgetItem()
            item.setData(EXAMPLE_ROLE, example.name)
            row = _ExampleRow(example, self.theme)
            item.setSizeHint(row.sizeHint())
            self.examples_list.addItem(item)
            self.examples_list.setItemWidget(item, row)
        if self.examples_list.count():
            self.examples_list.setCurrentRow(0)
        self.examples_list.itemDoubleClicked.connect(lambda _item: self.copy_selected_example())
        lay.addWidget(self.examples_list, 1)

        bottom = QHBoxLayout()
        back = QPushButton(self.theme.get_icon("nav.prev"), translate("ProjectLauncher", "Back"))
        back.setAutoDefault(False)
        back.clicked.connect(self.show_recent)
        bottom.addWidget(back)
        bottom.addStretch()
        self.copy_example_btn = QPushButton(translate("ProjectLauncher", "Copy and open…"))
        self.copy_example_btn.clicked.connect(self.copy_selected_example)
        bottom.addWidget(self.copy_example_btn)
        lay.addLayout(bottom)
        return page

    # ── Pages ─────────────────────────────────────────────────────────────

    def show_recent(self) -> None:
        """Affiche la page des projets récents."""
        self._clear_status()
        self.pages.setCurrentIndex(PAGE_RECENT)
        self.open_btn.setDefault(True)
        self.search_input.setFocus()

    def show_create(self) -> None:
        """Affiche la page « Nouveau projet »."""
        self._clear_status()
        self.pages.setCurrentIndex(PAGE_CREATE)
        self.create_btn.setDefault(True)
        self.form.name_input.setFocus()

    def show_examples(self) -> None:
        """Affiche la page des exemples."""
        self._clear_status()
        self.pages.setCurrentIndex(PAGE_EXAMPLES)
        self.copy_example_btn.setDefault(True)
        self.examples_list.setFocus()

    # ── Liste des projets récents ─────────────────────────────────────────

    def refresh(self) -> None:
        """Recharge la liste depuis les réglages (et revérifie les projets disparus)."""
        current = self.selected_path()
        self.recent_list.clear()
        for entry in self.pm.recent_projects():
            missing = not Path(entry["path"]).is_file()
            item = QListWidgetItem()
            item.setData(PATH_ROLE, entry["path"])
            item.setData(MISSING_ROLE, missing)
            item.setToolTip(entry["path"])
            item.setData(SEARCH_ROLE, f"{entry['name']} {entry['path']}".casefold())
            row = _RecentRow(entry, missing, self.theme)
            item.setSizeHint(row.sizeHint())
            self.recent_list.addItem(item)
            self.recent_list.setItemWidget(item, row)
            if entry["path"] == current:
                self.recent_list.setCurrentItem(item)
        if self.recent_list.currentItem() is None and self.recent_list.count():
            self.recent_list.setCurrentRow(0)
        self._apply_filter(self.search_input.text())

    def _apply_filter(self, text: str) -> None:
        needle = text.strip().casefold()
        visible = 0
        for i in range(self.recent_list.count()):
            item = self.recent_list.item(i)
            item.setHidden(bool(needle) and needle not in item.data(SEARCH_ROLE))
            visible += not item.isHidden()
        current = self.recent_list.currentItem()
        if current is not None and current.isHidden():
            first = next((self.recent_list.item(i) for i in range(self.recent_list.count())
                          if not self.recent_list.item(i).isHidden()), None)
            self.recent_list.setCurrentItem(first)

        empty = visible == 0
        self.recent_list.setVisible(not empty)
        self.empty_label.setVisible(empty)
        self.empty_label.setText(
            translate("ProjectLauncher", "No project matches “{text}”.").format(text=text.strip()) if self.recent_list.count()
            else translate("ProjectLauncher", "No recent projects yet.\nCreate a new project or open an existing one."))
        self._update_buttons()

    def selected_path(self) -> str | None:
        """Manifeste du projet récent sélectionné (``None`` : aucun, ou masqué par la recherche)."""
        item = self.recent_list.currentItem()
        if item is None or item.isHidden():
            return None
        return item.data(PATH_ROLE)

    def _selected_missing(self) -> bool:
        item = self.recent_list.currentItem()
        return bool(item is not None and item.data(MISSING_ROLE))

    def _update_buttons(self) -> None:
        has = self.selected_path() is not None
        self.remove_btn.setEnabled(has)
        self.open_btn.setEnabled(has and not self._selected_missing())

    # ── Actions ───────────────────────────────────────────────────────────

    def open_selected(self) -> None:
        """Ouvre le projet récent sélectionné et ferme le lanceur (projet disparu : message)."""
        path = self.selected_path()
        if path is None:
            return
        if self._selected_missing():
            self._show_status(translate("ProjectLauncher", "This project no longer exists: {path}\n"
                                  "Remove it from the list, or move it back.").format(path=path))
            return
        self._open(path)

    def _browse_project(self) -> None:
        folder = self.app.file_manager.choose_dir(
            self, translate("ProjectLauncher", "Select project folder"), kind="project")
        if folder:
            self._open(folder)

    def _open(self, path: str) -> None:
        if self.pm.open(path):
            self.accept()
        else:
            self._show_status(translate("ProjectLauncher", "Could not open a project from {path}\n"
                                  "(no readable .orvyx file).").format(path=path))

    def remove_selected(self) -> None:
        """Retire le projet sélectionné de la liste des récents (le dossier reste)."""
        path = self.selected_path()
        if path is not None:
            self._clear_status()
            self.pm.remove_recent(path)       # → recent_changed → refresh()

    def create_project(self) -> None:
        """Crée le projet du formulaire, l'ouvre et ferme le lanceur (erreur : message)."""
        error = self.form.error()
        if error:
            self._show_status(error)
            self.form.focus_error()
            return
        try:
            self.pm.create(**self.form.values())
        except (OSError, ValueError) as e:
            self._show_status(translate("ProjectLauncher", "Could not create the project:\n{error}").format(error=e))
            return
        self.accept()

    def selected_example(self) -> str | None:
        """Nom de l'exemple sélectionné (``None`` : aucun)."""
        item = self.examples_list.currentItem()
        return item.data(EXAMPLE_ROLE) if item is not None else None

    def copy_selected_example(self, folder: str | None = None) -> None:
        """Copie l'exemple sélectionné dans ``folder`` (demandé s'il manque),
        puis ouvre la copie et ferme le lanceur (erreur : message)."""
        name = self.selected_example()
        if name is None:
            return
        if not folder:
            folder = self.app.file_manager.choose_dir(
                self, translate("ProjectLauncher", "Copy the example into…"), kind="project")
        if not folder:
            return
        try:
            target = copy_example(name, folder)
        except (OSError, KeyError) as e:
            self._show_status(translate("ProjectLauncher", "Could not copy the example:\n{error}")
                              .format(error=e))
            return
        self._open(str(target))

    def _skip(self) -> None:
        self.continued_without_project = self.startup
        if self.startup:
            self.accept()
        else:
            self.reject()

    # ── Messages ──────────────────────────────────────────────────────────

    def _show_status(self, text: str) -> None:
        self.status_label.setText(text)
        self.status_label.show()

    def _clear_status(self) -> None:
        self.status_label.hide()
        self.status_label.clear()

    def done(self, result: int) -> None:
        # Le lanceur ne doit plus réagir aux projets récents une fois fermé
        """Qt : à la fermeture, cesse de suivre la liste des projets récents."""
        try:
            self.pm.recent_changed.disconnect(self.refresh)
        except (RuntimeError, TypeError):
            pass
        super().done(result)
