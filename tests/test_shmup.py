"""Shoot'em up : tirs et projectiles, défilement automatique, joueur tenu
dans l'écran, ennemis qui attendent la vue."""

import json
import math

import pytest
from PIL import Image
from pyglet.window import key
from test_degats_contact import _ecoute, _engine, _entite, _tick, _vie

from orvyx.core import project as core_project
from orvyx.core.scene import ADDABLE_COMPONENTS, ComponentData, EntityData, SceneDocument
from orvyx.core.tilemap import TilemapDocument, TilemapObject
from orvyx.runtime import actions as fmt
from orvyx.runtime.managers.projectiles import MAX_BULLETS


def _vaisseau(x, y, *, vie=3, on_screen=False, **tir):
    joueur = EntityData.create("Vaisseau", x, y)
    joueur.add_component("PlayerController").props.update(speed=100.0, on_screen=on_screen)
    joueur.add_component("RigidBody").props.update(friction=0.0, gravity_scale=0.0)
    joueur.add_component("BoxCollider").props.update(width=10.0, height=8.0)
    joueur.add_component("Sprite").props["asset"] = "assets/heros.png"
    joueur.add_component("Health").props.update(maximum=vie, current=vie, invulnerable=0.0)
    if tir:
        joueur.add_component("Shooter").props.update(
            {"fire": "key", "target": "enemies", "direction": 0.0, "cooldown": 0.1,
             "delay": 0.0, **tir})
    return joueur


def _ennemi(nom, x, y, *, vie=2, tir=None, mover=None):
    ennemi = EntityData.create(nom, x, y)
    ennemi.tags = ["ennemi"]
    ennemi.add_component("BoxCollider").props.update(width=12.0, height=12.0)
    ennemi.add_component("Sprite").props["asset"] = "assets/heros.png"
    ennemi.add_component("Health").props.update(maximum=vie, current=vie, invulnerable=0.0)
    if tir is not None:
        ennemi.add_component("Shooter").props.update({"delay": 0.0, **tir})
    if mover is not None:
        ennemi.add_component("Mover").props.update(mover)
    return ennemi


def _camera(x, y, **props):
    camera = EntityData.create("Caméra", x, y)
    camera.add_component("Camera").props.update({"is_main": True, "smoothing": 0.0, **props})
    return camera


def _projet(tmp_path, entites, *, largeur=20, mur=None):
    """Projet sans gravité, carte de ``largeur`` cases de 16 px sur 15 (vue 320 × 240)."""
    root, _ = core_project.create_project("Jeu", tmp_path, template="Empty", width=320,
                                          height=240, fps=60, languages=["fr"],
                                          default_lang="fr")
    (root / "assets").mkdir(exist_ok=True)
    Image.new("RGBA", (8, 8), (200, 50, 50, 255)).save(root / "assets" / "heros.png")
    carte = TilemapDocument(largeur, 15)
    carte.add_object_layer("Événements")
    if mur is not None:
        carte.add_object_layer("Collisions").add_object(TilemapObject(0, "Mur", "rect", *mur))
    (root / "maps").mkdir()
    carte.save(root / "maps" / "carte.tmj")
    scene = SceneDocument.blank("niveau", largeur * 16, 240)
    entite = EntityData.create("Carte")
    entite.add_component("TilemapRenderer").props["asset"] = "maps/carte.tmj"
    scene.add_entity(entite)
    for e in entites:
        scene.add_entity(e)
    scene.save(root / "scenes" / "niveau.scene")
    manifeste = next(root.glob("*.orvyx"))
    data = json.loads(manifeste.read_text())
    data["scenes"] = ["scenes/niveau.scene"]
    manifeste.write_text(json.dumps(data))
    return root


def _tenir(engine, touche, secondes):
    engine.input.on_key_press(touche, 0)
    _tick(engine, secondes)
    engine.input.on_key_release(touche, 0)
    engine.update(1 / 60)


def _angle(bullet):
    return round(math.degrees(math.atan2(-bullet.vy, bullet.vx))) % 360


