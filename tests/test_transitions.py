"""Transitions de scène (Sprint 10, ticket 10.11) : fondu au noir (ou à une
couleur) aux portes, à l'action goto, à la reprise d'une partie et à la
défaite ; réglage du manifeste, de la porte ou de l'action ; entrées ignorées
pendant le fondu ; pas de saut de caméra."""

import json
import shutil
from pathlib import Path

import pytest
from pyglet.window import key
from test_degats_contact import _fin_du_fondu
from test_runtime_levels import _engine, _heros_de, _projet, _tick

from orvyx.core.tilemap import ObjectLayer, TilemapDocument
from orvyx.runtime.managers.screens import DEFEAT_DELAY
from orvyx.runtime.managers.transition import (
    DEFAULT_DURATION, HOLD, HOLD_FRAMES, IDLE, IN, LAYER, OUT, fade_spec,
)

DEMO = Path.home() / "Bureau" / "demo_rpg"


def _manifeste(root, **transition):
    manifeste = next(root.glob("*.orvyx"))
    data = json.loads(manifeste.read_text())
    if transition.get("aucune"):
        data["engine"]["transition"] = False
    else:
        data["engine"]["transition"] = transition
    manifeste.write_text(json.dumps(data))


def _porte(root, **proprietes):
    """Ajoute des propriétés à la porte du village."""
    carte = TilemapDocument.load(root / "maps" / "village.tmj")
    porte = next(o for layer in carte.layers if isinstance(layer, ObjectLayer)
                 for o in layer.objects if o.name == "Porte")
    porte.properties = {**porte.properties, **proprietes}
    carte.save(root / "maps" / "village.tmj")


def _vers_la_porte(engine):
    """Le héros entre dans la porte du village (sans marcher)."""
    heros = _heros_de(engine)
    body = engine.physics.body_of(heros)
    body.body.position = (50, 68)
    _tick(engine)


def _film(engine, secondes=2.0):
    """Une ligne par image : (phase, opacité, scène, centre de la caméra)."""
    images = []
    for _ in range(round(secondes * 60)):
        engine.update(1 / 60)
        t = engine.transition
        images.append((t.phase, t.alpha, engine.scene.name, engine.camera.view_position))
    return images


def _voile(engine):
    return [w for w in engine.render.owned(engine.transition) if w.kind == "rect"]


# ── Réglages ────────────────────────────────────────────────────────────────

def test_reglages_d_un_fondu():
    assert fade_spec() == {}
    assert fade_spec("0,5", " #ffffff ") == {"duration": 0.5, "color": "#ffffff"}
    assert fade_spec(-1) == {"duration": 0.0}
    assert fade_spec("vite", 3) == {}


def test_reglage_par_defaut_du_manifeste(tmp_path):
    root = _projet(tmp_path)
    data = json.loads(next(root.glob("*.orvyx")).read_text())
    assert data["engine"]["transition"] == {"duration": 0.3, "color": "#000000"}  # projet neuf
    del data["engine"]["transition"]
    next(root.glob("*.orvyx")).write_text(json.dumps(data))
    assert _engine(root).transition.default() == {"duration": DEFAULT_DURATION,
                                                  "color": "#000000",
                                                  "style": "fade"}  # ancien projet
    _manifeste(root, duration=1, color="#203040")
    assert _engine(root).transition.default() == {"duration": 1.0, "color": "#203040",
                                                  "style": "fade"}
    _manifeste(root, aucune=True)
    assert _engine(root).transition.default()["duration"] == 0.0


# ── Porte ───────────────────────────────────────────────────────────────────

def test_une_porte_fait_un_fondu_au_noir(tmp_path):
    engine = _engine(_projet(tmp_path))
    changes = []
    engine.events.subscribe("level.changed", lambda s, a: changes.append(engine.transition.phase))
    _vers_la_porte(engine)
    images = _film(engine)
    phases = [p for p, *_ in images]
    sortie = [a for p, a, *_ in images if p == OUT]
    entree = [a for p, a, *_ in images if p == IN]
    assert phases[0] == OUT and phases[-1] == IDLE
    assert sortie == sorted(sortie) and entree == sorted(entree, reverse=True)
    assert len(sortie) == pytest.approx(DEFAULT_DURATION * 60, abs=2)       # 0,3 s
    assert len(entree) == pytest.approx(DEFAULT_DURATION * 60, abs=2)
    assert phases.count(HOLD) >= HOLD_FRAMES
    assert changes == [HOLD]                                                # changé au noir
    assert all(s == "village" for p, a, s, _ in images if p == OUT)         # avant : l'ancienne
    assert all(s == "maison" for p, a, s, _ in images if p == IN)           # après : la nouvelle
    assert engine.transition.color == (0, 0, 0)


