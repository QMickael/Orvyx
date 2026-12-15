"""Moteur, ticket 7.4 : niveaux, écrans, interface."""

import json

import pytest
from pyglet.window import key

from test_degats_contact import _fin_du_fondu

from orvyx.core import project as core_project
from orvyx.core.scene import EntityData, SceneDocument
from orvyx.core.tilemap import TilemapDocument, TilemapObject
from orvyx.runtime.engine import Engine
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.level import ARRIVAL_GRACE
from orvyx.runtime.project import Project


# --- projet de test : un village et une maison ---------------------------------------

def _carte(root, nom, objets):
    doc = TilemapDocument(20, 15)
    calque = doc.add_object_layer("Événements")
    for obj in objets:
        calque.add_object(obj)
    (root / "maps").mkdir(exist_ok=True)
    doc.save(root / "maps" / f"{nom}.tmj")


def _heros(x, y, sante=None):
    heros = EntityData.create("Héros", x, y)
    heros.tags = ["joueur"]
    heros.add_component("PlayerController").props["speed"] = 60.0
    heros.add_component("RigidBody").props.update(friction=0.0, gravity_scale=0.0)
    heros.add_component("BoxCollider").props.update(width=10.0, height=6.0, offset_y=5.0)
    if sante is not None:
        heros.add_component("Health").props.update(maximum=10, current=sante)
    camera = EntityData.create("Caméra", x, y)
    camera.add_component("Camera").props["is_main"] = True
    heros.children.append(camera)
    return heros


def _scene(root, nom, carte, heros):
    scene = SceneDocument.blank(nom, 320, 240)
    entite = EntityData.create("Carte")
    entite.add_component("TilemapRenderer").props["asset"] = f"maps/{carte}.tmj"
    scene.add_entity(entite)
    scene.add_entity(heros)
    (root / "scenes").mkdir(exist_ok=True)
    scene.save(root / "scenes" / f"{nom}.scene")


def _projet(tmp_path, *, titre=False):
    root, _ = core_project.create_project("Jeu", tmp_path, template="Empty",
                                          width=320, height=240, fps=60,
                                          languages=["fr"], default_lang="fr")
    _carte(root, "village", [
        TilemapObject(0, "Porte", "rect", 40, 60, 20, 16,
                      properties={"cible": "scenes/maison.scene", "arrivee": "Entrée"}),
        TilemapObject(0, "Devant la porte", "point", 50, 120),
        TilemapObject(0, "Porte cassée", "rect", 200, 90, 20, 20,
                      properties={"cible": "scenes/nulle_part.scene"}),
    ])
    _carte(root, "maison", [
        TilemapObject(0, "Entrée", "rect", 140, 180, 20, 10),
        TilemapObject(0, "Sortie", "rect", 140, 220, 20, 20,
                      properties=[{"name": "cible", "type": "string", "value": "scenes/village.scene"},
                                  {"name": "arrivee", "type": "string", "value": "Devant la porte"}]),
    ])
    _scene(root, "village", "village", _heros(50, 100, sante=7))
    _scene(root, "maison", "maison", _heros(20, 20))
    manifeste = next(root.glob("*.orvyx"))
    data = json.loads(manifeste.read_text())
    data["scenes"] = ["scenes/village.scene", "scenes/maison.scene"]
    data["engine"]["title_screen"] = titre
    manifeste.write_text(json.dumps(data))
    return root


def _engine(root):
    engine = Engine(Project.load(str(root)))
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


def _marche(engine, symbole, secondes):
    engine.input.on_key_press(symbole, 0)
    _tick(engine, round(secondes * 60))
    engine.input.on_key_release(symbole, 0)
    _tick(engine, 2)


def _heros_de(engine):
    return engine.entities.player.entity


# --- moteur : pause, scène par fichier, quitter ---------------------------------------

class Compteur(Manager):
    name = "compteur"
    pausable = True

    def __init__(self, engine):
        super().__init__(engine)
        self.n = 0

    def update(self, dt):
        self.n += 1


def test_la_pause_fige_les_managers_pausables(tmp_path):
    engine = Engine(Project.load(str(_projet(tmp_path))), managers=[Compteur])
    engine.start()
    engine.update(0.1)
    engine.paused = True
    engine.update(0.1)
    assert engine.compteur.n == 1
    assert {m.name for m in Engine(engine.project).managers if m.pausable} == {
        "logic", "dialog", "scripts", "movers", "physics", "collision", "entities", "ai", "units", "economy", "strategy", "health", "effects", "projectiles", "pickups", "waves", "spawns", "clicks", "race", "puzzles", "objects",
        "animation", "particles", "weather", "camera", "fog", "minimap"}