# ── Composants et actions ───────────────────────────────────────────────────

def test_composant_et_actions():
    tir = ComponentData.make("Shooter").props
    assert tir["fire"] == "auto" and tir["target"] == "player" and tir["direction"] == 180.0
    assert "Shooter" in ADDABLE_COMPONENTS
    for type_id in ("Wave", "Chest", "Lock", "Switch", "Pushable"):     # posables dans ScenEd
        assert type_id in ADDABLE_COMPONENTS
    assert {"scroll_x", "scroll_y"} <= set(ComponentData.make("Camera").props)
    assert ComponentData.make("PlayerController").props["on_screen"] is False
    assert ComponentData.make("Mover").props["on_screen"] is False
    assert set(fmt.SHOOTER_KEYS) == set(tir)
    assert fmt.validate([{"action": "fire"}, {"action": "scroll", "x": 0},
                         {"action": "shooter", "count": 3, "spread": 10}]) == []
    assert fmt.validate([{"action": "shooter", "vitesse": 3}]) != []


# ── Tirs ────────────────────────────────────────────────────────────────────

def test_un_ennemi_tire_sur_le_joueur(tmp_path):
    root = _projet(tmp_path, [_vaisseau(60, 120),
                              _ennemi("Tourelle", 200, 120, tir={"speed": 200.0, "cooldown": 0.5})])
    engine = _engine(root)
    joueur = _entite(engine, "Vaisseau")
    tirs, coups = _ecoute(engine, "projectile.fired"), _ecoute(engine, "projectile.hit")
    engine.update(1 / 60)
    assert len(tirs) == 1 and len(engine.projectiles.bullets) == 1
    assert engine.projectiles.bullets[0].vx < 0                         # 180° : vers la gauche
    _tick(engine, 0.8)
    assert coups and coups[0][0] is joueur and _vie(joueur) < 3


def test_le_joueur_tire_en_tenant_la_touche(tmp_path):
    root = _projet(tmp_path, [_vaisseau(60, 120, speed=300.0),
                              _ennemi("Cible", 200, 120, vie=2)])
    engine = _engine(root)
    morts = _ecoute(engine, "health.dead")
    _tick(engine, 0.3)
    assert engine.projectiles.bullets == []                             # pas de touche, pas de tir
    _tenir(engine, key.J, 1.0)
    assert morts and morts[0][0].name == "Cible"
    assert all(e.name != "Cible" for e in engine.scene.all_entities())


def test_le_tir_ne_touche_pas_son_tireur_ni_ses_allies(tmp_path):
    root = _projet(tmp_path, [_vaisseau(40, 40),
                              _ennemi("A", 200, 120, tir={"direction": 180.0, "speed": 100.0}),
                              _ennemi("B", 150, 120)])
    engine = _engine(root)
    _tick(engine, 1.0)
    assert _vie(_entite(engine, "A")) == 2 and _vie(_entite(engine, "B")) == 2


def test_salve_eventail_et_rotation(tmp_path):
    root = _projet(tmp_path, [_vaisseau(40, 40),
                              _ennemi("Boss", 160, 120, tir={"fire": "actions", "count": 3,
                                                              "spread": 20.0, "spin": 90.0,
                                                              "direction": 0.0})])
    engine = _engine(root)
    boss = _entite(engine, "Boss")
    _tick(engine, 0.5)
    assert engine.projectiles.bullets == []                             # « actions » : jamais seul
    assert engine.projectiles.fire(boss) == 3
    assert sorted(_angle(b) for b in engine.projectiles.bullets) == [0, 20, 340]
    engine.actions.run([{"action": "fire", "entity": "Boss"}])
    assert sorted(_angle(b) for b in engine.projectiles.bullets[3:]) == [70, 90, 110]


def test_viser_le_joueur(tmp_path):
    root = _projet(tmp_path, [_vaisseau(100, 40),
                              _ennemi("Tireur", 100, 140, tir={"aim": True, "direction": 0.0})])
    engine = _engine(root)
    engine.update(1 / 60)
    bullet = engine.projectiles.bullets[0]
    assert abs(bullet.vx) < 1e-6 and bullet.vy < 0                     # droit vers le haut