def test_pas_de_saut_de_camera(tmp_path):
    """La caméra a rejoint le joueur avant que l'image réapparaisse."""
    engine = _engine(_projet(tmp_path))
    _vers_la_porte(engine)
    images = _film(engine)
    visibles = [cam for p, a, s, cam in images if s == "maison" and a < 1.0]
    assert visibles and all(cam == pytest.approx(visibles[-1]) for cam in visibles)
    heros = _heros_de(engine)
    assert engine.camera.position == pytest.approx(engine.camera._clamped((heros.x, heros.y)))


def test_le_voile_couvre_l_ecran(tmp_path):
    engine = _engine(_projet(tmp_path))
    _vers_la_porte(engine)
    _tick(engine, 9)
    voile = _voile(engine)
    assert len(voile) == 1
    rect = voile[0]
    assert (rect.x, rect.y, rect.width, rect.height) == (0, 0, *engine.view_size)
    assert rect.layer == LAYER and 0 < rect.color[3] < 255 and rect.color[:3] == (0, 0, 0)
    _fin_du_fondu(engine)
    assert _voile(engine) == []


def test_les_entrees_sont_ignorees_pendant_le_fondu(tmp_path):
    engine = _engine(_projet(tmp_path))
    _vers_la_porte(engine)
    engine.input.on_key_press(key.RIGHT, 0)                                 # tenue tout du long
    _tick(engine)
    assert engine.transition.active
    debut = None
    while engine.transition.active:
        engine.update(1 / 60)
        assert not engine.input.is_down("move_right") and engine.input.axis() == (0.0, 0.0)
        if engine.transition.phase == IN and debut is None:
            debut = _heros_de(engine).x
    assert _heros_de(engine).x == pytest.approx(debut)                      # il n'a pas bougé
    _tick(engine, 20)
    assert engine.input.is_down("move_right") and _heros_de(engine).x > debut + 2
    engine.input.on_key_release(key.RIGHT, 0)


def test_on_ne_repart_pas_par_la_porte_d_arrivee(tmp_path):
    """Arrivé sur la sortie de la maison, le joueur n'est pas renvoyé au village."""
    engine = _engine(_projet(tmp_path))
    _porte(engine.project.root)
    engine.level.goto("scenes/maison.scene", "Sortie")
    _fin_du_fondu(engine)
    _tick(engine, 30)
    assert engine.scene.name == "maison"


def test_porte_sans_fondu_et_couleur_de_la_porte(tmp_path):
    root = _projet(tmp_path)
    _porte(root, transition=0)
    engine = _engine(root)
    _vers_la_porte(engine)
    _tick(engine, 2)
    assert engine.scene.name == "maison" and not engine.transition.active   # tout de suite
    assert _voile(engine) == []

    root = _projet(tmp_path / "b")
    _porte(root, transition="1", couleur_transition="#ffffff")
    engine = _engine(root)
    _vers_la_porte(engine)
    images = _film(engine, 3)
    assert engine.transition.color == (255, 255, 255)
    assert len([p for p, *_ in images if p == OUT]) == pytest.approx(60, abs=2)   # 1 s


def test_manifeste_sans_fondu(tmp_path):
    root = _projet(tmp_path)
    _manifeste(root, aucune=True)
    engine = _engine(root)
    _vers_la_porte(engine)
    _tick(engine, 2)
    assert engine.scene.name == "maison" and not engine.transition.active


def test_action_goto_avec_son_fondu(tmp_path):
    engine = _engine(_projet(tmp_path))
    _tick(engine)
    assert engine.actions.run({"action": "goto", "scene": "scenes/maison.scene",
                               "spawn": "Entrée", "fade": 0.5, "fade_color": "#102030"})
    images = _film(engine, 2)
    assert engine.transition.color == (16, 32, 48)
    assert len([p for p, *_ in images if p == OUT]) == pytest.approx(30, abs=2)
    assert engine.scene.name == "maison"


# ── Fondu demandé deux fois, actions au noir ────────────────────────────────

def test_deux_demandes_un_seul_fondu(tmp_path):
    engine = _engine(_projet(tmp_path))
    _tick(engine)
    faits = []
    couvert = []
    engine.events.subscribe("transition.covered", lambda: couvert.append(1))
    engine.transition.fade(lambda: faits.append("a"))
    _tick(engine, 5)
    engine.transition.fade(lambda: faits.append("b"))                     # pendant la sortie
    _tick(engine, 30)
    assert faits == ["a", "b"] and couvert == [1]
    engine.transition.fade(lambda: faits.append("c"))                     # déjà couvert ? non : il se découvre
    _fin_du_fondu(engine)
    assert faits == ["a", "b", "c"] and couvert == [1, 1]


def test_une_action_en_echec_n_arrete_pas_le_fondu(tmp_path, caplog):
    engine = _engine(_projet(tmp_path))
    _tick(engine)
    engine.transition.fade(lambda: 1 / 0)
    _fin_du_fondu(engine)
    assert "Action du fondu en échec" in caplog.text


