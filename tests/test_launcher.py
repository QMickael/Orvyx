"""Ticket 2.4 : lanceur de projets, formulaire de création, NewGameDialog."""
import json

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog  # noqa: E402

from orvyx.core.project import TEMPLATES  # noqa: E402
from orvyx.editor.ui.dialogs.new_game_dialog import NewGameDialog  # noqa: E402
from orvyx.editor.ui.launcher import ProjectForm, ProjectLauncher  # noqa: E402
from orvyx.editor.ui.launcher.project_launcher import MISSING_ROLE, PATH_ROLE, format_date  # noqa: E402


@pytest.fixture
def app(tmp_path, monkeypatch):
    """Application neuve, réglages dans tmp_path."""
    QApplication.instance() or QApplication([])
    from orvyx.editor.app import OrvyxApp
    from orvyx.editor.backend import paths
    monkeypatch.setattr(paths, "SETTINGS_FILE", tmp_path / "config" / "settings.json")
    a = OrvyxApp([])
    yield a
    a.project_manager.close()


@pytest.fixture
def projets(app, tmp_path):
    """Trois projets récents, Charlie le plus récent ; Bravo a disparu.
    Clés : "A", "B", "C"."""
    import shutil
    pm = app.project_manager
    racines = {}
    for cle, nom in (("A", "Alpha"), ("B", "Bravo"), ("C", "Charlie")):
        racines[cle] = pm.create(nom, str(tmp_path / "jeux"), 320, 240, "Empty")
        pm.close()
    shutil.rmtree(racines["B"])
    return racines


def _lignes(launcher):
    lst = launcher.recent_list
    return [(lst.item(i).data(PATH_ROLE), lst.item(i).data(MISSING_ROLE), lst.item(i).isHidden())
            for i in range(lst.count())]


def _selectionner(launcher, racine):
    lst = launcher.recent_list
    for i in range(lst.count()):
        if lst.item(i).data(PATH_ROLE).startswith(str(racine)):
            lst.setCurrentRow(i)
            return
    raise AssertionError(racine)


# ══════════════════════════════════════════════════════════════════════════════
#  Projets récents
# ══════════════════════════════════════════════════════════════════════════════

def test_liste_des_projets_recents(app, projets):
    launcher = ProjectLauncher(app)
    assert [(p.split("/")[-1], manquant) for p, manquant, _ in _lignes(launcher)] == [
        ("Charlie.orvyx", False), ("Bravo.orvyx", True), ("Alpha.orvyx", False)]
    assert launcher.selected_path().endswith("Charlie.orvyx")        # le plus récent présélectionné
    assert launcher.open_btn.isEnabled()


def test_projet_disparu_signale_et_pas_ouvrable(app, projets):
    launcher = ProjectLauncher(app)
    _selectionner(launcher, projets["B"])
    assert not launcher.open_btn.isEnabled()
    assert launcher.remove_btn.isEnabled()
    launcher.open_selected()
    assert launcher.result() != QDialog.DialogCode.Accepted
    assert not app.project_manager.is_open
    assert launcher.status_label.isVisibleTo(launcher)
    assert "no longer exists" in launcher.status_label.text()


def test_ouvrir_un_projet_recent(app, projets):
    launcher = ProjectLauncher(app)
    _selectionner(launcher, projets["A"])
    launcher.open_selected()
    assert launcher.result() == QDialog.DialogCode.Accepted
    assert app.project_manager.root == projets["A"]
    assert app.project_manager.recent_projects()[0]["name"] == "Alpha"  # remonté en tête


def test_double_clic_ouvre(app, projets):
    launcher = ProjectLauncher(app)
    _selectionner(launcher, projets["A"])
    launcher.recent_list.itemDoubleClicked.emit(launcher.recent_list.currentItem())
    assert app.project_manager.root == projets["A"]