def test_projectiles_retires_hors_de_la_vue_et_contre_un_mur(tmp_path):
    root = _projet(tmp_path, [_vaisseau(40, 40),
                              _ennemi("Gauche", 160, 120, tir={"direction": 180.0, "cooldown": 9}),
                              _ennemi("Droite", 160, 200, tir={"direction": 0.0, "cooldown": 9})],
                   mur=(240, 180, 16, 40))
    engine = _engine(root)
    engine.update(1 / 60)
    assert len(engine.projectiles.bullets) == 2
    _tick(engine, 0.5)
    restants = [b for b in engine.projectiles.bullets]
    assert len(restants) == 1 and restants[0].vx < 0                    # celui de droite : le mur
    _tick(engine, 1.5)
    assert engine.projectiles.bullets == []                             # sorti de la vue


def test_trop_de_projectiles(tmp_path):
    root = _projet(tmp_path, [_vaisseau(40, 40)])
    engine = _engine(root)
    for _ in range(MAX_BULLETS + 10):
        engine.projectiles.shoot(100, 100, 0, 0)
    assert len(engine.projectiles.bullets) == MAX_BULLETS


def test_amelioration_du_tir(tmp_path):
    root = _projet(tmp_path, [_vaisseau(60, 120, speed=300.0)])
    engine = _engine(root)
    joueur = _entite(engine, "Vaisseau")
    engine.actions.run([{"action": "shooter", "count": 3, "spread": 15}])
    assert joueur.get_component("Shooter").props["count"] == 3
    _tenir(engine, key.J, 0.05)
    assert len(engine.projectiles.bullets) == 3


def test_tireur_auto_hors_de_la_vue(tmp_path):
    root = _projet(tmp_path, [_vaisseau(60, 120), _camera(160, 120),
                              _ennemi("Loin", 600, 120, tir={})], largeur=60)
    engine = _engine(root)
    _tick(engine, 1.0)
    assert engine.projectiles.bullets == []


# ── Défilement ──────────────────────────────────────────────────────────────

def test_la_vue_defile_jusqu_au_bout(tmp_path):
    root = _projet(tmp_path, [_vaisseau(60, 120), _camera(160, 120, scroll_x=200.0)],
                   largeur=40)                                          # 640 px : 320 à parcourir
    engine = _engine(root)
    fins = _ecoute(engine, "camera.scroll_end")
    _tick(engine, 0.5)
    assert 250 < engine.camera.position[0] < 270
    assert abs(engine.camera.scroll_velocity[0] - 200.0) < 1e-6
    _tick(engine, 1.5)
    assert engine.camera.position[0] == 480 and len(fins) == 1
    assert engine.camera.scroll_velocity == (0.0, 0.0)


def test_action_scroll(tmp_path):
    root = _projet(tmp_path, [_vaisseau(60, 120), _camera(160, 120, scroll_x=60.0)], largeur=60)
    engine = _engine(root)
    _tick(engine, 0.5)
    engine.actions.run([{"action": "scroll", "x": 0}])
    arret = engine.camera.position
    _tick(engine, 0.5)
    assert engine.camera.position == arret                              # ne revient pas
    engine.actions.run([{"action": "scroll", "x": 120}])
    _tick(engine, 0.5)
    assert engine.camera.position[0] > arret[0] + 50


def test_le_joueur_reste_dans_l_ecran(tmp_path):
    root = _projet(tmp_path, [_vaisseau(30, 120, on_screen=True),
                              _camera(160, 120, scroll_x=100.0)], largeur=60)
    engine = _engine(root)
    joueur = _entite(engine, "Vaisseau")
    _tick(engine, 1.0)
    left, _top, width, _h = engine.camera.view_rect()
    assert joueur.x >= left + 4                                         # emporté par la vue
    _tenir(engine, key.LEFT, 1.0)
    left, _top, width, _h = engine.camera.view_rect()
    assert left + 4 <= joueur.x < left + 12                             # bloqué au bord gauche
    _tenir(engine, key.RIGHT, 5.0)
    left, _top, width, _h = engine.camera.view_rect()
    assert left + width - 12 < joueur.x <= left + width - 4             # … et au bord droit
    _tenir(engine, key.UP, 3.0)
    assert 4 - 1 <= joueur.y <= 8


