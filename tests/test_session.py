"""Ticket 2.3 : session (fermer / rouvrir l'éditeur) et modifications non enregistrées."""
import json

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QByteArray, Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from orvyx.core.scene import EntityData, SceneDocument  # noqa: E402
from orvyx.core.sprite import SpriteDocument  # noqa: E402
from orvyx.core.tilemap import TilemapDocument  # noqa: E402
from orvyx.editor.backend.session import SessionManager, decode_bytes, encode_bytes  # noqa: E402


# ══════════════════════════════════════════════════════════════════════════════
#  SessionManager
# ══════════════════════════════════════════════════════════════════════════════

@pytest.fixture
def fichiers(tmp_path):
    return tmp_path / "session.json", tmp_path / "coded_session.json"


def test_session_vide(fichiers):
    s = SessionManager(*fichiers)
    assert s.get("window") == {}
    assert s.sections() == []


def test_aller_retour(fichiers):
    s = SessionManager(*fichiers)
    s.set("window", {"tab": 2, "liste": [1, 2]})
    s.save()
    assert json.loads(fichiers[0].read_text())["version"] == 1
    relu = SessionManager(*fichiers)
    assert relu.get("window") == {"tab": 2, "liste": [1, 2]}


def test_copies(fichiers):
    s = SessionManager(*fichiers)
    data = {"liste": [1]}
    s.set("x", data)
    data["liste"].append(2)
    s.get("x")["liste"].append(3)
    assert s.get("x") == {"liste": [1]}


@pytest.mark.parametrize("contenu", ["{pas du json", "[1, 2]", '"texte"', ""])
def test_fichier_illisible_donne_une_session_vide(fichiers, contenu):
    fichiers[0].write_text(contenu)
    assert SessionManager(*fichiers).sections() == []


def test_section_mal_formee(fichiers):
    fichiers[0].write_text(json.dumps({"window": [1, 2], "editors.coded": "oups"}))
    s = SessionManager(*fichiers)
    assert s.get("window") == {} and s.get("editors.coded") == {}


def test_reprise_de_l_ancienne_session_coded(fichiers):
    fichiers[1].write_text(json.dumps({"root": "/r", "paths": ["/a.py", 3, "/b.py"], "active": 1}))
    s = SessionManager(*fichiers)
    assert s.get("editors.coded") == {
        "root": "/r", "files": [{"path": "/a.py"}, {"path": "/b.py"}], "active": 1}

    s.set("editors.coded", {"files": []})
    s.save()
    assert SessionManager(*fichiers).get("editors.coded") == {"files": []}   # plus reprise


def test_ancienne_session_sans_le_dossier_personnel(fichiers, monkeypatch):
    from pathlib import Path
    monkeypatch.setattr(Path, "home", lambda: Path("/maison"))
    fichiers[1].write_text(json.dumps({"root": "/maison", "paths": []}))
    assert SessionManager(*fichiers).get("editors.coded")["root"] == ""


def test_encodage_des_octets():
    data = QByteArray(b"\x00\x01etat\xff")
    assert decode_bytes(encode_bytes(data)) == data
    assert decode_bytes("pas du base64 !").isEmpty()
    assert decode_bytes(None).isEmpty()


# ══════════════════════════════════════════════════════════════════════════════
#  Fermer / rouvrir l'éditeur
# ══════════════════════════════════════════════════════════════════════════════

@pytest.fixture
def config(tmp_path, monkeypatch):
    """Configuration et session propres à chaque test."""
    QApplication.instance() or QApplication([])
    from orvyx.editor.backend import paths
    monkeypatch.setattr(paths, "SETTINGS_FILE", tmp_path / "config" / "settings.json")
    monkeypatch.setattr(paths, "SESSION_FILE", tmp_path / "config" / "session.json")
    monkeypatch.setattr(paths, "CODED_SESSION_FILE", tmp_path / "config" / "coded_session.json")
    return tmp_path


