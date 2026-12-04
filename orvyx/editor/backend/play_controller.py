"""
play_controller.py — Lance le jeu du projet ouvert (``python main.py``) et
l'arrête. Prévient quand le jeu démarre ou s'arrête, y compris tout seul
(fenêtre du jeu fermée) : ``running_changed(bool)``.
"""
import os
import subprocess
import sys

from PySide6.QtCore import QObject, QTimer, Signal

#: Intervalle de vérification de l'état du processus du jeu (ms)
POLL_MS = 500


class PlayController(QObject):
    """Lance et arrête le jeu du projet ouvert.

    Un minuteur vérifie l'état du processus et émet ``running_changed`` quand
    il change (le jeu peut s'arrêter seul).

    Args:
        project_manager (ProjectManager): le gestionnaire de projet de
            l'application.
        parent: parent Qt.
    """
    running_changed = Signal(bool)

    def __init__(self, project_manager, parent: QObject | None = None):
        super().__init__(parent)
        self._pm = project_manager
        self._process: subprocess.Popen | None = None
        self._was_running = False
        #: Options de débogage du jeu lancé (``"ai"`` : état des IA), variable ``ORVYX_DEBUG``.
        self.debug: set[str] = set()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._poll)
        self._timer.start(POLL_MS)

    def _poll(self) -> None:
        """Émet ``running_changed`` quand l'état du jeu change."""
        running = self.is_running()
        if running != self._was_running:
            self._was_running = running
            self.running_changed.emit(running)

    def set_debug(self, option: str, on: bool) -> None:
        """Active ou coupe une option de débogage pour les prochains lancements."""
        if on:
            self.debug.add(option)
        else:
            self.debug.discard(option)

    def is_running(self) -> bool:
        """Le jeu lancé par ce contrôleur tourne-t-il encore ?"""
        return self._process is not None and self._process.poll() is None

    def play(self, scene: str | None = None, menu: str | None = None) -> bool:
        """Lance ``python main.py`` dans le dossier du projet (relance s'il tournait).

        Args:
            scene: scène de départ, relative au projet (``scenes/maison.scene``) ;
                passée au jeu par la variable ``ORVYX_START_SCENE``.
                ``None`` : le jeu part de son début.
            menu: menu ouvert au démarrage (aperçu de ScreenEd), passé par la
                variable ``ORVYX_START_MENU``.

        Returns:
            ``False`` si aucun projet n'est ouvert ou si ``main.py`` manque.
        """
        if not self._pm.is_open:
            return False

        if self.is_running():
            self.stop()

        root = self._pm.root
        main_py = root / "main.py"

        if not main_py.exists():
            return False

        from orvyx.runtime.engine import DEBUG_ENV, START_MENU_ENV, START_SCENE_ENV
        env = dict(os.environ)
        env.pop(START_SCENE_ENV, None)
        env.pop(START_MENU_ENV, None)
        env.pop(DEBUG_ENV, None)
        if self.debug:
            env[DEBUG_ENV] = ",".join(sorted(self.debug))
        if scene:
            env[START_SCENE_ENV] = scene
        if menu:
            env[START_MENU_ENV] = menu
        self._process = subprocess.Popen(
            [sys.executable, "main.py"],
            cwd=str(root),
            env=env,
        )
        return True

    def stop(self) -> None:
        """Arrête le jeu (terminaison, puis arrêt forcé au bout de 3 s)."""
        if self._process is not None and self._process.poll() is None:
            self._process.terminate()
            try:
                self._process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self._process.kill()
        self._process = None