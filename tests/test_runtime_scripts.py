"""Moteur, ticket 7.6 : particules et scripts."""

import json
import logging
import sys
import textwrap

import pytest
from pyglet.window import key

from test_degats_contact import _fin_du_fondu

from orvyx.core import project as core_project
from orvyx.core.scene import EntityData, SceneDocument
from orvyx.core.tilemap import TilemapDocument, TilemapObject
from orvyx.runtime.engine import Engine
from orvyx.runtime.managers.particles import EFFECTS, MAX_PARTICLES, TOP_LAYER, effect_id
from orvyx.runtime.project import Project
from orvyx.runtime.script import Behaviour

COFFRE = '''
from orvyx.runtime.script import Behaviour
from outils import CONTENU

class Coffre(Behaviour):
    def start(self):
        self.game.setdefault("demarrages", 0)
        self.game["demarrages"] += 1
        self.images = 0

    def update(self, dt):
        self.images += 1

    def on_interact(self, player):
        if self.state.get("ouvert"):
            self.say("Vide.")
        else:
            self.state["ouvert"] = True
            self.burst("étincelles", 10)
            self.say("Tu trouves : {objets} !", objets=CONTENU)
        return True
'''

PNJ = '''
from orvyx.runtime.script import Behaviour

class Base(Behaviour):
    pass

class Pnj(Base):
    def on_interact(self, player):
        if self.game.get("ancien_vu"):
            return self.talk("garde_ok")
        return None                      # dialogue normal (composant Dialogue)

    def on_dialog_end(self, key):
        self.game["fin"] = key

BEHAVIOUR = Pnj
'''

CASSE = '''
from orvyx.runtime.script import Behaviour

class Casse(Behaviour):
    def update(self, dt):
        raise RuntimeError("boum")
'''

ZONE = '''
from orvyx.runtime.script import Behaviour

class Promeneur(Behaviour):
    def start(self):
        self.zones = []
        self.engine.scripts.game["promeneur"] = self

    def on_zone_enter(self, zone):
        self.zones.append(("entre", zone.name))

    def on_zone_exit(self, zone):
        self.zones.append(("sort", zone.name))

    def stop(self):
        self.game["arrete"] = True
'''


@pytest.fixture(autouse=True)
def _imports_propres(tmp_path):
    """Chaque test retrouve sys.path comme avant, sans les modules de ses scripts
    (les moteurs des tests ne sont pas tous arrêtés)."""
    path = list(sys.path)
    yield
    sys.path[:] = path
    for name, module in list(sys.modules.items()):
        if str(getattr(module, "__file__", None) or "").startswith(str(tmp_path)):
            del sys.modules[name]


# --- projet de test ---------------------------------------------------------------------

def _heros(x, y, script=None):
    heros = EntityData.create("Héros", x, y)
    heros.tags = ["joueur"]
    heros.add_component("PlayerController").props["speed"] = 60.0
    heros.add_component("RigidBody").props.update(friction=0.0, gravity_scale=0.0)
    heros.add_component("BoxCollider").props.update(width=10.0, height=6.0, offset_y=5.0)
    heros.add_component("Health").props.update(maximum=10, current=10)
    if script:
        heros.add_component("Script").props["path"] = script
    return heros


def _projet(tmp_path, *, heros=(50, 100), heros_script=None, autres=(), titre=False):
    root, _ = core_project.create_project("Jeu", tmp_path, template="Empty",
                                          width=320, height=240, fps=60,
                                          languages=["fr"], default_lang="fr")
    scripts = root / "scripts"
    scripts.mkdir(exist_ok=True)
    for nom, code in (("coffre", COFFRE), ("pnj", PNJ), ("casse", CASSE), ("zone", ZONE),
                      ("outils", "CONTENU = 'une épée'\n"), ("vide", "X = 1\n"),
                      ("syntaxe", "def (:\n")):
        (scripts / f"{nom}.py").write_text(textwrap.dedent(code), encoding="utf-8")
    carte = TilemapDocument(20, 15)
    events = carte.add_object_layer("Événements")
    events.add_object(TilemapObject(0, "Cheminée", "point", 160, 40,
                                    properties={"particules": "fumée"}))
    events.add_object(TilemapObject(0, "Pré", "rect", 40, 140, 30, 30))
    (root / "maps").mkdir()
    carte.save(root / "maps" / "carte.tmj")
    for nom in ("village", "maison"):
        scene = SceneDocument.blank(nom, 320, 240)
        entite = EntityData.create("Carte")
        entite.add_component("TilemapRenderer").props["asset"] = "maps/carte.tmj"
        scene.add_entity(entite)
        scene.add_entity(_heros(*heros, heros_script))
        for e in autres:
            scene.add_entity(EntityData.from_dict(e.to_dict()))
        scene.save(root / "scenes" / f"{nom}.scene")
    (root / "lang").mkdir()
    (root / "lang" / "fr.json").write_text(json.dumps({"dialogues": {
        "garde": ["Halte !"], "garde_ok": ["Passe."]}}), encoding="utf-8")
    manifeste = next(root.glob("*.orvyx"))
    data = json.loads(manifeste.read_text())
    data["scenes"] = ["scenes/village.scene", "scenes/maison.scene"]
    data["engine"]["title_screen"] = titre
    manifeste.write_text(json.dumps(data))
    return root


