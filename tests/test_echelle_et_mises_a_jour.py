"""Échelle de l'interface et recherche des mises à jour (sans réseau)."""
import json
import time

import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication  # noqa: E402


@pytest.fixture
def settings(tmp_path):
    QApplication.instance() or QApplication([])
    from orvyx.editor.backend.settings import SettingsManager
    return SettingsManager(tmp_path / "settings.json")


# ── Échelle ─────────────────────────────────────────────────────────────────

def test_echelle_de_l_interface(monkeypatch):
    from orvyx.editor.app import apply_ui_scale
    monkeypatch.delenv("QT_SCALE_FACTOR", raising=False)
    apply_ui_scale("auto")
    import os
    assert "QT_SCALE_FACTOR" not in os.environ
    apply_ui_scale("1.5")
    assert os.environ["QT_SCALE_FACTOR"] == "1.5"
    apply_ui_scale("2")                                   # déjà défini : on n'y touche pas
    assert os.environ["QT_SCALE_FACTOR"] == "1.5"


def test_reglage_echelle(settings):
    assert settings.get("ui.scale") == "auto"
    settings.set("ui.scale", "1.25")
    with pytest.raises(ValueError):
        settings.set("ui.scale", "3.7")


# ── Versions ────────────────────────────────────────────────────────────────

def test_comparaison_des_versions():
    from orvyx.editor.backend.updates import is_newer, parse_version
    assert parse_version("0.2") == (0, 2, 0) and parse_version("1.10.3") == (1, 10, 3)
    assert parse_version("0.3.0rc1") is None and parse_version("n'importe") is None
    assert is_newer("0.10.0", "0.9.5") and is_newer("0.2.1", "0.2.0")
    assert not is_newer("0.2.0", "0.2.0") and not is_newer("0.1.9", "0.2.0")
    assert not is_newer("0.3.0rc1", "0.2.0")              # préversion : ignorée
    assert is_newer("0.2.0", "0.2.0.dev3")                # la stable après sa préversion


# ── Recherche ───────────────────────────────────────────────────────────────

def _reponse(version):
    return json.dumps({"info": {"version": version}}).encode()


def test_rien_sans_le_reglage(settings, monkeypatch):
    from orvyx.editor.backend import updates
    checker = updates.UpdateChecker(settings)
    assert settings.get("updates.check") is False         # désactivé par défaut
    assert not checker.due() and not checker.check() and checker._network is None


def test_une_fois_par_jour(settings):
    from orvyx.editor.backend.updates import UpdateChecker
    settings.set("updates.check", True)
    checker = UpdateChecker(settings)
    assert checker.due()
    settings.set("updates.last_check", int(time.time()))
    assert not checker.due()


def test_nouvelle_version_annoncee_une_fois(settings, monkeypatch):
    import orvyx
    from orvyx.editor.backend.updates import UpdateChecker
    monkeypatch.setattr(orvyx, "__version__", "0.2.0")
    checker = UpdateChecker(settings)
    annonces = []
    checker.available.connect(annonces.append)
    assert checker.handle(_reponse("0.2.0")) is None      # à jour
    assert checker.handle(_reponse("0.3.0")) == "0.3.0"
    assert checker.handle(_reponse("0.3.0")) is None      # déjà annoncée
    assert checker.handle(b"pas du json") is None
    assert annonces == ["0.3.0"] and settings.get("updates.last_check") > 0


def test_message_de_mise_a_jour():
    QApplication.instance() or QApplication([])
    from PySide6.QtWidgets import QWidget
    from orvyx.editor.ui.update_notice import show_update_notice
    fenetre = QWidget()
    msg = show_update_notice(fenetre, "9.9.9")
    assert "9.9.9" in msg.text() and "pip install --upgrade orvyx" in msg.informativeText()
    msg.close()
