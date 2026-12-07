"""Moteur, ticket 8.6 : météo pilotable (scène, zones, scripts, fondus)."""

import logging
import shutil
import sys
import textwrap
from pathlib import Path

import pytest
from test_degats_contact import _fin_du_fondu
from test_runtime_scripts import _engine, _objet, _projet, _tick

from orvyx.core.scene import EntityData, SceneDocument
from orvyx.core.tilemap import TilemapDocument, TilemapObject
from orvyx.runtime.managers.physics import map_properties
from orvyx.runtime.tree import translate

DEMO = Path.home() / "Bureau" / "demo_rpg"

ORAGE = '''
from orvyx.runtime.script import Behaviour


class Orage(Behaviour):
    def on_interact(self, player):
        self.weather("pluie", intensity=2, fade=1)
        return True
'''


@pytest.fixture(autouse=True)
def _imports_propres(tmp_path):
    path = list(sys.path)
    yield
    sys.path[:] = path
    for name, module in list(sys.modules.items()):
        if str(getattr(module, "__file__", None) or "").startswith(str(tmp_path)):
            del sys.modules[name]


def _meteo(effet="snow", rate=40.0):
    e = EntityData.create("Météo")
    e.add_component("ParticleEmitter").props.update(effect=effet, rate=rate, screen=True)
    return e


def _jeu(tmp_path, *, zones=(), autres=(), maison_meteo=False):
    """Village enneigé (40 flocons/s), maison sans météo sauf ``maison_meteo``."""
    root = _projet(tmp_path, autres=[_meteo(), *autres])
    (root / "scripts" / "orage.py").write_text(textwrap.dedent(ORAGE), encoding="utf-8")
    carte = TilemapDocument.load(root / "maps" / "carte.tmj")
    calque = next(layer for layer in carte.layers if getattr(layer, "name", "") == "Événements")
    for nom, x, y, props in zones:
        calque.add_object(TilemapObject(0, nom, "rect", x, y, 30, 30, properties=props))
    carte.save(root / "maps" / "carte.tmj")
    if not maison_meteo:
        maison = SceneDocument.load(root / "scenes" / "maison.scene")
        for e in [e for e in maison.entities if e.name == "Météo"]:
            maison.entities.remove(e)
        maison.save(root / "scenes" / "maison.scene")
    return root, _engine(root)


def _aller(engine, x, y):
    heros = engine.entities.player.entity
    translate(heros, x - heros.x, y - heros.y)
    _tick(engine, 3)


def _ecran(engine):
    """Émetteurs « tout l'écran » (la carte a aussi une cheminée qui fume)."""
    return [e for e in engine.particles.emitters if e.screen]


def _meteo_seule(engine):
    """Particules de la météo (pas la fumée)."""
    return [p for p in engine.particles.particles if p.effect.top and p.effect.gravity == 0
            and p.effect.vy[0] > 0]


# --- météo de la scène --------------------------------------------------------------------

def test_meteo_de_la_scene(tmp_path):
    _, engine = _jeu(tmp_path)
    meteo = engine.weather
    assert meteo.scene_weather == ("snow", 40.0)
    assert (meteo.effect, meteo.intensity) == ("snow", 1.0)
    [emetteur] = _ecran(engine)                                # un seul : pas de doublon
    assert emetteur.screen and emetteur.rate == 40.0
    assert len(_meteo_seule(engine)) > 100                     # déjà en place

    engine.level.change("scenes/maison.scene")
    _tick(engine)
    assert meteo.effect is None and not _ecran(engine)
    assert not _meteo_seule(engine)                            # plus de neige dedans
    engine.level.change("scenes/village.scene")
    _tick(engine)
    assert meteo.effect == "snow" and len(_meteo_seule(engine)) > 100


def test_fondu_et_intensite(tmp_path):
    _, engine = _jeu(tmp_path)
    meteo = engine.weather
    vus = []
    engine.events.subscribe("weather.changed", lambda *a: vus.append(a))
    assert meteo.set("neige", intensity=2, fade=1)
    _tick(engine, 30)                                          # demi-seconde
    assert meteo.intensity == pytest.approx(1.5, abs=0.05)
    assert _ecran(engine)[0].rate == pytest.approx(60, abs=2)
    _tick(engine, 40)
    assert meteo.intensity == 2.0 and _ecran(engine)[0].rate == 80.0
    assert vus == [("snow", 2.0)]

    meteo.stop(fade=0.5)
    assert meteo.effect is None
    _tick(engine, 40)
    assert not _ecran(engine) and not meteo.tracks             # retiré une fois éteint
    assert _meteo_seule(engine)                                # les flocons finissent leur chute