class _Editeur:
    """Démarre l'éditeur comme main() sans lanceur ; à fermer avec quitter()."""

    def __init__(self):
        from orvyx.editor.app import OrvyxApp
        from orvyx.editor.ui.main_window import MainWindow
        self.app = OrvyxApp([])
        self.app.reopen_last_project()
        self.window = MainWindow(self.app)
        self.ferme = False
        QApplication.processEvents()

    def quitter(self) -> bool:
        self.ferme = self.window.close()
        if self.ferme:
            self.window.deleteLater()
            self.app.project_manager.close()
        return self.ferme


@pytest.fixture
def ouverts():
    editeurs = []
    yield editeurs
    for e in editeurs:                       # fenêtre restée ouverte (test échoué…)
        if not e.ferme:
            for tab in e.window.editor_tabs:
                tab.shutdown()
            e.window.deleteLater()
            e.app.project_manager.close()


def _demarrer(ouverts):
    e = _Editeur()
    ouverts.append(e)
    return e


def test_session_complete_restauree(config, ouverts):
    tmp = config
    a, b = tmp / "a.py", tmp / "b.py"
    a.write_text("ligne 1\nligne 2\nligne 3\n")
    b.write_text("x = 1\n" * 200)

    e = _demarrer(ouverts)
    w, pm = e.window, e.app.project_manager
    racine = pm.create("Jeu", str(tmp / "jeux"), 320, 240, "Platformer")
    autre = racine / "scenes" / "autre.scene"
    SceneDocument.blank("autre").save(autre)
    w.scene_editor_tab._load_scene(str(autre))

    coded = w.code_editor_tab
    coded.set_root(str(tmp))
    coded._open_file(str(a))
    coded._open_file(str(b))
    cur = coded._tabs[0].editor.textCursor()
    cur.setPosition(10)
    coded._tabs[0].editor.setTextCursor(cur)
    coded.docs.activate(0)

    carte = racine / "maps" / "niveau.tmj"           # les fichiers du projet reviennent avec lui
    doc = TilemapDocument(8, 8)
    doc.save(carte)
    w.tilemap_editor_tab._load_doc(TilemapDocument.load(carte))

    image = racine / "assets" / "perso.png"
    SpriteDocument.blank(8, 8).composite(0).save(image)
    assert w.sprite_editor_tab._load_image(str(image))

    scened = w.scene_editor_tab
    scened._inspector.hide()                       # panneau fermé
    scened._toolbar.action("view.snap").trigger()  # magnétisme activé
    w.tab_bar.setCurrentIndex(3)
    assert e.quitter()

    # ── Réouverture ──
    e2 = _demarrer(ouverts)
    w2 = e2.window
    assert e2.app.project_manager.root == racine
    assert w2.tab_bar.currentIndex() == 3
    assert w2.scene_editor_tab._scene_path == str(autre)
    assert w2.scene_editor_tab._inspector.isHidden()
    assert w2.scene_editor_tab.view_options()["view.snap"] is True
    assert w2.scene_editor_tab._canvas._snap_to_grid

    coded2 = w2.code_editor_tab
    assert [t.path for t in coded2._tabs] == [str(a), str(b)]
    assert coded2._current_index() == 0
    assert coded2._tabs[0].editor.textCursor().position() == 10
    assert coded2.fs_model.rootPath() == str(tmp)

    assert w2.tilemap_editor_tab._doc.path == carte
    assert w2.sprite_editor_tab._current_path == str(image)
    assert e2.quitter()


def test_fichiers_disparus_ignores(config, ouverts):
    tmp = config
    a = tmp / "a.py"
    a.write_text("x\n")
    e = _demarrer(ouverts)
    e.window.code_editor_tab._open_file(str(a))
    assert e.quitter()
    a.unlink()

    e2 = _demarrer(ouverts)
    assert e2.window.code_editor_tab._tabs == []
    assert e2.quitter()


