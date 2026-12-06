"""Moteur, ticket 7.2 : entrées, entités, objets et animation."""

import pytest
from PIL import Image
from pyglet.window import key

from orvyx.core import project as core_project
from orvyx.core.scene import EntityData, SceneDocument
from orvyx.runtime import roles
from orvyx.runtime.engine import Engine
from orvyx.runtime.managers.animation import parse_frames
from orvyx.runtime.managers.entities import facing
from orvyx.runtime.project import Project
from orvyx.runtime.sprites import SPRITE_LAYER_BASE


# --- projet de test -------------------------------------------------------------

def _images(root):
    sprites = root / "assets" / "sprites"
    sprites.mkdir(parents=True, exist_ok=True)
    Image.new("RGBA", (16, 16), (255, 255, 255, 255)).save(sprites / "heros.png")
    Image.new("RGBA", (10, 12), (255, 255, 255, 255)).save(sprites / "coffre.png")
    # Planche 3 × 4 de 16 × 20 : chaque image a sa couleur.
    planche = Image.new("RGBA", (48, 80))
    for row in range(4):
        for col in range(3):
            planche.paste((col * 80, row * 60, 50, 255), (col * 16, row * 20, col * 16 + 16, row * 20 + 20))
    planche.save(sprites / "marche.png")


def _entite(nom, x, y, *, sprite="", tags=(), composants=None):
    e = EntityData.create(nom, x, y)
    e.tags = list(tags)
    if sprite:
        e.add_component("Sprite").props["asset"] = sprite
    for type_id, props in (composants or {}).items():
        composant = e.get_component(type_id) or e.add_component(type_id)
        composant.props.update(props)
    return e


def _scene(root, *, vitesse=50.0, avec_camera=True):
    scene = SceneDocument.blank("test", 640, 480)
    heros = _entite("Héros", 100, 100, sprite="assets/sprites/heros.png", composants={
        "Animation": {"sheet": "assets/sprites/marche.png", "columns": 3, "rows": 4, "fps": 10.0,
                      "directions": "down,left,right,up", "idle": "0", "walk": "1,2"},
        "PlayerController": {"speed": vitesse},
    })
    if avec_camera:
        camera = _entite("Caméra", 100, 100, composants={"Camera": {"zoom": 2.0, "is_main": True}})
        heros.children.append(camera)
    scene.add_entity(heros)
    scene.add_entity(_entite("Ancien", 200, 50, sprite="assets/sprites/heros.png", tags=["PNJ"]))
    scene.add_entity(_entite("Loup", 300, 80, tags=["ennemi"]))
    scene.add_entity(_entite("Coffre", 150, 160, sprite="assets/sprites/coffre.png", tags=["interactif"],
                             composants={"Transform": {"scale_x": 2.0, "rotation": 90.0}}))
    scene.entities[-1].get_component("Sprite").props.update(opacity=0.5, tint="#ff0000")
    scene.add_entity(_entite("Vide", 0, 0))
    scene.save(root / core_project.MAIN_SCENE)
    return scene


@pytest.fixture
def root(tmp_path):
    root, _ = core_project.create_project("Jeu", tmp_path, template="Empty",
                                          width=320, height=240)
    _images(root)
    _scene(root)
    return root


def _engine(root, window=None):
    engine = Engine(Project.load(str(root)))
    engine.window = window
    engine.start()
    return engine


def _appui(engine, *symboles):
    for s in symboles:
        engine.input.on_key_press(s, 0)


def _relache(engine, *symboles):
    for s in symboles:
        engine.input.on_key_release(s, 0)


# --- rôles --------------------------------------------------------------------------

def test_roles():
    joueur = _entite("J", 0, 0, composants={"PlayerController": {}})
    joueur_tag = _entite("J2", 0, 0, tags=["Joueur"])
    pnj = _entite("P", 0, 0, tags=[" npc "])
    ennemi = _entite("E", 0, 0, tags=["enemy"])
    coffre = _entite("C", 0, 0, sprite="c.png", tags=["interactif"])
    vide = _entite("V", 0, 0)
    assert [roles.kind(e) for e in (joueur, joueur_tag, pnj, ennemi, coffre)] == \
        ["player", "player", "npc", "enemy", "object"]
    assert roles.is_actor(pnj) and not roles.is_object(pnj)
    assert roles.is_object(coffre) and not roles.is_actor(coffre)
    assert not roles.is_object(vide) and not roles.is_actor(vide)


def test_managers_repartissent_la_scene(root):
    engine = _engine(root)
    assert [(a.entity.name, a.kind) for a in engine.entities.actors] == \
        [("Héros", "player"), ("Ancien", "npc"), ("Loup", "enemy")]
    assert engine.entities.player.entity.name == "Héros"
    assert engine.entities.player.speed == 50.0
    assert engine.entities.find(engine.entities.actors[2].entity.uid).drawable is None   # sans sprite
    assert [o.entity.name for o in engine.objects.objects] == ["Coffre"]
    assert engine.objects.with_tag("Interactif")[0].entity.name == "Coffre"