def test_charger_une_scene_par_son_fichier(tmp_path):
    engine = Engine(Project.load(str(_projet(tmp_path))), managers=[])
    engine.start()
    assert engine.scene_path.name == "village.scene"
    engine.load_scene("scenes/maison.scene")
    assert engine.scene.name == "maison" and engine.scene_path.name == "maison.scene"
    with pytest.raises(FileNotFoundError):
        engine.load_scene("scenes/nulle_part.scene")
    assert engine.scene.name == "maison"


def test_quitter_pendant_une_image_attend_sa_fin(tmp_path):
    vus = []

    class Quitte(Manager):
        name = "quitte"

        def update(self, dt):
            self.engine.quit()

    class Apres(Manager):
        name = "apres"

        def update(self, dt):
            vus.append(self.engine.running)

    engine = Engine(Project.load(str(_projet(tmp_path))), managers=[Quitte, Apres])
    engine.start()
    engine.update(0.1)
    assert vus == [True] and not engine.running


# --- entrées --------------------------------------------------------------------------

def test_echap_met_en_pause_sans_fermer(tmp_path):
    engine = _engine(_projet(tmp_path))
    assert engine.input.on_key_press(key.ESCAPE, 0) is True      # pyglet ne ferme pas
    assert engine.input.on_key_press(key.LEFT, 0) is None
    _tick(engine)
    assert engine.input.is_down("pause")


def test_le_stick_parcourt_les_menus_sans_fausser_l_axe(tmp_path):
    class Manette:
        a = b = x = y = start = back = False
        leftstick = (0.0, -0.8)        # pyglet : y vers le haut, donc vers le bas
        dpad = (0.0, 0.0)

    engine = _engine(_projet(tmp_path))
    engine.input.controllers.append(Manette())
    _tick(engine)
    assert engine.input.is_down("move_down") and engine.input.pressed("move_down")
    assert engine.input.axis() == pytest.approx((0.0, 0.8))      # inclinaison gardée


# --- écrans ---------------------------------------------------------------------------

def test_sans_menu_titre_on_joue_directement(tmp_path):
    engine = _engine(_projet(tmp_path))
    assert engine.screens.names == ["game"] and not engine.paused
    _tick(engine)
    assert engine.ui.menu_lines == []


def test_menu_jeu_pause_reprise(tmp_path):
    engine = _engine(_projet(tmp_path, titre=True))
    heros = _heros_de(engine)
    assert engine.screens.names == ["game", "title"] and engine.paused
    _marche(engine, key.RIGHT, 0.3)
    assert (heros.x, heros.y) == (50, 100)                        # le monde est figé
    assert engine.ui.menu_lines == ["Nouvelle partie", "Options", "Quitter"]
    assert engine.ui.health is None                               # écran opaque

    _tape(engine, key.RETURN)                                     # Nouvelle partie
    assert engine.screens.names == ["game"] and not engine.paused
    _marche(engine, key.RIGHT, 0.3)
    assert heros.x > 60

    _tape(engine, key.ESCAPE)                                     # pause
    assert engine.screens.names == ["game", "pause"] and engine.paused
    assert engine.ui.menu_lines == ["Reprendre", "Sauvegarder", "Inventaire", "Quêtes",
                                    "Options", "Menu principal", "Quitter le jeu"]
    x = heros.x
    _marche(engine, key.RIGHT, 0.3)
    assert heros.x == x
    _tape(engine, key.ESCAPE)                                     # reprise
    assert engine.screens.names == ["game"]
    _marche(engine, key.RIGHT, 0.3)
    assert heros.x > x


def test_menus_options_retour_et_menu_principal(tmp_path):
    engine = _engine(_projet(tmp_path, titre=True))
    _tape(engine, key.RETURN)
    _marche(engine, key.RIGHT, 0.3)
    _tape(engine, key.P)
    for _ in range(4):
        _tape(engine, key.DOWN)
    _tape(engine, key.RETURN)                                     # Options
    assert engine.screens.names == ["game", "pause", "options"]
    assert engine.ui.menu_lines == ["Plein écran : non", "Musique : 100 %", "Sons : 100 %",
                                    "Commandes", "Retour"]
    _tape(engine, key.RETURN)                                     # sans fenêtre : rien
    _tape(engine, key.BACKSPACE)                                  # retour
    assert engine.screens.names == ["game", "pause"]
    _tape(engine, key.DOWN)
    _tape(engine, key.RETURN)                                     # Menu principal
    assert engine.screens.names == ["game", "title"]
    _tape(engine, key.BACKSPACE)                                  # pas de retour au titre
    assert engine.screens.names == ["game", "title"]
    _tape(engine, key.RETURN)                                     # Nouvelle partie : on repart
    _fin_du_fondu(engine)
    assert engine.screens.names == ["game"]
    assert (_heros_de(engine).x, _heros_de(engine).y) == (50, 100)