def test_defilement_restaure(config, ouverts):
    tmp = config
    long = tmp / "long.py"
    long.write_text("".join(f"ligne_{i} = {i}\n" for i in range(500)))
    e = _demarrer(ouverts)
    e.window.show()
    coded = e.window.code_editor_tab
    e.window.tab_bar.setCurrentIndex(3)
    coded._open_file(str(long))
    QApplication.processEvents()
    barre = coded._tabs[0].editor.verticalScrollBar()
    barre.setValue(200)
    assert e.quitter()

    e2 = _demarrer(ouverts)
    e2.window.show()
    QApplication.processEvents()
    assert e2.window.code_editor_tab._tabs[0].editor.verticalScrollBar().value() == 200
    assert e2.quitter()


def test_session_abimee_ne_bloque_pas_le_demarrage(config, ouverts):
    from orvyx.editor.backend import paths
    paths.SESSION_FILE.parent.mkdir(parents=True, exist_ok=True)
    paths.SESSION_FILE.write_text(json.dumps({
        "window": {"geometry": "%%%", "state": 12, "tab": 99, "maximized": "oui"},
        "project": {"path": 3},
        "editors.coded": {"files": [3, {"path": None}, "x"], "active": "z", "splitters": "y"},
        "editors.scened": {"scene": ["liste"]},
        "editors.tilemaped": {"map": "/introuvable.tmj"},
        "editors.sprited": {"image": 5},
    }))
    e = _demarrer(ouverts)
    assert e.window.code_editor_tab._tabs == []
    assert not e.app.project_manager.is_open
    assert e.quitter()


def test_fenetre_non_maximisee(config, ouverts):
    e = _demarrer(ouverts)
    assert e.window.windowState() & Qt.WindowState.WindowMaximized   # premier lancement
    e.window.setWindowState(Qt.WindowState.WindowNoState)
    assert e.quitter()

    e2 = _demarrer(ouverts)
    assert not e2.window.windowState() & Qt.WindowState.WindowMaximized
    assert e2.quitter()


def test_scene_hors_du_projet_ignoree(config, ouverts):
    tmp = config
    e = _demarrer(ouverts)
    racine = e.app.project_manager.create("Jeu", str(tmp / "jeux"), 320, 240, "Empty")
    ailleurs = tmp / "ailleurs.scene"
    SceneDocument.blank("ailleurs").save(ailleurs)
    e.window.scene_editor_tab._load_scene(str(ailleurs))
    assert e.quitter()

    e2 = _demarrer(ouverts)
    assert e2.window.scene_editor_tab._scene_path == str(racine / "scenes" / "main.scene")
    assert e2.quitter()


# ══════════════════════════════════════════════════════════════════════════════
#  Modifications non enregistrées
# ══════════════════════════════════════════════════════════════════════════════

def test_scene_modifiee():
    doc = SceneDocument.from_template("Platformer")
    assert not doc.modified
    doc.push_undo()
    doc.entities.append(EntityData.create("X"))
    assert doc.modified
    doc.undo()
    assert not doc.modified                       # retour à l'état enregistré


def test_scene_enregistree_puis_relue(tmp_path):
    doc = SceneDocument.blank()
    doc.entities.append(EntityData.create("X"))
    assert doc.modified
    doc.save(tmp_path / "s.scene")
    assert not doc.modified
    assert not SceneDocument.load(tmp_path / "s.scene").modified


def test_sprite_modifie(tmp_path):
    doc = SpriteDocument.blank(4, 4)
    assert not doc.modified
    doc.set_pixel(0, 0, 1, 1, (255, 0, 0, 255))
    assert doc.modified
    doc.set_pixel(0, 0, 1, 1, (0, 0, 0, 0))
    assert not doc.modified                       # pixel remis à l'identique
    doc.layers[0].visible = False
    assert doc.modified
    doc.save_orvyx(tmp_path / "s.osprite")
    assert not doc.modified
    assert not SpriteDocument.load_orvyx(tmp_path / "s.osprite").modified