# --- InputManager -------------------------------------------------------------------

def test_entrees_axe_et_diagonale(root):
    engine = _engine(root)
    entrees = engine.input
    engine.update(0)
    assert entrees.axis() == (0.0, 0.0)
    _appui(engine, key.RIGHT)
    engine.update(0)
    assert entrees.axis() == (1.0, 0.0)
    _appui(engine, key.Z)                                  # haut en AZERTY
    engine.update(0)
    dx, dy = entrees.axis()
    assert dx == pytest.approx(0.7071, abs=1e-4) and dy == pytest.approx(-0.7071, abs=1e-4)
    _relache(engine, key.RIGHT, key.Z)
    _appui(engine, key.LEFT, key.D)                        # gauche + droite s'annulent
    engine.update(0)
    assert entrees.axis() == (0.0, 0.0)


def test_entrees_pressed_une_seule_image(root):
    engine = _engine(root)
    entrees = engine.input
    _appui(engine, key.SPACE)
    engine.update(0)
    assert entrees.pressed("confirm") and entrees.is_down("confirm")
    engine.update(0)
    assert not entrees.pressed("confirm") and entrees.is_down("confirm")
    _relache(engine, key.SPACE)
    engine.update(0)
    assert not entrees.is_down("confirm")
    # Appui et relâchement entre deux images : compté une fois.
    _appui(engine, key.SPACE)
    _relache(engine, key.SPACE)
    engine.update(0)
    assert entrees.pressed("confirm")
    engine.update(0)
    assert not entrees.is_down("confirm")


def test_entrees_perte_du_focus_et_liaison(root):
    engine = _engine(root)
    entrees = engine.input
    _appui(engine, key.UP)
    entrees.release_all()
    engine.update(0)
    assert not entrees.is_down("move_up")
    entrees.bind("dash", key.LSHIFT)
    _appui(engine, key.LSHIFT)
    engine.update(0)
    assert entrees.pressed("dash")


class _Manette:
    def __init__(self, stick=(0.0, 0.0), dpad=(0.0, 0.0), **boutons):
        self.leftstick, self.dpad = stick, dpad
        for nom in ("a", "b", "x", "y", "start", "back"):
            setattr(self, nom, boutons.get(nom, False))


def test_entrees_manette(root):
    engine = _engine(root)
    entrees = engine.input
    manette = _Manette(stick=(0.0, 1.0), a=True)          # stick vers le haut (y pyglet)
    entrees.controllers.append(manette)
    engine.update(0)
    assert entrees.axis() == (0.0, -1.0)
    assert entrees.pressed("confirm")
    manette.leftstick, manette.a = (0.1, 0.1), False       # dans la zone morte
    manette.dpad = (-1.0, 0.0)
    engine.update(0)
    assert entrees.axis() == (-1.0, 0.0)
    assert not entrees.is_down("confirm")


# --- EntityManager ------------------------------------------------------------------

def test_le_joueur_se_deplace_avec_ses_enfants(root):
    engine = _engine(root)
    heros = engine.entities.player
    camera = heros.entity.children[0]
    _appui(engine, key.RIGHT)
    engine.update(0.5)
    assert (heros.entity.x, heros.entity.y) == (125, 100)          # 50 px/s × 0,5 s
    assert (camera.x, camera.y) == (125, 100)
    assert heros.drawable.x == 125
    assert 110 < engine.camera.position[0] < 125                   # la caméra suit, amortie
    assert engine.camera.position[1] == pytest.approx(100)
    assert heros.facing == "right" and heros.moving
    _relache(engine, key.RIGHT)
    _appui(engine, key.UP)
    engine.update(0.2)
    assert (heros.entity.x, heros.entity.y) == (125, 90)
    assert heros.facing == "up"
    _relache(engine, key.UP)
    engine.update(0.1)
    assert not heros.moving and heros.facing == "up"


def test_les_pnj_ne_bougent_pas(root):
    engine = _engine(root)
    _appui(engine, key.DOWN)
    engine.update(1.0)
    ancien = engine.entities.actors[1]
    assert (ancien.entity.x, ancien.entity.y) == (200, 50)


def test_direction_regardee():
    assert facing(1, 0, "down") == "right"
    assert facing(-1, 0.2, "down") == "left"
    assert facing(0.1, -1, "left") == "up"
    assert facing(1, 1, "right") == "right"                # diagonale : garde la direction
    assert facing(1, 1, "up") == "down"                    # … sinon la verticale


# --- AnimationManager ---------------------------------------------------------------

