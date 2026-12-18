"""Moteur, ticket 7.1 : ressources, monde, caméra et rendu."""

import logging

import pytest
from PIL import Image

from orvyx.core import project as core_project
from orvyx.core.scene import EntityData, SceneDocument
from orvyx.core.sprite import SpriteDocument
from orvyx.core.tilemap import ImageLayer, TilemapDocument, TilesetRef
from orvyx.runtime.engine import Engine
from orvyx.runtime.managers import (
    ClickManager, EffectManager, ScoreManager, UnitManager, EconomyManager, StrategyManager, FogManager, MinimapManager,
    AIManager, ActionRunner, CollisionManager, AnimationManager, CameraManager, EntityManager, HealthManager, InputManager, InventoryManager, ObjectManager, ProjectileManager, QuestManager,
    LevelManager, LogicManager, MoverManager, CheckpointManager, PickupManager, PuzzleManager, PhysicsManager, RenderManager, ResourceManager, ScreenManager, UIManager,
    WorldManager, DialogManager, LanguageManager, PreferencesManager, SaveManager, SoundManager,
    LightingManager, ParallaxManager, ParticleManager, ScriptManager, SpawnManager, TowerManager, RaceManager, TransitionManager, WaveManager, WeatherManager,
)
from orvyx.runtime.managers.camera import parse_color
from orvyx.runtime.project import Project


# --- projet de test -------------------------------------------------------------

def _tileset(path, colonnes=4, lignes=2, taille=16):
    """Jeu de tuiles : chaque tuile d'une couleur différente."""
    image = Image.new("RGBA", (colonnes * taille, lignes * taille))
    for i in range(colonnes * lignes):
        x, y = (i % colonnes) * taille, (i // colonnes) * taille
        image.paste((i * 30, 255 - i * 30, 100, 255), (x, y, x + taille, y + taille))
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)


def _carte(root, largeur=4, hauteur=3):
    """Carte ``maps/test.tmj`` : un calque plein (gid 1..), un presque vide,
    un calque caché, un calque d'objets et un calque image."""
    _tileset(root / "assets" / "tiles.png")
    Image.new("RGBA", (20, 10), (255, 0, 0, 255)).save(root / "assets" / "fond.png")
    doc = TilemapDocument(largeur, hauteur)
    doc.add_tileset(TilesetRef(first_gid=1, name="tiles", image="../assets/tiles.png",
                               image_width=64, image_height=32))
    sol = doc.layers[0]
    for y in range(hauteur):
        for x in range(largeur):
            sol.set(x, y, 1 + (x + y) % 8)
    deco = doc.add_tile_layer("Décor")
    deco.set(1, 2, 8)
    deco.opacity = 0.5
    cache = doc.add_tile_layer("Caché")
    cache.set(0, 0, 3)
    cache.visible = False
    doc.add_object_layer("Collisions")
    image_layer = doc.add_image_layer("Fond", "../assets/fond.png")
    assert isinstance(image_layer, ImageLayer)
    image_layer.offset_x, image_layer.offset_y = 8, 4
    (root / "maps").mkdir(exist_ok=True)
    doc.save(root / "maps" / "test.tmj")
    return doc


def _scene(root, *, x=0.0, y=0.0, scale=1.0, camera=None, visible=True):
    """Remplace la scène principale : une carte et, si demandé, une caméra."""
    scene = SceneDocument.blank("test", 640, 480)
    scene.bg_color = "#102030"
    carte = EntityData.create("Carte")
    carte.x, carte.y = x, y
    t = carte.get_component("Transform")
    t.props["scale_x"] = t.props["scale_y"] = scale
    tm = carte.add_component("TilemapRenderer")
    tm.props.update(asset="maps/test.tmj", visible=visible)
    scene.add_entity(carte)
    if camera is not None:
        cam = EntityData.create("Caméra")
        cam.x, cam.y = camera["pos"]
        cam.add_component("Camera").props.update(camera["props"])
        scene.add_entity(cam)
    scene.save(root / core_project.MAIN_SCENE)
    return scene


