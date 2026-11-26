from orvyx.editor.i18n import translate, QT_TRANSLATE_NOOP
import qtawesome as qta

from PySide6.QtWidgets import QApplication, QMainWindow, QWidget, QHBoxLayout, QPushButton, \
                            QTabBar, QStylePainter, QStyleOptionTab, QStyle, \
                            QVBoxLayout, QStackedWidget, QMessageBox
from PySide6.QtGui import QAction
from PySide6.QtCore import Qt, QSize, QTimer

import logging

from orvyx.editor.backend.constants import APP_NAME, APP_VERSION
from orvyx.editor.backend.session import decode_bytes, encode_bytes
from orvyx.editor.backend.play_controller import PlayController

from orvyx.editor.ui.dialogs.settings_dialog import OrvyxSettingsDialog
from orvyx.editor.ui.dialogs.about_dialog import AboutDialog
from orvyx.editor.ui.dialogs.new_game_dialog import NewGameDialog
from orvyx.editor.ui.launcher import ProjectLauncher

from orvyx.editor.ui.tabs.base import BaseEditorTab
from orvyx.editor.ui.tabs.scene_editor.scene_editor_tab import SceneEditorTab
from orvyx.editor.ui.tabs.tilemap_editor.tilemap_editor_tab import TilemapEditorTab
from orvyx.editor.ui.tabs.sprite_editor.sprite_editor_tab import SpriteEditorTab
from orvyx.editor.ui.tabs.code_editor.code_editor_tab import CodeEditorTab

from orvyx.editor.ui.theme import icon_color


log = logging.getLogger(__name__)

# Titres des onglets (textes source à traduire), dans l'ordre d'affichage
TAB_TITLES = (
    QT_TRANSLATE_NOOP("MainWindow", "ScenEd"),
    QT_TRANSLATE_NOOP("MainWindow", "TileMapEd"),
    QT_TRANSLATE_NOOP("MainWindow", "SpritEd"),
    QT_TRANSLATE_NOOP("MainWindow", "CodEd"),
)


