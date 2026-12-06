"""Moteur, ticket 8.4 : sauvegarde et reprise de la partie."""

import json
import logging
import shutil
from pathlib import Path

import pytest
from pyglet.window import key
from test_degats_contact import _fin_du_fondu
from test_runtime_dialog import _engine, _projet, _tape, _tick

from orvyx.runtime.managers.saves import VERSION
from orvyx.runtime.project import Project
from orvyx.runtime.tree import translate

DEMO = Path.home() / "Bureau" / "demo_rpg"


def _sauvegarde(root):
    return Project.load(str(root)).user_dir / "saves" / "partie.json"


def _entite(engine, nom):
    return next(e for e in engine.scene.all_entities() if e.name == nom)


def _heros(engine):
    return engine.entities.player.entity


def _aller(engine, x, y):
    heros = _heros(engine)
    translate(heros, x - heros.x, y - heros.y)
    _tick(engine, 2)


def _parler(engine, nom):
    """Va à côté de ``nom``, lui parle et lit tout le dialogue."""
    cible = _entite(engine, nom)
    _aller(engine, cible.x, cible.y + 20)
    _tape(engine, key.RETURN)
    assert engine.dialog.current is not None, nom
    for _ in range(40):
        if engine.dialog.current is None:
            break
        _tick(engine, 30)                                         # lettres écrites
        _tape(engine, key.RETURN)
    assert engine.dialog.current is None
    _tick(engine)


def _pause_sauvegarder(engine):
    _tape(engine, key.ESCAPE)
    assert engine.ui.menu_lines[1] == "Sauvegarder"
    _tape(engine, key.DOWN)
    _tape(engine, key.RETURN)
    assert engine.ui.menu_lines[1] == "Partie sauvegardée"
    _tape(engine, key.ESCAPE)                                      # retour au jeu


@pytest.fixture
def demo(tmp_path):
    if not (DEMO / "demo_rpg.orvyx").is_file():
        pytest.skip("démo absente (~/Bureau/demo_rpg)")
    root = tmp_path / "demo_rpg"
    shutil.copytree(DEMO, root, ignore=shutil.ignore_patterns("__pycache__"))
    return root


# --- critère d'acceptation : la démo --------------------------------------------------

def test_demo_continuer_puis_nouvelle_partie(demo):
    engine = _engine(demo)
    _tick(engine)
    assert engine.ui.menu_lines[0] == "Nouvelle partie"            # pas encore de sauvegarde
    _tape(engine, key.RETURN)

    garde = _entite(engine, "Garde du pont")
    garde_avant = (garde.x, garde.y)
    _parler(engine, "Ancien")
    _parler(engine, "Garde du pont")
    assert (garde.x, garde.y) != garde_avant                       # il s'est écarté
    _parler(engine, "Coffre")
    assert engine.inventory.has("epee_bois")
    _aller(engine, 520, 120)
    heros_sauve = (_heros(engine).x, _heros(engine).y)
    _pause_sauvegarder(engine)
    garde_sauve = (garde.x, garde.y)                                # jeu en pause : il ne bouge plus
    assert not list(demo.rglob("partie.json"))                     # rien dans le projet
    engine.stop()

    # --- relance : « Continuer » ---
    engine = _engine(demo)
    _tick(engine)
    assert engine.ui.menu_lines[:2] == ["Continuer", "Nouvelle partie"]
    reprise = []
    engine.events.subscribe("game.loaded", lambda _d: reprise.append(
        next((g.x, g.y) for g in engine.scene.all_entities() if g.name == "Garde du pont")))
    _tape(engine, key.RETURN)
    _fin_du_fondu(engine)
    assert engine.screens.names == ["game"]
    assert (_heros(engine).x, _heros(engine).y) == pytest.approx(heros_sauve, abs=0.5)
    assert garde_sauve != pytest.approx(garde_avant)
    assert reprise == [pytest.approx(garde_sauve)]                  # là où il était (10.13)
    assert engine.inventory.contents == {"epee_bois": 1, "potion": 1}
    _parler(engine, "Coffre")                                       # vide : rien de plus
    assert engine.inventory.contents == {"epee_bois": 1, "potion": 1}

    # --- « Nouvelle partie » repart de zéro ---
    _tape(engine, key.ESCAPE)
    for _ in range(5):
        _tape(engine, key.DOWN)
    assert engine.ui.menu_lines[5] == "Menu principal"
    _tape(engine, key.RETURN)
    _tape(engine, key.DOWN)                                         # Continuer → Nouvelle partie
    _tape(engine, key.RETURN)
    _fin_du_fondu(engine)
    assert engine.scripts.game == {}
    garde = _entite(engine, "Garde du pont")
    assert (garde.x, garde.y) == pytest.approx(garde_avant)
    assert (_heros(engine).x, _heros(engine).y) != pytest.approx(heros_sauve, abs=0.5)
    assert _sauvegarde(demo).is_file()                              # la sauvegarde reste