def test_un_ennemi_attend_la_vue_puis_disparait(tmp_path):
    ennemi = _ennemi("Passant", 500, 120, mover={"distance_x": -100.0, "speed": 200.0,
                                                  "loop": "remove", "on_screen": True})
    root = _projet(tmp_path, [_vaisseau(60, 120), _camera(160, 120, scroll_x=200.0), ennemi],
                   largeur=60)
    engine = _engine(root)
    retires = _ecoute(engine, "entity.removed")
    _tick(engine, 0.5)
    assert _entite(engine, "Passant").x == 500                          # pas encore vu
    _tick(engine, 1.5)
    assert retires and retires[0][0].name == "Passant"


def test_verification_du_tir(tmp_path):
    from orvyx.core.checks import check_project

    root = _projet(tmp_path, [_vaisseau(60, 120),
                              _ennemi("Muet", 200, 120, tir={"fire": "key", "effect": "zut"})])
    messages = [p.message for p in check_project(root) if "Shooter" in p.where]
    assert any("effet de particules inconnu" in m for m in messages)
    assert any("ne tirera jamais" in m for m in messages)


def test_ecrase_contre_un_mur_par_le_defilement(tmp_path):
    root = _projet(tmp_path, [_vaisseau(40, 120, on_screen=True),
                              _camera(160, 120, scroll_x=100.0)],
                   largeur=60, mur=(56, 0, 16, 240))                   # un mur sur toute la hauteur
    engine = _engine(root)
    joueur = _entite(engine, "Vaisseau")
    ecrases = _ecoute(engine, "player.crushed")
    _tick(engine, 2.0)
    assert ecrases and _vie(joueur) == 0


# ── Modèle de projet ────────────────────────────────────────────────────────

def test_modele_shmup_jouable(tmp_path):
    from orvyx.core.checks import ERROR, check_project
    from orvyx.core.shmup_template import SCORE

    root, data = core_project.create_project("Fusee", tmp_path, template="Shmup",
                                             width=640, height=360)
    assert data["engine"]["gravity"] is False
    assert [p for p in check_project(root) if p.severity == ERROR] == []
    assert (root / "menus" / "hud.json").is_file()
    engine = _engine(root)
    joueur = engine.entities.player.entity
    assert engine.camera.zoom == 2.0 and engine.camera.scrolling
    fins = _ecoute(engine, "camera.scroll_end")
    engine.input.on_key_press(key.J, 0)                                # tire sans arrêt
    for seconde in range(24):
        engine.input.on_key_press(key.UP if seconde % 2 else key.DOWN, 0)
        _tick(engine, 1.0)
        engine.input.on_key_release(key.UP if seconde % 2 else key.DOWN, 0)
        if fins:
            break
    assert fins                                                         # la vue est au bout
    assert engine.scripts.game.get(SCORE, 0) > 0                        # des ennemis abattus
    left, top, width, height = engine.camera.view_rect()
    assert left <= joueur.x <= left + width or _vie(joueur) == 0


def test_nouvelle_scene_shmup():
    scene = SceneDocument.from_template("Shmup", width=640, height=360)
    noms = sorted(e.name for e in scene.entities)
    assert noms == ["Camera", "Player"]
    camera = next(e for e in scene.entities if e.name == "Camera").get_component("Camera")
    assert camera.props["scroll_x"] > 0 and camera.props["zoom"] == 2.0


def test_l_amelioration_suit_le_joueur_au_niveau_suivant(tmp_path):
    root = _projet(tmp_path, [_vaisseau(60, 120, speed=300.0)])
    (root / "scenes" / "niveau2.scene").write_bytes((root / "scenes" / "niveau.scene").read_bytes())
    engine = _engine(root)
    engine.actions.run([{"action": "shooter", "count": 3}])
    engine.level.change("scenes/niveau2.scene")
    joueur = engine.entities.player.entity
    assert joueur.get_component("Shooter").props["count"] == 3
    assert engine.projectiles.fire(joueur) == 3


