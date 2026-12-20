"""Configuration commune des tests Orvyx."""
import os

import pytest

import orvyx.runtime  # noqa: F401 — sans écran, pyglet passe hors écran avant tout import de pyglet.window

# Qt sans affichage : aucun test ne doit ouvrir de fenêtre
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# Les tests attendent l'anglais par défaut, quelle que soit la langue du poste.
os.environ["LANGUAGE"] = "en"


@pytest.fixture(scope="session", autouse=True)
def _config_utilisateur_isolee(tmp_path_factory):
    """Aucun test ne lit ni n'écrit la vraie configuration de l'utilisateur
    (réglages, session, couleurs favorites)."""
    from orvyx.editor.backend import paths
    tmp = tmp_path_factory.mktemp("config_utilisateur")
    mp = pytest.MonkeyPatch()
    mp.setattr(paths, "CONFIG_DIR", tmp)
    mp.setattr(paths, "SETTINGS_FILE", tmp / "settings.json")
    mp.setattr(paths, "SESSION_FILE", tmp / "session.json")
    mp.setattr(paths, "CODED_SESSION_FILE", tmp / "coded_session.json")
    try:
        from orvyx.editor.ui.tabs.sprite_editor import favorite_colors
        mp.setattr(favorite_colors, "CONFIG_PATH", tmp / "favorite_colors.json")
    except ImportError:          # PySide6 absent : tests Qt ignorés de toute façon
        pass
    yield tmp
    mp.undo()


@pytest.fixture(autouse=True)
def _donnees_joueur_isolees(tmp_path_factory, monkeypatch):
    """Les jeux lancés par les tests gardent leurs réglages dans un dossier
    neuf à chaque test : ni ceux de la machine, ni ceux du test précédent."""
    from orvyx.runtime import paths
    monkeypatch.setattr(paths, "USER_DATA_ROOT", tmp_path_factory.mktemp("joueur"))


@pytest.fixture(scope="session", autouse=True)
def _pas_de_vrai_pyright():
    """CodEd démarre pyright dès qu'un projet est ouvert : dans les tests
    d'interface, le démarrage est simulé (sinon un serveur Node.js par test).
    L'autocomplétion réelle est testée dans un processus à part
    (``test_coded.py::test_autocompletion_reelle``)."""
    try:
        from orvyx.editor.ui.tabs.code_editor.lsp_client import LspClient
    except ImportError:
        yield
        return
    mp = pytest.MonkeyPatch()
    mp.setattr(LspClient, "start", lambda self: True)
    yield
    mp.undo()


@pytest.fixture(autouse=True)
def _detruire_les_widgets_en_attente():
    """Après chaque test, détruit les widgets passés à ``deleteLater()``.

    Sans boucle d'événements, Qt ne les détruit jamais : les fenêtres des
    tests précédents resteraient abonnées au ThemeManager (unique), et chaque
    changement de thème les restylerait toutes (la suite triplait de durée).
    """
    yield
    try:
        from PySide6.QtCore import QCoreApplication, QEvent
    except ImportError:
        return
    if QCoreApplication.instance() is not None:
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