@pytest.fixture
def root(tmp_path):
    root, _ = core_project.create_project("Jeu", tmp_path, template="Empty",
                                          width=320, height=240)
    _carte(root)
    return root


def _engine(root, **kw):
    engine = Engine(Project.load(str(root)), **kw)
    engine.start()
    return engine


# --- Engine -------------------------------------------------------------------------

def test_engine_managers_par_defaut_dans_l_ordre(root):
    engine = Engine(Project.load(str(root)))
    assert [type(m) for m in engine.managers] == [
        ResourceManager, LanguageManager, PreferencesManager, InputManager, ScreenManager,
        SaveManager, LevelManager, TransitionManager, ActionRunner, LogicManager, DialogManager, ScriptManager, MoverManager, PhysicsManager, CollisionManager, WorldManager, EntityManager,
        AIManager, UnitManager, EconomyManager, StrategyManager, HealthManager, EffectManager, ProjectileManager, CheckpointManager, PickupManager, WaveManager, SpawnManager, ClickManager, TowerManager, RaceManager, PuzzleManager, InventoryManager, QuestManager, ScoreManager, ObjectManager, AnimationManager, ParticleManager, WeatherManager, CameraManager, FogManager, MinimapManager,
        ParallaxManager, LightingManager, SoundManager, UIManager,
        RenderManager]
    assert engine.window is None
    assert engine.view_size == (320.0, 240.0)


# --- ResourceManager ----------------------------------------------------------------

def test_ressources_chemins_et_cache(root):
    engine = _engine(root)
    res = engine.resources
    assert res.resolve("assets/tiles.png") == (root / "assets" / "tiles.png").resolve()
    assert res.resolve("../assets/tiles.png", root / "maps") == (root / "assets" / "tiles.png").resolve()
    image = res.image("assets/tiles.png")
    assert (image.width, image.height) == (64, 32)
    assert res.image(root / "assets" / "tiles.png") is image


def test_ressources_image_absente_signalee_une_fois(root, caplog):
    res = _engine(root).resources
    with caplog.at_level(logging.WARNING):
        assert res.image("assets/absent.png") is None
        assert res.image("assets/absent.png") is None
    assert len([r for r in caplog.records if "absent.png" in r.getMessage()]) == 1


def test_ressources_osprite(root):
    sprite = SpriteDocument.blank(3, 2)
    sprite.set_pixel(0, 0, 0, 0, (255, 0, 0, 255))
    sprite.save_orvyx(root / "assets" / "perso.osprite")
    image = _engine(root).resources.image("assets/perso.osprite")
    assert (image.width, image.height) == (3, 2)
    # Pixel haut-gauche rouge : dans pyglet, c'est la dernière ligne en partant du bas.
    data = image.get_bytes("RGBA", 3 * 4)
    assert data[(1 * 3 + 0) * 4:(1 * 3 + 0) * 4 + 4] == bytes((255, 0, 0, 255))


# --- WorldManager -------------------------------------------------------------------

def test_monde_place_les_tuiles_comme_scened(root):
    _scene(root, x=100, y=50)
    world = _engine(root).world

    assert len(world.maps) == 1
    carte = world.maps[0]
    assert carte.bounds == (100.0, 50.0, 64.0, 48.0)
    assert [lay.name for lay in carte.object_layers] == ["Collisions"]

    sol = [d for d in world.draws if d.layer == 0]
    assert len(sol) == 4 * 3
    premiere = sol[0]
    assert (premiere.x, premiere.y, premiere.width, premiere.height) == (100, 50, 16, 16)
    assert premiere.region == (0, 0, 16, 16)                   # gid 1
    assert premiere.image == (root / "assets" / "tiles.png").resolve()
    derniere = sol[-1]                                          # (3, 2) : gid 1 + 5 % 8 = 6
    assert (derniere.x, derniere.y) == (100 + 48, 50 + 32)
    assert derniere.region == (16, 16, 16, 16)

    deco = [d for d in world.draws if d.layer == 1]
    assert len(deco) == 1 and deco[0].opacity == 0.5
    # Calque caché et calque d'objets ignorés : le calque image prend l'ordre 2.
    fond = [d for d in world.draws if d.layer == 2]
    assert len(fond) == 1
    assert (fond[0].region, fond[0].x, fond[0].y, fond[0].width, fond[0].height) == \
        (None, 108, 54, 20, 10)