@pytest.fixture
def editeur(config, ouverts):
    return _demarrer(ouverts)


def _repondre(monkeypatch, tab, reponse):
    questions = []
    monkeypatch.setattr(tab, "ask_save_changes", lambda nom: questions.append(nom) or reponse)
    return questions


def _modifier_scene(tab):
    tab._doc.push_undo()
    tab._doc.entities.append(EntityData.create("Nouveau"))


def test_quitter_avec_une_scene_modifiee(editeur, monkeypatch, config):
    pm = editeur.app.project_manager
    racine = pm.create("Jeu", str(config / "jeux"), 320, 240, "Empty")
    scene = editeur.window.scene_editor_tab
    _modifier_scene(scene)

    questions = _repondre(monkeypatch, scene, "cancel")
    assert not editeur.window.close()                    # fermeture annulée
    assert questions == ["main"]

    _repondre(monkeypatch, scene, "save")
    assert editeur.quitter()
    enregistree = json.loads((racine / "scenes" / "main.scene").read_text())
    assert [e["name"] for e in enregistree["entities"]] == ["Nouveau"]


def test_ignorer_ne_sauve_pas(editeur, monkeypatch, config):
    racine = editeur.app.project_manager.create("Jeu", str(config / "jeux"), 320, 240, "Empty")
    _modifier_scene(editeur.window.scene_editor_tab)
    _repondre(monkeypatch, editeur.window.scene_editor_tab, "discard")
    assert editeur.quitter()
    assert json.loads((racine / "scenes" / "main.scene").read_text())["entities"] == []


def test_changer_de_projet_demande(editeur, monkeypatch, config):
    pm = editeur.app.project_manager
    pm.create("Jeu", str(config / "jeux"), 320, 240, "Empty")
    w = editeur.window
    _modifier_scene(w.scene_editor_tab)

    _repondre(monkeypatch, w.scene_editor_tab, "cancel")
    w.commands.run("project.close")
    assert pm.is_open
    monkeypatch.setattr(editeur.app.file_manager, "choose_dir", lambda *a, **k: str(config))
    w.commands.run("project.open")
    assert pm.root == config / "jeux" / "Jeu"

    _repondre(monkeypatch, w.scene_editor_tab, "discard")
    w.commands.run("project.close")
    assert not pm.is_open


def test_scene_non_modifiee_ne_demande_rien(editeur, monkeypatch, config):
    editeur.app.project_manager.create("Jeu", str(config / "jeux"), 320, 240, "Platformer")
    questions = _repondre(monkeypatch, editeur.window.scene_editor_tab, "cancel")
    editeur.window.commands.run("project.close")
    assert questions == []
    assert editeur.quitter()


def test_carte_modifiee(editeur, monkeypatch, config):
    tab = editeur.window.tilemap_editor_tab
    tab._load_doc(TilemapDocument(4, 4))
    tab._doc.add_tile_layer("Sol")
    assert tab._doc.modified

    _repondre(monkeypatch, tab, "save")
    monkeypatch.setattr(editeur.app.file_manager, "save_file", lambda *a, **k: "")
    assert not tab.can_close()                            # « Enregistrer sous » annulé

    cible = config / "carte.tmj"
    monkeypatch.setattr(editeur.app.file_manager, "save_file", lambda *a, **k: str(cible))
    assert tab.can_close()
    assert cible.exists() and not tab._doc.modified

    tab._doc.add_tile_layer("Décor")
    questions = _repondre(monkeypatch, tab, "cancel")
    calls = []
    monkeypatch.setattr(editeur.app.file_manager, "open_file", lambda *a, **k: calls.append(1) or "")
    tab._on_open()
    assert questions == ["carte.tmj"] and calls == []     # Ouvrir… annulé avant le dialogue
    _repondre(monkeypatch, tab, "discard")
    assert editeur.quitter()