def test_recherche(app, projets):
    launcher = ProjectLauncher(app)
    launcher.search_input.setText("ALPH")                # insensible à la casse
    assert [cache for *_, cache in _lignes(launcher)] == [True, True, False]
    assert launcher.selected_path().endswith("Alpha.orvyx")  # la sélection suit le filtre

    launcher.search_input.setText("introuvable")
    assert all(cache for *_, cache in _lignes(launcher))
    assert launcher.empty_label.isVisibleTo(launcher)
    assert not launcher.recent_list.isVisibleTo(launcher)
    assert "introuvable" in launcher.empty_label.text()
    assert not launcher.open_btn.isEnabled()

    launcher.search_input.clear()
    assert not any(cache for *_, cache in _lignes(launcher))


def test_retirer_de_la_liste(app, projets):
    launcher = ProjectLauncher(app)
    _selectionner(launcher, projets["B"])
    launcher.remove_selected()
    assert [p.split("/")[-1] for p, *_ in _lignes(launcher)] == ["Charlie.orvyx", "Alpha.orvyx"]
    assert [e["name"] for e in app.project_manager.recent_projects()] == ["Charlie", "Alpha"]
    assert (projets["A"] / "Alpha.orvyx").exists()


def test_liste_vide(app):
    launcher = ProjectLauncher(app)
    assert launcher.recent_list.count() == 0
    assert launcher.empty_label.isVisibleTo(launcher)
    assert not launcher.open_btn.isEnabled() and not launcher.remove_btn.isEnabled()


def test_ouvrir_un_dossier(app, projets, monkeypatch):
    launcher = ProjectLauncher(app)
    monkeypatch.setattr(app.file_manager, "choose_dir", lambda *a, **k: str(projets["A"].parent))
    launcher._browse_project()                           # dossier sans .orvyx
    assert launcher.result() != QDialog.DialogCode.Accepted
    assert launcher.status_label.isVisibleTo(launcher)

    monkeypatch.setattr(app.file_manager, "choose_dir", lambda *a, **k: str(projets["C"]))
    launcher._browse_project()
    assert launcher.result() == QDialog.DialogCode.Accepted
    assert app.project_manager.root == projets["C"]


def test_continuer_sans_projet_au_demarrage(app):
    launcher = ProjectLauncher(app, startup=True)
    launcher._skip()
    assert launcher.result() == QDialog.DialogCode.Accepted
    assert launcher.continued_without_project
    assert not app.project_manager.is_open


def test_fermer_depuis_le_menu(app):
    launcher = ProjectLauncher(app)
    launcher._skip()
    assert launcher.result() == QDialog.DialogCode.Rejected
    assert not launcher.continued_without_project


def test_afficher_au_demarrage(app):
    launcher = ProjectLauncher(app)
    assert launcher.startup_check.isChecked()
    launcher.startup_check.setChecked(False)
    assert app.settings.get("ui.show_launcher") is False
    assert json.loads(app.settings.path.read_text())["ui.show_launcher"] is False


def test_lanceur_ferme_ne_suit_plus_la_liste(app, projets):
    launcher = ProjectLauncher(app)
    launcher._skip()
    app.project_manager.clear_recent()                   # ne doit pas toucher au lanceur fermé
    assert launcher.recent_list.count() == 3


def test_format_date():
    assert format_date("") == ""
    assert format_date("pas une date") == ""
    texte = format_date("2026-11-26T11:19:00")
    assert "26" in texte and "11" in texte and "19" in texte


# ══════════════════════════════════════════════════════════════════════════════
#  Création
# ══════════════════════════════════════════════════════════════════════════════

def _remplir(form, nom, emplacement):
    form.name_input.setText(nom)
    form.path_input.setText(str(emplacement))


