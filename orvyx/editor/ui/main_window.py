"""
main_window.py — Fenêtre principale de l'éditeur Orvyx.

Elle se limite à l'assemblage : actions et menus (des commandes, voir
``orvyx.editor.commands``), barre latérale (onglets des éditeurs, boutons),
les sept éditeurs, et les connexions entre eux. Le travail est ailleurs :

* commandes : ``orvyx/editor/commands`` (projet : ``commands/project.py``) ;
* lancement du jeu : ``backend/play_controller.py`` ;
* session (position, onglet, éditeurs) : ``ui/window_session.py`` ; barre latérale : ``ui/sidebar.py`` ;
* sauvegarde automatique : ``ui/autosave.py``.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QHBoxLayout, QMainWindow, QStackedWidget, QWidget

from orvyx.editor.backend.constants import APP_NAME, APP_VERSION
from orvyx.editor.backend.play_controller import PlayController
from orvyx.editor.commands.project import can_leave_project
from orvyx.editor.i18n import QT_TRANSLATE_NOOP, translate
from orvyx.editor.ui.autosave import Autosaver
from orvyx.editor.ui.dialogs.build_dialog import BuildDialog
from orvyx.editor.ui.sidebar import EditorSidebar, HorizontalTabBar  # noqa: F401 (réexporté)
from orvyx.editor.ui.tabs.base import BaseEditorTab
from orvyx.editor.ui.tabs.code_editor.code_editor_tab import CodeEditorTab
from orvyx.editor.ui.tabs.language_editor.language_editor_tab import LanguageEditorTab
from orvyx.editor.ui.tabs.logic_editor.logic_editor_tab import LogicEditorTab
from orvyx.editor.ui.tabs.scene_editor.scene_editor_tab import SceneEditorTab
from orvyx.editor.ui.tabs.screen_editor.screen_editor_tab import ScreenEditorTab
from orvyx.editor.ui.tabs.sprite_editor.sprite_editor_tab import SpriteEditorTab
from orvyx.editor.ui.tabs.tilemap_editor.tilemap_editor_tab import TilemapEditorTab
from orvyx.editor.ui.window_session import restore_window_session, save_window_session

# Titres des onglets (textes source à traduire), dans l'ordre d'affichage
TAB_TITLES = (
    QT_TRANSLATE_NOOP("MainWindow", "ScenEd"),
    QT_TRANSLATE_NOOP("MainWindow", "TileMapEd"),
    QT_TRANSLATE_NOOP("MainWindow", "SpritEd"),
    QT_TRANSLATE_NOOP("MainWindow", "CodEd"),
    QT_TRANSLATE_NOOP("MainWindow", "LangEd"),
    QT_TRANSLATE_NOOP("MainWindow", "ScreenEd"),
    QT_TRANSLATE_NOOP("MainWindow", "LogicEd"),
)


class MainWindow(QMainWindow):
    """Fenêtre principale : menus, barre latérale et les éditeurs (``app`` : OrvyxApp)."""

    #: Menus : (titre source, identifiants de commandes ; None = séparateur)
    MENUS = (
        (QT_TRANSLATE_NOOP("MainWindow", "Game"), (
            "project.launcher", None, "project.new", "project.open", None,
            "app.save_all", "game.play", "game.play_scene", "game.check", "game.items", "game.quests", "game.build", "game.export", None,
            "project.settings", None, "project.close", "app.quit")),
        (QT_TRANSLATE_NOOP("MainWindow", "Settings"), ("app.preferences",)),
        (QT_TRANSLATE_NOOP("MainWindow", "Help"), ("help.doc", "help.tuto", None, "help.about")),
    )

    def __init__(self, app):
        super().__init__()
        self.app = app
        self.play_controller = PlayController(app.project_manager, self)
        self.build_dialog = BuildDialog(self)
        self.commands = app.commands             # la fenêtre fournit leur contexte
        self.commands.window = self

        self._build_ui()
        self._connect()
        self.autosaver = Autosaver(self)

        # Projet ouvert avant la fenêtre (lanceur au démarrage) : les éditeurs
        # n'ont pas reçu le signal, on le leur renvoie.
        pm = app.project_manager
        if pm.is_open:
            pm.project_opened.emit(str(pm.root))
        self.restore_session()

    # ── Construction ──────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        self.setWindowTitle(f"{APP_NAME} - v{APP_VERSION}")
        # Maximisée par défaut ; la session précédente peut en décider autrement.
        # (Pas de move() ici : sur une fenêtre cachée, Qt réappliquerait ensuite
        # l'état maximisé par-dessus celui de la session.)
        self.setWindowState(Qt.WindowState.WindowMaximized)
        self.setMinimumSize(800, 600)

        self.create_actions()
        self.create_menus()

        self.sidebar = EditorSidebar()
        self.tab_bar = self.sidebar.tab_bar
        self.save_btn, self.run_btn, self.build_btn = (    # enregistrer, lancer, compiler
            self.sidebar.add_button(self.actions[a]) for a in ("app.save_all", "game.play", "game.build"))

        self.stack = QStackedWidget()
        # (ordre de création d'origine : il fixe l'ordre des abonnements aux signaux)
        self.scene_editor_tab = SceneEditorTab(self.app)
        self.code_editor_tab = CodeEditorTab(self.app)
        self.sprite_editor_tab = SpriteEditorTab(self.app)
        self.tilemap_editor_tab = TilemapEditorTab(self.app)
        self.language_editor_tab = LanguageEditorTab(self.app)
        self.screen_editor_tab = ScreenEditorTab(self.app)
        self.logic_editor_tab = LogicEditorTab(self.app)
        tabs = (self.scene_editor_tab, self.tilemap_editor_tab, self.sprite_editor_tab,
                self.code_editor_tab, self.language_editor_tab, self.screen_editor_tab,
                self.logic_editor_tab)
        for widget, text in zip(tabs, TAB_TITLES, strict=True):
            self.tab_bar.addTab(translate("MainWindow", text))
            self.stack.addWidget(widget)

        container = QWidget()
        lay = QHBoxLayout(container)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(self.sidebar)
        lay.addWidget(self.stack, 1)
        self.setCentralWidget(container)

    def create_actions(self) -> None:
        """Une action par commande de fenêtre (partagée par menus et boutons) ;
        ses raccourcis valent dans toute la fenêtre."""
        self.actions = {}
        for _title, command_ids in self.MENUS:
            for command_id in filter(None, command_ids):
                action = self.commands.action(command_id)
                self.actions[command_id] = action
                self.addAction(action)
        self.commands.refresh()

    def create_menus(self) -> None:
        """Menus Jeu, Paramètres et Aide, à partir de :attr:`MENUS`."""
        menu_bar = self.menuBar()
        for title, command_ids in self.MENUS:
            menu = menu_bar.addMenu(translate("MainWindow", title))
            for command_id in command_ids:
                if command_id is None:
                    menu.addSeparator()
                else:
                    menu.addAction(self.actions[command_id])

    def _connect(self) -> None:
        app, refresh = self.app, self.commands.refresh
        self.tab_bar.currentChanged.connect(self.stack.setCurrentIndex)
        # Disponibilité des commandes : projet, jeu, construction
        app.project_manager.project_opened.connect(lambda _r: refresh())
        app.project_manager.project_closed.connect(refresh)
        self.play_controller.running_changed.connect(lambda _r: refresh())
        self.build_dialog.started.connect(refresh)
        self.build_dialog.finished.connect(lambda _ok: refresh())
        # Langue (les actions des commandes se retraduisent seules) ; police
        app.signals.language_changed.connect(self._on_language_changed)
        app.signals.font_size_changed.connect(lambda _k: self.centralWidget().update())
        QApplication.instance().aboutToQuit.connect(self.play_controller.stop)

    def _on_language_changed(self, lang: str) -> None:
        self.menuBar().clear()
        self.create_menus()
        self.setWindowTitle(f"{APP_NAME} - v{APP_VERSION}")
        for i, text in enumerate(TAB_TITLES):
            self.tab_bar.setTabText(i, translate("MainWindow", text))
        # Les éditeurs se retraduisent eux-mêmes (BaseEditorTab.retranslate)

    # ── Éditeurs ──────────────────────────────────────────────────────────

    @property
    def editor_tabs(self) -> list[BaseEditorTab]:
        """Les éditeurs, dans l'ordre des onglets."""
        return [self.stack.widget(i) for i in range(self.stack.count())]

    def current_editor(self) -> BaseEditorTab | None:
        """Onglet d'éditeur affiché (cible des commandes d'éditeur)."""
        stack = getattr(self, "stack", None)
        widget = stack.currentWidget() if stack is not None else None
        return widget if isinstance(widget, BaseEditorTab) else None

    def can_leave_project(self) -> bool:
        """Voir :func:`orvyx.editor.commands.project.can_leave_project`."""
        return can_leave_project(self)

    # ── Fermeture et session ──────────────────────────────────────────────

    def closeEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : chaque éditeur peut annuler ; sinon, session enregistrée et éditeurs arrêtés."""
        if not all(tab.can_close() for tab in self.editor_tabs):
            event.ignore()
            return
        self.save_session()
        for tab in self.editor_tabs:
            tab.shutdown()
        super().closeEvent(event)

    def save_session(self) -> None:
        """Voir :func:`~orvyx.editor.ui.window_session.save_window_session`."""
        save_window_session(self)

    def restore_session(self) -> None:
        """Voir :func:`~orvyx.editor.ui.window_session.restore_window_session`."""
        restore_window_session(self)
