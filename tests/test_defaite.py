"""Défaite et reprise (Sprint 10, ticket 10.4) : menu « defeat », actions
``load_game`` et ``restart``, menu de défaite remplacé par le projet."""

import json
import shutil
from pathlib import Path

import pytest
from pyglet.window import key
from test_degats_contact import (
    _aller, _bete, _ecoute, _engine, _entite, _fin_du_fondu, _heros, _projet, _tick, _vie,
)

from orvyx.runtime import actions as fmt
from orvyx.runtime import menus
from orvyx.runtime.managers.screens import DEFEAT_DELAY
from orvyx.runtime.texts import BUILTIN_TEXTS

DEMO = Path.home() / "Bureau" / "demo_rpg"


def _tape(engine, symbole):
    engine.input.on_key_press(symbole, 0)
    engine.update(1 / 60)
    engine.input.on_key_release(symbole, 0)
    engine.update(1 / 60)


def _choisir(engine, texte):
    """Descend jusqu'à la ligne ``texte`` du menu ouvert et la valide."""
    lignes = engine.ui.menu_lines
    for _ in range(lignes.index(texte)):
        _tape(engine, key.DOWN)
    _tape(engine, key.RETURN)


def _textes(engine):
    """Textes dessinés par le menu ouvert (titres et lignes)."""
    return [w.text for w in engine.render.owned(engine.ui._menu) if w.kind == "text"]


def _tomber(engine):
    heros = _entite(engine, "Héros")
    engine.health.hit(heros, 99)
    _tick(engine, DEFEAT_DELAY + 0.1)
    _fin_du_fondu(engine)                                          # le menu s'ouvre au noir
    return heros


# ── Format ──────────────────────────────────────────────────────────────────

def test_menu_textes_et_actions():
    menu = menus.DEFAULT_MENUS["defeat"]
    assert menus.validate(menu, check_actions=fmt.validate,
                          check_condition=fmt.validate_condition) == []
    assert menu["back"] is False
    for langue in ("fr", "en"):
        assert {"menu.defeat", "menu.load_game", "menu.restart"} <= set(BUILTIN_TEXTS[langue])
    assert BUILTIN_TEXTS["fr"]["menu.defeat"] == "Vous êtes tombé"
    assert fmt.validate([{"action": "load_game"}, {"action": "restart"}]) == []


# ── Jeu ─────────────────────────────────────────────────────────────────────

def test_a_terre_le_menu_de_defaite_s_ouvre(tmp_path):
    root = _projet(tmp_path, [_heros(100, 100)])
    engine = _engine(root)
    _tick(engine, 0.1)
    defaites = _ecoute(engine, "game.defeat")
    heros = _entite(engine, "Héros")
    engine.health.hit(heros, 99)
    _tick(engine, DEFEAT_DELAY / 2)
    assert engine.screens.names == ["game"]                       # le temps de le voir tomber
    x = heros.x
    engine.input.on_key_press(key.RIGHT, 0)
    _tick(engine, 0.3)
    engine.input.on_key_release(key.RIGHT, 0)
    assert heros.x == pytest.approx(x)                             # à terre, il ne bouge plus
    _tick(engine, DEFEAT_DELAY / 2 + 0.1)
    assert engine.screens.names == ["game", "defeat"] and engine.paused
    assert defaites == [()]
    assert engine.ui.menu_lines == ["Recommencer", "Quitter le jeu"]     # pas de sauvegarde
    assert _textes(engine)[0] == "Vous êtes tombé"
    _tape(engine, key.ESCAPE)                                      # on ne s'en échappe pas
    assert engine.screens.names == ["game", "defeat"]


def test_reprendre_la_sauvegarde(tmp_path):
    root = _projet(tmp_path, [_heros(100, 100), _bete("Loup", 200, 200)])
    engine = _engine(root)
    _tick(engine, 0.1)
    heros = _entite(engine, "Héros")
    engine.scripts.game["etape"] = 1
    assert engine.saves.save()
    _aller(engine, heros, 150, 60)
    engine.scripts.game["etape"] = 2
    _tomber(engine)
    assert "Reprendre la sauvegarde" in engine.ui.menu_lines
    _choisir(engine, "Reprendre la sauvegarde")
    _fin_du_fondu(engine)
    heros = _entite(engine, "Héros")
    assert engine.screens.names == ["game"] and not engine.paused
    assert _vie(heros) == 6 and (round(heros.x), round(heros.y)) == (100, 100)
    assert engine.scripts.game["etape"] == 1


def test_recommencer_la_scene(tmp_path):
    root = _projet(tmp_path, [_heros(100, 100)])
    engine = _engine(root)
    _tick(engine, 0.1)
    redemarrages = _ecoute(engine, "game.restart")
    _aller(engine, _entite(engine, "Héros"), 150, 60)
    engine.scripts.game["etape"] = 2
    _tomber(engine)
    _choisir(engine, "Recommencer")
    _fin_du_fondu(engine)
    heros = _entite(engine, "Héros")
    assert engine.screens.names == ["game"]
    assert _vie(heros) == 6 and (round(heros.x), round(heros.y)) == (100, 100)
    assert engine.scripts.game["etape"] == 2                       # la partie continue
    assert redemarrages == [()]


