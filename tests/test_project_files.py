"""Ticket 2.2 : écriture atomique, projets récents, FileManager."""
import json
import os
import stat

import pytest

from orvyx.core.fileio import atomic_write_json, atomic_write_text

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication, QFileDialog  # noqa: E402

from orvyx.editor.backend.file_manager import FileManager  # noqa: E402
from orvyx.editor.backend.project_manager import ProjectManager  # noqa: E402
from orvyx.editor.backend.settings import MAX_RECENT_PROJECTS, SettingsManager  # noqa: E402


def _plante(*a, **k):
    raise OSError("disque plein")


# ══════════════════════════════════════════════════════════════════════════════
#  Écriture atomique
# ══════════════════════════════════════════════════════════════════════════════

def test_ecrit_le_texte(tmp_path):
    f = tmp_path / "a.txt"
    atomic_write_text(f, "été\n")
    assert f.read_text(encoding="utf-8") == "été\n"
    atomic_write_text(f, "hiver")
    assert f.read_text(encoding="utf-8") == "hiver"
    assert [p.name for p in tmp_path.iterdir()] == ["a.txt"]


def test_json_identique_a_json_dump(tmp_path):
    data = {"nom": "Jeu", "liste": [1, 2], "imbriqué": {"é": True}}
    f = tmp_path / "a.json"
    atomic_write_json(f, data)
    assert f.read_text(encoding="utf-8") == json.dumps(data, indent=2, ensure_ascii=False)


def test_echec_en_cours_garde_l_ancien_fichier(tmp_path, monkeypatch):
    f = tmp_path / "a.txt"
    f.write_text("ancien")
    monkeypatch.setattr("orvyx.core.fileio.os.fsync", _plante)
    with pytest.raises(OSError):
        atomic_write_text(f, "nouveau")
    assert f.read_text() == "ancien"
    assert [p.name for p in tmp_path.iterdir()] == ["a.txt"]


def test_json_non_serialisable_ne_touche_pas_au_fichier(tmp_path):
    f = tmp_path / "a.json"
    f.write_text("{}")
    with pytest.raises(TypeError):
        atomic_write_json(f, {"x": object()})
    assert f.read_text() == "{}"
    assert [p.name for p in tmp_path.iterdir()] == ["a.json"]


