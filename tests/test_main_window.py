"""MainWindow et interface BaseEditorTab (Qt offscreen, config et session isolées)."""
import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QMessageBox  # noqa: E402

from orvyx.editor.ui.tabs.base import BaseEditorTab  # noqa: E402
from orvyx.editor.ui.tabs.code_editor.code_editor_tab import CodeEditorTab  # noqa: E402


@pytest.fixture(scope="module")
def app():
    # Configuration utilisateur isolée par tests/conftest.py
    from orvyx.editor.app import OrvyxApp
    return OrvyxApp([])


@pytest.fixture
def window(app):
    from orvyx.editor.ui.main_window import MainWindow
    w = MainWindow(app)
    yield w
    for tab in w.editor_tabs:
        tab.shutdown()
    w.deleteLater()


def test_tous_les_onglets_implementent_base_editor_tab(window):
    assert len(window.editor_tabs) == 7   # ScenEd, TileMapEd, SpritEd, CodEd, LangEd, ScreenEd, LogicEd
    assert all(isinstance(t, BaseEditorTab) for t in window.editor_tabs)


def test_libelles_des_onglets_apres_changement_de_langue(app, window):
    avant = [window.tab_bar.tabText(i) for i in range(window.tab_bar.count())]
    app.set_language("fr")
    app.set_language("en")
    apres = [window.tab_bar.tabText(i) for i in range(window.tab_bar.count())]
    assert apres == avant
    assert not any(t.startswith("tab.") for t in apres)   # pas de clé i18n brute


def _fichier_modifie(window, tmp_path):
    fichier = tmp_path / "script.py"
    fichier.write_text("x = 1\n", encoding="utf-8")
    coded = window.code_editor_tab
    coded._open_file(str(fichier))
    coded._tabs[-1].editor.insertPlainText("# modif\n")
    assert coded._tabs[-1].editor.document().isModified()
    return fichier


def _repondre(monkeypatch, role):
    """Simule le clic sur le bouton de rôle `role` dans la boîte « non enregistré »."""
    monkeypatch.setattr(QMessageBox, "exec", lambda self: 0)
    monkeypatch.setattr(QMessageBox, "clickedButton",
                        lambda self: next(b for b in self.buttons() if self.buttonRole(b) == role))


def test_fermeture_annulee_si_fichier_non_enregistre(window, tmp_path, monkeypatch):
    _fichier_modifie(window, tmp_path)
    _repondre(monkeypatch, QMessageBox.ButtonRole.RejectRole)    # « Annuler »

    window.show()
    assert window.close() is False          # la fenêtre reste ouverte
    assert len(window.code_editor_tab._tabs) == 1


def test_fermeture_avec_enregistrement(window, tmp_path, monkeypatch):
    fichier = _fichier_modifie(window, tmp_path)
    _repondre(monkeypatch, QMessageBox.ButtonRole.AcceptRole)    # « Enregistrer »

    window.show()
    assert window.close() is True
    assert "# modif" in fichier.read_text(encoding="utf-8")


def _tab(window, cls):
    return next(t for t in window.editor_tabs if isinstance(t, cls))


def test_tilemap_nouvelle_carte_puis_redimensionner(window, monkeypatch):
    """Régression : ResizeMapDialog recevait un argument en trop (TypeError)."""
    from PySide6.QtWidgets import QDialog
    from orvyx.editor.ui.tabs.tilemap_editor import tilemap_editor_tab as tm
    tab = _tab(window, tm.TilemapEditorTab)
    monkeypatch.setattr(tm.NewMapDialog, "exec", lambda self: QDialog.DialogCode.Accepted)
    tab._on_new_map()
    w, h = tab._doc.width, tab._doc.height
    monkeypatch.setattr(tm.ResizeMapDialog, "exec", lambda self: QDialog.DialogCode.Accepted)
    monkeypatch.setattr(tm.ResizeMapDialog, "get_data", lambda self: (w + 2, h + 1))
    tab._on_resize_map()
    assert (tab._doc.width, tab._doc.height) == (w + 2, h + 1)