def test_actions_a_la_fin_du_defilement(tmp_path):
    camera = _camera(160, 120, scroll_x=400.0,
                     on_scroll_end=[{"action": "set", "var": "fini", "value": True}])
    root = _projet(tmp_path, [_vaisseau(60, 120), camera], largeur=40)
    engine = _engine(root)
    _tick(engine, 0.5)
    assert not engine.scripts.game.get("fini")
    _tick(engine, 0.5)
    assert engine.scripts.game.get("fini") is True


# ── Aperçu des tirs dans ScenEd ─────────────────────────────────────────────

def test_apercu_des_tirs():
    from orvyx.core import shooter
    assert shooter.volley(180, 3, 30) == [150, 180, 210]
    vx, vy = shooter.velocity(90, 10)
    assert abs(vx) < 1e-9 and vy == -10                      # 90° monte : y vers le bas
    assert shooter.preview(EntityData.create("Rien", 0, 0)) is None
    tourelle = EntityData.create("Tourelle", 100, 50)
    tourelle.add_component("Shooter").props.update(
        count=3, spread=20.0, offset_x=-8.0, speed=50.0, life=2.0, aim=True)
    apercu = shooter.preview(tourelle)
    assert apercu.muzzle == (92.0, 50.0) and apercu.range == 100.0 and apercu.aim
    assert apercu.shots == [[160.0, 180.0, 200.0]]          # sans rotation : un seul tir
    tourelle.get_component("Shooter").props["spin"] = 10.0
    apercu = shooter.preview(tourelle)
    assert len(apercu.shots) == shooter.PREVIEW_SHOTS
    assert apercu.shots[1] == [170.0, 190.0, 210.0]           # le tir suivant a tourné


def test_le_moteur_tire_comme_l_apercu(tmp_path):
    from orvyx.core import shooter
    boss = _ennemi("Boss", 150, 60, tir={"count": 5, "spread": 30.0, "spin": 12.0,
                                         "direction": 180.0})
    engine = _engine(_projet(tmp_path, [_vaisseau(20, 60), boss]))
    attendu = shooter.preview(boss, shots=2).shots
    for tir in attendu:
        avant = len(engine.projectiles.bullets)
        engine.projectiles.fire(boss)
        angles = sorted(round(_angle(b) % 360, 3) for b in engine.projectiles.bullets[avant:])
        assert angles == sorted(round(a % 360, 3) for a in tir)


def test_scened_dessine_les_tirs_de_la_selection():
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from orvyx.editor.ui.tabs.scene_editor.scene_canvas import SceneCanvasWidget
    doc = SceneDocument.blank("s", 320, 240)
    tourelle = EntityData.create("Tourelle", 160, 120)
    tourelle.add_component("Shooter").props.update(count=3, spin=15.0)
    caisse = EntityData.create("Caisse", 40, 40)
    doc.add_entity(tourelle)
    doc.add_entity(caisse)
    canvas = SceneCanvasWidget()
    canvas.resize(320, 240)
    canvas.set_document(doc)
    dessins = []
    original = canvas._shooter_overlay.draw
    canvas._shooter_overlay.draw = lambda painter, c, entity: (
        dessins.append(entity.name), original(painter, c, entity))
    canvas.grab()
    assert dessins == []                                     # rien de sélectionné
    canvas.set_selection([tourelle.uid])
    canvas.grab()
    assert dessins == ["Tourelle"]
    canvas.set_selection([caisse.uid])                       # sans Shooter : rien
    canvas.grab()
    assert dessins == ["Tourelle"]


def test_toutes_les_actions_ont_un_libelle():
    pytest.importorskip("PySide6")
    from orvyx.editor.ui.tabs.language_editor.dialogue_editor import ACTION_LABELS
    assert set(fmt.ACTIONS) <= set(ACTION_LABELS)