def _objet(nom, x, y, script=None, dialogue=None):
    e = EntityData.create(nom, x, y)
    e.add_component("BoxCollider").props.update(width=12.0, height=12.0)
    if script:
        e.add_component("Script").props["path"] = script
    if dialogue:
        e.add_component("Dialogue").props.update(key=dialogue, speaker=nom)
    return e


def _engine(root):
    engine = Engine(Project.load(str(root)))
    engine.particles.rng.seed(1)
    engine.start()
    return engine


def _tick(engine, n=1):
    for _ in range(n):
        engine.update(1 / 60)


def _tape(engine, symbole):
    engine.input.on_key_press(symbole, 0)
    _tick(engine)
    engine.input.on_key_release(symbole, 0)
    _tick(engine)


# --- particules ---------------------------------------------------------------------------

def test_noms_des_effets():
    assert effect_id("fumée") == effect_id("FUMEE") == effect_id("smoke") == "smoke"
    assert effect_id("Neige") == "snow" and effect_id("étincelles") == "sparkles"
    assert effect_id("feu") == "fire" and effect_id("eau") == "water"
    assert effect_id("inconnu") is None
    assert set(EFFECTS) >= {"fire", "smoke", "snow", "water"}


def test_cheminee_de_la_carte_fume(tmp_path):
    engine = _engine(_projet(tmp_path))
    particles = engine.particles
    [cheminee] = particles.emitters
    assert (cheminee.effect, cheminee.x, cheminee.y) == ("smoke", 160, 40)
    _tick(engine, 60)
    assert 4 <= len(particles.particles) <= 8                            # ~6 par seconde
    assert all(p.y < 40 and p.layer == TOP_LAYER for p in particles.particles)   # elle monte
    dots = engine.render.owned(particles)
    assert len(dots) == len(particles.particles)                          # un point par particule


def test_les_particules_meurent_et_les_points_sont_recycles(tmp_path):
    engine = _engine(_projet(tmp_path))
    particles = engine.particles
    particles.clear()
    assert particles.burst("sparkles", 100, 100) == EFFECTS["sparkles"].burst
    _tick(engine)
    n = len(engine.render.owned(particles))
    _tick(engine, 90)                                                     # 1,5 s : toutes mortes
    assert particles.particles == []
    particles.burst("sparkles", 100, 100, 5)
    _tick(engine)
    assert len(engine.render.owned(particles)) == n                       # rien de recréé


def test_neige_sur_tout_l_ecran_et_emetteur_qui_suit(tmp_path):
    neige = EntityData.create("Météo")
    neige.add_component("ParticleEmitter").props.update(effect="snow", screen=True)
    feu = EntityData.create("Feu", 200, 150)
    feu.add_component("ParticleEmitter").props.update(effect="fire", rate=30)
    engine = _engine(_projet(tmp_path, autres=[neige, feu]))
    particles = engine.particles
    flocons = [p for p in particles.particles if p.effect is EFFECTS["snow"]]
    assert len(flocons) > 200                                             # déjà en place
    assert min(p.y for p in flocons) < 40 and max(p.y for p in flocons) > 200
    assert min(p.x for p in flocons) < 40 and max(p.x for p in flocons) > 280

    entite = next(e for e in engine.scene.all_entities() if e.name == "Feu")
    _tick(engine, 30)
    entite.components[0].props["x"] = 20.0                                # le feu se déplace
    particles.particles = [p for p in particles.particles if p.effect is not EFFECTS["fire"]]
    _tick(engine, 6)
    flammes = [p for p in particles.particles if p.effect is EFFECTS["fire"]]
    assert flammes and all(abs(p.x - 20) < 10 for p in flammes)
    assert all(p.layer != TOP_LAYER for p in flammes)                     # trié avec les sprites