def test_monde_echelle_du_transform(root):
    _scene(root, x=10, y=20, scale=2.0)
    world = _engine(root).world
    assert world.maps[0].bounds == (10.0, 20.0, 128.0, 96.0)
    seconde = [d for d in world.draws if d.layer == 0][1]       # tuile (1, 0)
    assert (seconde.x, seconde.y, seconde.width, seconde.height) == (42, 20, 32, 32)


def test_monde_carte_masquee_ou_absente(root, caplog):
    _scene(root, visible=False)
    engine = _engine(root)
    assert engine.world.maps == [] and engine.world.bounds is None

    scene = SceneDocument.blank("x")
    carte = EntityData.create("Carte")
    carte.add_component("TilemapRenderer").props["asset"] = "maps/absente.tmj"
    scene.add_entity(carte)
    with caplog.at_level(logging.WARNING):
        engine.events.emit("scene.loaded", scene)
    assert engine.world.maps == []
    assert any("absente.tmj" in r.getMessage() for r in caplog.records)


def test_monde_publie_ses_limites_et_se_vide_a_l_arret(root):
    _scene(root, x=5, y=6)
    engine = Engine(Project.load(str(root)))
    recu = []
    engine.events.subscribe("world.loaded", recu.append)
    engine.start()
    assert recu == [(5.0, 6.0, 64.0, 48.0)]
    engine.stop()
    assert engine.world.maps == [] and engine.world.draws == []


# --- CameraManager ------------------------------------------------------------------

def test_camera_reprend_la_camera_principale(root):
    _scene(root, camera={"pos": (30, 40),
                         "props": {"zoom": 2.0, "is_main": True, "bg_color": "#ff8000"}})
    camera = _engine(root).camera
    assert camera.position == (30, 40)
    assert camera.zoom == 2.0
    assert camera.background == (255, 128, 0)
    assert camera.bounds == (0.0, 0.0, 64.0, 48.0)       # publié par le monde


def test_camera_sans_camera_dans_la_scene(root):
    _scene(root)
    camera = _engine(root).camera
    assert camera.position == (320, 240)                  # centre de la scène 640×480
    assert camera.zoom == 1.0
    assert camera.background == (0x10, 0x20, 0x30)


def test_camera_limites(root):
    _scene(root)
    camera = _engine(root).camera
    camera.bounds = (0, 0, 1000, 800)
    camera.zoom = 2.0                                     # vue : 160 × 120
    camera.position = (10, 10)
    assert camera.view_position == (80, 60)
    camera.position = (990, 790)
    assert camera.view_position == (920, 740)
    camera.position = (500, 400)
    assert camera.view_position == (500, 400)
    camera.bounds = (100, 100, 50, 40)                    # carte plus petite que la vue
    assert camera.view_position == (125, 120)
    camera.bounds = None
    camera.position = (-5, -5)
    assert camera.view_position == (-5, -5)


def test_camera_zoom_borne_et_conversion_ecran(root):
    _scene(root)
    camera = _engine(root).camera
    camera.zoom = 50
    assert camera.zoom == CameraManager.MAX_ZOOM
    camera.zoom = 0
    assert camera.zoom == CameraManager.MIN_ZOOM
    camera.bounds = None
    camera.zoom = 2.0
    camera.position = (100, 100)
    # Fenêtre 320 × 240 : son centre est le centre de la vue ; y pyglet vers le haut.
    assert camera.screen_to_world(160, 120) == (100, 100)
    assert camera.screen_to_world(0, 240) == (20, 40)