def test_creer_un_projet(app, tmp_path):
    launcher = ProjectLauncher(app)
    launcher.show_create()
    assert launcher.pages.currentIndex() == 1
    _remplir(launcher.form, "MonJeu", tmp_path)
    launcher.form.select_template("Platformer")
    launcher.create_project()

    assert launcher.result() == QDialog.DialogCode.Accepted
    pm = app.project_manager
    assert pm.root == tmp_path / "MonJeu"
    assert pm.data["template"] == "Platformer"
    assert pm.data["engine"]["gravity"] is True          # coché par le modèle
    assert pm.recent_projects()[0]["name"] == "MonJeu"


@pytest.mark.parametrize("nom, emplacement, attendu", [
    ("", "x", "Enter a project name."),
    ("a/b", "x", "cannot contain"),
    ("..", "x", "cannot contain"),
    ("Jeu", "", "Choose a location."),
])
def test_creation_refusee(app, tmp_path, nom, emplacement, attendu):
    launcher = ProjectLauncher(app)
    launcher.show_create()
    _remplir(launcher.form, nom, tmp_path / emplacement if emplacement else "")
    launcher.create_project()
    assert launcher.result() != QDialog.DialogCode.Accepted
    assert attendu in launcher.status_label.text()
    assert not app.project_manager.is_open


def test_ne_cree_pas_par_dessus_un_projet_existant(app, tmp_path):
    racine = app.project_manager.create("Jeu", str(tmp_path), 320, 240, "Empty")
    app.project_manager.close()
    avant = (racine / "Jeu.orvyx").read_text()

    launcher = ProjectLauncher(app)
    launcher.show_create()
    _remplir(launcher.form, "Jeu", tmp_path)
    launcher.create_project()
    assert launcher.result() != QDialog.DialogCode.Accepted
    assert "already exists" in launcher.status_label.text()
    assert (racine / "Jeu.orvyx").read_text() == avant

    (tmp_path / "Vide").mkdir()                          # dossier vide : accepté
    _remplir(launcher.form, "Vide", tmp_path)
    assert launcher.form.error() == ""


def test_echec_de_creation_affiche(app, tmp_path, monkeypatch):
    launcher = ProjectLauncher(app)
    launcher.show_create()
    _remplir(launcher.form, "Jeu", tmp_path)

    def plante(**_):
        raise OSError("disque plein")
    monkeypatch.setattr(app.project_manager, "create", plante)
    launcher.create_project()
    assert launcher.result() != QDialog.DialogCode.Accepted
    assert "disque plein" in launcher.status_label.text()


def test_message_efface_quand_on_corrige(app, tmp_path):
    launcher = ProjectLauncher(app)
    launcher.show_create()
    launcher.create_project()
    assert launcher.status_label.isVisibleTo(launcher)
    launcher.form.name_input.setText("J")
    assert not launcher.status_label.isVisibleTo(launcher)


# ══════════════════════════════════════════════════════════════════════════════
#  Formulaire
# ══════════════════════════════════════════════════════════════════════════════

def test_cartes_des_modeles(app):
    form = ProjectForm(app)
    assert list(form.template_cards) == list(TEMPLATES)
    assert form.template == "Empty"
    assert not form.gravity_check.isChecked()
    for modele, gravite in (("Platformer", True), ("Top-down", False), ("RPG", True)):
        form.select_template(modele)
        assert form.template == modele
        assert form.gravity_check.isChecked() is gravite
        assert form.template_description.text()
    assert sum(c.isChecked() for c in form.template_cards.values()) == 1


def test_valeurs_du_formulaire(app, tmp_path):
    form = ProjectForm(app)
    _remplir(form, "  Jeu  ", tmp_path)
    assert form.render_mode.currentData() == "nearest"        # pixel art par défaut
    form.render_mode.setCurrentIndex(form.render_mode.findData("linear"))
    form.fps_select.setCurrentIndex(2)
    for i in range(form.lang_list.count()):              # coche fr et de, décoche en
        item = form.lang_list.item(i)
        code = item.data(Qt.ItemDataRole.UserRole)
        item.setCheckState(Qt.CheckState.Checked if code in ("fr", "de") else Qt.CheckState.Unchecked)
    v = form.values()
    assert (v["name"], v["title"], v["location"]) == ("Jeu", "Jeu", str(tmp_path))
    assert (v["render_mode"], v["fps"]) == ("linear", 120)
    assert (v["languages"], v["default_lang"]) == (["fr", "de"], "fr")
    assert "Jeu" in form.target_label.text()