@pytest.mark.skipif(os.name != "posix", reason="permissions POSIX")
def test_permissions_conservees(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("x")
    f.chmod(0o640)
    atomic_write_text(f, "y")
    assert stat.S_IMODE(f.stat().st_mode) == 0o640


@pytest.mark.skipif(os.name != "posix", reason="permissions POSIX")
def test_nouveau_fichier_suit_le_umask(tmp_path):
    reference = tmp_path / "ref.txt"
    reference.write_text("x")                       # comme open(path, "w")
    f = tmp_path / "a.txt"
    atomic_write_text(f, "x")
    assert stat.S_IMODE(f.stat().st_mode) == stat.S_IMODE(reference.stat().st_mode)


@pytest.mark.skipif(os.name != "posix", reason="liens symboliques POSIX")
def test_lien_symbolique_conserve(tmp_path):
    cible = tmp_path / "vrai.txt"
    cible.write_text("ancien")
    lien = tmp_path / "lien.txt"
    lien.symlink_to(cible)
    atomic_write_text(lien, "nouveau")
    assert lien.is_symlink()
    assert cible.read_text() == "nouveau"


def test_sauvegardes_du_noyau_sont_atomiques(tmp_path, monkeypatch):
    """Projet et scène : une écriture ratée laisse le fichier précédent intact."""
    from orvyx.core import project as core_project
    root, data = core_project.create_project("Jeu", tmp_path)
    manifeste = root / "Jeu.orvyx"
    scene = root / core_project.MAIN_SCENE
    avant = manifeste.read_text(), scene.read_text()

    from orvyx.core.scene import SceneDocument
    doc = SceneDocument.load(scene)
    monkeypatch.setattr("orvyx.core.fileio.os.fsync", _plante)
    with pytest.raises(OSError):
        core_project.write_project(manifeste, {**data, "name": "Autre"})
    with pytest.raises(OSError):
        doc.save(scene)
    assert (manifeste.read_text(), scene.read_text()) == avant


# ══════════════════════════════════════════════════════════════════════════════
#  Réglages liste / dictionnaire
# ══════════════════════════════════════════════════════════════════════════════

@pytest.fixture
def settings(tmp_path):
    return SettingsManager(tmp_path / "config" / "settings.json")


def test_get_renvoie_une_copie(settings):
    settings.get("project.recent").append({"path": "/x"})
    settings.get("files.last_dirs")["scene"] = "/x"
    assert settings.get("project.recent") == []
    assert settings.get("files.last_dirs") == {}
    assert settings.default("project.recent") == []


def test_set_avec_la_valeur_modifiee_est_detecte(settings):
    dirs = settings.get("files.last_dirs")
    dirs["scene"] = "/tmp"
    assert settings.update({"files.last_dirs": dirs}) == ["files.last_dirs"]
    dirs["scene"] = "/ailleurs"                      # l'appelant garde sa copie
    assert settings.get("files.last_dirs") == {"scene": "/tmp"}


def test_projets_recents_mal_formes_filtres_a_la_lecture(tmp_path):
    f = tmp_path / "settings.json"
    bons = [{"path": f"/p{i}.orvyx", "name": f"P{i}", "opened": ""} for i in range(30)]
    f.write_text(json.dumps({"version": 2, "project.recent": [
        "pas un dict", {"name": "sans chemin"}, {"path": 3}, {"path": ""},
        {"path": "/a.orvyx", "name": 5}, {"path": "/a.orvyx", "name": "doublon"},
        *bons,
    ], "files.last_dirs": {"scene": "/s", "vide": "", "nombre": 3}}))
    s = SettingsManager(f)
    recent = s.get("project.recent")
    assert recent[0] == {"path": "/a.orvyx", "name": "", "opened": ""}
    assert len(recent) == MAX_RECENT_PROJECTS
    assert s.get("files.last_dirs") == {"scene": "/s"}


def test_mauvais_type_refuse(settings):
    with pytest.raises(ValueError):
        settings.set("project.recent", {"path": "/x"})
    with pytest.raises(ValueError):
        settings.set("files.last_dirs", ["/x"])


# ══════════════════════════════════════════════════════════════════════════════
#  Projets récents
# ══════════════════════════════════════════════════════════════════════════════

@pytest.fixture
def pm(qapp, settings):
    return ProjectManager(settings)


def _chemins(pm):
    return [e["path"] for e in pm.recent_projects()]


def test_creer_et_ouvrir_remplissent_la_liste(pm, tmp_path):
    a = pm.create("A", str(tmp_path), 320, 240, "Empty")
    b = pm.create("B", str(tmp_path), 320, 240, "Empty")
    assert _chemins(pm) == [str(b / "B.orvyx"), str(a / "A.orvyx")]
    assert pm.recent_projects()[0]["name"] == "B"
    assert pm.recent_projects()[0]["opened"]          # date ISO

    pm.close()
    assert pm.open(str(a))                            # rouvert : remonte en tête, sans doublon
    assert _chemins(pm) == [str(a / "A.orvyx"), str(b / "B.orvyx")]


def test_ouverture_echouee_n_ajoute_rien(pm, tmp_path):
    assert not pm.open(str(tmp_path))
    assert pm.recent_projects() == []


def test_enregistrer_met_a_jour_le_nom(pm, tmp_path):
    root = pm.create("Jeu", str(tmp_path), 320, 240, "Empty")
    pm.data["name"] = "Renommé"
    pm.save()
    assert pm.recent_projects() == [
        {"path": str(root / "Jeu.orvyx"), "name": "Renommé",
         "opened": pm.recent_projects()[0]["opened"]}]


def test_retirer_et_vider(pm, tmp_path):
    signaux = []
    pm.recent_changed.connect(lambda: signaux.append(1))
    a = pm.create("A", str(tmp_path), 320, 240, "Empty")
    pm.create("B", str(tmp_path), 320, 240, "Empty")
    assert len(signaux) == 2

    assert pm.remove_recent(a / "A.orvyx")
    assert not pm.remove_recent(a / "A.orvyx")        # déjà retiré : rien
    assert [e["name"] for e in pm.recent_projects()] == ["B"]
    assert (a / "A.orvyx").exists()                    # le projet n'est pas touché

    pm.clear_recent()
    pm.clear_recent()
    assert pm.recent_projects() == []
    assert len(signaux) == 4


def test_la_liste_survit_au_redemarrage(qapp, settings, tmp_path):
    root = ProjectManager(settings).create("Jeu", str(tmp_path), 320, 240, "Empty")
    relu = ProjectManager(SettingsManager(settings.path))
    assert _chemins(relu) == [str(root / "Jeu.orvyx")]


def test_sans_reglages_pas_de_liste(qapp, tmp_path):
    pm = ProjectManager()
    pm.create("Jeu", str(tmp_path), 320, 240, "Empty")
    assert pm.recent_projects() == []
    assert not pm.remove_recent(tmp_path / "Jeu" / "Jeu.orvyx")


# ══════════════════════════════════════════════════════════════════════════════
#  FileManager
# ══════════════════════════════════════════════════════════════════════════════

@pytest.fixture
def fm(pm, settings):
    return FileManager(settings, pm)


@pytest.fixture
def dialogue(monkeypatch):
    """Remplace les dialogues Qt : note le dossier de départ, renvoie `reponse`."""
    appels = {"reponse": ""}

    def faux(nom):
        def f(parent, caption, start="", filter=""):
            appels.update(nom=nom, caption=caption, start=start, filter=filter)
            r = appels["reponse"]
            return r if nom == "dir" else (r, "")
        return staticmethod(f)

    monkeypatch.setattr(QFileDialog, "getOpenFileName", faux("open"))
    monkeypatch.setattr(QFileDialog, "getSaveFileName", faux("save"))
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", faux("dir"))
    return appels


def test_depart_par_defaut_dossier_personnel(fm, monkeypatch, tmp_path):
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path / "maison")
    assert fm.start_dir("scene") == str(tmp_path / "maison")


