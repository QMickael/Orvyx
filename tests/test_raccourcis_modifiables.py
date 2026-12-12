"""Raccourcis clavier modifiables : registre, réglage keys.custom, page des Préférences."""
import pytest

pytest.importorskip("PySide6")

from PySide6.QtGui import QKeySequence  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402


@pytest.fixture
def window(tmp_path, monkeypatch):
    QApplication.instance() or QApplication([])
    from orvyx.editor.app import OrvyxApp
    from orvyx.editor.backend import paths
    from orvyx.editor.ui.main_window import MainWindow
    monkeypatch.setattr(paths, "SETTINGS_FILE", tmp_path / "config" / "settings.json")
    app = OrvyxApp([])
    w = MainWindow(app)
    yield w
    w.play_controller.stop()
    for tab in w.editor_tabs:
        tab.shutdown()
    w.deleteLater()
    app.project_manager.close()


def _texte(action):
    return action.shortcut().toString(QKeySequence.SequenceFormat.PortableText)


def test_toutes_les_actions_sont_inscrites(window):
    from orvyx.editor.backend.shortcuts import ShortcutRegistry
    ids = {e.id for e in ShortcutRegistry.instance().entries()}
    assert "Orvyx/game.play" in ids                                  # commande de la fenêtre
    assert any(i.startswith("SpritEd/") for i in ids)               # barre d'outils
    assert any(i.startswith("SpritEd/menu.") for i in ids)          # menu d'un onglet
    assert ShortcutRegistry.instance().entry("Orvyx/game.play").default == "F5"


def test_le_reglage_change_les_raccourcis(window):
    app, play = window.app, window.app.commands.action("game.play")
    assert _texte(play) == "F5"
    app.settings.set("keys.custom", {"Orvyx/game.play": "Ctrl+R"})
    assert _texte(play) == "Ctrl+R" and "Ctrl+R" in play.toolTip()
    app.settings.set("keys.custom", {"Orvyx/game.play": ""})       # aucun
    assert _texte(play) == ""
    app.settings.set("keys.custom", {})
    assert _texte(play) == "F5"


def test_raccourci_choisi_applique_aux_actions_creees_ensuite(window):
    from orvyx.editor.ui.tabs.sprite_editor.sprite_editor_tab import SpriteEditorTab
    window.app.settings.set("keys.custom", {"SpritEd/zoom.fit": "Ctrl+Alt+F"})
    tab = SpriteEditorTab(window.app)
    try:
        assert _texte(tab._toolbar.action("zoom.fit")) == "Ctrl+Alt+F"
    finally:
        tab.shutdown()


def test_conflits(window):
    from orvyx.editor.backend.shortcuts import ShortcutRegistry
    reg = ShortcutRegistry.instance()
    assert reg.conflicts({}) == {}                                   # d'origine : aucun signalé
    conflits = reg.conflicts({"Orvyx/game.play": "Ctrl+Alt+S"})      # = Tout enregistrer
    assert "Orvyx/app.save_all" in conflits["Ctrl+Alt+S"]


def test_page_des_preferences(window):
    from orvyx.editor.ui.dialogs.settings_dialog import OrvyxSettingsDialog
    app = window.app
    dlg = OrvyxSettingsDialog(app, window)
    page = dlg.shortcuts
    assert page is not None and "keys" in dlg.sections
    page.select("Orvyx/game.play")
    page.key_edit.setKeySequence(QKeySequence("Ctrl+R"))              # l'utilisateur tape
    assert dlg.values()["keys.custom"] == {"Orvyx/game.play": "Ctrl+R"}
    assert page.tree.currentItem().text(1) == QKeySequence("Ctrl+R").toString(
        QKeySequence.SequenceFormat.NativeText)
    page.set_shortcut("Orvyx/app.save_all", "Ctrl+R")
    assert page.conflict_label.text()                                 # signalé
    page.set_shortcut("Orvyx/app.save_all", "Ctrl+Alt+S")            # = défaut : retiré
    assert "Orvyx/app.save_all" not in page.value()
    page.search.setText("zzzz introuvable")
    assert all(page.tree.topLevelItem(i).isHidden() for i in range(page.tree.topLevelItemCount()))
    dlg._on_save()
    assert app.settings.get("keys.custom") == {"Orvyx/game.play": "Ctrl+R"}
    assert _texte(app.commands.action("game.play")) == "Ctrl+R"
    dlg2 = OrvyxSettingsDialog(app, window)
    dlg2.show_section("keys")
    dlg2.restore_defaults()
    assert dlg2.values()["keys.custom"] == {}