class MainWindow(QMainWindow):
    def __init__(self, app):
        super().__init__()
        self.app = app

        self.play_controller = PlayController(app.project_manager)
        
        # écoute le changement de langue
        app.signals.language_changed.connect(self._on_language_changed)
        # écoute le changement de thème
        app.signals.theme_changed.connect(self._on_theme_changed)
        # écoute le changement de font_size
        app.signals.font_size_changed.connect(self._on_font_size_changed)

        self._build_ui()

        # Projet ouvert avant la fenêtre (lanceur au démarrage) : les éditeurs
        # n'ont pas reçu le signal, on le leur renvoie.
        pm = app.project_manager
        if pm.is_open:
            pm.project_opened.emit(str(pm.root))

        self.restore_session()

        QApplication.instance().aboutToQuit.connect(self._on_quit)
    
    def _build_ui(self):
        self.setWindowTitle(f"{APP_NAME} - v{APP_VERSION}")

        # Maximisée par défaut ; la session précédente peut en décider autrement.
        # (Pas de move() ici : sur une fenêtre cachée, Qt réappliquerait ensuite
        # l'état maximisé par-dessus celui de la session.)
        self.setWindowState(Qt.WindowState.WindowMaximized)
        self.setMinimumSize(800, 600)

        self.create_actions()
        self.create_menus()
        self.create_tooltabs()

        self._play_monitor = QTimer(self)
        self._play_monitor.timeout.connect(self._check_play_process)
        self._play_monitor.start(500)

    def _on_theme_changed(self, theme: str):
        self.menuBar().clear()
        self.create_menus()
        self._rebuild_toolbar_buttons()


    def _on_language_changed(self, lang: str):
        # Retraduire les actions existantes (pas besoin de les recréer)
        self._retranslate_actions()

        # Reconstruire les menus avec la nouvelle langue
        self.menuBar().clear()
        self.create_menus()
        self.setWindowTitle(f"{APP_NAME} - v{APP_VERSION}")
        self.menuBar().update()

        # Onglets
        for i, text in enumerate(TAB_TITLES):
            self.tab_bar.setTabText(i, translate("MainWindow", text))

        # Les onglets se retraduisent eux-mêmes (BaseEditorTab.retranslate)

    def _retranslate_actions(self):
        for action in self.actions.values():
            action.setText(translate("MainWindow", action.data()))


    def _on_font_size_changed(self, size_key: str):
        self.update()
        self.centralWidget().update()

    def create_menus(self):
        menu_bar = self.menuBar()

        # 🎮 Game
        game_menu = menu_bar.addMenu(translate("MainWindow", "Game"))
        game_menu.addAction(self.actions["game.launcher"])
        game_menu.addSeparator()
        game_menu.addAction(self.actions["game.new"])
        game_menu.addAction(self.actions["game.import"])
        game_menu.addSeparator()
        game_menu.addAction(self.actions["game.save"])
        game_menu.addAction(self.actions["game.compile"])
        game_menu.addSeparator()
        game_menu.addAction(self.actions["game.settings"])
        game_menu.addSeparator()
        game_menu.addAction(self.actions["game.close"])
        game_menu.addAction(self.actions["game.quit"])

        # ⚙️ Settings
        settings_menu = menu_bar.addMenu(translate("MainWindow", "Settings"))
        settings_menu.addAction(self.actions["settings.open"])

        # ❓ Help
        help_menu = menu_bar.addMenu(translate("MainWindow", "Help"))
        help_menu.addAction(self.actions["help.doc"])
        help_menu.addAction(self.actions["help.tuto"])
        help_menu.addSeparator()
        help_menu.addAction(self.actions["help.about"])

    def create_actions(self):
        self.actions = {}

        def add_action(name, text, handler=None, shortcut=None, enabled=True):
            """`name` : identifiant de l'action ; `text` : texte source (anglais) à traduire."""
            action = QAction(translate("MainWindow", text), self)
            action.setData(text)

            if handler:
                action.triggered.connect(handler)

            if shortcut:
                action.setShortcut(shortcut)

            action.setEnabled(enabled)

            self.actions[name] = action

        # 🎮 Game
        add_action("game.launcher", QT_TRANSLATE_NOOP("MainWindow", "Project Launcher…"),
                   self.open_launcher, "Ctrl+Shift+O")
        add_action("game.new", QT_TRANSLATE_NOOP("MainWindow", "New Game"), self.open_new_game_dialog)
        add_action("game.import", QT_TRANSLATE_NOOP("MainWindow", "Import Game"), self._on_open_project)
        add_action("game.compile", QT_TRANSLATE_NOOP("MainWindow", "Build Game"))
        add_action("game.settings", QT_TRANSLATE_NOOP("MainWindow", "Game Settings"))
        add_action("game.save", QT_TRANSLATE_NOOP("MainWindow", "Save Game"), self._on_save)
        add_action("game.close", QT_TRANSLATE_NOOP("MainWindow", "Close Game"), self._on_close_project)
        add_action("game.quit", QT_TRANSLATE_NOOP("MainWindow", "Quit"), self.close, "Ctrl+Q")

        # 🧰 Settings
        add_action("settings.open", QT_TRANSLATE_NOOP("MainWindow", "Preferences"), self._on_settings)

        # ❓ Help
        add_action("help.about", QT_TRANSLATE_NOOP("MainWindow", "About"), self._on_about)
        add_action("help.doc", QT_TRANSLATE_NOOP("MainWindow", "Documentation"))
        add_action("help.tuto", QT_TRANSLATE_NOOP("MainWindow", "Tutorials"))


    def can_leave_project(self) -> bool:
        """Chaque éditeur peut empêcher de quitter le projet courant
        (scène non enregistrée…). Toujours vrai si aucun projet n'est ouvert."""
        if not self.app.project_manager.is_open:
            return True
        return all(tab.can_leave_project() for tab in self.editor_tabs)

    def open_new_game_dialog(self):
        dialog = NewGameDialog(self.app, self)
        if not dialog.exec() or not self.can_leave_project():
            return
        try:
            self.app.project_manager.create(**dialog.values())
        except (OSError, ValueError) as e:
            QMessageBox.critical(
                self, translate("MainWindow", "Error"),
                translate("ProjectLauncher", "Could not create the project:\n{error}").format(error=e))

    def open_launcher(self):
        """Menu Jeu → Lanceur de projets : choisir un autre projet."""
        if self.can_leave_project():
            ProjectLauncher(self.app, self).exec()
 
    def _on_open_project(self):
        folder = self.app.file_manager.choose_dir(
            self, translate("MainWindow", "Select project folder"), kind="project")
        if folder and self.can_leave_project():
            ok = self.app.project_manager.open(folder)
            if not ok:
                QMessageBox.warning(
                    self,
                    translate("MainWindow", "Error"),
                    translate("MainWindow", "No .orvyx file found in this folder."),
                )


    def _on_settings(self):
        OrvyxSettingsDialog(self.app, parent=self).exec()

    def _on_about(self):
        AboutDialog(self.app, parent=self).exec()

    def _on_save(self):
        self.app.project_manager.save()

    def _on_close_project(self):
        if not self.app.project_manager.is_open or not self.can_leave_project():
            return
        self.app.project_manager.close()

    def _on_doc(self):
        print("documentation !")

    def _on_tuto(self):
        print("tutoriels !")

    #### ---------- RUNNING GAME ------------------
    def _on_run(self):
        if self.play_controller.is_running():
            self.play_controller.stop()
            self._update_run_icon()
        else:
            ok = self.play_controller.play()
            if ok:
                self._update_run_icon()
            else:
                print("Impossible de lancer le jeu (projet non ouvert ou main.py manquant)")

    def _update_run_icon(self):
            color = icon_color(self.app.current_theme)
            icon_name = "fa5s.stop" if self.play_controller.is_running() else "fa5s.play"
            self.run_btn.setIcon(qta.icon(icon_name, color=color))

    def _check_play_process(self):
            if not self.play_controller.is_running() and hasattr(self, 'run_btn'):
                color = icon_color(self.app.current_theme)
                if self.run_btn.icon().cacheKey() != qta.icon("fa5s.play", color=color).cacheKey():
                    self._update_run_icon()

    #### -----------------------------------------------

    def _on_quit(self):
        self.play_controller.stop()

    def create_tooltabs(self):
        container = QWidget()
        main_layout = QHBoxLayout(container)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Panneau gauche
        left_panel = QWidget()
        left_panel.setFixedWidth(120)
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 4)
        left_layout.setSpacing(0)

        self.tab_bar = HorizontalTabBar()
        self.tab_bar.currentChanged.connect(lambda i: self.stack.setCurrentIndex(i))
        left_layout.addWidget(self.tab_bar)

        # Boutons en bas du panneau gauche
        self.btn_container = QWidget()
        self.btn_container.setFixedHeight(80)
        self.btn_layout = QHBoxLayout(self.btn_container)
        self.btn_layout.setContentsMargins(4, 4, 4, 4)
        self.btn_layout.setSpacing(4)
        left_layout.addWidget(self.btn_container)

        left_layout.addStretch()

        # Zone de contenu
        self.stack = QStackedWidget()
        self.scene_editor_tab = SceneEditorTab(self.app)
        self.code_editor_tab = CodeEditorTab(self.app)
        self.sprite_editor_tab = SpriteEditorTab(self.app)

        self.tilemap_editor_tab = TilemapEditorTab(self.app)

        tabs = [self.scene_editor_tab, self.tilemap_editor_tab,
                self.sprite_editor_tab, self.code_editor_tab]
        for widget, text in zip(tabs, TAB_TITLES, strict=True):
            self.tab_bar.addTab(translate("MainWindow", text))
            self.stack.addWidget(widget)

        main_layout.addWidget(left_panel)
        main_layout.addWidget(self.stack, 1)

        self.setCentralWidget(container)
        self._rebuild_toolbar_buttons()



    def _build_toolbar(self):
        self._rebuild_toolbar_buttons()

    def _rebuild_toolbar_buttons(self):
        color = icon_color(self.app.current_theme)

        while self.btn_layout.count():
            item = self.btn_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        save_btn = QPushButton()
        save_btn.setStyleSheet("text-align: center")
        save_btn.setIcon(qta.icon("fa5s.save", color=color))
        save_btn.setIconSize(QSize(20, 20))
        save_btn.setToolTip(translate("MainWindow", "Save your game (Ctrl+S)"))
        #save_btn.setFixedWidth(142)
        save_btn.clicked.connect(self._on_save)

        self.run_btn = QPushButton()
        self.run_btn.setStyleSheet("text-align: center")
        self.run_btn.setIcon(qta.icon("fa5s.play", color=color))
        self.run_btn.setIconSize(QSize(20, 20))
        self.run_btn.setToolTip(translate("MainWindow", "Run your game"))
        #run_btn.setFixedWidth(142)
        self.run_btn.clicked.connect(self._on_run)

        self.btn_layout.addWidget(save_btn)
        self.btn_layout.addWidget(self.run_btn)

    @property
    def editor_tabs(self) -> list[BaseEditorTab]:
        """Les 4 sous-éditeurs, dans l'ordre des onglets."""
        return [self.stack.widget(i) for i in range(self.stack.count())]

    def closeEvent(self, event) -> None:
        # Chaque éditeur peut annuler la fermeture (fichier non enregistré…)
        for tab in self.editor_tabs:
            if not tab.can_close():
                event.ignore()
                return
        self.save_session()
        for tab in self.editor_tabs:
            tab.shutdown()
        super().closeEvent(event)

    # ── Session ───────────────────────────────────────────────────────────

    def save_session(self) -> None:
        """Mémorise fenêtre, onglet actif, projet et état de chaque éditeur."""
        session = self.app.session
        session.set("window", {
            "geometry":  encode_bytes(self.saveGeometry()),
            "state":     encode_bytes(self.saveState()),
            "maximized": self.isMaximized(),
            "tab":       self.tab_bar.currentIndex(),
        })
        pm = self.app.project_manager
        session.set("project", {"path": str(pm.orvyx_file) if pm.is_open else ""})
        for tab in self.editor_tabs:
            if tab.session_key:
                session.set(f"editors.{tab.session_key}", tab.session_state())
        try:
            session.save()
        except OSError as e:
            log.warning("Session non enregistrée : %s", e)

    def restore_session(self) -> None:
        """Réapplique la session précédente (rien si c'est le premier lancement)."""
        session = self.app.session
        window = session.get("window")
        if window:
            self.restoreGeometry(decode_bytes(window.get("geometry")))
            self.restoreState(decode_bytes(window.get("state")))
            self.setWindowState(Qt.WindowState.WindowMaximized if window.get("maximized", True)
                                else Qt.WindowState.WindowNoState)
            tab = window.get("tab")
            if isinstance(tab, int) and 0 <= tab < self.tab_bar.count():
                self.tab_bar.setCurrentIndex(tab)
        for tab in self.editor_tabs:
            if not tab.session_key:
                continue
            try:
                tab.restore_session_state(session.get(f"editors.{tab.session_key}"))
            except Exception:       # une session abîmée ne doit pas empêcher de démarrer
                log.exception("Session de %s non restaurée", tab.session_key)

    
class HorizontalTabBar(QTabBar):
    def __init__(self):
        super().__init__()
        self.setShape(QTabBar.Shape.RoundedWest)  # empile verticalement

    def tabSizeHint(self, index):
        s = super().tabSizeHint(index)
        return QSize(120, s.width())  # width=150, height=hauteur naturelle d'un onglet

    def paintEvent(self, event):
        painter = QStylePainter(self)
        for i in range(self.count()):
            opt = QStyleOptionTab()
            self.initStyleOption(opt, i)
            opt.shape = QTabBar.Shape.RoundedNorth  # texte horizontal
            painter.drawControl(QStyle.ControlElement.CE_TabBarTabShape, opt)
            painter.drawText(opt.rect, Qt.AlignmentFlag.AlignCenter, opt.text)