def test_de_la_neige_a_la_pluie(tmp_path):
    _, engine = _jeu(tmp_path)
    meteo = engine.weather
    meteo.set("rain", fade=1)
    _tick(engine, 30)
    neige, pluie = meteo.tracks
    assert (neige.effect, pluie.effect) == ("snow", "rain")
    assert neige.intensity == pytest.approx(0.5, abs=0.05)
    assert pluie.intensity == pytest.approx(0.5, abs=0.05)
    assert pluie.base_rate == 180                              # débit de l'effet
    _tick(engine, 40)
    assert [t.effect for t in meteo.tracks] == ["rain"] and meteo.effect == "rain"


def test_sans_fondu_et_valeurs_invalides(tmp_path, caplog):
    _, engine = _jeu(tmp_path)
    meteo = engine.weather
    meteo.set("pluie", fade=0)
    assert meteo.intensity == 1.0
    _tick(engine)
    assert [t.effect for t in meteo.tracks] == ["rain"]
    with caplog.at_level(logging.WARNING):
        assert not meteo.set("feu")                            # pas une météo
        assert not meteo.set("grêle")
    assert "Météo inconnue" in caplog.text and meteo.effect == "rain"
    meteo.set("neige", intensity=99, fade=0)
    assert meteo.intensity == 3.0                              # bornée
    meteo.set("aucune", fade=0)
    assert meteo.effect is None


# --- zones et scripts ----------------------------------------------------------------------

def test_zone_meteo(tmp_path):
    zones = [("Forêt", 200, 40, {"meteo": "pluie", "intensite": 0.5, "fondu": 0}),
             ("Abri", 200, 140, {"meteo": "aucune", "fondu": "2"}),
             ("Cassée", 120, 40, {"meteo": "neige", "intensite": "beaucoup"})]
    _, engine = _jeu(tmp_path, zones=zones)
    meteo = engine.weather
    _aller(engine, 215, 55)
    assert (meteo.effect, meteo.intensity) == ("rain", 0.5)
    _aller(engine, 215, 155)
    assert meteo.effect is None and meteo.tracks              # fondu de 2 s en cours
    _tick(engine, 130)
    assert not meteo.tracks


def test_zone_meteo_invalide(tmp_path, caplog):
    _, engine = _jeu(tmp_path, zones=[("Cassée", 120, 40, {"meteo": "neige",
                                                              "intensite": "beaucoup"})])
    with caplog.at_level(logging.WARNING):
        _aller(engine, 135, 55)
    assert "intensité ou fondu invalide" in caplog.text
    assert engine.weather.effect == "snow"


def test_un_script_declenche_la_pluie(tmp_path):
    from pyglet.window import key
    from test_runtime_scripts import _tape
    _, engine = _jeu(tmp_path, autres=[_objet("Sorcier", 50, 75, "scripts/orage.py")])
    _tape(engine, key.RETURN)
    assert engine.weather.effect == "rain"
    _tick(engine, 70)
    assert engine.weather.intensity == 2.0
    assert _ecran(engine)[-1].rate == 360


def test_la_pause_fige_le_fondu(tmp_path):
    _, engine = _jeu(tmp_path)
    from orvyx.runtime.managers.screens import PauseScreen
    engine.weather.set("neige", intensity=2, fade=1)
    engine.screens.push(PauseScreen(engine.screens))
    engine.update(0.5)
    assert engine.weather.intensity == 1.0


# --- critère d'acceptation : la démo ---------------------------------------------------------

def _porte(engine, scene_cible):
    """Centre (dans le monde) de la zone de la carte qui mène à ``scene_cible``."""
    for loaded in engine.world.maps:
        for layer in loaded.object_layers:
            for obj in layer.objects:
                props = map_properties(obj.properties)
                texte = str(props.get("cible", "")) + str(props.get("action", ""))
                if props.get("graphe"):                              # porte en graphe (11.10)
                    texte += (engine.project.root / props["graphe"]).read_text(encoding="utf-8")
                if scene_cible in texte:
                    return loaded.object_center(obj)
    raise AssertionError(f"pas de porte vers {scene_cible}")


def _passer_la_porte(engine, scene_cible):
    avant = engine.scene_path
    _aller(engine, *_porte(engine, scene_cible))
    for _ in range(60):
        if engine.scene_path != avant:
            break
        _tick(engine)
    assert engine.scene_path.name == Path(scene_cible).name
    _fin_du_fondu(engine)
    _tick(engine, 30)                                          # délai d'arrivée


def test_demo_neige_dehors_pas_dans_la_maison(tmp_path):
    if not (DEMO / "demo_rpg.orvyx").is_file():
        pytest.skip("démo absente (~/Bureau/demo_rpg)")
    root = tmp_path / "demo_rpg"
    shutil.copytree(DEMO, root, ignore=shutil.ignore_patterns("__pycache__"))
    engine = _engine(root)
    engine.screens.reset()                                     # Nouvelle partie
    _tick(engine)
    assert engine.weather.effect == "snow" and engine.particles.particles

    _passer_la_porte(engine, "maison.scene")
    assert engine.weather.effect is None
    assert not engine.particles.particles
    _passer_la_porte(engine, "village.scene")
    assert engine.weather.effect == "snow"
    assert len(engine.particles.particles) > 100