def test_camera_suit_une_cible(root):
    _scene(root)
    engine = _engine(root)
    camera = engine.camera
    camera.bounds = None                                  # la carte (64 × 48) bornerait la vue
    cible = [50.0, 60.0]
    camera.follow(lambda: cible)
    engine.update(0.01)
    assert camera.position == (50, 60)
    cible[:] = [70.0, 80.0]
    engine.update(0.01)
    assert camera.position == (70, 80)
    camera.follow(None)
    cible[:] = [0.0, 0.0]
    engine.update(0.01)
    assert camera.position == (70, 80)


def test_camera_tremblement_decroit(root):
    _scene(root)
    engine = _engine(root)
    camera = engine.camera
    camera.bounds = None
    camera.position = (100, 100)
    camera.random.seed(1)
    camera.shake(10, 1.0)
    assert camera.shaking
    engine.update(0.25)
    x, y = camera.view_position
    assert (x, y) != (100, 100)
    assert abs(x - 100) <= 7.5 and abs(y - 100) <= 7.5    # amplitude : 10 × 0,75
    engine.update(1.0)
    assert not camera.shaking
    assert camera.view_position == (100, 100)
    camera.shake(0, 1.0)
    assert not camera.shaking


def test_parse_color():
    assert parse_color("#1f3a24") == (0x1f, 0x3a, 0x24)
    assert parse_color("n'importe", "#ffffff") == (255, 255, 255)
    assert parse_color("") == (0, 0, 0)


# --- RenderManager ------------------------------------------------------------------

def test_rendu_inactif_sans_fenetre(root):
    _scene(root)
    engine = _engine(root)
    assert not engine.render.active
    image = engine.render.add_image(engine.world, root / "assets" / "tiles.png", 3, 4)
    assert image.sprite is None
    assert (image.x, image.y, image.width, image.height) == (3, 4, 64, 32)
    image.move(5, 6)
    assert (image.x, image.y) == (5, 6)
    engine.draw()                                         # sans effet, sans erreur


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


def test_rendu_cree_les_sprites_en_coordonnees_pyglet(root, fenetre):
    _scene(root, x=100, y=50)
    engine = Engine(Project.load(str(root)))
    engine.window = fenetre
    engine.start()
    render = engine.render
    assert render.active

    images = render.owned(engine.world)
    assert len(images) == len(engine.world.draws) == 4 * 3 + 1 + 1
    sprites = [i.sprite for i in images]
    premier = sprites[0]                                  # tuile (0, 0) de 16 px en (100, 50)
    assert (premier.x, premier.y) == (100, -(50 + 16))
    assert (premier.width, premier.height) == (16, 16)
    assert premier.opacity == 255
    deco = sprites[12]
    assert deco.opacity == 128

    engine.update(0.01)
    engine.draw()
    assert fenetre.context.clear_color[:3] == pytest.approx((0x10 / 255, 0x20 / 255, 0x30 / 255))

    # Rechargement : les anciennes images disparaissent.
    engine.load_scene(0)
    assert len(render.owned(engine.world)) == len(images)
    assert all(i not in render.owned(engine.world) and i.sprite is None for i in images)
    engine.stop()
    assert not any(render._owned.values())


def test_echelle_des_distances_selon_la_case(tmp_path):
    from aide_iso_strategie import projet
    engine = projet(tmp_path, [])
    assert engine.world.maps[0].cell_size == (32.0, 32.0)
    assert engine.world.distance_scale == 2.0                       # deux fois la case de référence
    engine.world.maps[0].cell_size = (16.0, 16.0)
    assert engine.world.distance_scale == 1.0
    engine.world.maps[0].cell_size = (8.0, 8.0)
    assert engine.world.distance_scale == 1.0                       # jamais moins de 1