def test_depart_dossier_des_projets(fm, settings, tmp_path):
    settings.set("project.dir", str(tmp_path))
    assert fm.start_dir("scene") == str(tmp_path)
    settings.set("project.dir", str(tmp_path / "disparu"))
    assert fm.start_dir("scene") != str(tmp_path / "disparu")


def test_depart_projet_ouvert(fm, pm, settings, tmp_path):
    settings.set("project.dir", str(tmp_path))
    root = pm.create("Jeu", str(tmp_path), 320, 240, "Empty")
    assert fm.start_dir("scene") == str(root)


def test_dernier_dossier_retenu_par_type(fm, dialogue, tmp_path):
    (tmp_path / "cartes").mkdir()
    dialogue["reponse"] = str(tmp_path / "cartes" / "niveau.tmj")
    assert fm.open_file(None, "Ouvrir", "Tiled (*.tmj)", kind="tilemap") == dialogue["reponse"]
    assert dialogue["filter"] == "Tiled (*.tmj)"

    assert fm.start_dir("tilemap") == str(tmp_path / "cartes")
    assert fm.start_dir("sprite") != str(tmp_path / "cartes")    # autre type


def test_annuler_ne_retient_rien(fm, dialogue, settings):
    dialogue["reponse"] = ""
    assert fm.open_file(None, "Ouvrir", kind="scene") == ""
    assert settings.get("files.last_dirs") == {}


