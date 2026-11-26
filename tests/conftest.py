"""Configuration commune des tests Orvyx."""
import os

import pytest

# Qt sans affichage : aucun test ne doit ouvrir de fenêtre
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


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