def test_emettre_arreter_et_plafond(tmp_path, caplog):
    engine = _engine(_projet(tmp_path))
    particles = engine.particles
    with caplog.at_level(logging.WARNING):
        assert particles.emit("lave") is None and particles.burst("lave", 0, 0) == 0
    assert "lave" in caplog.text
    pluie = particles.emit("pluie", 100, 100, rate=100000)
    _tick(engine, 2)
    assert len(particles.particles) == MAX_PARTICLES
    particles.stop(pluie)
    assert pluie not in particles.emitters
    engine.load_scene(1)
    assert len(particles.emitters) == 1 and particles.particles == []    # la cheminée seule


def test_la_pause_fige_les_particules(tmp_path):
    engine = _engine(_projet(tmp_path))
    _tick(engine, 30)
    avant = [(p.x, p.y) for p in engine.particles.particles]
    _tape(engine, key.ESCAPE)
    _tick(engine, 30)
    assert [(p.x, p.y) for p in engine.particles.particles] == avant


# --- scripts ------------------------------------------------------------------------------

def test_un_script_s_execute_et_se_souvient(tmp_path):
    coffre = _objet("Coffre", 50, 75, "scripts/coffre.py")
    engine = _engine(_projet(tmp_path, autres=[coffre]))
    scripts = engine.scripts
    [behaviour] = scripts.behaviours
    assert type(behaviour).__name__ == "Coffre" and isinstance(behaviour, Behaviour)
    _tick(engine, 5)
    assert behaviour.images == 5 and scripts.game["demarrages"] == 1      # start une seule fois

    _tape(engine, key.RETURN)                                             # ouvrir le coffre
    assert engine.dialog.line == "Tu trouves : une épée !"
    assert engine.dialog.current.speaker == "Coffre"
    assert any(p.effect is EFFECTS["sparkles"] for p in engine.particles.particles)
    _tape(engine, key.RETURN)
    _tape(engine, key.RETURN)
    assert not engine.dialog.active

    engine.load_scene(1)
    engine.load_scene(0)                                                  # retour au village
    _tick(engine)
    assert scripts.game["demarrages"] == 2
    _tape(engine, key.RETURN)
    assert engine.dialog.line == "Vide."                                  # il s'en souvient


def test_nouvelle_partie_oublie_la_memoire_et_la_sante(tmp_path):
    coffre = _objet("Coffre", 50, 75, "scripts/coffre.py")
    engine = _engine(_projet(tmp_path, autres=[coffre], titre=True))
    _tape(engine, key.RETURN)                                             # Nouvelle partie
    _tape(engine, key.RETURN)                                             # ouvrir le coffre
    assert engine.scripts.state_of(engine.scripts.behaviours[0].entity) == {"ouvert": True}
    engine.entities.player.entity.get_component("Health").props["current"] = 3
    engine.dialog.close()
    engine.screens.show_title()
    _tick(engine)
    _tape(engine, key.RETURN)                                             # Nouvelle partie
    _fin_du_fondu(engine)
    assert engine.scripts.game == {"demarrages": 1}
    assert engine.scripts.state_of(engine.scripts.behaviours[0].entity) == {}
    assert engine.entities.player.entity.get_component("Health").props["current"] == 10


def test_script_qui_laisse_parler_le_dialogue_ou_le_remplace(tmp_path):
    garde = _objet("Garde", 50, 75, "scripts/pnj.py", dialogue="garde")
    engine = _engine(_projet(tmp_path, autres=[garde]))
    assert type(engine.scripts.behaviours[0]).__name__ == "Pnj"           # BEHAVIOUR choisi
    _tape(engine, key.RETURN)
    assert engine.dialog.line == "Halte !"                                # on_interact → None
    _tape(engine, key.RETURN)                                             # finir la réplique
    _tape(engine, key.RETURN)                                             # fermer
    assert engine.scripts.game["fin"] == "garde"                          # on_dialog_end
    engine.scripts.game["ancien_vu"] = True
    _tape(engine, key.RETURN)
    assert engine.dialog.line == "Passe."                                 # le script décide