def test_dossier_retenu_hors_du_projet_ignore(fm, pm, settings, tmp_path):
    (tmp_path / "ailleurs").mkdir()
    fm.remember("scene", tmp_path / "ailleurs")
    assert fm.start_dir("scene") == str(tmp_path / "ailleurs")   # aucun projet ouvert

    root = pm.create("Jeu", str(tmp_path), 320, 240, "Empty")
    assert fm.start_dir("scene") == str(root)                   # pas l'autre dossier

    fm.remember("scene", root / "scenes" / "main.scene")
    assert fm.start_dir("scene") == str(root / "scenes")


def test_dossier_retenu_disparu_ignore(fm, tmp_path, monkeypatch):
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    (tmp_path / "temp").mkdir()
    fm.remember("scene", tmp_path / "temp")
    (tmp_path / "temp").rmdir()
    assert fm.start_dir("scene") == str(tmp_path)


def test_enregistrer_propose_le_nom(fm, dialogue, tmp_path):
    fm.remember("scene", tmp_path)
    fm.save_file(None, "Enregistrer", kind="scene", name="main.scene")
    assert dialogue["start"] == str(tmp_path / "main.scene")
    fm.save_file(None, "Enregistrer", kind="scene", name="/chemin/complet.png")
    assert dialogue["start"] == "/chemin/complet.png"


def test_choisir_un_dossier(fm, dialogue, tmp_path):
    dialogue["reponse"] = str(tmp_path)
    assert fm.choose_dir(None, "Dossier", kind="project", start="/depart") == str(tmp_path)
    assert dialogue["start"] == "/depart"
    assert fm.start_dir("project") == str(tmp_path)


def test_les_dossiers_retenus_survivent_au_redemarrage(fm, settings, tmp_path):
    fm.remember("sprite", tmp_path)
    assert FileManager(SettingsManager(settings.path)).start_dir("sprite") == str(tmp_path)


# ══════════════════════════════════════════════════════════════════════════════
#  Application
# ══════════════════════════════════════════════════════════════════════════════

def test_l_application_porte_les_managers(qapp):
    from orvyx.editor.app import OrvyxApp
    from orvyx.editor.ui.main_window import MainWindow
    app = OrvyxApp([])
    assert isinstance(app.project_manager, ProjectManager)   # avant toute fenêtre
    assert isinstance(app.file_manager, FileManager)
    pm = app.project_manager
    w = MainWindow(app)
    try:
        assert app.project_manager is pm
        assert w.play_controller._pm is pm
    finally:
        for tab in w.editor_tabs:
            tab.shutdown()
        w.deleteLater()


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def test_un_projet_ne_se_range_pas_dans_le_projet_ouvert(fm, pm, settings, tmp_path):
    root = pm.create("Jeu", str(tmp_path), 320, 240, "Empty")
    assert fm.start_dir("project") == str(root.parent)            # pas dans le projet ouvert
    fm.remember("project", root / "scenes")                       # un dossier du projet retenu
    assert fm.start_dir("project") == str(root.parent)
    (tmp_path / "jeux").mkdir()
    fm.remember("projects", tmp_path / "jeux")
    assert fm.start_dir("projects") == str(tmp_path / "jeux")


def test_un_sous_projet_n_appartient_pas_au_projet(tmp_path):
    from orvyx.core.project import belongs_to, outside_projects, owning_project
    demo = tmp_path / "demo"
    (demo / "scenes").mkdir(parents=True)
    (demo / "demo.orvyx").write_text("{}")
    (demo / "scenes" / "carte.scene").write_text("{}")
    (demo / "platformer" / "scenes").mkdir(parents=True)
    (demo / "platformer" / "platformer.orvyx").write_text("{}")
    niveau = demo / "platformer" / "scenes" / "level1.scene"
    niveau.write_text("{}")
    assert owning_project(niveau) == (demo / "platformer").resolve()
    assert belongs_to(demo / "scenes" / "carte.scene", demo)
    assert not belongs_to(niveau, demo) and belongs_to(niveau, demo / "platformer")
    assert not belongs_to(tmp_path / "ailleurs.scene", demo)
    assert outside_projects(demo / "platformer" / "scenes") == tmp_path.resolve()
    assert outside_projects(tmp_path) == tmp_path.resolve()