def test_emplacement_par_defaut(app, tmp_path):
    assert ProjectForm(app).path_input.text() == ""
    app.file_manager.remember("projects", tmp_path)
    assert ProjectForm(app).path_input.text() == str(tmp_path)
    (tmp_path / "projets").mkdir()
    app.settings.set("project.dir", str(tmp_path / "projets"))
    assert ProjectForm(app).path_input.text() == str(tmp_path / "projets")


def test_formulaire_traduit(app):
    app.set_language("fr")
    try:
        form = ProjectForm(app)
        assert form.template_cards["Top-down"].text() == "Vue de dessus"
        assert form.error() == "Saisissez un nom de projet."
    finally:
        app.set_language("en")


# ══════════════════════════════════════════════════════════════════════════════
#  NewGameDialog, MainWindow, démarrage
# ══════════════════════════════════════════════════════════════════════════════

def test_new_game_dialog(app, tmp_path):
    dlg = NewGameDialog(app)
    dlg._on_create()
    assert dlg.result() != QDialog.DialogCode.Accepted
    assert dlg.error_label.isVisibleTo(dlg)
    _remplir(dlg.form, "Jeu", tmp_path)
    assert not dlg.error_label.isVisibleTo(dlg)
    dlg._on_create()
    assert dlg.result() == QDialog.DialogCode.Accepted
    assert dlg.values()["location"] == str(tmp_path)


def test_fenetre_creee_apres_le_lanceur_charge_le_projet(app, tmp_path):
    """Au démarrage, le projet est ouvert avant la fenêtre : ScenEd doit le charger."""
    from orvyx.editor.ui.main_window import MainWindow
    app.project_manager.create("Jeu", str(tmp_path), 320, 240, "Platformer")
    w = MainWindow(app)
    try:
        doc = w.scene_editor_tab._doc
        assert doc is not None
        assert "Player" in [e.name for e in doc.entities]
        assert "project.launcher" in w.actions
    finally:
        for tab in w.editor_tabs:
            tab.shutdown()
        w.deleteLater()


@pytest.mark.parametrize("afficher, resultat, fenetre_attendue", [
    (True, QDialog.DialogCode.Rejected, False),   # lanceur fermé : Orvyx quitte
    (True, QDialog.DialogCode.Accepted, True),
    (False, None, True),                          # option décochée : pas de lanceur
])
def test_demarrage(monkeypatch, tmp_path, afficher, resultat, fenetre_attendue):
    QApplication.instance() or QApplication([])
    from orvyx.editor import main as entree
    from orvyx.editor.backend import paths
    from orvyx.editor.backend.settings import SettingsManager
    monkeypatch.setattr(paths, "SETTINGS_FILE", tmp_path / "settings.json")
    SettingsManager().set("ui.show_launcher", afficher)

    lanceurs, fenetres = [], []
    monkeypatch.setattr(entree.ProjectLauncher, "exec",
                        lambda self: lanceurs.append(self) or resultat)

    class FausseFenetre:
        def __init__(self, app):
            fenetres.append(app)
        def setWindowIcon(self, icon): ...
        def show(self): ...
    monkeypatch.setattr(entree, "MainWindow", FausseFenetre)
    monkeypatch.setattr(entree.OrvyxApp, "exec", lambda self: 0)

    try:
        entree.main()
    except SystemExit:
        pass
    assert len(lanceurs) == (1 if afficher else 0)
    assert bool(fenetres) is fenetre_attendue