def test_sprite_modifie_dans_l_editeur(editeur, monkeypatch, config):
    tab = editeur.window.sprite_editor_tab
    tab._doc.set_pixel(0, 0, 0, 0, (255, 255, 255, 255))
    doc = tab._doc

    _repondre(monkeypatch, tab, "cancel")
    tab._new_sprite()
    assert tab._doc is doc                                # rien remplacé

    cible = config / "sprite.png"
    _repondre(monkeypatch, tab, "save")
    monkeypatch.setattr(editeur.app.file_manager, "save_file", lambda *a, **k: str(cible))
    assert tab.can_close()
    assert cible.exists() and not tab._doc.modified
    assert editeur.quitter()


def test_image_ouverte_non_modifiee(editeur, config):
    image = config / "p.png"
    SpriteDocument.blank(4, 4).composite(0).save(image)
    tab = editeur.window.sprite_editor_tab
    assert tab._load_image(str(image))
    assert not tab._doc.modified
    assert editeur.quitter()


def test_question_traduite(editeur, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    vus = {}

    def capturer(box):
        vus["titre"] = box.windowTitle()
        vus["boutons"] = sorted(b.text() for b in box.buttons())
        return 0
    monkeypatch.setattr(QMessageBox, "exec", capturer)
    editeur.app.set_language("fr")
    try:
        assert editeur.window.scene_editor_tab.ask_save_changes("main") == "cancel"
    finally:
        editeur.app.set_language("en")
    assert vus == {"titre": "Modifications non enregistrées",
                   "boutons": ["Annuler", "Enregistrer", "Ignorer"]}
    assert editeur.quitter()


# ══════════════════════════════════════════════════════════════════════════════
#  SpritEd : conversions d'images (bugs trouvés par les tests de session)
# ══════════════════════════════════════════════════════════════════════════════

@pytest.mark.parametrize("largeur", [1, 3, 5, 16])        # pas de ligne ≠ 4 × largeur possible
def test_qimage_vers_pil(largeur):
    QApplication.instance() or QApplication([])
    from PySide6.QtGui import QColor, QImage
    from orvyx.editor.ui.tabs.sprite_editor.sprite_data import qimage_to_pil
    img = QImage(largeur, 2, QImage.Format.Format_RGB888)  # format à lignes complétées
    img.fill(QColor(10, 20, 30))
    img.setPixelColor(largeur - 1, 1, QColor(200, 100, 50))
    pil = qimage_to_pil(img)
    assert pil.size == (largeur, 2) and pil.mode == "RGBA"
    assert pil.getpixel((0, 0)) == (10, 20, 30, 255)
    assert pil.getpixel((largeur - 1, 1)) == (200, 100, 50, 255)


def test_exports_gif_et_planche(tmp_path):
    QApplication.instance() or QApplication([])
    from PIL import Image
    from orvyx.editor.ui.tabs.sprite_editor.exporter import export_gif, export_spritesheet
    doc = SpriteDocument.blank(4, 4, 2)
    doc.set_pixel(0, 1, 2, 2, (255, 0, 0, 255))
    export_gif(doc, tmp_path / "a.gif")
    export_spritesheet(doc, tmp_path / "a.png")
    assert Image.open(tmp_path / "a.gif").n_frames == 2
    assert Image.open(tmp_path / "a.png").size == (8, 4)


def test_dossier_personnel_par_defaut_non_retenu(config, ouverts):
    """Sans dossier ouvert, la session ne retient pas le dossier personnel :
    le rouvrir relancerait pyright sur tout le dossier personnel."""
    e = _demarrer(ouverts)
    assert e.window.code_editor_tab.session_state()["root"] == ""
    e.window.code_editor_tab.set_root(str(config))
    assert e.window.code_editor_tab.session_state()["root"] == str(config)
    assert e.quitter()