def test_zones_et_arret_des_scripts(tmp_path):
    engine = _engine(_projet(tmp_path, heros=(55, 120), heros_script="scripts/zone.py"))
    _tick(engine)
    promeneur = engine.scripts.game["promeneur"]
    engine.input.on_key_press(key.DOWN, 0)
    _tick(engine, 60)
    engine.input.on_key_release(key.DOWN, 0)
    _tick(engine, 2)
    assert promeneur.zones[:2] == [("entre", "Pré"), ("sort", "Pré")]
    engine.load_scene(1)
    assert engine.scripts.game["arrete"] is True                          # stop()


def test_scripts_en_erreur(tmp_path, caplog):
    autres = [_objet("Casse", 200, 200, "scripts/casse.py"),
              _objet("Vide", 220, 200, "scripts/vide.py"),
              _objet("Syntaxe", 240, 200, "scripts/syntaxe.py"),
              _objet("Absent", 260, 200, "scripts/absent.py"),
              _objet("Coffre", 280, 200, "scripts/coffre.py")]
    with caplog.at_level(logging.WARNING):
        engine = _engine(_projet(tmp_path, autres=autres))
        _tick(engine, 3)
    assert [type(b).__name__ for b in engine.scripts.behaviours] == ["Coffre"]
    assert engine.scripts.behaviours[0].images == 3                       # les autres continuent
    texte = caplog.text
    assert "boum" in texte and "Casse.update" in texte
    assert "ne définit pas de classe Behaviour" in texte
    assert "Erreur dans le script" in texte and "syntaxe.py" in texte
    assert "Script introuvable" in texte
    assert texte.count("Casse.update") == 1                               # une seule fois


def test_modules_et_chemin_rendus_a_l_arret(tmp_path):
    engine = _engine(_projet(tmp_path, autres=[_objet("Coffre", 50, 75, "scripts/coffre.py")]))
    dossier = str(engine.project.root / "scripts")
    assert dossier in sys.path
    assert any(n.startswith("orvyx_script_coffre_") for n in sys.modules)
    noms = list(engine.scripts._module_names)
    engine.stop()
    assert dossier not in sys.path
    assert noms and not any(n in sys.modules for n in noms)
    assert "outils" not in sys.modules                                    # voisin importé


def test_raccourcis_du_comportement(tmp_path):
    coffre = _objet("Coffre", 50, 75, "scripts/coffre.py")
    engine = _engine(_projet(tmp_path, autres=[coffre]))
    b = engine.scripts.behaviours[0]
    assert (b.name, b.x, b.y) == ("Coffre", 50, 75)
    assert b.player is engine.entities.player.entity and b.find("Coffre") is b.entity
    assert not b.moving and b.find("Personne") is None
    b.move_to(60, 80)
    assert (b.x, b.y) == (60, 80)
    emitter = b.emit("feu")
    assert emitter.entity is b.entity
    b.play_sound("assets/sounds/bip.wav")
    assert engine.sound.last_sound.name == "bip.wav"
    assert b.text("menu.resume") == "Reprendre"


# --- pyglet -------------------------------------------------------------------------------

@pytest.fixture
def fenetre():
    """Fenêtre pyglet invisible ; test ignoré sans affichage OpenGL."""
    pyglet = pytest.importorskip("pyglet")
    try:
        window = pyglet.window.Window(320, 240, visible=False)
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"Pas de contexte OpenGL : {e}")
    yield window
    window.close()


def test_points_pyglet(tmp_path, fenetre):
    engine = Engine(Project.load(str(_projet(tmp_path))))
    engine.window = fenetre
    engine.start()
    dot = engine.render.add_dot(engine, 10, 20, 4, (255, 0, 0, 128), layer=5)
    assert tuple(dot.shape.position) == (8, -22) and dot.shape.width == 4   # y retourné
    dot.place(30, 40, 2, (0, 255, 0, 255))
    assert tuple(dot.shape.position) == (29, -41) and dot.shape.visible
    dot.hide()
    assert not dot.shape.visible
    _tick(engine, 30)
    engine.draw()
    assert all(d.shape is not None for d in engine.render.owned(engine.particles))
    engine.stop()