def test_quitter_depuis_le_menu(tmp_path):
    engine = _engine(_projet(tmp_path, titre=True))
    _tape(engine, key.UP)                                         # Quitter (le menu boucle)
    engine.input.on_key_press(key.RETURN, 0)
    _tick(engine)
    assert not engine.running


# --- niveaux --------------------------------------------------------------------------

def test_une_porte_mene_a_une_autre_carte(tmp_path):
    engine = _engine(_projet(tmp_path))
    changements = []
    engine.events.subscribe("level.changed", lambda s, a: changements.append((s.name, a)))
    engine.input.on_key_press(key.UP, 0)                          # vers la porte…
    for _ in range(60):
        _tick(engine)
        if changements:
            break
    engine.input.on_key_release(key.UP, 0)                        # …lâchée à l'arrivée
    _fin_du_fondu(engine)
    assert changements == [("maison", "Entrée")]
    heros = _heros_de(engine)
    assert engine.scene.name == "maison"
    assert (heros.x, heros.y) == pytest.approx((150, 185), abs=1.5)   # centre de « Entrée »
    assert heros.children[0].x == pytest.approx(heros.x)             # la caméra suit
    assert heros.get_component("Health").props["current"] == 7       # la santé suit

    _marche(engine, key.DOWN, 1.0)                                # sortie (propriétés Tiled en liste)
    _fin_du_fondu(engine)
    assert changements[-1] == ("village", "Devant la porte")
    heros = _heros_de(engine)
    assert engine.scene.name == "village"
    assert heros.x == pytest.approx(50)


def test_arriver_sur_une_porte_ne_renvoie_pas_en_arriere(tmp_path):
    root = _projet(tmp_path)
    engine = _engine(root)
    assert engine.level.change("scenes/maison.scene", "Sortie")   # arrivée dans la sortie
    _tick(engine, 3)
    assert engine.scene.name == "maison"
    _tick(engine, round(ARRIVAL_GRACE * 60) + 2)
    assert engine.scene.name == "maison"                          # on y est déjà : pas de nouvelle entrée


def test_une_porte_cassee_ne_fait_rien(tmp_path, caplog):
    engine = _engine(_projet(tmp_path))
    heros = _heros_de(engine)
    heros.x, heros.y = 210, 92                                    # dans « Porte cassée »
    _tick(engine, 4)
    _fin_du_fondu(engine)
    assert engine.scene.name == "village"
    assert "nulle_part" in caplog.text
    assert not engine.level.place_player("Inconnu")
    assert engine.level.spawn_point("Devant la porte") == (50, 120)


def test_nouvelle_partie_apres_une_partie_repart_du_debut(tmp_path):
    engine = _engine(_projet(tmp_path, titre=True))
    _tape(engine, key.RETURN)
    _marche(engine, key.UP, 0.6)
    _fin_du_fondu(engine)
    assert engine.scene.name == "maison"
    engine.screens.show_title()
    _tick(engine)
    _tape(engine, key.RETURN)
    _fin_du_fondu(engine)
    assert engine.scene.name == "village"


# --- interface ------------------------------------------------------------------------

def test_barre_de_vie(tmp_path):
    engine = _engine(_projet(tmp_path))
    _tick(engine)
    assert engine.ui.health == (7, 10)
    _heros_de(engine).get_component("Health").props["current"] = 99
    _tick(engine)
    assert engine.ui.health == (10, 10)                           # bornée
    engine.level.change("scenes/maison.scene")
    _heros_de(engine).components = [c for c in _heros_de(engine).components
                                    if c.type_id != "Health"]
    _tick(engine)
    assert engine.ui.health is None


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


def test_elements_d_interface_pyglet(tmp_path, fenetre):
    engine = Engine(Project.load(str(_projet(tmp_path, titre=True))))
    engine.window = fenetre
    engine.start()
    _tick(engine)
    render = engine.render
    rect = render.add_rect(engine, 10, 20, 100, 30, (255, 0, 0))
    assert rect.shape.position == (10, 240 - 20 - 30)            # y retourné
    assert rect.color == (255, 0, 0, 255)
    rect.set(y=0, color=(0, 0, 255, 128))
    assert rect.shape.position == (10, 210) and tuple(rect.shape.color) == (0, 0, 255, 128)
    texte = render.add_text(engine, "Bonjour", 160, 40, anchor_x="center")
    assert texte.shape.text == "Bonjour" and texte.shape.y == 200
    texte.set(text="Salut", visible=False)
    assert texte.shape.text == "Salut" and not texte.shape.visible
    render.remove_owner(engine)
    assert rect.shape is None and texte.shape is None
    menu = [w for w in render.owned(engine.ui._menu) if w.kind == "text"]
    assert [w.text for w in menu][:2] == ["Jeu", "›  Nouvelle partie  ‹"]
    engine.draw()
    engine.stop()