def test_animation_planche_et_clips(root):
    engine = _engine(root)
    heros = engine.entities.player
    etat = engine.animation.state(heros.entity)
    assert etat.frame_size == (16, 20)
    assert etat.sheet == (root / "assets" / "sprites" / "marche.png").resolve()
    assert (etat.clip, etat.direction, etat.region) == ("idle", "down", (0, 0, 16, 20))
    assert (heros.drawable.width, heros.drawable.height) == (16, 20)
    assert heros.drawable.region == (0, 0, 16, 20)

    _appui(engine, key.LEFT)
    engine.update(0.05)                                    # walk, image 1 : colonne 1
    assert (etat.clip, etat.direction) == ("walk", "left")
    assert heros.drawable.region == (16, 20, 16, 20)
    engine.update(0.1)                                     # 0,15 s à 10 i/s : colonne 2
    assert heros.drawable.region == (32, 20, 16, 20)
    engine.update(0.1)                                     # 0,25 s : retour à la colonne 1
    assert heros.drawable.region == (16, 20, 16, 20)
    _relache(engine, key.LEFT)
    engine.update(0.05)
    assert etat.clip == "idle" and heros.drawable.region == (0, 20, 16, 20)


def test_animation_detachee_au_rechargement(root):
    engine = _engine(root)
    ancien_uid = engine.entities.player.entity.uid
    engine.load_scene(0)
    nouveau = engine.entities.player
    assert nouveau.entity.uid == ancien_uid
    assert engine.animation.state(nouveau.entity).drawable is nouveau.drawable
    assert len(engine.animation._states) == 1


def test_animation_sans_sprite_ni_planche(root):
    scene = SceneDocument.blank("x")
    marcheur = _entite("M", 10, 10, tags=["pnj"], composants={
        "Animation": {"sheet": "assets/sprites/marche.png", "columns": 3, "rows": 4}})
    perdu = _entite("P", 10, 10, tags=["pnj"], composants={"Animation": {"sheet": "absent.png"}})
    scene.add_entity(marcheur)
    scene.add_entity(perdu)
    engine = _engine(root)
    engine.events.emit("scene.loaded", scene)
    m, p = engine.entities.actors
    assert m.drawable is not None and m.drawable.region == (0, 0, 16, 20)
    assert p.drawable is None and engine.animation.state(p.entity) is None


def test_parse_frames():
    assert parse_frames("1, 2;3") == [1, 2, 3]
    assert parse_frames("a, 4, ") == [4]
    assert parse_frames("") == []


# --- sprites des objets ---------------------------------------------------------------

def test_sprite_d_objet_comme_scened(root):
    engine = _engine(root)
    coffre = engine.objects.objects[0].drawable
    assert (coffre.x, coffre.y) == (150, 160)              # centré sur l'entité
    assert coffre.anchor == "center"
    assert (coffre.width, coffre.height) == (20, 12)       # 10 × 12, échelle x 2
    assert coffre.rotation == 90.0
    assert coffre.opacity == 0.5
    assert coffre.color == (255, 0, 0)
    assert coffre.layer == SPRITE_LAYER_BASE + 160


def test_tri_par_y(root):
    engine = _engine(root)
    heros = engine.entities.player
    _appui(engine, key.DOWN)
    engine.update(1.5)                                     # y : 100 → 175, sous le coffre (160)
    assert heros.drawable.layer == SPRITE_LAYER_BASE + 175
    assert heros.drawable.layer > engine.objects.objects[0].drawable.layer


# --- avec une fenêtre OpenGL ------------------------------------------------------------

@pytest.fixture
def fenetre():
    """Fenêtre pyglet invisible ; test ignoré sans affichage OpenGL."""
    pyglet = pytest.importorskip("pyglet")
    try:
        window = pyglet.window.Window(64, 48, visible=False)
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"Pas de contexte OpenGL : {e}")
    yield window
    window.close()


def _coins(sprite):
    """(gauche, bas, droite, haut) du quadrilatère réellement dessiné
    (pyglet 3 : sommets relatifs à la position du sprite)."""
    v = list(sprite._vertex_list.position[:])
    xs, ys = [x + sprite.x for x in v[0::3]], [y + sprite.y for y in v[1::3]]
    return min(xs), min(ys), max(xs), max(ys)


def test_sprites_pyglet(root, fenetre):
    engine = _engine(root, fenetre)
    heros = engine.entities.player.drawable
    sprite = heros.sprite
    assert sprite.position[:2] == (100, -100)              # centre, y retourné
    assert (sprite.width, sprite.height) == (16, 20)
    assert _coins(sprite) == (92, -110, 108, -90)          # dessiné centré sur l'entité
    coffre = engine.objects.objects[0].drawable.sprite
    assert coffre.color == (255, 0, 0, 128)                # teinte et opacité ensemble
    assert coffre.rotation == 90.0
    assert (coffre.width, coffre.height) == (20, 12)

    _appui(engine, key.RIGHT)
    engine.update(0.05)
    assert sprite.position[:2] == (102.5, -100)
    assert sprite.image is engine.render._region(heros.image, (16, 40, 16, 20))
    assert _coins(sprite) == (94.5, -110, 110.5, -90)      # nouvelle image, toujours centrée
    engine.draw()
    engine.stop()
    assert heros.sprite is None
