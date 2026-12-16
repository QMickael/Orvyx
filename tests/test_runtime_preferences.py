"""Moteur, ticket 8.3 : les Options du joueur gardées entre deux lancements."""

import json
import logging

import pyglet
import pytest
from pyglet.window import key
from test_runtime_dialog import _engine, _projet, _tape, _tick

from orvyx.runtime import paths
from orvyx.runtime.engine import Engine
from orvyx.runtime.managers.preferences import SETTINGS_FILE
from orvyx.runtime.project import Project
from orvyx.runtime.window import GameWindow


class FausseFenetre:
    """Juste ce qu'il faut au menu Options pour le plein écran."""

    fullscreen = False

    def set_fullscreen(self, on):
        self.fullscreen = on

    def get_size(self):
        return 320, 240


def _relancer(root):
    """Quitte le jeu et le relance (nouveau moteur, même joueur)."""
    return _engine(root)


def _options(engine):
    _tape(engine, key.DOWN)
    _tape(engine, key.RETURN)                                     # titre → Options


def _fichier(root):
    return Project.load(str(root)).user_dir / SETTINGS_FILE


def test_dossier_du_joueur_hors_du_projet(tmp_path, monkeypatch):
    root = _projet(tmp_path, titre=True)
    project = Project.load(str(root))
    assert project.user_dir.name == "Jeu"
    assert root not in project.user_dir.parents
    monkeypatch.setattr(paths, "USER_DATA_ROOT", None)               # le vrai, sans écrire
    assert paths.game_user_dir('Mon jeu: "épisode" 1/2').name == "Mon jeu_ _épisode_ 1_2"
    assert paths.game_user_dir("...").name == "Orvyx Game"


def test_langue_et_volume_repris_au_lancement_suivant(tmp_path):
    root = _projet(tmp_path, langues=("en", "fr"), titre=True)
    engine = _engine(root)
    _options(engine)
    _tape(engine, key.DOWN)
    _tape(engine, key.RIGHT)                                      # Langue → français
    _tape(engine, key.DOWN)
    for _ in range(3):
        _tape(engine, key.LEFT)                                   # Musique 70 %
    engine.stop()
    assert json.loads(_fichier(root).read_text()) == {
        "version": 1, "language": "fr", "music_volume": 0.7}       # seulement ce qui a changé
    assert not list(root.rglob(SETTINGS_FILE))                    # rien dans le projet

    engine = _relancer(root)
    assert engine.language.current == "fr"
    assert engine.sound.music_volume == pytest.approx(0.7)
    assert engine.sound.sound_volume == 1.0                        # pas touché : défaut
    _tick(engine)
    assert engine.ui.menu_lines[0] == "Nouvelle partie"


def test_ecrit_des_le_changement(tmp_path):
    """Un jeu qui plante après les Options garde quand même les réglages."""
    root = _projet(tmp_path, titre=True)
    engine = _engine(root)
    engine.sound.set_sound_volume(0.4)
    assert json.loads(_fichier(root).read_text())["sound_volume"] == pytest.approx(0.4)


def test_le_manifeste_donne_les_defauts(tmp_path):
    root = _projet(tmp_path, langues=("en", "fr"))
    engine = _engine(root)
    assert not engine.preferences.values and engine.preferences.fullscreen is None
    assert engine.language.current == "en"
    assert not _fichier(root).exists()                             # rien changé, rien écrit


def test_plein_ecran_garde(tmp_path, monkeypatch):
    root = _projet(tmp_path, titre=True)
    engine = _engine(root)
    engine.window = FausseFenetre()
    _options(engine)
    _tape(engine, key.RETURN)                                     # Plein écran : oui
    assert engine.window.fullscreen
    engine.window = None
    engine.stop()
    assert json.loads(_fichier(root).read_text())["fullscreen"] is True

    ouvertures = []
    monkeypatch.setattr(pyglet.window.Window, "__init__",
                        lambda self, **kw: ouvertures.append(("fenêtre", kw.get("fullscreen"))))
    monkeypatch.setattr(pyglet.window.Window, "set_fullscreen",
                        lambda self, on=True, **kw: ouvertures.append(("plein écran", on, kw)))
    monkeypatch.setattr(GameWindow, "_fit_camera", lambda self: None)
    for choix in (None, False):
        GameWindow(Engine(Project.load(str(root))), fullscreen=choix)
    # Ouverte en fenêtre puis passée en plein écran, sans taille : l'écran
    # garde sa résolution. Le choix explicite est prioritaire.
    assert ouvertures == [("fenêtre", None), ("plein écran", True, {}), ("fenêtre", None)]


@pytest.mark.parametrize("contenu", [
    "{pas du json",
    "[1, 2, 3]",
    "",
    json.dumps({"language": 3, "music_volume": "fort", "fullscreen": "oui"}),
])
def test_fichier_illisible_n_empeche_pas_de_demarrer(tmp_path, caplog, contenu):
    root = _projet(tmp_path, langues=("en", "fr"), titre=True)
    _fichier(root).parent.mkdir(parents=True, exist_ok=True)
    _fichier(root).write_text(contenu)
    with caplog.at_level(logging.WARNING):
        engine = _engine(root)
    assert engine.running and engine.language.current == "en"
    assert engine.sound.music_volume == 1.0
    assert "glage" in caplog.text                                  # « Réglage(s) du joueur… »
    engine.sound.set_music_volume(0.5)                             # le fichier est réparé
    assert json.loads(_fichier(root).read_text()) == {"version": 1, "music_volume": 0.5}


def test_valeurs_partielles_et_langue_disparue(tmp_path):
    root = _projet(tmp_path, langues=("en", "fr"))
    _fichier(root).parent.mkdir(parents=True)
    _fichier(root).write_text(json.dumps(
        {"language": "de", "music_volume": 7, "sound_volume": 0.25, "inconnu": 1}))
    engine = _engine(root)
    assert engine.language.current == "en"                         # allemand retiré du jeu
    assert engine.sound.music_volume == 1.0                        # borné
    assert engine.sound.sound_volume == 0.25


def test_dossier_en_lecture_seule(tmp_path, monkeypatch, caplog):
    bloque = tmp_path / "bloque"
    bloque.write_text("un fichier, pas un dossier")
    monkeypatch.setattr(paths, "USER_DATA_ROOT", bloque)
    engine = _engine(_projet(tmp_path, titre=True))
    with caplog.at_level(logging.WARNING):
        engine.sound.set_music_volume(0.3)                        # écriture impossible
    assert engine.sound.music_volume == pytest.approx(0.3) and engine.running
    assert "Impossible d'écrire" in caplog.text


def test_oublier_les_reglages(tmp_path):
    root = _projet(tmp_path, titre=True)
    engine = _engine(root)
    engine.sound.set_music_volume(0.2)
    engine.preferences.reset()
    assert not _fichier(root).exists()
    assert _relancer(root).sound.music_volume == 1.0


def test_capture_ignore_les_reglages(tmp_path):
    from orvyx.runtime import capture
    root = _projet(tmp_path, langues=("en", "fr"), titre=True)
    _fichier(root).parent.mkdir(parents=True)
    _fichier(root).write_text(json.dumps({"language": "fr", "fullscreen": True}))
    vus = []
    try:
        capture.capture(root, tmp_path / "image.png", 0.05,
                        actions={0: lambda e: vus.append(e.language.current)})
    except RuntimeError as e:
        pytest.skip(str(e))
    assert vus == ["en"]
    assert json.loads(_fichier(root).read_text()) == {"language": "fr", "fullscreen": True}