def test_coded_dialogues_arborescence_suivent_la_langue(app, window, tmp_path, monkeypatch):
    """Régression : les gardes hasattr(i18n, "t") figeaient ces textes en français."""
    from PySide6.QtWidgets import QInputDialog
    tab = _tab(window, CodeEditorTab)
    (tmp_path / "x.py").touch()
    vus = []
    monkeypatch.setattr(QMessageBox, "question",
                        lambda *a, **k: vus.append(a[1:3]) or QMessageBox.StandardButton.No)
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: vus.append(a[1:3]))
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("x.py", True))
    try:
        for lang, attendu in [("en", ('Delete the file "x.py"?', '"x.py" already exists.')),
                              ("fr", ("Supprimer le fichier « x.py » ?", "« x.py » existe déjà."))]:
            app.set_language(lang)
            vus.clear()
            tab._file_actions.delete(str(tmp_path / "x.py"))
            tab._file_actions.new_file(str(tmp_path))
            assert [v[1] for v in vus] == list(attendu)
    finally:
        app.set_language("fr")


def test_changement_de_theme_relaye_aux_editeurs(app, window, monkeypatch):
    """app.set_theme passe par ThemeManager, qui prévient les 4 éditeurs."""
    recus = []
    for tab in window.editor_tabs:
        monkeypatch.setattr(tab, "apply_theme", lambda name, t=tab: recus.append((t, name)))
    # Les slots sont connectés à la création : on reconnecte vers les espions.
    for tab in window.editor_tabs:
        app.signals.theme_changed.connect(tab.apply_theme)
    try:
        app.set_theme("light")
        assert app.current_theme == app.theme.name == "github_light"
        assert {t for t, n in recus if n == "github_light"} == set(window.editor_tabs)
    finally:
        for tab in window.editor_tabs:
            app.signals.theme_changed.disconnect(tab.apply_theme)
        app.set_theme("dracula")


# ── Dialogues de fichiers : tous passent par app.file_manager (ticket 2.2) ────

class _FileManagerEspion:
    """Note chaque dialogue demandé et répond « annulé »."""
    def __init__(self):
        self.appels = []

    def _note(self, methode, kind):
        self.appels.append((methode, kind))
        return ""

    def open_file(self, parent, caption, filter="", *, kind="default", start=""):
        return self._note("open", kind)

    def save_file(self, parent, caption, filter="", *, kind="default", name=""):
        return self._note("save", kind)

    def choose_dir(self, parent, caption, *, kind="default", start=""):
        return self._note("dir", kind)


def test_les_dialogues_de_fichiers_passent_par_le_file_manager(app, window, tmp_path, monkeypatch):
    from orvyx.core.tilemap import TilemapDocument
    espion = _FileManagerEspion()
    monkeypatch.setattr(app, "file_manager", espion)
    app.project_manager.create("Jeu", str(tmp_path), 320, 240, "Empty")
    try:
        tilemap = window.tilemap_editor_tab
        tilemap._load_doc(TilemapDocument(10, 10))
        sprite = window.sprite_editor_tab
        coded = window.code_editor_tab

        for slot in (lambda: window.commands.run("project.open"),
                     window.scene_editor_tab._on_open_scene,
                     tilemap._on_open, tilemap._on_save_as,
                     tilemap._on_export_json, tilemap._on_export_png,
                     tilemap._tileset_panel._on_add_tileset,
                     sprite._open_sprite, sprite._save_sprite, sprite._on_export_gif,
                     coded._on_open_file, coded._on_open_folder):
            slot()
    finally:
        app.project_manager.close()

    assert espion.appels == [
        ("dir", "project"),
        ("open", "scene"),
        ("open", "tilemap"), ("save", "tilemap"),
        ("save", "export"), ("save", "export"),
        ("open", "tileset"),
        ("open", "sprite"), ("save", "sprite"), ("save", "export"),
        ("open", "code"), ("dir", "code.folder"),
    ]