def test_menu_principal_si_le_jeu_a_un_titre(tmp_path):
    root = _projet(tmp_path, [_heros(100, 100)])
    manifeste = next(root.glob("*.orvyx"))
    data = json.loads(manifeste.read_text())
    data["engine"]["title_screen"] = True
    manifeste.write_text(json.dumps(data))
    engine = _engine(root)
    engine.screens.new_game()
    _tick(engine, 0.1)
    _tomber(engine)
    assert "Menu principal" in engine.ui.menu_lines
    _choisir(engine, "Menu principal")
    assert engine.screens.names == ["game", "title"]


def test_pas_de_defaite_si_on_est_soigne_a_temps(tmp_path):
    root = _projet(tmp_path, [_heros(100, 100)])
    engine = _engine(root)
    _tick(engine, 0.1)
    heros = _entite(engine, "Héros")
    engine.health.hit(heros, 99)
    engine.health.heal(heros)
    _tick(engine, DEFEAT_DELAY + 0.2)
    assert engine.screens.names == ["game"]


def test_un_ennemi_qui_meurt_n_ouvre_rien(tmp_path):
    root = _projet(tmp_path, [_heros(100, 100), _bete("Loup", 200, 200, vie=1)])
    engine = _engine(root)
    _tick(engine, 0.1)
    engine.health.hit(_entite(engine, "Loup"), 5)
    _tick(engine, DEFEAT_DELAY + 0.2)
    assert engine.screens.names == ["game"]


def test_le_menu_du_projet_remplace_celui_du_moteur(tmp_path):
    root = _projet(tmp_path, [_heros(100, 100)])
    (root / "menus").mkdir(exist_ok=True)
    (root / "menus" / "defeat.json").write_text(json.dumps({"back": False, "elements": [
        {"type": "text", "text": "Le loup a gagné"},
        {"type": "button", "id": "encore", "text": "Encore !", "action": {"action": "restart"}}]}),
        encoding="utf-8")
    engine = _engine(root)
    _tick(engine, 0.1)
    _tomber(engine)
    assert engine.ui.menu_lines == ["Encore !"] and _textes(engine)[0] == "Le loup a gagné"
    _tape(engine, key.RETURN)
    _fin_du_fondu(engine)
    assert engine.screens.names == ["game"] and _vie(_entite(engine, "Héros")) == 6


# ── Démo ────────────────────────────────────────────────────────────────────

def _demo(tmp_path):
    if not (DEMO / "demo_rpg.orvyx").is_file():
        pytest.skip("démo absente (~/Bureau/demo_rpg)")
    root = tmp_path / "demo_rpg"
    shutil.copytree(DEMO, root, ignore=shutil.ignore_patterns("__pycache__"))
    return root


def test_demo_battu_par_le_loup_puis_reprendre(tmp_path):
    """Critère : se faire battre par le loup, choisir « Reprendre » : la partie
    repart de la dernière sauvegarde."""
    from orvyx.runtime.engine import Engine
    from orvyx.runtime.project import Project
    engine = Engine(Project.load(str(_demo(tmp_path))))
    engine.ai.rng.seed(3)
    engine.start()
    engine.screens.new_game()
    _tick(engine, 0.1)
    heros, loup = _entite(engine, "Héros"), _entite(engine, "Loup")
    depart = (round(heros.x), round(heros.y))
    assert engine.saves.save()

    _aller(engine, heros, loup.x - 30, loup.y)                     # le loup le voit…
    for _ in range(12):                                            # … et le mord jusqu'à terre
        if engine.screens.names != ["game"]:
            break
        _tick(engine, 1.0)
        _aller(engine, heros, loup.x - 16, loup.y)                 # il reste à sa portée
    _fin_du_fondu(engine)
    assert _vie(heros) == 0
    assert engine.screens.names == ["game", "defeat"]
    _choisir(engine, "Reprendre la sauvegarde")
    _fin_du_fondu(engine)
    heros = _entite(engine, "Héros")
    assert engine.screens.names == ["game"]
    assert _vie(heros) == 6 and (round(heros.x), round(heros.y)) == depart


def test_demo_menu_de_defaite_fait_dans_screened(tmp_path):
    """Critère : un menu de défaite fait dans l'éditeur de menus remplace celui par défaut."""
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from orvyx.editor.app import OrvyxApp
    from orvyx.editor.backend.menu_document import menu_names
    from orvyx.editor.ui.tabs.screen_editor.screen_editor_tab import ScreenEditorTab
    from orvyx.runtime.engine import Engine
    from orvyx.runtime.project import Project
    root = _demo(tmp_path)
    assert "defeat" in menu_names(root)
    app = QApplication.instance()
    app = app if isinstance(app, OrvyxApp) else OrvyxApp([])
    assert app.project_manager.open(str(root))
    tab = ScreenEditorTab(app)
    try:
        assert tab.open_menu("defeat", ask=False)
        tab.select(0)                                              # le titre
        titre = tab.inspector.fields["text"]
        titre.setText("Le loup a gagné…")
        titre.editingFinished.emit()
        tab.save_document()
        assert (root / "menus" / "defeat.json").is_file()
    finally:
        tab.shutdown()

    engine = Engine(Project.load(str(root)))
    engine.start()
    engine.screens.new_game()
    _tick(engine, 0.1)
    _tomber(engine)
    assert _textes(engine)[0] == "Le loup a gagné…"