def test_scene_et_sante_sauvegardees(demo):
    engine = _engine(demo)
    _tick(engine)
    _tape(engine, key.RETURN)
    sante = _heros(engine).get_component("Health")
    sante.props["current"] = 2
    engine.level.change("scenes/maison.scene")
    _tick(engine)
    assert engine.saves.save()
    data = json.loads(_sauvegarde(demo).read_text())
    assert data["version"] == VERSION and data["scene"] == "scenes/maison.scene"
    assert data["player"]["components"]["Health"]["current"] == 2
    engine.stop()

    engine = _engine(demo)
    _tick(engine)
    _tape(engine, key.RETURN)                                       # Continuer
    _fin_du_fondu(engine)
    assert engine.scene_path == demo / "scenes" / "maison.scene"
    assert _heros(engine).get_component("Health").props["current"] == 2


# --- cas abîmés -----------------------------------------------------------------------

def _ecrire(root, contenu):
    path = _sauvegarde(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(contenu if isinstance(contenu, str) else json.dumps(contenu))


@pytest.mark.parametrize("contenu, message", [
    ("{abîmé", "illisible"),
    ({"version": VERSION + 1, "scene": "scenes/village.scene"}, "version inconnue"),
    ({"version": VERSION, "scene": "scenes/disparue.scene"}, "introuvable"),
    ([1, 2], "mal formée"),
])
def test_sauvegarde_abimee(tmp_path, caplog, contenu, message):
    root = _projet(tmp_path, titre=True)
    _ecrire(root, contenu)
    engine = _engine(root)
    _tick(engine)
    assert engine.ui.menu_lines[0] == "Continuer"
    with caplog.at_level(logging.WARNING):
        _tape(engine, key.RETURN)
    assert message in caplog.text
    assert engine.screens.names == ["game", "title"]                # on reste au menu
    assert engine.ui.menu_lines[0] == "Nouvelle partie"             # la ligne a disparu
    _tape(engine, key.RETURN)
    assert engine.screens.names == ["game"]


def test_memoire_non_json_laissee_de_cote(tmp_path, caplog):
    engine = _engine(_projet(tmp_path))
    engine.scripts.game.update(quete=3, objet=object(), liste=(1, 2))
    with caplog.at_level(logging.WARNING):
        assert engine.saves.save()
    assert "objet" in caplog.text
    data = json.loads(engine.saves.path().read_text())
    assert data["scripts"]["game"] == {"quete": 3, "liste": [1, 2]}


def test_sauvegarde_impossible(tmp_path, monkeypatch, caplog):
    from orvyx.runtime import paths
    bloque = tmp_path / "bloque"
    bloque.write_text("un fichier, pas un dossier")
    monkeypatch.setattr(paths, "USER_DATA_ROOT", bloque)
    engine = _engine(_projet(tmp_path))
    _tape(engine, key.ESCAPE)
    _tape(engine, key.DOWN)
    with caplog.at_level(logging.WARNING):
        _tape(engine, key.RETURN)
    assert engine.ui.menu_lines[1] == "Sauvegarde impossible" and engine.running


def test_menus_en_anglais(tmp_path):
    engine = _engine(_projet(tmp_path, langues=("en",)))
    _tape(engine, key.ESCAPE)
    assert engine.ui.menu_lines[:5] == ["Back to the game", "Save", "Inventory", "Quests",
                                        "Options"]    # reprise : texte du projet
    _tape(engine, key.DOWN)
    _tape(engine, key.RETURN)
    assert engine.ui.menu_lines[1] == "Game saved"
    engine.screens.show_title()
    _tick(engine)
    assert engine.ui.menu_lines[0] == "Continue"