# ── Partie : reprise, nouvelle partie, défaite ──────────────────────────────

def test_reprendre_la_partie_au_noir(tmp_path):
    engine = _engine(_projet(tmp_path))
    _tick(engine)
    engine.level.change("scenes/maison.scene", "Entrée")
    _tick(engine)
    assert engine.saves.save()
    engine.level.change("scenes/village.scene")
    _tick(engine)
    assert engine.screens.continue_game()
    images = _film(engine)
    assert all(s == "village" for p, a, s, _ in images if p == OUT)
    assert all(s == "maison" for p, a, s, _ in images if p == IN)


def test_la_defaite_s_ouvre_au_noir(tmp_path):
    engine = _engine(_projet(tmp_path))
    _tick(engine)
    engine.health.hit(_heros_de(engine), 99)
    _tick(engine, round(DEFEAT_DELAY * 60) + 2)
    assert engine.transition.phase == OUT and engine.screens.names == ["game"]
    _fin_du_fondu(engine)
    assert engine.screens.names == ["game", "defeat"]


def test_nouvelle_partie_depuis_le_titre(tmp_path):
    engine = _engine(_projet(tmp_path, titre=True))
    engine.screens.new_game()                                               # la première : sans fondu
    assert not engine.transition.active and engine.screens.names == ["game"]
    engine.screens.show_title()
    engine.screens.new_game()                                               # une autre : au noir
    assert engine.transition.phase == OUT and engine.screens.names == ["game", "title"]
    _fin_du_fondu(engine)
    assert engine.screens.names == ["game"]


# ── Vérification et éditeur ─────────────────────────────────────────────────

def test_verification(tmp_path):
    from orvyx.core.checks import check_project
    root = _projet(tmp_path)
    _porte(root, transition="vite", couleur_transition="rouge")
    carte = TilemapDocument.load(root / "maps" / "maison.tmj")
    entree = next(o for layer in carte.layers if isinstance(layer, ObjectLayer)
                 for o in layer.objects if o.name == "Entrée")
    entree.properties = {"action": json.dumps({"action": "goto", "scene": "scenes/village.scene",
                                               "fade": -1})}
    carte.save(root / "maps" / "maison.tmj")
    messages = [p.message for p in check_project(root)]
    assert "durée de fondu invalide « vite » (des secondes)" in messages
    assert "couleur de fondu invalide « rouge » (#rrggbb)" in messages
    assert any(m.endswith("durée de fondu négative : -1") for m in messages)


def test_proprietes_de_porte_dans_tilemaped():
    pytest.importorskip("PySide6")
    from orvyx.editor.ui.tabs.tilemap_editor.object_panel import KNOWN_PROPERTIES
    assert {"transition", "couleur_transition"} <= set(KNOWN_PROPERTIES)


# ── Démo ────────────────────────────────────────────────────────────────────

def test_demo_entrer_et_sortir_de_la_maison(tmp_path):
    """Critère : entrer dans la maison et en sortir se fait avec un fondu au
    noir, sans saut visible de la caméra."""
    if not (DEMO / "demo_rpg.orvyx").is_file():
        pytest.skip("démo absente (~/Bureau/demo_rpg)")
    from orvyx.runtime.engine import Engine
    from orvyx.runtime.project import Project
    root = tmp_path / "demo_rpg"
    shutil.copytree(DEMO, root, ignore=shutil.ignore_patterns("__pycache__"))
    engine = Engine(Project.load(str(root)))
    engine.start()
    engine.screens.new_game()
    _tick(engine, 6)

    def porte(nom):
        for loaded in engine.world.maps:
            for layer in loaded.object_layers:
                for obj in layer.objects:
                    texte = str(obj.properties)
                    graphe = dict(obj.properties or {}).get("graphe")   # porte en graphe (11.10)
                    if graphe:
                        texte += (root / graphe).read_text(encoding="utf-8")
                    if obj.properties and nom in texte:
                        return loaded.object_center(obj)
        raise AssertionError(f"porte vers {nom} introuvable")

    for depart, arrivee in (("village", "maison"), ("maison", "village")):
        assert engine.scene.name.lower().startswith(depart) or depart in str(engine.scene_path)
        x, y = porte(f"scenes/{arrivee}.scene")
        engine.physics.body_of(_heros_de(engine)).body.position = (x, y)
        images = _film(engine, 2)
        assert not engine.transition.active and arrivee in str(engine.scene_path)
        assert max(a for _p, a, *_ in images) == 1.0                         # au noir
        assert engine.transition.color == (0, 0, 0)
        visibles = [cam for p, a, s, cam in images if p == IN]
        assert visibles and all(cam == pytest.approx(visibles[-1], abs=0.01) for cam in visibles)
        _tick(engine, 40)                                                    # quitter la porte d'arrivée
